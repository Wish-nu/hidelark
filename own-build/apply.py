#!/usr/bin/env python3
"""Turn a fresh copy of Firefox's source into Hidelark's source.

Usage: apply.py /path/to/firefox-source
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
START = "// Hidelark settings start here."
LEVEL = "browser.contentblocking.category"

# Settings that only make sense in our own build.
BUILD_PREFS = {
    "browser.aboutwelcome.enabled": False,  # Firefox's own welcome tour
    "browser.preonboarding.enabled": False,  # Mozilla's terms of use for official Firefox
    "browser.shell.checkDefaultBrowser": False,  # the installer does not register it as a choice
    "browser.newtab.preload": False,  # the start page is ours, so do not load Firefox's behind it
}


def replace(path, old, new, encoding="utf-8"):
    """Swap one piece of text, and stop if Firefox's source no longer has it exactly once."""
    text = path.read_text(encoding=encoding)
    if text.count(old) != 1:
        sys.exit(f"{path}: expected to find this once, found it {text.count(old)} times:\n{old}")
    path.write_text(text.replace(old, new), encoding=encoding)


def settings():
    prefs = dict(BUILD_PREFS)
    for group in json.loads((PROJECT / "settings.json").read_text(encoding="utf-8")):
        prefs.update(group["prefs"])
    return prefs


def add_settings(source):
    # The end of this file, because the last value given for a setting is the one that counts.
    path = source / "browser/app/profile/firefox.js"
    text = path.read_text(encoding="utf-8").split("\n" + START)[0].rstrip("\n")
    # The blocking level is chosen by set_strict_blocking instead.
    lines = [f"pref({json.dumps(name)}, {json.dumps(value)});"
             for name, value in settings().items() if name != LEVEL]
    path.write_text("\n".join([text, "", START, *lines, ""]), encoding="utf-8")


def set_strict_blocking(source):
    """Choose strict tracker blocking on the first start of a new profile.

    Firefox ignores a built-in default for this and goes back to standard, which leaves some of
    strict's protections off. Doing it once lets people pick another level and keep it.
    """
    replace(source / "browser/components/protections/ContentBlockingPrefs.sys.mjs",
            "  init() {\n    this.setPrefExpectationsAndUpdate();\n",
            "  init() {\n"
            '    if (!Services.prefs.getBoolPref("hidelark.strictChosen", false)) {\n'
            '      Services.prefs.setBoolPref("hidelark.strictChosen", true);\n'
            '      Services.prefs.setStringPref(this.PREF_CB_CATEGORY, "strict");\n'
            "    }\n"
            "    this.setPrefExpectationsAndUpdate();\n")


def add_button(source):
    """Put the add-on inside the browser, next to the ones Firefox already includes."""
    target = source / "browser/extensions/hidelark"
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(PROJECT / "addon", target / "extension")
    manifest_path = target / "extension/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Add-ons inside the browser may see private windows unless they say otherwise.
    manifest["incognito"] = "not_allowed"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (target / "moz.build").write_text('JAR_MANIFESTS += ["jar.mn"]\n', encoding="utf-8")
    (target / "jar.mn").write_text(
        "browser.jar:\n    builtin-addons/hidelark/ (extension/**)\n", encoding="utf-8")
    replace(source / "browser/extensions/moz.build",
            '    "formautofill",\n', '    "formautofill",\n    "hidelark",\n')
    # The start page is part of this browser, so do not ask whether an extension may set it.
    addon_id = manifest["browser_specific_settings"]["gecko"]["id"]
    replace(source / "browser/components/extensions/ExtensionControlledPopup.sys.mjs",
            "    // We don't show a doorhanger for distribution installed add-ons.\n",
            f'    // Hidelark\'s own start page.\n    if (id === "{addon_id}") {{\n      return true;\n    }}\n'
            "    // We don't show a doorhanger for distribution installed add-ons.\n")


def add_name_and_icon(source):
    branding = source / "browser/branding/hidelark"
    shutil.rmtree(branding, ignore_errors=True)
    shutil.copytree(source / "browser/branding/unofficial", branding)
    for path in (branding / "configure.sh", branding / "locales/en-US/brand.ftl",
                 branding / "locales/en-US/brand.properties"):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"(?<==)(\s*)(?:Nightly|Firefox)$", r"\1Hidelark", text, flags=re.M)
        path.write_text(text.replace("nightlyunofficial", "hidelark"), encoding="utf-8")
    replace(branding / "locales/en-US/brand.ftl", '{ " " }',
            "Hidelark is built from Firefox source code. It is not made or endorsed by Mozilla.")
    for path in branding.glob("**/*.js"):
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("https://nightly.mozilla.org", ""), encoding="utf-8")

    with tempfile.TemporaryDirectory() as folder:
        for icon, private in ((PROJECT / "icon.ico", False), (HERE / "private.ico", True)):
            # The last picture in the icon file is the largest.
            big = Path(folder) / "big.png"
            subprocess.run(["convert", f"{icon}[6]", str(big)], check=True)
            for path in branding.glob("**/*.png"):
                if ("private" in path.name.lower()) != private:
                    continue
                size = subprocess.run(["identify", "-format", "%wx%h", str(path)],
                                      check=True, capture_output=True, text=True).stdout
                subprocess.run(["convert", str(big), "-resize", size, "-background", "none",
                                "-gravity", "center", "-extent", size, str(path)], check=True)
    for name in ("firefox.ico", "firefox64.ico", "newtab.ico", "newwindow.ico"):
        shutil.copy(PROJECT / "icon.ico", branding / name)
    shutil.copy(HERE / "private.ico", branding / "pbmode.ico")
    shutil.copy(PROJECT / "addon/icon.svg", branding / "content/about-logo.svg")
    for name in ("about-wordmark.svg", "firefox-wordmark.svg"):
        shutil.copy(HERE / "wordmark.svg", branding / "content" / name)

    # Windows shows these when you look at the properties of the program.
    replace(source / "browser/app/module.ver", "WIN32_MODULE_TRADEMARKS=Firefox is a Trademark of The Mozilla Foundation.",
            "WIN32_MODULE_TRADEMARKS=Not made or endorsed by Mozilla.", "latin-1")
    replace(source / "browser/app/module.ver", "WIN32_MODULE_COMPANYNAME=Mozilla Corporation",
            "WIN32_MODULE_COMPANYNAME=Hidelark", "latin-1")

    # Parts of the browser that Firefox names after itself. Names of Mozilla's own services stay.
    parts = source / "toolkit/locales/en-US/toolkit/branding/brandings.ftl"
    text = parts.read_text(encoding="utf-8")
    text = re.sub(r"= Firefox (Screenshots|Suggest|Home|View|Labs|Translations|Profiler)$",
                  r"= Hidelark \1", text, flags=re.M)
    parts.write_text(text, encoding="utf-8")
    # The first bookmarks are all about Firefox, so start with none.
    bookmarks = source / "browser/base/content/default-bookmarks.html"
    text = bookmarks.read_text(encoding="utf-8")
    start, end = text.index("#ifndef NIGHTLY_BUILD"), text.index("#endif") + len("#endif")
    bookmarks.write_text(text[:start] + text[end:].lstrip("\n"), encoding="utf-8")

    # This also moves the profile out of Mozilla's folder, so an ordinary Firefox is not touched.
    replace(source / "browser/moz.configure",
            'imply_option("MOZ_APP_VENDOR", "Mozilla")',
            'imply_option("MOZ_APP_VENDOR", "Hidelark")\n'
            # Tell websites "Firefox", like millions of others. Our own name would make every
            # user easy to recognise.
            'imply_option("MOZ_APP_UA_NAME", "Firefox")')


# Firefox's purples and our greens. Each pair is equally bright, so text stays as easy to read.
GREENS = {
    "violet-0": "#e8f2ee", "violet-10": "#d5e7df", "violet-20": "#b1d2c5", "violet-30": "#81b7a3",
    "violet-40": "#4d9880", "violet-50": "#287760", "violet-60": "#125a46", "violet-70": "#103f32",
    "violet-80": "#0f2820", "violet-90": "#101815",
    "violet-desaturated-0": "#eef2f0", "violet-desaturated-10": "#dbe7e2",
    "violet-desaturated-20": "#bfd1ca", "violet-desaturated-30": "#9db6ac",
    "violet-desaturated-40": "#78968a", "violet-desaturated-50": "#56756a",
    "violet-desaturated-60": "#3c584e", "violet-desaturated-70": "#243e35",
    "violet-desaturated-80": "#122821", "violet-desaturated-90": "#051812",
}


def add_colours(source):
    tokens = source / "toolkit/themes/shared/design-system/dist"
    path = tokens / "tokens-shared.css"
    text = path.read_text(encoding="utf-8")
    for name, green in GREENS.items():
        text, count = re.subn(rf"(--color-{name}: )#[0-9a-f]{{6}};", rf"\g<1>{green};", text)
        if count != 1:
            sys.exit(f"{path}: expected to find the colour {name} once, found it {count} times.")
    path.write_text(text, encoding="utf-8")
    for name in ("tokens-shared.css", "tokens-platform.css"):
        path = tokens / name
        text = path.read_text(encoding="utf-8")
        if "rgba(117, 102, 159," not in text:
            sys.exit(f"{path}: Firefox's button colours have changed.")
        text = text.replace("rgba(117, 102, 159,", "rgba(86, 117, 106,")
        path.write_text(text.replace("rgba(182, 170, 217,", "rgba(157, 182, 172,"), encoding="utf-8")

    # Private windows take their colours from this list while the browser is being compiled.
    path = tokens.parent / "src/tokens/base/color.nova.tokens.json"
    colours = json.loads(path.read_text(encoding="utf-8"))
    for name, green in GREENS.items():
        family, step = name.rsplit("-", 1)
        colours[family][step]["value"] = green
    path.write_text(json.dumps(colours, indent=2) + "\n", encoding="utf-8")
    replace(source / "browser/themes/addons/privatewindow/manifest.in.json",
            "rgba(182,170,217,0.4)", "rgba(157,182,172,0.4)")

    shared = source / "browser/themes/shared"
    # The line around the open tab goes from purple to orange.
    replace(shared / "tabbrowser/tab.tokens.css",
            "--tab-border-color-selected-trailing: var(--color-orange-30);",
            "--tab-border-color-selected-trailing: var(--color-violet-20);")
    replace(shared / "browser-shared.css", "    fill: #7338e2;\n", "    fill: #1f5a4b;\n")
    replace(source / "browser/branding/hidelark/content/aboutDialog.css", "#130829", "#08211a")
    replace(source / "browser/branding/hidelark/content/aboutDialog.css",
            "hsla(235, 43%, 10%, 0.5)", "rgba(0, 0, 0, 0.25)")

    # Mozilla's mask and fox drawings, in the places people see every day.
    private = shared / "privatebrowsing"
    for name in ("favicon.svg", "pbm-logo.svg"):
        shutil.copy(HERE / "private.svg", private / name)
    (private / "fox-tail.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>\n', encoding="utf-8")
    for name in ("sidebar/firefox.svg", "icons/window-firefox.svg"):
        shutil.copy(HERE / "glyph.svg", shared / name)


def fix_texts(source):
    """Texts that would say Mozilla made this browser, or call it Firefox."""
    about = source / "browser/locales/en-US/browser/aboutDialog.ftl"
    replace(about, "community-2 = { -brand-short-name } is designed by <label",
            "community-2 = { -brand-short-name } is built from Firefox, which is designed by <label")
    replace(about, 'helpus = Want to help? <label', 'helpus = Want to help { -vendor-short-name }? <label')
    errors = source / "browser/locales/en-US/chrome/overrides/appstrings.properties"
    text = errors.read_text(encoding="utf-8")
    errors.write_text(re.sub(r"\bFirefox\b", "Hidelark", text), encoding="utf-8")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    source = Path(sys.argv[1]).resolve()
    if not (source / "browser/moz.configure").exists():
        sys.exit(f"{source} does not look like Firefox's source.")
    if (source / "browser/branding/hidelark").exists():
        sys.exit("This copy already has the Hidelark changes. Undo them first: git reset --hard && git clean -fd browser")
    add_name_and_icon(source)
    add_colours(source)
    fix_texts(source)
    add_settings(source)
    set_strict_blocking(source)
    add_button(source)
    print("The Hidelark changes are in place.")


if __name__ == "__main__":
    main()
