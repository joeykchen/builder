import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
FAKE_GO = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

sdk = Path(__file__).resolve().parents[1]
args = sys.argv[1:]
if args[:1] == ['-C']:
    os.chdir(args[1])
    args = args[2:]
# Simulate a Go installation that selects a newer SDK for the ispx module.
if sdk.name == 'launcher go' and Path.cwd().name == 'ispx' and os.environ.get('GOTOOLCHAIN') == 'auto':
    sdk = sdk.with_name('stock go')
if args[:1] == ['env']:
    values = {'GOROOT': str(sdk), 'GOVERSION': (sdk / 'version').read_text(),
              'GOFLAGS': os.environ.get('GOFLAGS', '')}
    for key in args[1:]:
        print(values[key])
elif args[:2] in (['tool', 'compile'], ['tool', 'asm']):
    sys.exit(0 if sdk.name == 'patched go' and args[2:] == ['-ifacefuncval', '-V'] else 2)
elif args[0] == 'build':
    Path(args[args.index('-o') + 1]).write_text(json.dumps({
        'sdk': sdk.name, 'args': args, 'target': [os.environ.get('GOOS'), os.environ.get('GOARCH')],
        'flags': os.environ.get('GOFLAGS'), 'goroot': os.environ.get('GOROOT'),
        'toolchain': os.environ.get('GOTOOLCHAIN'),
    }))
elif args[:2] == ['tool', 'pkgdatagen']:
    Path(args[args.index('-o') + 1]).write_text(sdk.name)
elif args[0] != 'generate':
    sys.exit('Unexpected go command: ' + repr(args))
"""


class BuildWasmTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="wasm build ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        for path in (
            "gui/build-wasm.sh",
            "tools/ispx/build.sh",
            "tools/spxls/build.sh",
            "tools/xgoexec-bundle/build.sh",
        ):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / path, target)
        self.assets = self.root / "gui/src/assets/wasm"
        self.assets.mkdir(parents=True)
        self.caller = self.root / "caller"
        self.caller.mkdir()
        for name in ("launcher go", "stock go", "patched go"):
            sdk = self.root / name
            (sdk / "bin").mkdir(parents=True)
            go = sdk / "bin/go"
            go.write_text(FAKE_GO)
            go.chmod(0o755)
            (sdk / "lib/wasm").mkdir(parents=True)
            (sdk / "lib/wasm/wasm_exec.js").write_text(name)
            (sdk / "version").write_text("go1.25.0" if name == "launcher go" else "go1.26.10")

    def build(self, script, patch=None, flags="-buildvcs=false"):
        env = dict(os.environ)
        env.pop("SPX_PATCH_GOROOT", None)
        env.pop("GOROOT", None)
        env.update(
            PATH=str(self.root / "launcher go/bin") + os.pathsep + env["PATH"],
            GOTOOLCHAIN="auto",
            GOFLAGS=flags,
        )
        if patch is not None:
            env["SPX_PATCH_GOROOT"] = patch
        return subprocess.run(
            ["bash", str(self.root / script)], cwd=self.caller, env=env,
            text=True, capture_output=True,
        )

    def assert_wasm(self, path, sdk):
        build = json.loads(path.read_text())
        self.assertEqual(build["sdk"], sdk)
        self.assertEqual(build["goroot"], str(self.root / sdk))
        self.assertEqual(build["toolchain"], "local")
        self.assertEqual(build["target"], ["js", "wasm"])
        self.assertEqual(build["flags"], "-buildvcs=false")
        self.assertEqual("-tags=goplus.ifacefuncval" in build["args"], sdk == "patched go")

    def test_gui_uses_the_module_sdk_and_limits_patch_to_ispx(self):
        for patch in (None, "../patched go"):
            with self.subTest(patch=patch):
                result = self.build("gui/build-wasm.sh", patch)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((self.assets / "wasm_exec.js").read_text(), "stock go")
                self.assert_wasm(self.assets / "ispx.wasm", "patched go" if patch else "stock go")
                self.assert_wasm(self.assets / "spxls.wasm", "stock go")
                self.assert_wasm(self.assets / "xgoexec.wasm", "stock go")

    def test_standalone_build_accepts_sdk_relative_to_caller(self):
        result = self.build("tools/ispx/build.sh", "../patched go")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_wasm(self.root / "tools/ispx/ispx.wasm", "patched go")

    def test_invalid_patch_settings_preserve_the_existing_interpreter(self):
        output = self.root / "tools/ispx/ispx.wasm"
        output.write_text("previous build")
        for patch, version, flags in (
            ("../stock go", "go1.26.10", ""),
            ("../patched go", "go1.26.5", ""),
            ("../patched go", "go1.26.10", "-tags=custom"),
        ):
            with self.subTest(patch=patch, version=version, flags=flags):
                (self.root / "patched go/version").write_text(version)
                result = self.build("tools/ispx/build.sh", patch, flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(output.read_text(), "previous build")


if __name__ == "__main__":
    unittest.main()
