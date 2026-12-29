#!/usr/bin/env bash
# Put the ad blocker and the licence files into an unpacked program folder.
# Usage: add-extras.sh /path/to/hidelark-folder /path/to/hidelark-changes.patch
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
program=$1
changes=$2
tag=$(cat "$here/firefox-version.txt")

# uBlock Origin exactly as its makers publish it. Mozilla has signed the file, and the browser
# checks that. After the first start it updates itself like any other add-on.
ublock=1.78.2
sum=8e2ab7a53250b3543318fe5bf98c5017333296b5d24d6070add67142818d10fe
file="$program/distribution/extensions/uBlock0@raymondhill.net.xpi"
mkdir -p "$(dirname "$file")"
curl -fsSL --retry 4 -o "$file" \
  "https://github.com/gorhill/uBlock/releases/download/$ublock/uBlock0_$ublock.firefox.signed.xpi"
echo "$sum  $file" | sha256sum --check --quiet
unzip -p "$file" LICENSE.txt > "$program/uBlock-Origin-LICENSE.txt"

sed -e "s/FIREFOX_VERSION_TAG/$tag/" -e "s/UBLOCK_VERSION/$ublock/" "$here/SOURCE.txt" > "$program/SOURCE.txt"
cp "$changes" "$program/hidelark-changes.patch"
