#!/usr/bin/env python3
"""Open the fingerprint check in Firefox with each kind of settings and check the results.

Needs Firefox and a screen. Without a screen, Firefox has no 3D drawing to test.
Usage: FIREFOX=/path/to/firefox python3 lab/fingerprint.py [ordinary] [private] [look-alike]
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import browser  # noqa: E402
from visit import Marionette  # noqa: E402

# What each line must say. Lines not named here are only reported.
EXPECTED = {
    "ordinary": {"drawing": "Same", "drawing3d": "Same", "graphics": "Same"},
    "private": {"drawing": "Differs", "drawing3d": "Differs", "graphics": "Hidden", "fonts": "Hidden"},
    "look-alike": {"drawing": "Differs", "drawing3d": "Differs", "graphics": "Hidden", "fonts": "Hidden"},
}
READ = """return Object.fromEntries([...document.querySelectorAll("tbody tr")].map(row =>
    [row.dataset.key, [...row.cells].slice(1).map(cell => cell.textContent)]));"""


def run(firefox, mode, url, work):
    prefs = {} if mode == "ordinary" else browser.all_prefs(look_alike=mode == "look-alike")
    profile = Path(tempfile.mkdtemp())
    browser.write_profile(profile, prefs)
    environment = {name: value for name, value in os.environ.items() if "proxy" not in name.lower()}
    process = subprocess.Popen([firefox, "--no-remote", "--marionette", "--profile", str(profile)],
                               env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        control = Marionette()
        control.call("WebDriver:NewSession")
        control.call("WebDriver:Navigate", url=url)
        for _ in range(100):
            if control.call("WebDriver:ExecuteScript", args=[],
                            script="return document.body.dataset.ready === 'yes'")["value"]:
                break
            time.sleep(0.1)
        rows = control.call("WebDriver:ExecuteScript", script=READ, args=[])["value"]
        picture = control.call("WebDriver:TakeScreenshot", full=True)["value"]
        (work / f"fingerprint-{mode}.png").write_bytes(base64.b64decode(picture))
        control.call("Marionette:Quit", flags=["eForceQuit"])
        process.wait(15)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        shutil.rmtree(profile, ignore_errors=True)
    return rows


def main():
    firefox = os.environ.get("FIREFOX") or browser.find_firefox()
    if not firefox:
        sys.exit("Set FIREFOX to the path of Firefox.")
    work = HERE / "work"
    work.mkdir(exist_ok=True)
    url = browser.serve_fingerprint_check()
    results, wrong = {}, []
    for mode in sys.argv[1:] or EXPECTED:
        rows = results[mode] = run(firefox, mode, url, work)
        print(f"\n{mode}")
        for key, (first, second, result) in rows.items():
            print(f"  {key:10} {result:14} {first[:40]} | {second[:40]}")
        for key, expected in EXPECTED[mode].items():
            found = rows.get(key, ["", "", "missing"])[2]
            if found != expected:
                wrong.append(f"{mode}, {key}: expected {expected}, got {found}")
    (work / "fingerprint.json").write_text(json.dumps(results, indent=2))
    print("\n" + ("\n".join(wrong) or "Every line was as expected."))
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
