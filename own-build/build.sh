#!/usr/bin/env bash
# Download Firefox's source, add the Hidelark changes and compile it. Runs on Linux.
# With HIDELARK_TARGET=windows it makes the program for 64-bit Windows instead.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=${1:-$HOME/hidelark-build}
version=$(cat "$here/firefox-version.txt")
mkdir -p "$work"
if [ ! -d "$work/firefox" ]; then
  git clone --depth 1 --branch "$version" https://github.com/mozilla-firefox/firefox "$work/firefox"
fi
cd "$work/firefox"
# Start from Mozilla's untouched files each time, so old changes cannot pile up.
git reset -q --hard "$version"
git clean -qfd browser toolkit
python3 "$here/apply.py" "$work/firefox"
# Anyone who gets the program may ask for the changed Mozilla files, so keep them with it.
git add -A browser toolkit
git diff --cached --binary > "$work/hidelark-changes.patch"
git reset -q
cp "$here/mozconfig" "$work/mozconfig"
if [ "${HIDELARK_TARGET:-linux}" = windows ]; then cat "$here/mozconfig.windows" >> "$work/mozconfig"; fi
# Put anything that is only true for this computer, such as compiler paths, in this file.
if [ -f "$work/mozconfig.local" ]; then cat "$work/mozconfig.local" >> "$work/mozconfig"; fi
echo "mk_add_options MOZ_OBJDIR=$work/obj" >> "$work/mozconfig"
export MOZCONFIG=$work/mozconfig
./mach build
./mach package
if [ "${HIDELARK_TARGET:-linux}" = linux ]; then
  # Open the finished file, add the ad blocker and the licence files, and close it again.
  archive=$(ls "$work"/obj/dist/hidelark-*.tar.xz)
  rm -rf "$work/linux" && mkdir "$work/linux"
  tar -xJf "$archive" -C "$work/linux"
  "$here/add-extras.sh" "$work/linux/hidelark" "$work/hidelark-changes.patch"
  cp "$here/install-linux.sh" "$work/linux/hidelark/install.sh"
  tar --owner=0 --group=0 --numeric-owner -cJf "$archive" -C "$work/linux" hidelark
fi
echo "Finished. The program is in $work/obj/dist"
