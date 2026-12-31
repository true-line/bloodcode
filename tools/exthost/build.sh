#!/bin/sh
# Makes the extension host that BloodCode starts, from VS Code's source at the commit in package.json.
#
#     tools/exthost/build.sh OUT.mjs
#
# Needs git, Node and npm. It fetches only the `src` folder.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
commit=$(sed -n 's/.*"vscode": "\(.*\)".*/\1/p' "$here/package.json")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git init -q "$work/vscode"
cd "$work/vscode"
git remote add origin https://github.com/microsoft/vscode
git sparse-checkout set src
git fetch -q --depth 1 --filter=blob:none origin "$commit"
git checkout -q FETCH_HEAD
cd - >/dev/null
cp "$here/package.json" "$here/package-lock.json" "$here/bundle.mjs" "$work"
npm ci --ignore-scripts --no-audit --no-fund --silent --prefix "$work"
node "$work/bundle.mjs" "$work/vscode" "$out"
