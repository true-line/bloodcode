#!/bin/sh
# Makes the extension host that BloodCode starts, from VS Code's source at the commit in package.json, and the
# extensions that VS Code itself comes with. The signs of its icon font come along as pictures.
#
#     tools/exthost/build.sh OUT_DIR
#
# It writes OUT_DIR/host.mjs, OUT_DIR/extensions, OUT_DIR/codicons, OUT_DIR/glyphs.mjs, OUT_DIR/devcontainer, OUT_DIR/container and the licences. Needs git, Node and npm. It fetches only what it uses of the source.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
commit=$(sed -n 's/.*"vscode": "\(.*\)".*/\1/p' "$here/package.json")
# Without links, because npm takes the lock file of a linked folder for that of another project.
work=$(cd "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$work"' EXIT
git init -q "$work/vscode"
cd "$work/vscode"
git remote add origin https://github.com/microsoft/vscode
git sparse-checkout set --no-cone '/LICENSE.txt' '/ThirdPartyNotices.txt' '/src/' '/extensions/' '!/extensions/copilot/' '!/extensions/vscode-*/'
git fetch -q --depth 1 --filter=blob:none origin "$commit"
git checkout -q FETCH_HEAD
cd - >/dev/null
cp "$here/package.json" "$here/package-lock.json" "$here/bundle.mjs" "$here/extensions.mjs" "$here/licences.mjs" "$here/codicons.mjs" "$work"
# The lock file has esbuild for Apple silicon and for Linux only.
npm ci --ignore-scripts --no-audit --no-fund --loglevel=error --prefix "$work"
node "$work/bundle.mjs" "$work/vscode" "$out/host.mjs"
node "$work/extensions.mjs" "$work/vscode" "$out/extensions"
# What starts dev containers, and BloodCode's scripts for the inside of one.
rm -rf "$out/devcontainer" "$out/container"
cp -R "$work/node_modules/@devcontainers/cli" "$out/devcontainer"
cp -R "$here/container" "$out/container"
cp "$here/../agentbox/turn.mjs" "$out/container/"
cp -R "$work/node_modules/jsonc-parser" "$out/container/jsonc-parser"
node "$work/codicons.mjs" "$out/codicons"
cp "$here/glyphs.mjs" "$out"
cp "$work/vscode/LICENSE.txt" "$work/vscode/ThirdPartyNotices.txt" "$out"
