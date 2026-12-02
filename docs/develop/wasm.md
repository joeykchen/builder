# Building WebAssembly

Run `./gui/build-wasm.sh` from the repository root to build the language server,
SPX interpreter and tutorial executor. The script uses the Go toolchain selected
by the interpreter module for all three binaries and the accompanying
`wasm_exec.js`. The default interpreter uses icall.

## Patch mode

Set `SPX_PATCH_GOROOT` to a Go SDK rebuilt with reflectx v1.8.3 to use patched
interface callbacks in `ispx.wasm`. The SDK version must match
`go -C tools/ispx env GOVERSION` exactly. A local Builder build can reuse an
SDK prepared for SPX when the versions match. SPX workflows use Go 1.26.5.
Builder's Docker and Vercel builds use Go 1.26.10.

To prepare an SDK on macOS or Linux with a local SPX checkout, run this from the
Builder repository root. Set `spx_worktree` to the absolute path of the checkout
containing `cmd/ispx/prepare-patched-go.sh`.

```sh
spx_worktree="$PWD/../spx-optional-iface-patch"
patch_goroot="$(cd tools/ispx && bash "$spx_worktree/cmd/ispx/prepare-patched-go.sh")" &&
  SPX_PATCH_GOROOT="$patch_goroot" ./gui/build-wasm.sh
```

For a standalone Builder checkout, apply `iface_patch@v1.8.3` to a copy of the
SDK shown by `go -C tools/ispx env GOROOT`, rebuild it with `make.bash`, then
set `SPX_PATCH_GOROOT` to that copy. [reflectx v1.8.3 patch and rebuild instructions](https://github.com/goplus/reflectx/blob/v1.8.3/cmd/iface_patch/README.md#patch-and-rebuild)

`SPX_PATCH_GOROOT` also works with `./tools/ispx/build.sh` for the interpreter
alone and with `pnpm dev` from `gui`. The build supplies the interpreter's
`goplus.ifacefuncval` tag. Keep `-tags` out of `GOFLAGS` in patch mode.
The pinned SPX module backports the icall guard onto v4.0.3 to match the
`@xgo-pkgs/spx` 4.0.3 assets.

## Docker

Create an SDK-image directory with the patched Linux Go 1.26.10 SDK for the
image architecture in `go-patched/`. Add this `Dockerfile`.

```dockerfile
FROM golang:1.26.10
COPY go-patched /opt/go-patched
```

Build the SDK image, then build the GUI from the Builder repository root.

```sh
docker build -t builder-go-patched:1.26.10 /path/to/sdk-image
docker build -f gui/build/Dockerfile \
  --build-arg GO_BASE_IMAGE=builder-go-patched:1.26.10 \
  --build-arg SPX_PATCH_GOROOT=/opt/go-patched .
```

Omit both build arguments for the default GUI image.

## Vercel

`gui/vercel-install.sh` installs stock Go 1.26.10 in `/usr/local/go`. For a
patched build, provision a separate Linux SDK of that version and set
`SPX_PATCH_GOROOT` to its path in the build environment. If you prepare the SDK
during installation, ensure the directory persists into the build phase.
