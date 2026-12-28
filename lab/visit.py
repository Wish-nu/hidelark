#!/usr/bin/env python3
"""Visit the lab sites in one Firefox session, controlled over Firefox's Marionette port."""
import base64
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import browser  # noqa: E402

PAGES = ["https://ordinary-shop.test/", "https://private-clinic.test/appointments",
         "http://plain-site.test/search/my-private-question"]

# Extra cases for the button: IPv6, a site that sends you on, a second visit and a kept copy.
BUTTON_PAGES = PAGES + ["https://modern-site.test/", "https://moved-site.test/", PAGES[0],
                        "https://kept-site.test/", "https://kept-site.test/"]


class Marionette:
    def __init__(self, port=2828, wait=40):
        deadline = time.time() + wait
        while True:
            try:
                self.socket = socket.create_connection(("127.0.0.1", port), timeout=120)
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.3)
        self.buffer = b""
        self.count = 0
        self.receive()

    def receive(self):
        while b":" not in self.buffer:
            self.buffer += self.socket.recv(65536)
        size, self.buffer = self.buffer.split(b":", 1)
        while len(self.buffer) < int(size):
            self.buffer += self.socket.recv(65536)
        message, self.buffer = self.buffer[:int(size)], self.buffer[int(size):]
        return json.loads(message)

    def call(self, command, **parameters):
        self.count += 1
        data = json.dumps([0, self.count, command, parameters]).encode()
        self.socket.sendall(str(len(data)).encode() + b":" + data)
        _, _, error, result = self.receive()
        if error:
            raise RuntimeError(error["message"].splitlines()[0])
        return result


def open_tab(control, url):
    handle = control.call("WebDriver:NewWindow", type="tab")["handle"]
    control.call("WebDriver:SwitchToWindow", handle=handle)
    control.call("WebDriver:Navigate", url=url)


def addon_address(control):
    control.call("Marionette:SetContext", value="chrome")
    script = f'return WebExtensionPolicy.getByID("{browser.ADDON_ID}").mozExtensionHostname'
    name = control.call("WebDriver:ExecuteScript", script=script, args=[])["value"]
    control.call("Marionette:SetContext", value="content")
    return f"moz-extension://{name}/"


def ask_addon(control, address, site, picture):
    """Open the button's panel for a site and read what it tells the user."""
    open_tab(control, f"{address}popup.html?site={site}")
    script = """for (const row of document.querySelectorAll("details")) row.open = true;
        const list = id => [...document.querySelectorAll(id + " li")].map(li => li.innerText.split("\\n")[0]);
        return {site: document.querySelector("#site").textContent,
          verdict: document.querySelector("#verdict").textContent,
          rows: Object.fromEntries([...document.querySelectorAll("summary")].map(s =>
            [s.children[0].textContent, s.children[1].textContent])),
          blocked: list("#blocked")};"""
    for _ in range(20):
        ready = control.call("WebDriver:ExecuteScript", args=[],
                             script="return document.body.dataset.ready === 'yes'")["value"]
        if ready:
            break
        time.sleep(0.1)
    answer = control.call("WebDriver:ExecuteScript", script=script, args=[])["value"]
    element = control.call("WebDriver:FindElement", using="css selector", value="main")["value"]
    image = control.call("WebDriver:TakeScreenshot", id=list(element.values())[0], full=False)["value"]
    picture.write_bytes(base64.b64decode(image))
    return answer


def read_start_page(control, address, picture):
    """What the start page says about everything since the browser opened."""
    open_tab(control, f"{address}start.html")
    time.sleep(1)
    answer = control.call("WebDriver:ExecuteScript", args=[], script="""return {
        names: Object.fromEntries([...document.querySelectorAll("#names li")].map(li =>
          [li.textContent, li.className === "covered" ? "Hidden" : "Readable"])),
        blocked: document.querySelector("#blocked").title.split("\\n").filter(Boolean)};""")["value"]
    picture.write_bytes(base64.b64decode(control.call("WebDriver:TakeScreenshot", full=False)["value"]))
    return answer


def main():
    firefox, mode, profile, output = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
    # The button rounds check the button. The others measure traffic, without the button.
    addon = mode.startswith("button-")
    own_build = firefox == os.environ.get("OWN_BUILD")  # has its settings and the button inside
    prefs = {} if own_build or mode in ("ordinary", "button-ordinary") else browser.all_prefs()
    if addon and own_build:
        pass
    elif addon:
        if browser.channel(firefox) not in browser.OPEN_CHANNELS:
            print("  Skipped: the button needs Firefox ESR, Developer Edition or Nightly.")
            return
        browser.install_addon(profile)
        prefs.update(browser.ADDON_PREFS)
    else:
        # Automation normally switches some background features off. Keep them on for a fair test.
        prefs["remote.prefs.recommended"] = False
    browser.write_profile(profile, prefs)
    # Newer versions of Firefox ask for this in the environment instead of on the command line.
    environment = {**os.environ, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"}
    process = subprocess.Popen([firefox, "--headless", "--no-remote", "--marionette",
                                "--remote-allow-system-access",
                                "--profile", str(profile)],
                               env=environment, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    results = []
    try:
        control = Marionette()
        control.call("WebDriver:NewSession")
        control.call("WebDriver:SetTimeouts", pageLoad=8000)
        time.sleep(8)  # let start-up traffic happen, and the block list load
        address = addon_address(control) if addon else ""
        for page in (BUTTON_PAGES if addon else PAGES):
            try:
                if addon:
                    open_tab(control, page)
                else:
                    control.call("WebDriver:Navigate", url=page)
                problem = None
            except RuntimeError as error:
                problem = str(error)
            time.sleep(2)
            try:
                title = control.call("WebDriver:GetTitle")["value"]
            except RuntimeError:
                title = ""  # Firefox's own error pages do not always share a title
            result = {"page": page, "title": title, "problem": problem}
            if addon and not problem:
                host = page.split("/")[2].replace("moved-site", "www.moved-site")
                result["button"] = ask_addon(control, address, host,
                                              output.parent / f"button-{host}.png")
            results.append(result)
        if addon:
            start = read_start_page(control, address, output.parent / "start-page.png")
            (output.parent / "start.json").write_text(json.dumps(start, indent=2))
        control.call("Marionette:Quit", flags=["eForceQuit"])
        process.wait(15)
    finally:
        if process.poll() is None:
            process.kill()
    output.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
