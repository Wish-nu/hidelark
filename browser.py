#!/usr/bin/env python3
"""Open the Firefox you already have with private settings, in its own profile.

Your normal Firefox profile, bookmarks and passwords are never touched.
"""
import argparse
import functools
import http.server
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
    with zipfile.ZipFile(folder / f"{ADDON_ID}.xpi", "w", zipfile.ZIP_DEFLATED) as package:
        for source in sorted((HERE / "addon").iterdir()):
            package.write(source, source.name)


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="about:blank")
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
        print("Firefox was not found. Install it from https://www.firefox.com, "
              "or point to it with --firefox.", file=sys.stderr)
        return 1
    # An absolute path: Firefox rejects a relative one.
    profile = args.profile.expanduser().resolve()
    prefs = all_prefs(args.allow_dns_fallback, args.look_alike)
    if channel(firefox) in OPEN_CHANNELS:
        install_addon(profile)
        prefs.update(ADDON_PREFS)
    else:
        print("The provider button is off: this Firefox only accepts add-ons signed by Mozilla. "
              "The README shows how to get it.")
    write_profile(profile, prefs)
    url = args.url
    if args.check_fingerprint:
        url = serve_fingerprint_check()
    process = subprocess.Popen([firefox, "--no-remote", "--profile", str(profile), url])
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
