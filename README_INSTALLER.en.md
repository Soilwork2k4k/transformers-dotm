# DOTM Installer (PC port + localization)

[Русская версия](README_INSTALLER.md)

`DOTM_Installer.exe` is a self-extracting installer for the Transformers:
Dark of the Moon PC port. It takes **your own copy of the game** (Xbox 360
image, base TU0), extracts the files, installs the prebuilt port and either
applies the Russian localization or keeps the original language files.

The archive contains no ISO, `default.xex`, `*.xxx`, `Coalesced.*` or other
game files: only the prebuilt port, setup tools, the port plan (`portplan`),
the localization plan (`ruplan`) and a portable Python runtime. All
game-derived files are created locally on your machine.

## What you choose at launch

1. **Installer language** — Russian or English. This changes only the setup
   window, not the game version.
2. **Game version**:
   - **Russian version** — Russian text, fonts and subtitles, plus the PC
     settings screen and 60 FPS cap. English and other stock languages can
     be selected with `SwitchLanguage.cmd`.
   - **English version** — original game language files (English, Deutsch,
     Français, Español, Italiano). There is no Russian text; reinstall in
     Russian mode to get it. The PC settings screen and 60 FPS cap work in
     all of these languages as well: `portplan` and the settings labels are
     installed in both modes.

## Requirements

- Windows 10 (1909+) or Windows 11, x64;
- AVX-capable CPU (Haswell / Bulldozer or newer);
- Direct3D 12 GPU and driver (Shader Model 6.0);
- 8 GB of RAM;
- about 10 GB of free space plus room for the ISO;
- your own legal Xbox 360 copy, base TU0 version.

Nothing else needs to be installed: Python, the Visual C++ runtime and the
port itself are bundled. Visual Studio, the Windows SDK and the ReXGlue SDK
are not required — the port is not compiled locally.

## Installation

1. Unpack `DOTM_Installer.zip` (or run `DOTM_Installer.exe` directly).
2. Run `DOTM_Installer.exe`.
3. Choose the installer language.
4. Select the game ISO and an empty install folder.
5. Choose the Russian or English game version and click **Install**.
6. Wait for the success message. Log: `%TEMP%\DotmSetup.log`, the last line is
   `RESULT: OK` or `RESULT: FAIL`.

Result: `<install folder>\Binaries\transformers_dotm.exe`, a desktop shortcut
and `SwitchLanguage.cmd` for changing the language.

Automatic mode without dialogs:

```bat
7z x DOTM_Installer.exe -osetup
setup\DotmSetup.exe auto "<path to ISO>" "<install folder>" ru
```

The last argument is `ru` or `original`; it defaults to `ru`. You can also
preselect the setup window language with `--lang ru` or `--lang en`.

## Difference from the builder edition

| | Installer | Builder edition |
|---|---|---|
| Game data in the package | no | no |
| Prebuilt port | yes | no, built locally |
| VS/SDK/ReXGlue required | no | yes |
| First launch | play immediately | long compilation |
| Size | ~30 MB | ~12 MB |

The old `DOTM_Setup.exe` from the previous release remains a fallback: it
contains ready-made game-derived files and is not part of this package.

## Integrity

File sizes and SHA-256 hashes are listed in `SHA256SUMS.txt` next to the
installer. Verify with:

```bat
certutil -hashfile DOTM_Installer.exe SHA256
```

## Legal boundary

The installer does not contain or distribute the game. The ISO, extracted
files and the installation result remain your local derivative files. Do not
redistribute them. You need your own legal copy of the game.
