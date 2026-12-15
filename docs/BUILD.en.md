[Русская версия](BUILD.md)

# Building from sources

The port is built from **your** dump: ReXGlue recompiles the game functions
into C++ and links them with the host. The ready-made `default.xex` and the
generated code are not part of the repository.

## What you need

- Windows 10/11 x64 (supported platform; D3D12).
- Visual Studio 2022 (or newer) with the components:
  - "Desktop development with C++";
  - Windows 10/11 SDK;
  - "C++ Clang tools for Windows" (LLVM).
- CMake 3.25+ and Ninja (usually installed together with VS or CMake).
- ReXGlue SDK **0.12.0** (win-amd64).
- Python 3.11+ for the scripts in `tools/`.
- 7-Zip — only if you build the installer.

Checking the environment:

```bat
set REXSDK_DIR=<path>\rexglue-sdk-0.12.0\win-amd64
check_env.cmd
```

## Build environment

`build.cmd` locates Visual Studio itself via `vswhere.exe`, along with CMake
and Ninja shipped with VS, as well as the Windows SDK. If the components are
installed in non-standard locations, set the paths manually:

```bat
set VS_PATH=<path>\Microsoft Visual Studio\2022\Community
set WINSDK=<path>\Windows Kits\10
set WINSDKARCH=<path>\Windows Kits\10\Lib\<version>\ucrt\x64
```

`build.cmd` calls `vcvars64.bat` **without redirecting the output**. Do not
add `>nul` and do not run the script with a global `> log.txt`: inside,
`vcvars` captures stdout itself, and with redirection `INCLUDE`/`LIB` remain
empty. The symptom is `could not open 'kernel32.lib'`.

If a separate NuGet Windows SDK is used, specify `WINSDK` (headers and
`ucrt`) and `WINSDKARCH` (the `x64` libraries). `build.cmd` also picks up
the `..\winsdk\sdk` and `..\winsdk\sdkx64` folders next to the repository.

## Game dump

You need your legal copy of the game for Xbox 360. From it you need:

- `default.xex` (base version, TU0);
- the whole `TransGame` folder.

The size of the base `default.xex` is 26 591 232 bytes. The file extracted
from the ISO is encrypted and compressed (MD5
`edb34f6447e533b8e9ce405e4907c625`). Codegen needs a decrypted image of the
same size (MD5 `7b13fbf05f6e2bf692676d6b3fe049fd`). Any tool that can unpack
XEX2 will do; `xextool` is one option. It is not included in the repository
and players do not need it.

The public port has already been built from an image with the swap/present
patch. For a local build, apply this patch to the decrypted file **before
codegen**:

```bat
py -3 tools\patch_xex.py --input decrypted.xex --output build.xex
```

`patch_xex.py` changes the platform string and the swap instruction; the
Coalesced SHA1 slots are not needed at build time, because the port updates
them in memory from `dotm_runtime.ini`. The original `default.xex` in the
game folder is not modified in the process.

Point the manifest at the game folder and the patched xex for codegen:

```bat
py -3 tools\configure_manifest.py --game-root "<game folder>" --xex build.xex
```

`game_root` is needed by codegen to find resources, `file_path` points to
`build.xex`. Both paths are written relative to
`transformers_dotm_manifest.toml`.

If you do not want to patch the xex, you can build the port from the stock
decrypted image: the platform string and SHA1 will still be fixed at
startup, but the presentation mode will remain console. The public port
uses the variant with the swap patch.

## Build

From a regular cmd (the script will try to locate MSVC via vswhere itself):

```bat
set REXSDK_DIR=<path>\rexglue-sdk-0.12.0\win-amd64
build.cmd
```

Or manually:

```bat
cmake --preset win-amd64 -DCMAKE_PREFIX_PATH="%REXSDK_DIR%"
cmake --build --preset win-amd64-release --parallel
```

Result:

```
out\build\win-amd64\Release\transformers_dotm.exe
out\build\win-amd64\Release\*.dll
```

`rexglue codegen` runs automatically as part of the build. The first run is
long: it analyzes the xex and generates C++ into `generated/`. The
`generated/` folder is not committed — it is created from your dump.
Immediately after codegen, before compilation, the build applies the
960×540 render-base patch with `tools/patch_render_540p.cmake`; it is
idempotent and re-applied automatically if the generated sources change.

## If something does not build

| Error | What to check |
|---|---|
| `clang` not found | install LLVM/Clang in VS or add `...\VC\Tools\Llvm\x64\bin` to `PATH` |
| `rexglueConfig.cmake` not found | `REXSDK_DIR` must point to `...\rexglue-sdk-0.12.0\win-amd64` |
| codegen: unsupported xex / bad magic | TU1 was used, or an encrypted file or a corrupted dump; a decrypted TU0 is required |
| errors about `generated/...` | delete `out/` and `generated/`, rerun CMake |
| `could not open 'kernel32.lib'` | Windows SDK is not set: specify `WINSDK`/`WINSDKARCH` or run from the "x64 Native Tools Command Prompt" |
| `vswhere` finds nothing | VS is installed in a non-standard location; set `VS_PATH` |
| `INCLUDE`/`LIB` empty after vcvars | do not redirect the output of `vcvars64.bat` (no `>nul`, `>log.txt`) |

## Icon

`assets/dotm.ico` is not in the repository: the official icon is a game
asset. If you want your own, put an `assets/dotm.ico` file there; CMake will
pick it up automatically, and `make_payload.py` will place it in
`payload/port` for the shortcut. Without an icon the exe will be built
without an icon; the installer will then take `dotm.ico` from your installed
game, if it is present there.

## Local run and installation

The built exe looks for `default.xex` in its own folder or one level up if
launched from `Binaries`. A quick way to check the full cycle is to build an
installation from an ISO into a temporary folder:

```bat
py -3 tools\builder\build_game.py install ^
    --iso "<path to ISO>" ^
    --out "<temporary folder>" ^
    --pack tools\builder\pack ^
    --port-dir "out\build\win-amd64\Release" ^
    --no-runtime --no-shortcut
```

Or build the payload and the installer as described in
[PAYLOAD.md](PAYLOAD.en.md) and install the game like a regular player.
