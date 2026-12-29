#!/usr/bin/env bash
# Pack a finished Windows build into one Setup file. Run build.sh with HIDELARK_TARGET=windows first.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=${1:-$HOME/hidelark-build}
version=$(cat "$work/firefox/browser/config/version_display.txt")
rm -rf "$work/installer"
mkdir -p "$work/installer"
unzip -q "$work"/obj/dist/hidelark-*.win64.zip -d "$work/installer"
"$here/add-extras.sh" "$work/installer/hidelark" "$work/hidelark-changes.patch"
cp "$here/installer.nsi" "$work/installer/"
cp "$here/../icon.ico" "$work/icon.ico"
cd "$work/installer"
makensis -V2 "-DVERSION=$version" "-DPROGRAM=$work/installer/hidelark" \
  "-DOUTPUT=$work/Hidelark-Setup-$version.exe" installer.nsi
ls -l "$work/Hidelark-Setup-$version.exe"
