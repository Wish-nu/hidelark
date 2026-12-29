#!/bin/sh
# Install Hidelark for the person who runs this, without administrator rights.
# It sits next to the program: unpack the download, then run ./install.sh
# To remove it again: ~/.local/share/hidelark/install.sh --remove
set -eu
here=$(cd "$(dirname "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
program=$data/hidelark
command=$HOME/.local/bin/hidelark
menu=$data/applications/hidelark.desktop
icons=$data/icons/hicolor

stop() { echo "$1" >&2; exit 1; }
[ "$(id -u)" != 0 ] || [ -n "${HIDELARK_ALLOW_ROOT:-}" ] || stop "Run this as your normal user, without sudo."
# A changed program under an open browser makes its tabs crash.
for link in /proc/[0-9]*/exe; do
  case $(readlink "$link" 2>/dev/null || :) in
    "$program"/*) stop "Hidelark is open. Close it, then run this again." ;;
  esac
done

take_away() {
  # Only ever delete a folder that holds this program.
  if [ -f "$program/hidelark-bin" ]; then rm -rf "$program"; fi
  rm -f "$command" "$menu" "$icons"/*/apps/hidelark.png
}
refresh() {
  if command -v update-desktop-database >/dev/null; then update-desktop-database -q "$data/applications" || :; fi
}

if [ "${1:-}" = --remove ]; then
  take_away
  refresh
  echo "Hidelark is removed. Your bookmarks and history are still in ${XDG_CONFIG_HOME:-~/.config}/hidelark."
  exit 0
fi

[ "$(uname -m)" = x86_64 ] || stop "This download is for 64-bit Intel and AMD computers. Yours is $(uname -m)."
[ -f "$here/hidelark-bin" ] || stop "Run install.sh from inside the unpacked hidelark folder."
[ "$here" != "$program" ] || stop "Hidelark is already installed here. To remove it, add --remove."
missing=$( { ldd "$here/libxul.so"; ldd "$here/libmozgtk.so"; ldd "$here/hidelark-bin"; } 2>&1 |
  grep -E "not found" | grep -vE "libmoz|libgkcodecs|liblgpllibs|libnss|libnspr|libsmime|libssl3|libpl|libxul" | sort -u || :)
if [ -n "$missing" ]; then
  echo "$missing" >&2
  case $missing in
    *GLIBC*) stop "This Linux version is too old. You need Debian 12, Ubuntu 22.04 or something newer." ;;
  esac
  echo "Some system libraries are missing. Install them, then run this again:" >&2
  echo "  Kali, Debian 13, Ubuntu 24:  sudo apt install libgtk-3-0t64 libasound2t64 libx11-xcb1 libxtst6" >&2
  echo "  Debian 12, Ubuntu 22, Mint:  sudo apt install libgtk-3-0 libasound2 libx11-xcb1 libxtst6" >&2
  echo "  Fedora:                      sudo dnf install gtk3 alsa-lib libXtst" >&2
  echo "  Arch, Manjaro:               sudo pacman -S gtk3 alsa-lib libxtst" >&2
  stop "  openSUSE:                    sudo zypper install libgtk-3-0 libasound2 libXtst6"
fi

take_away
mkdir -p "$program" "$(dirname "$command")" "$(dirname "$menu")"
cp -R "$here/." "$program/"
ln -s "$program/hidelark" "$command"
for size in 16 32 48 64 128; do
  mkdir -p "$icons/${size}x$size/apps"
  cp "$program/browser/chrome/icons/default/default$size.png" "$icons/${size}x$size/apps/hidelark.png"
done
cat > "$menu" <<END
[Desktop Entry]
Type=Application
Name=Hidelark
Comment=Browse the web privately
Exec="$program/hidelark" %u
Icon=hidelark
Terminal=false
Categories=Network;WebBrowser;
MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;
StartupNotify=true
StartupWMClass=hidelark
END
refresh
echo "Hidelark is installed. Open it from your applications menu, or run: $command"
echo "It does not update itself. For a new version, download it and run its install.sh."
