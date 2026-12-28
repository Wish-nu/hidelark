import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import browser  # noqa: E402
import provider_view  # noqa: E402

# These need a program that Windows cannot run, so Windows skips them.
unix_only = pytest.mark.skipif(os.name == "nt", reason="uses a shell script as Firefox")


def test_dns_never_falls_back_unless_asked():
    assert browser.all_prefs()["network.trr.mode"] == 3
    assert browser.all_prefs(allow_dns_fallback=True)["network.trr.mode"] == 2


def test_no_setting_appears_in_two_groups():
    names = [name for group in browser.load_groups() for name in group["prefs"]]
    assert len(names) == len(set(names))


def test_every_group_explains_itself():
    assert all(group["why"] for group in browser.load_groups())


def test_user_js_round_trips():
    prefs = {"a.flag": True, "a.number": 3, "a.text": 'say "hi"'}
    found = re.findall(r"^user_pref\((.+?), (.+)\);$", browser.to_user_js(prefs), re.M)
    assert {json.loads(k): json.loads(v) for k, v in found} == prefs


@unix_only
def test_launcher_starts_firefox_with_its_own_profile(tmp_path):
    fake = tmp_path / "firefox"
    fake.write_text(f'#!{sys.executable}\nimport sys, pathlib\n'
                    f'pathlib.Path(r"{tmp_path}/args").write_text("\\n".join(sys.argv[1:]))\n')
    fake.chmod(0o755)
    code = subprocess.call([sys.executable, str(ROOT / "browser.py"), "https://example.org",
                            "--firefox", str(fake), "--profile", "own"], cwd=tmp_path)
    assert code == 0
    assert (tmp_path / "args").read_text().splitlines() == [
        "--profile", str(tmp_path / "own"), "https://example.org"]
    assert "network.trr.mode" in (tmp_path / "own" / "user.js").read_text()


def test_provider_view_sorts_what_it_sees():
    seen = provider_view.summarise([
        ["Shop.test", "", "", "", "10.0.0.1", ""],
        ["", "shop.test", "", "", "203.0.113.1", ""],
        ["", "", "plain.test", "/search?q=x", "203.0.113.2", ""],
        ["", "", "", "", "", "2001:db8::1"],
    ])
    assert seen == {"lookups": ["shop.test"], "names": ["shop.test"],
                    "pages": ["http://plain.test/search?q=x"],
                    "addresses": ["203.0.113.1", "203.0.113.2", "2001:db8::1"]}


def test_tshark_is_found_where_windows_puts_it(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    with pytest.raises(RuntimeError, match="keep TShark ticked"):
        provider_view.find_tshark()
    program = tmp_path / "Wireshark" / "tshark.exe"
    program.parent.mkdir()
    program.touch()
    assert provider_view.find_tshark() == str(program)


@pytest.mark.skipif(not shutil.which("tshark"), reason="needs tshark")
def test_packets_split_by_the_network_card_are_still_read(tmp_path):
    # Windows records these with an IPv6 length of zero.
    request = b"GET /page HTTP/1.1\r\nHost: shop.test\r\n\r\n"
    address = bytes.fromhex("20010db8" + "00" * 11)
    ip = struct.pack("!IHBB", 6 << 28, 0, 6, 64) + address + b"\x01" + address + b"\x02"
    tcp = struct.pack("!HHIIBBHHH", 50000, 80, 1, 1, 5 << 4, 0x18, 1000, 0, 0)
    packet = b"\x02" * 12 + b"\x86\xdd" + ip + tcp + request
    capture = tmp_path / "split.pcap"
    capture.write_bytes(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
                        + struct.pack("<IIII", 0, 0, len(packet), len(packet)) + packet)
    assert provider_view.read_capture(str(capture))["pages"] == ["http://shop.test/page"]


def fake_firefox(tmp_path, channel):
    folder = tmp_path / channel / "defaults" / "pref"
    folder.mkdir(parents=True)
    (folder / "channel-prefs.js").write_text(f'pref("app.update.channel", "{channel}");')
    firefox = tmp_path / channel / "firefox"
    firefox.write_text("#!/bin/sh\n")
    firefox.chmod(0o755)
    return firefox


def start(firefox, profile):
    return subprocess.run([sys.executable, str(ROOT / "browser.py"), "--firefox", str(firefox),
                           "--profile", str(profile)], capture_output=True, text=True)


@unix_only
def test_button_is_installed_where_firefox_allows_it(tmp_path):
    start(fake_firefox(tmp_path, "esr"), tmp_path / "p")
    package = tmp_path / "p" / "extensions" / f"{browser.ADDON_ID}.xpi"
    assert "manifest.json" in zipfile.ZipFile(package).namelist()
    assert "xpinstall.signatures.required" in (tmp_path / "p" / "user.js").read_text()


@unix_only
def test_signing_check_stays_on_in_ordinary_firefox(tmp_path):
    result = start(fake_firefox(tmp_path, "release"), tmp_path / "p")
    assert "button is off" in result.stdout
    assert not (tmp_path / "p" / "extensions").exists()
    assert "signatures.required" not in (tmp_path / "p" / "user.js").read_text()


def test_addon_id_matches_the_launcher():
    manifest = json.loads((ROOT / "addon" / "manifest.json").read_text())
    assert manifest["browser_specific_settings"]["gecko"]["id"] == browser.ADDON_ID


def test_look_alike_is_off_again_when_not_asked_for():
    # The profile remembers settings, so "off" has to be written too.
    assert browser.all_prefs()["privacy.resistFingerprinting"] is False
    assert browser.all_prefs(look_alike=True)["privacy.resistFingerprinting"] is True


@unix_only
def test_check_page_stays_up_when_firefox_returns_at_once(tmp_path):
    # Windows: firefox.exe starts the real browser and ends immediately.
    fake = tmp_path / "firefox"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    process = subprocess.Popen([sys.executable, str(ROOT / "browser.py"), "--check-fingerprint",
                                "--firefox", str(fake), "--profile", str(tmp_path / "p")],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    line = next(line for line in process.stdout if "running at" in line)
    url = line.split()[-1].replace("localhost", "127.0.0.1")
    time.sleep(1)
    assert process.poll() is None
    assert b"Fingerprint check" in urllib.request.urlopen(url).read()
    process.communicate("\n", timeout=10)
    assert process.returncode == 0
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(url)


def test_fingerprint_check_is_served_to_this_computer_only():
    url = browser.serve_fingerprint_check()
    page = urllib.request.urlopen(url.replace("localhost", "127.0.0.1")).read().decode()
    assert "Fingerprint check" in page
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(url.replace("localhost", "127.0.0.1") + "../settings.json")


def test_button_file_is_left_alone_when_nothing_changed(tmp_path):
    # Windows refuses to change the file while the browser is open.
    browser.install_addon(tmp_path)
    package = next((tmp_path / "extensions").iterdir())
    os.utime(package, (1, 1))
    browser.install_addon(tmp_path)
    assert package.stat().st_mtime == 1


@pytest.mark.skipif(os.name != "nt", reason="needs Windows")
def test_shortcut_starts_the_browser_without_a_terminal(tmp_path):
    assert browser.make_shortcut(["--profile", str(tmp_path / "a folder")]) == 0
    read = """$path = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Privacy Browser.lnk'
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
        $link.TargetPath; $link.Arguments; $link.IconLocation"""
    target, arguments, icon = subprocess.run(["powershell", "-NoProfile", "-Command", read],
                                             capture_output=True, text=True).stdout.splitlines()
    assert target.lower().endswith("pythonw.exe")
    assert arguments == subprocess.list2cmdline(
        [str(ROOT / "browser.py"), "--profile", str(tmp_path / "a folder")])
    assert Path(icon.rsplit(",", 1)[0]).exists()
