#!/usr/bin/env bash
# Pack a finished Windows build into one Setup file. Run build.sh with HIDELARK_TARGET=windows first.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=${1:-$HOME/hidelark-build}
tag=$(cat "$here/firefox-version.txt")
version=$(cat "$work/firefox/browser/config/version_display.txt")
rm -rf "$work/installer"
mkdir -p "$work/installer"
unzip -q "$work"/obj/dist/hidelark-*.win64.zip -d "$work/installer"
sed "s/FIREFOX_VERSION_TAG/$tag/" "$here/SOURCE.txt" > "$work/installer/SOURCE.txt"
cp "$here/installer.nsi" "$work/installer/"
cp "$here/../icon.ico" "$work/icon.ico"
cd "$work/installer"
makensis -V2 "-DVERSION=$version" "-DPROGRAM=$work/installer/hidelark" \
  "-DCHANGES=$work/hidelark-changes.patch" "-DOUTPUT=$work/Hidelark-Setup-$version.exe" installer.nsi
ls -l "$work/Hidelark-Setup-$version.exe"
