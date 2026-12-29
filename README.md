# Hidelark

A private way to browse. Hidelark opens the Firefox you already have with private settings, in a separate profile. It comes with its own start page, a button, a lab and a recording reader that show what an internet provider can still read while you browse.

On a Windows PC, recorded with Wireshark, Chrome looked up Wikipedia in plain text and this browser did not. The site's name was still readable in both when the connection opened, because Wikipedia does not hide it. [All results and their limits](RESULTS.md)

![What the provider saw in the lab](screenshots/provider-view.png)

*From the lab: three made-up sites, recorded from the provider's seat.*

## Try it

You need [Firefox](https://www.firefox.com) and Python 3.9 or newer.

```bash
python3 browser.py https://example.org
```

On Windows, type `py` instead of `python3`. Your normal Firefox profile, bookmarks and passwords are not touched. The private profile is kept in a folder called `PrivacyBrowser` in your home folder. Delete that folder to start fresh. That also deletes your saved sites and picture.

### Open it from the desktop on Windows

Run this once in the folder:

```
py browser.py --make-shortcut
```

It puts **Hidelark** on your desktop, with a lark whose eyes are covered. Double-click it to open the browser without a terminal. If the browser is already open, you get another window. Any options you add, such as `--look-alike`, are kept in the shortcut. If you move the folder, run the command again. To remove the shortcut, delete it.

### See what it changes

To read what every setting does:

```bash
python3 browser.py --explain
```

If hotel or airport Wi-Fi will not let you sign in, close the browser and start it with `--allow-dns-fallback`. While you use that option, your provider can read the names you look up if encrypted DNS fails.

## The start page

Hidelark opens on its own page, and so does every new tab.

![The start page, plain and with a picture](screenshots/start-page.png)

*Example names, to show the layout.*

- **Search or type an address.** An address opens directly. Anything else goes to the search engine you pick beside the box. That company sees what you search for.
- **Your sites.** Add the ones you open often. They are kept in the private profile on your computer.
- **Your picture.** Choose any picture from your computer. It is copied into the private profile and never uploaded. The panels on top turn see-through, so it shows behind them.
- **What your provider could read.** Every site name your pages contacted since the browser opened. Names your provider could read are on white. Hidden names are covered, and pointing at one shows it to you. The list is kept in memory only and is gone when you close the browser.

There is no news feed, because fetching one would contact other sites every time you open the browser. The page itself loads nothing from the internet.

The first time, Firefox tells you that an extension changed your new tab or home page. Click **Keep Changes**. The start page needs the same Firefox versions as the button below. In ordinary Firefox you get Firefox's own page.

## The provider button

An eye button in the toolbar shows what your internet provider can read about the page you are on. The number on it counts the site names your provider can read. Click it, then click **Why?** beside any line to learn how that part of the internet works.

![The button on a site that leaks its name, and on one that does not](screenshots/provider-button.png)

The button works in Firefox **ESR** and **Developer Edition**, which are both free from Mozilla. Ordinary Firefox only accepts add-ons that Mozilla has signed, so there the browser starts without the button and the start page.

- **Windows:** install Firefox Developer Edition. `browser.py` finds it by itself.
- **Linux:** install Firefox ESR or unpack Developer Edition, then add `--firefox /path/to/firefox` if it is not found.

To allow the button, the private profile accepts unsigned add-ons. Do not install add-ons from places you do not trust in it. Your normal Firefox profile keeps the check.

To try the button in ordinary Firefox, open `about:debugging`, choose **This Firefox**, then **Load Temporary Add-on**, and pick `addon/manifest.json`. It goes away when you close Firefox.

The button keeps its notes in memory, one page per tab, and reports nothing to anyone. It covers page traffic only, and so does the start page, not what other programs or Firefox itself send. If it says to reload, it has no notes on that page.

To update, close the browser, replace the folder with the new one, and start it again.

## The fingerprint check

Websites can recognise a browser without cookies. They ask it to make a hidden drawing and read small details about the computer, and together these work like a fingerprint. To see yours:

```bash
python3 browser.py --check-fingerprint
```

The page opens as two separate websites on your own computer and compares what each could read. Nothing is sent to the internet. To see the difference the settings make, open the address it prints in your normal browser too. The page works until you press Enter in the terminal or close it.

![The fingerprint check with the private settings](screenshots/fingerprint-check.png)

The private settings give each site a different drawing and hide the graphics card and added fonts. Your time zone, languages, screen size, processor cores and Firefox version still look the same everywhere, so a determined site can still combine them.

To hide more, start with `--look-alike`. Every site then sees a standard time zone, a rounded window size and other standard answers. Expect wrong times, light pages only and some broken sites. [Mozilla does not recommend it](https://support.mozilla.org/en-US/kb/resist-fingerprinting) for everyday use. Leave the option out next time to go back.

If a picture editor or game goes wrong because of the changed drawings, use that site in your normal browser.

## What it changes

| Change | What it does |
|---|---|
| Encrypted DNS, with no fallback | Lookups go to Quad9 over an encrypted connection. If that fails, pages do not open |
| Hidden site names | Uses Encrypted Client Hello on sites that support it |
| Strict tracker blocking | Known trackers do not load. Each site keeps its own cookies |
| Fingerprint resistance | Changes hidden drawings from site to site. Hides the graphics card and added fonts |
| Encrypted pages only | Shows a warning before an unencrypted page opens |
| No guessing ahead | Does not contact sites you have not opened |
| No reports home | Turns off usage reports, studies and sponsored suggestions |

## What it does not hide

- **Server addresses.** Your provider still sees which addresses you connect to, when, and how much data moves.
- **Site names on many sites.** The name is hidden only if the site supports Encrypted Client Hello.
- **Your lookups from Quad9.** You are trusting Quad9 instead of your provider. To pick another service, change the address in `settings.json`.
- **Your address from the websites you visit.**
- **Every detail of your computer.** See the fingerprint check above.

If you need to be anonymous, use [Tor Browser](https://www.torproject.org).

## See what your own provider can read

Only record your own traffic, on a network you are allowed to record.

1. Install [Wireshark](https://www.wireshark.org) and start recording on your Wi-Fi or network connection.
2. Visit a few sites, stop, and save the file as `mine.pcapng`.
3. Run `python3 provider_view.py mine.pcapng`.

On Windows, type `py` instead of `python3`. The script finds Wireshark in its usual folder.

If you look in Wireshark itself, first open **Edit > Preferences > Protocols > IPv6** and tick **Support packet-capture from IPv6 TSO-enabled hardware**. Otherwise some site names can go missing. The script does this for you.

The recording includes every app on the computer, not only the browser. Do not share the file, because it shows where you have been.

## Run the lab

The lab builds a closed network inside one Linux machine: your computer, the provider and several made-up sites. It visits three of them with ordinary Firefox, then with the private settings, then with encrypted DNS cut off. Two of them load a tracker. The button is tested on a few more. Nothing reaches the real internet.

You need Linux, Firefox, [Go](https://go.dev), and these packages:

```bash
sudo apt install iproute2 tshark tcpdump libnss3-tools
sudo FIREFOX=/path/to/firefox lab/run.sh
```

The Firefox that Ubuntu installs as a snap may not start inside the lab. Download the ordinary Linux version instead. The lab takes about four minutes and writes `lab/work/report.html`. With Firefox ESR or Developer Edition it also compares every answer the button gives with the recording. To repeat one part, name it, for example `lab/run.sh button-private`.

To test the fingerprint settings, run this on a computer with a screen. It needs no `sudo`.

```bash
FIREFOX=/path/to/firefox python3 lab/fingerprint.py
```

## The trial build

[own-build](own-build/README.md) compiles Hidelark as its own browser from Firefox's source, with everything inside. It works on Linux and has a Windows installer, but it does not update itself, so use `browser.py` for everyday browsing.

## Tests

```bash
python3 -m pip install pytest
python3 -m pytest tests
node --test tests/*.test.js
```

## What has been tested

| Part | Linux | Windows | macOS |
|---|---|---|---|
| Private settings | Lab, Firefox 162 and Developer Edition 163 | One Wikipedia visit recorded, Developer Edition | Not tried |
| Start page | Every name compared with the lab recording, Developer Edition 163 | Opened from the shortcut on a GitHub test machine, Developer Edition | Not tried |
| Provider button | Lab, every answer checked, ESR 153 and Developer Edition 163 | Used on real sites, answers not checked one by one | Not tried |
| Desktop shortcut | Windows only | Made and opened twice on a GitHub test machine, Developer Edition | Windows only |
| Fingerprint check | Developer Edition 163 | Developer Edition, compared with Chrome | Not tried |
| `--look-alike` | Developer Edition 163 | Not tried | Not tried |
| `--allow-dns-fallback` | Settings only, not on a real sign-in page | Not tried | Not tried |
| The lab | Yes | Needs Linux | Needs Linux |
| Trial build | Lab, and installing on Kali, Debian, Ubuntu, Fedora and Arch | Installer and settings only, on GitHub's machine | Not built |

The snap version of Firefox has not been tried either. [RESULTS.md](RESULTS.md) has the numbers, how they were measured and what they do not prove.

## Names and licences

The start page uses the Atkinson Hyperlegible Next typeface, under the [SIL Open Font License](addon/atkinson-next-LICENSE.txt).

This project does not include or share a copy of Firefox. The trial build downloads Firefox's source from Mozilla when you run it. [Mozilla's policy](https://www.mozilla.org/en-US/foundation/trademarks/distribution-policy/) says a changed Firefox, even one with only different settings, cannot be shared under the Firefox name without permission.
