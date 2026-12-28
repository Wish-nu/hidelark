#!/usr/bin/env python3
"""Open the Firefox you already have with private settings, in its own profile.

Your normal Firefox profile, bookmarks and passwords are never touched.
"""
import argparse
import functools
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The folder keeps its name from before Hidelark had one, so nobody loses their profile.
# Not a hidden folder: Ubuntu's snap version of Firefox cannot open those.
DEFAULT_PROFILE = Path.home() / "PrivacyBrowser" / "profile"

ADDON_ID = "provider-view@privacy-browser.local"
# Ordinary Firefox only accepts add-ons signed by Mozilla. These versions let you turn that off.
OPEN_CHANNELS = {"esr", "aurora", "nightly"}
ADDON_PREFS = {
    "xpinstall.signatures.required": False,
    "extensions.autoDisableScopes": 14,  # switch on add-ons found in this profile, and no others
}


def load_groups():
    return json.loads((HERE / "settings.json").read_text(encoding="utf-8"))


def all_prefs(allow_dns_fallback=False, look_alike=False):
    prefs = {}
    for group in load_groups():
        prefs.update(group["prefs"])
    if allow_dns_fallback:
        # 2 = try encrypted DNS first, then ordinary DNS. 3 = encrypted only.
        prefs["network.trr.mode"] = 2
    if look_alike:
        prefs["privacy.resistFingerprinting"] = True
    return prefs


def to_user_js(prefs):
    lines = ["// Written by browser.py each time it starts. Edit settings.json instead."]
    for name, value in prefs.items():
        lines.append(f"user_pref({json.dumps(name)}, {json.dumps(value)});")
    return "\n".join(lines) + "\n"


def write_profile(profile, prefs):
    profile.mkdir(parents=True, exist_ok=True)
    # Firefox reads user.js at every start, so these settings always win.
    (profile / "user.js").write_text(to_user_js(prefs), encoding="utf-8")


def channel(firefox):
    """Which kind of Firefox this is, such as "release" or "esr". Empty if it does not say."""
    folder = Path(firefox).resolve().parent
    for base in (folder, folder / "FirefoxApp"):
        try:
            text = (base / "defaults" / "pref" / "channel-prefs.js").read_text(encoding="utf-8")
        except OSError:
            continue
        found = re.search(r'"app\.update\.channel",\s*"([^"]+)"', text)
        if found:
            return found.group(1)
    return ""


def install_addon(profile):
    folder = profile / "extensions"
    folder.mkdir(parents=True, exist_ok=True)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as package:
        for source in sorted((HERE / "addon").iterdir()):
            package.write(source, source.name)
    # Windows does not allow changing the file while the browser is open, so only do it if needed.
    target = folder / f"{ADDON_ID}.xpi"
    if not target.exists() or target.read_bytes() != data.getvalue():
        target.write_bytes(data.getvalue())


def find_firefox():
    # ESR and Developer Edition come first, because they can load the provider button.
    candidates = [shutil.which("firefox-esr"), shutil.which("firefox")]
    if sys.platform == "darwin":
        candidates.append("/Applications/Firefox.app/Contents/MacOS/firefox")
    if os.name == "nt":
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
            base = os.environ.get(variable)
            if base:
                candidates.insert(0, str(Path(base) / "Firefox Developer Edition" / "firefox.exe"))
                candidates.append(str(Path(base) / "Mozilla Firefox" / "firefox.exe"))
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def complain(message):
    if sys.stderr:
        print(message, file=sys.stderr)
    elif os.name == "nt":  # started from the desktop shortcut, so there is no terminal
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "Hidelark", 0x10)


def windowless_python():
    """The Python that opens no terminal window. Falls back to the ordinary one."""
    quiet = Path(sys.executable).with_name("pythonw.exe")
    return str(quiet) if quiet.exists() else sys.executable


def make_shortcut(arguments):
    """Put a shortcut on the Windows desktop. It starts the browser with these arguments."""
    script = """$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
# Hidelark was called Privacy Browser before. Remove the shortcut made under that name.
$old = Join-Path $desktop 'Privacy Browser.lnk'
if ((Test-Path $old) -and $shell.CreateShortcut($old).Arguments -like '*browser.py*') { Remove-Item $old }
$path = Join-Path $desktop 'Hidelark.lnk'
$link = $shell.CreateShortcut($path)
$link.TargetPath = $env:PB_TARGET
$link.Arguments = $env:PB_ARGUMENTS
$link.WorkingDirectory = $env:PB_FOLDER
$link.IconLocation = $env:PB_ICON
$link.Description = 'Firefox with private settings'
$link.Save()
$path"""
    # The values travel as variables, so spaces and quotes in folder names cannot break the script.
    values = {"PB_TARGET": windowless_python(), "PB_FOLDER": os.getcwd(),
              "PB_ARGUMENTS": subprocess.list2cmdline([str(HERE / "browser.py"), *arguments]),
              "PB_ICON": str(HERE / "icon.ico")}
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                            env={**os.environ, **values}, capture_output=True,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        complain("The shortcut could not be made.\n" + result.stderr.strip())
        return 1
    print(f"Shortcut made: {result.stdout.strip()}\n"
          "If you move this folder, run the same command again.")
    return 0


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve_fingerprint_check():
    """Serve the check page to this computer only, and return its address."""
    handler = functools.partial(QuietHandler, directory=str(HERE / "fingerprint"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://localhost:{server.server_port}/"


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("url", nargs="?", help="a page to open, instead of the start page")
    parser.add_argument("--firefox", help="path to Firefox, if it is not found by itself")
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--allow-dns-fallback", action="store_true",
                        help="use ordinary DNS if encrypted DNS fails, for example on hotel "
                             "Wi-Fi. Your provider can then see those lookups.")
    parser.add_argument("--look-alike", action="store_true",
                        help="hide more: every site sees the same time zone, a rounded window "
                             "size and other standard answers. Some sites will look or work wrong.")
    parser.add_argument("--check-fingerprint", action="store_true",
                        help="open a page that shows what two websites can read and compare")
    parser.add_argument("--make-shortcut", action="store_true",
                        help="put a shortcut on the Windows desktop, then stop. Other options "
                             "you add are kept in the shortcut.")
    parser.add_argument("--explain", action="store_true",
                        help="print what every setting is for, then stop")
    args = parser.parse_args()

    if args.explain:
        for group in load_groups():
            print(f"\n{group['group']}\n  {group['why']}")
            for name, value in group["prefs"].items():
                print(f"    {name} = {json.dumps(value)}")
        return 0

    firefox = args.firefox or find_firefox()
    if not firefox:
        complain("Firefox was not found. Install it from https://www.firefox.com, "
                 "or point to it with --firefox.")
        return 1
    if args.make_shortcut:
        if os.name != "nt":
            complain("--make-shortcut works on Windows only.")
            return 1
        return make_shortcut([option for option in sys.argv[1:] if option != "--make-shortcut"])
    # An absolute path: Firefox rejects a relative one.
    profile = args.profile.expanduser().resolve()
    prefs = all_prefs(args.allow_dns_fallback, args.look_alike)
    if channel(firefox) in OPEN_CHANNELS:
        try:
            install_addon(profile)
        except PermissionError:
            complain("Close Hidelark first, then start it again to update it.")
            return 1
        prefs.update(ADDON_PREFS)
    else:
        print("The provider button and the start page are off: this Firefox only accepts add-ons signed by Mozilla. "
              "The README shows how to get it.")
    write_profile(profile, prefs)
    url = args.url  # with no address, Firefox opens its home page, which the add-on sets
    if args.check_fingerprint:
        url = serve_fingerprint_check()
    process = subprocess.Popen([firefox, "--profile", str(profile), *([url] if url else [])])
    if args.check_fingerprint:
        # On Windows, firefox.exe starts the real browser and ends at once, so waiting for it
        # would stop the check page straight away. Wait for the user instead.
        print(f"The check page is running at {url}\n"
              "Open that address in your normal browser too, to compare.\n"
              "Keep this window open. Press Enter here when you have finished.", flush=True)
        try:
            input()
        except EOFError:  # nobody is at the keyboard
            pass
    return process.wait()


if __name__ == "__main__":
    sys.exit(main())
