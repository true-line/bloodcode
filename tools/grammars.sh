#!/bin/sh
# Fetches the grammars that BloodCode colours text with into ./grammars, beside ./shell, for running it from a
# checkout. Homebrew does this by itself: keep the version and the sum the same as in Formula/bloodcode.rb.
set -eu
cd "$(dirname "$0")/.."
file=$(mktemp)
trap 'rm -f "$file"' EXIT
curl -fsSL https://registry.npmjs.org/tm-grammars/-/tm-grammars-1.34.8.tgz -o "$file"
echo "873329b021d1cc0e83f94ddcde783cf902580e103ea4ce897459908af9557b06  $file" | shasum -a 256 -c - >/dev/null
rm -rf grammars
mkdir grammars
tar -xzf "$file" -C grammars --strip-components 2 package/grammars
tar -xzf "$file" -C grammars --strip-components 1 package/NOTICE
