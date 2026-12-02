#!/bin/bash
set -euo pipefail

gui_dir="$(dirname -- "$0")"
tools="$gui_dir/../tools"
assets="$gui_dir/src/assets/wasm"

# All WASM binaries share the interpreter module's wasm_exec.js.
GOROOT="$(go -C "$tools/ispx" env GOROOT)"
export GOROOT GOTOOLCHAIN=local PATH="$GOROOT/bin:$PATH"
cp -f "$GOROOT/lib/wasm/wasm_exec.js" "$assets/"

(cd "$tools/spxls" && ./build.sh)
cp "$tools/spxls/spxls.wasm" "$tools/spxls/spxls-pkgdata.zip" "$assets/"

"$tools/ispx/build.sh"
cp "$tools/ispx/ispx.wasm" "$assets/"

(cd "$tools/xgoexec-bundle" && ./build.sh)
cp "$tools/xgoexec-bundle/xgoexec.wasm" "$assets/"
