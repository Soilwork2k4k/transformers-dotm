# Transformers: Dark of the Moon — builder edition

[Русская версия](README_BUILDER.md)

Build the PC port and the Russian localization locally from **your own** game
files. The package contains no ISO, `default.xex`, `*.xxx`, `Coalesced.*`,
prebuilt exe or patches with game bytes: only the port sources, tools, the
port plan (`portplan`) and the localization plan (`ruplan`).

## Requirements

- Windows 10/11 x64.
- Your own legal Xbox 360 copy of the game, base TU0 version (ISO).
- A **decrypted** `default.xex` (26,591,232 bytes). Inside the ISO it is stored
  encrypted; decrypt it with any XEX2 tool, for example
  `xextool -e u default.xex`. The decryption tool is not included.
- Visual Studio 2022 or newer with "Desktop development with C++",
  Windows 10/11 SDK and "C++ Clang tools for Windows" (LLVM).
- ReXGlue SDK **0.15.0** (win-amd64).
- About 10 GB of free space (the game is ~8 GB plus the build).

Python and the runtime DLLs are bundled; CMake and Ninja are installed with
Visual Studio.

## Installation

1. Extract the package to a folder without spaces or non-ASCII characters in
   its path, for example `D:\DOTM_Builder`.
2. Run `BuildDotm.cmd`.
3. Provide:
   - the ISO with the base version of the game;
   - the decrypted `default.xex`;
   - an empty folder for the game installation;
   - the `rexglue-sdk-0.15.0\win-amd64` folder (if `REXSDK_DIR` is not set).
4. Wait for the build to finish. The first run is long: ReXGlue recompiles the
   game functions and creates `generated\`.

The script copies the xex to `_build\codegen.xex`, applies the compatibility
patch to the copy, extracts the ISO, applies `portplan` (the PC graphics
settings screen and 60 FPS work in all languages), builds and installs the
port, then applies `ruplan` and verifies the result. The original
`default.xex` is not modified; it also stays stock in the installed game.

Result: `<install folder>\Binaries\transformers_dotm.exe`, a desktop shortcut
and `SwitchLanguage.cmd` for switching languages.

## Troubleshooting

Log: `%TEMP%\DOTM_Builder.log`, the last line is `RESULT: OK` or
`RESULT: FAIL`.

| Symptom | What to check |
|---|---|
| xex is rejected | a decrypted TU0 image exactly 26,591,232 bytes is required |
| `clang`/`cmake` not found | install the C++ Clang tools and CMake in Visual Studio |
| `rexglueConfig.cmake` not found | the path must point to `...\win-amd64` |
| errors under `generated\...` | delete `out\` and `generated\`, then run again |
| `could not open 'kernel32.lib'` | install the Windows SDK or set `WINSDK`/`WINSDKARCH` |

## Legal boundary

The ISO, `default.xex`, extracted game files and the build output are your
local derivative files. Do not upload them and do not distribute the package
together with them. English and the other languages remain in the installation
and get the PC settings screen and 60 FPS; the Russian mode is enabled by
`user_language = 12`.
