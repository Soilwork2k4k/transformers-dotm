[Русская версия](README.md)

# Installer

`DotmSetup.exe` is a small .NET launcher styled after the game's main menu.
It:

- lets you choose the window language: Russian or English;
- shows the ISO, installation folder and game version selection: Russian
  localization or original files (or works in `auto` mode);
- runs the bundled `payload/tools/builder/build_game.py`;
- shows the installation log and writes `%TEMP%\DotmSetup.log`.

The launcher itself does not read the ISO and does not copy game files. All
the work is done by the builder:

- extracts the game files from the ISO;
- applies `payload/portplan` in both modes (PC graphics settings/60 FPS in
  `Coalesced.ini`, the PC menu branch and settings screen, HUD key labels);
- adds the PC settings labels to every stock language `Coalesced.*`, so the
  graphics screen works in all six languages;
- saves the stock and Russian language files in `_lang_stock`/`_lang_rus`;
- in Russian mode layers `payload/ruplan` on top (subtitles, fonts,
  `Coalesced.RUS`, `Startup_RUS.xxx`, language selection);
- in original mode keeps the stock language files;
- copies `payload/port` into `Binaries`;
- writes `dotm_runtime.ini` with the SHA1 of `Coalesced.ini`/`.int`;
- places `SwitchLanguage.cmd` in the game root for switching languages;
- duplicates the cutscenes `X.bik` → `X_360.bik` and `X_360_INT.bik`;
- creates a shortcut and verifies the installation.

## Player PC Requirements

The launcher and the game are designed for:

- Windows 10 (1909+) or Windows 11, x64;
- a CPU with AVX (Intel Haswell / AMD Bulldozer or newer);
- a GPU and driver with Direct3D 12 (Shader Model 6.0);
- 8 GB of RAM;
- about 10 GB of free space for the game (plus room for the ISO and for the
  temporary unpacking of the payload into `%TEMP%`).

Nothing else needs to be installed:

- Python 3.14 and the Visual C++ Runtime are included in the payload;
- 7-Zip is not needed — the installer is self-extracting;
- .NET Framework 4.x is already present in Windows 10/11 — only the launcher
  itself needs it.

If the game is installed into `Program Files`, run `SwitchLanguage.cmd` as
administrator to switch the language.

`default.xex` is **not replaced** and is not part of the payload. The port
applies the platform string and the SHA1 in memory at launch.

The launcher source is `DotmSetup.cs`; the window background is embedded as
the `InstallBg` resource from `assets/installer/background.png`. It contains
no game data. The ready-made `DOTM_Installer.zip` (containing
`DOTM_Installer.exe`) contains data derived from game files (the port, the
`portplan` port patches and the `ruplan` localization plan), which is why it
is a Release asset rather than part of the git repository.
See [../../docs/LEGAL.en.md](../../docs/LEGAL.en.md).

## Modes

- GUI: run the SFX `DOTM_Installer.exe`, choose the window language, the ISO,
  an empty folder and the game version.
- Automatic mode of the inner launcher:

  ```bat
  7z x DOTM_Installer.exe -osetup
  setup\DotmSetup.exe auto "<path to ISO>" "<path to installation folder>" ru
  ```

  The last argument is `ru` or `original`; it defaults to `ru`. The window
  language is set with `--lang ru` or `--lang en` before `auto`.
  Log: `%TEMP%\DotmSetup.log`, the last line is `RESULT: OK`/`RESULT: FAIL`.
  Return code 0 means success.

## Building the Launcher

Requires .NET Framework 4.x (present in Windows 10/11):

```bat
py -3 tools\installer\build_launcher.py
```

The script compiles `DotmSetup.cs` into `DotmSetup.exe` via `csc.exe`, embeds
the background from `assets/installer/background.png` as the `InstallBg`
resource and does not add debug information.

## Building the Setup

The recommended way is one command from the project root:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

The script rebuilds the launcher, stages the payload with the port,
`portplan`, `ruplan`, Python and licenses, then calls `make_setup.py`. Result:
`dist_installer\DOTM_Installer.exe`, `DOTM_Installer.zip` and
`SHA256SUMS.txt`.

The SFX can also be built manually if the payload is already prepared:

```bat
py -3 tools\installer\make_setup.py --payload payload --out dist_installer\DOTM_Installer.exe
```

What `make_setup.py` does:

1. copies `DotmSetup.exe` and `payload` into a temporary folder;
2. packs them into 7z (`-mx=9 -ms=on`, with BCJ2);
3. verifies that the archive has `DotmSetup.exe` in the root,
   `payload/port/transformers_dotm.exe`, `payload/portplan/manifest.json`,
   `payload/ruplan/manifest.json` (or `payload/pack/manifest.json` for the old
   delta pack),
   `payload/python/python.exe`, `payload/tools/builder/build_game.py`, and that
   the payload has no game data or local paths;
4. appends `sfx_prefix.bin` to the archive;
5. verifies the resulting exe with `7z t`;
6. creates `DOTM_Installer.zip` next to it with a single `DOTM_Installer.exe`
   (`-mx=0`) and verifies its listing.

The ZIP can be disabled with the `--no-zip` flag or renamed with `--zip-out`.

`sfx_prefix.bin` is a 7-Zip SFX module with the config:

```
;!@Install@!UTF-8!
RunProgram="DotmSetup.exe"
;!@InstallEnd@!
```

It unpacks the archive into a temporary folder and runs `DotmSetup.exe`.

## Requirements

- 7-Zip (`7z.exe`) in `PATH` or `--sevenzip "C:\Program Files\7-Zip\7z.exe"`.
- A built port, `payload_builder/portplan` and `payload_builder/ruplan` (see
  `tools/make_installer.py`).
- .NET Framework 4.x to compile the launcher.

## SmartScreen

The installer is not signed, so Windows may show a warning. Unpack
`DOTM_Installer.zip` and verify the contents like this:

```bat
7z l DOTM_Installer.exe
7z x DOTM_Installer.exe -ocheck
```

Inside there will be only `DotmSetup.exe` and the `payload` folder.
