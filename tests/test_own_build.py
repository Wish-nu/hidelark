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
