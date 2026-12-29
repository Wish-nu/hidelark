#!/usr/bin/env python3
"""Start a finished Hidelark build with an empty home folder and check what is inside it.

Usage: check.py /path/to/hidelark [folder for screenshots]
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "lab")]
import apply  # noqa: E402
import browser  # noqa: E402
from visit import Marionette, addon_address, open_tab  # noqa: E402

AD_BLOCKER = "uBlock0@raymondhill.net"
FACTS = """
const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
const { AppConstants } = ChromeUtils.importESModule("resource://gre/modules/AppConstants.sys.mjs");
const { ContentBlockingPrefs } = ChromeUtils.importESModule(
  "moz-src:///browser/components/protections/ContentBlockingPrefs.sys.mjs");
const [id, blockerId, names, done] = arguments;
(async () => {
  const defaults = Services.prefs.getDefaultBranch("");
  const read = (branch, name) => ({
    [Ci.nsIPrefBranch.PREF_BOOL]: () => branch.getBoolPref(name, null),
    [Ci.nsIPrefBranch.PREF_INT]: () => branch.getIntPref(name, null),
    [Ci.nsIPrefBranch.PREF_STRING]: () => branch.getStringPref(name, null),
  })[branch.getPrefType(name)]?.() ?? null;
  const addon = await AddonManager.getAddonByID(id);
  const policy = WebExtensionPolicy.getByID(id);
  const blocker = await AddonManager.getAddonByID(blockerId);
  done({
    name: Services.appinfo.name, vendor: Services.appinfo.vendor, version: Services.appinfo.version,
    title: Services.strings.createBundle("chrome://branding/locale/brand.properties")
      .GetStringFromName("brandFullName"),
    agent: Cc["@mozilla.org/network/protocol;1?name=http"].getService(Ci.nsIHttpProtocolHandler).userAgent,
    profile: Services.dirsvc.get("ProfD", Ci.nsIFile).path,
    button: addon && { active: addon.isActive, builtin: addon.isBuiltin, version: addon.version,
      privateWindows: policy.privateBrowsingAllowed },
    adBlocker: blocker && { version: blocker.version, active: blocker.isActive,
      signed: blocker.signedState === AddonManager.SIGNEDSTATE_SIGNED,
      removable: Boolean(blocker.permissions & AddonManager.PERM_CAN_UNINSTALL),
      updates: AddonManager.shouldAutoUpdate(blocker) },
    strictBlocking: ContentBlockingPrefs.prefsMatch("strict"),
    signing: AppConstants.MOZ_REQUIRE_SIGNING, updater: AppConstants.MOZ_UPDATER,
    crashReporter: AppConstants.MOZ_CRASHREPORTER, telemetry: AppConstants.MOZ_TELEMETRY_REPORTING,
    safeBrowsingKey: AppConstants.MOZ_GOOGLE_SAFEBROWSING_API_KEY !== "no-google-safebrowsing-api-key",
    settings: Object.fromEntries(names.map(name => [name, [read(defaults, name), read(Services.prefs, name)]])),
    home: Services.prefs.getStringPref("browser.startup.homepage"),
    pages: Array.from(Services.wm.getMostRecentWindow("navigator:browser").gBrowser.tabs,
      tab => tab.linkedBrowser.currentURI.spec),
    popups: Array.from(Services.wm.getMostRecentWindow("navigator:browser").document
      .querySelectorAll("panel[panelopen=true], popupnotification:not([hidden])"), popup => popup.id),
  });
})().catch(error => done({ failed: String(error) }));
"""
INSTALL = """
const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
const [path, done] = arguments;
(async () => {
  const file = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
  file.initWithPath(path);
  const install = await AddonManager.getInstallForFile(file);
  try { await install.install(); } catch (error) {}
  done(install.addon && install.state === AddonManager.STATE_INSTALLED ? "accepted" : "refused");
})().catch(error => done("refused"));
"""


def main():
    program = str(Path(sys.argv[1]).resolve())
    shots = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        environment = {**os.environ, "HOME": home, "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"}
        for name in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            environment.pop(name, None)
        # Automation normally switches some protections off. The first start only makes the profile,
        # so that the second can be told to leave them on.
        # On Windows the program starts a second one and stops, unless told to wait for it. The
        # profile goes to the real settings folder there, so only run this on a test computer.
        wait = ["-wait-for-browser"] if os.name == "nt" else []
        profiles = Path(os.environ["APPDATA"]) / "Hidelark" if wait else Path(home)
        subprocess.run([program, *wait, "--headless", "--screenshot", f"{home}/unused.png", "about:blank"],
                       env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        for times in profiles.glob("**/times.json"):
            (times.parent / "user.js").write_text('user_pref("remote.prefs.recommended", false);\n')
        process = subprocess.Popen([program, *wait, "--marionette", "--remote-allow-system-access"],
                                   env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            control = Marionette()
            control.call("WebDriver:NewSession")
            time.sleep(6)
            expected = apply.settings()
            control.call("Marionette:SetContext", value="chrome")
            facts = control.call("WebDriver:ExecuteAsyncScript", script=FACTS,
                                 args=[browser.ADDON_ID, AD_BLOCKER, list(expected)])["value"]
            stranger = Path(home) / "stranger.xpi"
            with zipfile.ZipFile(stranger, "w") as package:
                package.writestr("manifest.json", json.dumps({
                    "manifest_version": 2, "name": "Stranger", "version": "1",
                    "browser_specific_settings": {"gecko": {"id": "stranger@example.org"}}}))
            facts["unsigned add-on"] = control.call("WebDriver:ExecuteAsyncScript", script=INSTALL,
                                                    args=[str(stranger)])["value"]
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                address = addon_address(control)
                open_tab(control, address + "start.html")
                time.sleep(1)
                control.call("Marionette:SetContext", value="chrome")
                picture = control.call("WebDriver:TakeScreenshot", full=False)["value"]
                (shots / "own-build.png").write_bytes(base64.b64decode(picture))
            control.call("Marionette:Quit", flags=["eForceQuit"])
            process.wait(20)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        facts["profile"] = facts.get("profile", "").replace(home, "~")
    seen = facts.pop("settings", {})
    # Both the built-in value and the one in use have to match. The blocking level is the
    # exception: it is chosen at the first start.
    wrong = {name: seen.get(name) for name, value in expected.items()
             if seen.get(name) != [None if name == apply.LEVEL else value, value]}
    print(json.dumps(facts, indent=2))
    print(f"{len(expected) - len(wrong)} of {len(expected)} settings are inside and in use")
    for name, value in wrong.items():
        print(f"  {name}: {value}")
    button = facts.get("button") or {}
    blocker = facts.get("adBlocker") or {}
    good = (all(blocker.get(fact) for fact in ("active", "signed", "removable", "updates"))
            and not facts.get("popups") and not wrong and facts.get("strictBlocking") and facts.get("name") == "Hidelark" and button.get("active") and button.get("builtin")
            and not button.get("privateWindows") and facts["unsigned add-on"] == "refused"
            and "Hidelark" not in facts["agent"])
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
