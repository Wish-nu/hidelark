# Hidelark as its own browser

This is a trial. It compiles Firefox's source with our name, icon, settings, start page and eye button inside, so nothing has to be added from outside.

![The trial build](../screenshots/own-build.png)

For everyday browsing, keep using `browser.py`. This build does not update itself, and it does not warn about dangerous sites. See [what it cannot do yet](#what-it-cannot-do-yet).

## What it changes in Firefox

| Part | Change |
|---|---|
| Name and icon | Hidelark and a lark with covered eyes, in place of Firefox's. Private windows have a darker one |
| Colours | Green in place of Firefox's purple, at the same brightness so text stays readable |
| Ad blocker | [uBlock Origin](https://github.com/gorhill/uBlock), unchanged and signed by Mozilla. You can switch it off or remove it, and it updates itself |
| Settings | Everything in `settings.json`, as built-in defaults you can still change |
| Tracker blocking | Set to strict at the first start |
| Start page and eye button | Part of the browser, with no question about keeping them. Not active in private windows, as before |
| Add-ons | Only ones signed by Mozilla are accepted. `browser.py` has to switch this check off to load the button |
| Profile | In its own folder, away from Firefox's |
| Welcome tour, updater, crash reports | Left out |
| Name told to websites | Still "Firefox", because our own name would make you easy to recognise |

`add-extras.sh` adds the ad blocker to the finished program. `apply.py` makes all the other changes. It stops if a new Firefox version has moved something it expects.

## Install it

| Computer | File |
|---|---|
| Windows | `Hidelark-Setup-162.0.2.exe` |
| Linux, 64-bit Intel or AMD | `Hidelark-Linux-162.0.2-x86_64.tar.xz` |

The Windows file is on this repository's Releases page. The Linux file is on the [`linux-download`](https://github.com/Wish-nu/hidelark/tree/linux-download) branch. On Linux, run these where you downloaded the file:

```bash
tar -xf Hidelark-Linux-162.0.2-x86_64.tar.xz
./hidelark/install.sh
```

Then open Hidelark from the applications menu. It installs for you only, so do not use `sudo`. To remove it, close it and run `~/.local/share/hidelark/install.sh --remove`. It needs Debian 12, Ubuntu 22.04, or anything newer, such as Kali.

## Build the Windows installer

GitHub builds it, because the compile needs Microsoft's and Mozilla's build tools. Open **Actions**, choose **Windows installer** and run it on the `windows-build` branch. GitHub only shows that button once the workflow is on `main`; until then, a push to `windows-build` that changes the browser starts it. The first run took under 4 hours on GitHub's free 2-core machine, and in a private repository that counts against your monthly allowance. Compiled parts are kept for the next run.

The same run then installs it on a separate Windows machine, checks it, and removes it again. GitHub keeps the installer for 3 days. To keep it longer, run **Draft release**, which copies it into a draft that only people who can edit the repository can see.

It installs for one person, without administrator rights, in `%LOCALAPPDATA%\Programs\Hidelark`. Removing it keeps your bookmarks and history in `%APPDATA%\Hidelark`.

## Build it on Linux

You need about 30 GB of free disk space, 8 GB of memory or more, and an hour or more.

1. Install clang 20, lld, Rust 1.95, cbindgen, Node.js, nasm, ImageMagick and the GTK 3 development files. Mozilla lists the rest in its [Linux guide](https://firefox-source-docs.mozilla.org/setup/linux_build.html).
2. Put any paths that only fit your computer in `~/hidelark-build/mozconfig.local`.
3. Run `own-build/build.sh`.

The finished program is `~/hidelark-build/obj/dist/bin/hidelark`. The file to copy to another Linux computer is in `obj/dist`, and its name ends in `.tar.xz`. It holds `install-linux.sh` as `install.sh`.

On Ubuntu 24.04 the trial used this `mozconfig.local`, with `CC=clang-20`, `CXX=clang++-20` and `RUSTUP_TOOLCHAIN=1.95.0` set in the terminal:

```
ac_add_options --disable-bootstrap
ac_add_options --enable-linker=lld
ac_add_options --with-libclang-path=/usr/lib/llvm-20/lib
ac_add_options --with-wasi-sysroot=/path/to/wasi
```

The last line keeps Firefox's extra sandbox for some of its libraries. The folder needs `include/wasm32-wasi` and `lib/wasm32-wasi`, linked to the ones Ubuntu's `wasi-libc` and `libc++-20-dev-wasm32` packages put in `/usr`.

A program made this way only starts on Linux versions as new as the one it was compiled on. To make it run on older ones, copy `/usr/include`, `/usr/lib`, `/lib` and `/lib64` from an older system with the same development packages, and add its folder:

```
ac_add_options --with-sysroot=/path/to/older-system
```

The shared file was made with Ubuntu 22.04's. Firefox 162 does not accept anything older than GCC 11's files, so Ubuntu 20.04 and Debian 11 are out.

## Check it

```bash
python3 own-build/check.py /path/to/hidelark
sudo FIREFOX=/path/to/firefox OWN_BUILD=/path/to/hidelark lab/run.sh
```

The first starts the browser with an empty home folder and reads what is inside it. The second runs the lab. In its private rounds nothing is set from outside, so it tests the build itself.

## What the trial showed

Firefox 162.0.2, on Linux, December 2026:

- The first compile took 58 minutes on 4 processor cores. Later ones took 2 to 8 minutes, because most parts were kept.
- All 44 settings were inside and in use. An unsigned add-on was refused.
- In the lab, the provider read 1 of the 3 site names, and no lookups. With encrypted DNS cut off it read none. The tracker loaded 0 times. This matches `browser.py`.
- The button and start page gave 34 answers, and all matched the recording.
- In the fingerprint check, two sites got different drawings, and the graphics card and added fonts were hidden.

The shared Linux file, Firefox 162.0.2, in containers with an Xfce desktop, December 2026:

- It installed, opened, and was removed on Kali, Debian 12, Ubuntu 22.04, Fedora 40 and Arch.
- On each, all 45 settings were inside and in use, uBlock Origin was on, and an unsigned add-on was refused.
- `install.sh` refused to remove an open browser. On systems without the needed libraries it named the packages to install.
- The lab was not run again on this file, and it was not tried on a real computer.

The Windows installer, Firefox 162.0.2, on GitHub's Windows machine:

- It installed, opened from the desktop shortcut, and was removed without leaving program files or shortcuts.
- All 45 settings were inside and in use, tracker blocking was strict, and an unsigned add-on was refused.
- Installing over an open browser was refused, and the browser was not damaged.
- The lab has not been run on Windows, and no website was opened there.

Two mistakes turned up on the way, and both are fixed. The first build told every website it was "Hidelark". And Firefox moved strict tracker blocking back to standard, because it ignores a built-in default for that setting.

## What it cannot do yet

- **Update itself.** Each Firefox security update needs a new build, and Firefox has a new version every two weeks. Until you rebuild, known holes stay open.
- **Warn about dangerous sites.** Firefox's phishing and malware warnings use Google's lists, which need a key that Mozilla has and we do not.
- **Install without a warning.** The installer is not signed, so Windows will probably say it does not know the publisher.
- **Be the default browser.** The installer does not offer it to Windows as a choice.
- **Run on macOS.** Only Linux and Windows were built.
- **Stop contacting Mozilla.** At start-up it still looked up Mozilla's servers for block lists and other settings, push messages and location, over encrypted DNS.
- **Block ads in private windows from the start.** Firefox keeps add-ons out of them. To allow it, open Add-ons, choose uBlock Origin and set **Run in Private Windows** to Allow.
- **Drop every trace of Firefox.** A few help texts still say Firefox, some pages still show its fox, and some links go to Mozilla.

The Windows installer and the Linux file both carry every change made to Mozilla's files, as its licence asks, and the ad blocker's licence.

Not tested: real websites, video services with copy protection, and everyday use over days. The trial machine could only reach the lab's made-up sites.
