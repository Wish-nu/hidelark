import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "own-build")]
import apply  # noqa: E402
import browser  # noqa: E402


def fake_source(folder):
    target = folder / "browser/app/profile/firefox.js"
    target.parent.mkdir(parents=True)
    target.write_text('pref("network.trr.mode", 0);\n', encoding="utf-8")
    return target


def test_every_private_setting_is_built_in(tmp_path):
    target = fake_source(tmp_path)
    apply.add_settings(tmp_path)
    built_in = {}
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.startswith("pref("):
            name, value = json.loads(f"[{line[5:-2]}]")
            built_in[name] = value  # the last one counts, as in Firefox
    for name, value in browser.all_prefs().items():
        if name != apply.LEVEL:  # chosen at the first start instead
            assert built_in[name] == value


def test_settings_are_not_added_twice(tmp_path):
    target = fake_source(tmp_path)
    apply.add_settings(tmp_path)
    once = target.read_text(encoding="utf-8")
    apply.add_settings(tmp_path)
    assert target.read_text(encoding="utf-8") == once


def test_a_changed_firefox_source_stops_the_build(tmp_path):
    page = tmp_path / "page.txt"
    page.write_text("something new", encoding="utf-8")
    with pytest.raises(SystemExit):
        apply.replace(page, "something old", "ours")


def test_new_colours_replace_all_the_purples(tmp_path):
    tokens = tmp_path / "toolkit/themes/shared/design-system/dist"
    tokens.mkdir(parents=True)
    ramp = "".join(f"  --color-{name}: #764edd;\n" for name in apply.GREENS)
    button = "  --hover: rgba(117, 102, 159, 0.25), rgba(182, 170, 217, 0.25);\n"
    (tokens / "tokens-shared.css").write_text(ramp + button, encoding="utf-8")
    (tokens / "tokens-platform.css").write_text(button, encoding="utf-8")
    colours = {"violet": {}, "violet-desaturated": {}}
    for name in apply.GREENS:
        family, step = name.rsplit("-", 1)
        colours[family][step] = {"value": "#764edd"}
    private = tmp_path / "toolkit/themes/shared/design-system/src/tokens/base/color.nova.tokens.json"
    private.parent.mkdir(parents=True)
    private.write_text(json.dumps(colours), encoding="utf-8")
    pieces = {
        "browser/themes/addons/privatewindow/manifest.in.json": "rgba(182,170,217,0.4)",
        "browser/themes/shared/tabbrowser/tab.tokens.css":
            "--tab-border-color-selected-trailing: var(--color-orange-30);",
        "browser/themes/shared/browser-shared.css": "    fill: #7338e2;\n",
        "browser/branding/hidelark/content/aboutDialog.css": "#130829 hsla(235, 43%, 10%, 0.5)",
    }
    for name, text in pieces.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    for name in ("privatebrowsing", "sidebar", "icons"):
        (tmp_path / "browser/themes/shared" / name).mkdir()
    apply.add_colours(tmp_path)
    text = (tokens / "tokens-shared.css").read_text(encoding="utf-8")
    assert "#764edd" not in text and "117, 102, 159" not in text
    assert "#764edd" not in private.read_text(encoding="utf-8")
    for name, green in apply.GREENS.items():
        assert f"--color-{name}: {green};" in text


def test_a_missing_colour_stops_the_build(tmp_path):
    tokens = tmp_path / "toolkit/themes/shared/design-system/dist"
    tokens.mkdir(parents=True)
    (tokens / "tokens-shared.css").write_text("nothing here", encoding="utf-8")
    with pytest.raises(SystemExit):
        apply.add_colours(tmp_path)
