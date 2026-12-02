#!/bin/bash
set -euo pipefail

module_dir="$(dirname -- "${BASH_SOURCE[0]}")"
go_cmd=go
build_flags=(-trimpath -ldflags "-s -w")
if [[ -n ${SPX_PATCH_GOROOT:-} ]]; then
    stock_version="$(go -C "$module_dir" env GOVERSION)"
    GOROOT="$(cd -- "$SPX_PATCH_GOROOT" && pwd)"
    export GOROOT GOTOOLCHAIN=local
    go_cmd="$GOROOT/bin/go"
    patch_version="$("$go_cmd" env GOVERSION)"
    if [[ $patch_version != "$stock_version" ]]; then
        echo "SPX_PATCH_GOROOT uses $patch_version and must match $stock_version for wasm_exec.js" >&2
        exit 1
    fi
    case "$("$go_cmd" env GOFLAGS)" in
        *-tags*) echo "Patch mode sets -tags; remove -tags from GOFLAGS" >&2; exit 1 ;;
    esac
    for tool in compile asm; do
        if ! "$go_cmd" tool "$tool" -ifacefuncval -V >/dev/null 2>&1; then
            echo "SPX_PATCH_GOROOT requires a fully rebuilt iface_patch SDK ($tool lacks -ifacefuncval)" >&2
            exit 1
        fi
    done
    build_flags+=(-tags=goplus.ifacefuncval)
fi

GOOS=js GOARCH=wasm "$go_cmd" -C "$module_dir" build "${build_flags[@]}" -o ispx.wasm .
