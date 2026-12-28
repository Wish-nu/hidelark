#!/usr/bin/env bash
# Download Firefox's source, add the Hidelark changes and compile it. Linux only.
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
git clean -qfd browser
python3 "$here/apply.py" "$work/firefox"
cp "$here/mozconfig" "$work/mozconfig"
# Put anything that is only true for this computer, such as compiler paths, in this file.
if [ -f "$work/mozconfig.local" ]; then cat "$work/mozconfig.local" >> "$work/mozconfig"; fi
echo "mk_add_options MOZ_OBJDIR=$work/obj" >> "$work/mozconfig"
export MOZCONFIG=$work/mozconfig
./mach build
./mach package
echo "Finished. Start it with: $work/obj/dist/bin/hidelark"
