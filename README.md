# Hidelark 162.0.2 for Linux

**This download is for Linux.** For Windows, get `Hidelark-Setup-162.0.2.exe` from the [Releases page](https://github.com/Wish-nu/hidelark/releases).

It works on Kali, Debian 12 or newer, Ubuntu 22.04 or newer, Fedora and Arch, on 64-bit Intel and AMD computers.

## Install

Sign in to GitHub and [download `Hidelark-Linux-162.0.2-x86_64.tar.xz`](https://github.com/Wish-nu/hidelark/raw/linux-download/Hidelark-Linux-162.0.2-x86_64.tar.xz). Then open a terminal and run:

```bash
cd ~/Downloads
tar -xf Hidelark-Linux-162.0.2-x86_64.tar.xz
./hidelark/install.sh
```

Do not use `sudo`. Hidelark then appears in your applications menu.

## Remove

Close Hidelark, then run:

```bash
~/.local/share/hidelark/install.sh --remove
```

Your bookmarks and history stay in `~/.config/hidelark`.

## Good to know

- It does not update itself. For a new version, download it and run its `install.sh`.
- It does not warn about dangerous websites.
- uBlock Origin is included.
