[Русская версия](RELEASE.md)

# How to Publish the Project and a Release on GitHub

This file is an instruction for the repository owner. Nothing is uploaded
automatically: every command is run manually and deliberately.

## 1. What Goes into Git and What Goes into a Release

| Where | What |
|---|---|
| git repository | `src/`, `tools/` (except `tools/builder/pack`), `docs/`, `examples/`, `assets/` (without icons), `CMakeLists.txt`, `CMakePresets.json`, `build.cmd`, `check_env.cmd`, `LICENSE`, `README.md`, `README.ru.md`, `README_INSTALLER*.md`, `RELEASE.md`, `tools/installer/DotmSetup.cs`, `build_launcher.py`, `make_setup.py`, `sfx_prefix.bin`, `tools/make_installer.py`, `tools/builder/make_ruplan.py` |
| | `tools/switch_language.ps1` and `docs/LANGUAGE.md` — language switching |
| GitHub Release (asset) | `DOTM_Installer.zip` — contains `DOTM_Installer.exe`, which in turn contains a `payload` with the port, the `portplan` and `ruplan` plans, Python and scripts |
| Nowhere | ISO, `default.xex`, `*.xxx`, `Coalesced.*`, `payload/`, `payload_builder/`, `ruplan/`, `tools/builder/pack/`, `dist/`, `dist_installer/`, `dist_builder/`, compiled exe/DLLs |

The git repository contains **no game data**. `DotmSetup.exe` in
`tools/installer` is only a launcher without game files. Everything derived
from the game lives in the Release asset. The legal side is described in
[docs/LEGAL.en.md](docs/LEGAL.en.md).

`.gitignore` already excludes game files, `payload/`, `payload_builder/`,
`ruplan/`, `tools/builder/pack/`, `dist/`, `dist_installer/`, `dist_builder/`,
`out/`, `generated/` and compiled exes. Before committing, check:

```bat
git status
git check-ignore -v payload payload_builder dist dist_installer dist_builder out generated tools\builder\pack
```

## 2. Pre-publish Checks

1. Build the port according to [docs/BUILD.en.md](docs/BUILD.en.md).
2. Build the installer according to [docs/PAYLOAD.en.md](docs/PAYLOAD.en.md):

   ```bat
   py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
   ```

3. Verify both artifacts and the hashes:

   ```bat
   certutil -hashfile dist_installer\DOTM_Installer.zip SHA256
   7z t dist_installer\DOTM_Installer.zip
   7z l dist_installer\DOTM_Installer.zip
   7z x dist_installer\DOTM_Installer.zip -ocheck
   certutil -hashfile check\DOTM_Installer.exe SHA256
   7z t check\DOTM_Installer.exe
   7z l check\DOTM_Installer.exe
   ```

   The ZIP must contain a single `DOTM_Installer.exe`. It must not contain
   `payload/xex/default.xex`, full `*.xxx` or `Coalesced.*`. Only the port,
   `portplan` and `ruplan`, Python, licenses and scripts. Compare the sizes and SHA256 with
   `dist_installer\SHA256SUMS.txt`.

4. Install the game from the built setup into a clean folder and run:

   ```bat
   py -3 tools\check_ru.py --game-root "<installation folder>"
   ```

   The check must confirm the language, the stock `default.xex` and that the
   SHA1 values in `dotm_runtime.ini` match.

5. If necessary, launch the game and make sure the port log contains the lines
   `title image: Scaleform platform set to WIN` and
   `title image: Coalesced.ini and Coalesced.int digests updated`.

## 3. Publishing the Sources

The repository is already initialized locally. If you are publishing to a new
GitHub repository:

```bat
git add .
git status
git commit -m "Transformers: Dark of the Moon PC port (ReXGlue 0.15.0)"
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```

Run all commands **from the project folder**. Do not run `git add .` from a
drive root: there may be a stray empty `.git` there, and the entire drive will
end up in the commit.

Before `git add .`, review `git status` once more: the list must not contain
`*.xex`, `*.xxx`, `Coalesced.*`, `payload/`, `tools/builder/pack/`, `dist/` or
large binaries, except `tools/installer/DotmSetup.exe` and `sfx_prefix.bin`.

## 4. Publishing the Release

1. Open **Releases → Draft a new release**.
2. Tag: for example `v1.0`.
3. Title: `Transformers: Dark of the Moon — PC Port (RU)`.
4. Attach `DOTM_Installer.zip` as an asset (do not commit it to git).
5. Paste the description (you can use the template below) and publish.

GitHub will add `Source code (zip)` and `Source code (tar.gz)` to the release
itself — these are archives of the repository at the tag, there is no need to
build them manually. Flatpak is not needed: the port only works on Windows.

Release description template:

```markdown
An unofficial PC port of Transformers: Dark of the Moon (Xbox 360) on ReXGlue 0.15.0.
Fully Russian interface, subtitles and fonts.

## Requirements
Windows 10 (1909+)/11 x64, AVX-capable CPU, Direct3D 12 GPU, 8 GB of RAM,
about 10 GB of free space. Python, 7-Zip and Visual C++ are not required.

## Installation
1. Download DOTM_Installer.zip and unpack it.
2. Verify the SHA256 of the archive:
   `185481df72b90b1fd4e76568b9ca4bec2102175c9c3d2e6ed25d66f5662ff33d`.
   SHA256 of the installer inside:
   `75220534a073fe461079d730626460ba037ca6c0d2bd5fa6b163523521cfe62e`.
3. Run DOTM_Installer.exe, choose the window language, specify your Xbox 360
   ISO and an empty installation folder, then choose the Russian localization
   or the original files. The PC settings screen and 60 FPS work in both modes
   and in all languages.
4. Launch the desktop shortcut.

You need your own legal copy of the game. The ISO is not included in the release.
The installer is not signed, so SmartScreen may warn you.

After installation the language can be switched without reinstalling:
`SwitchLanguage.cmd` in the game folder (Russian, English, German,
French, Spanish, Italian).

`default.xex` is not modified: the port applies the necessary patches in memory.
Contents and hashes: docs/PAYLOAD.en.md. Languages: docs/LANGUAGE.en.md.
Graphics and TOML: docs/GRAPHICS.en.md. Patches: docs/PATCHES.en.md.
```

## 5. Risks

- The Release asset contains recompiled game code, the `ruplan` localization
  plan and derivatives of game files. This is derived from game data; the
  rights holder may file a DMCA complaint, and GitHub may hide the release or
  block the account.
- It is safer to publish only the sources and tools and not to upload
  disputed files. The repository owner makes the decision.
- Do not add the ISO, `default.xex`, `payload`, `payload_builder`, `ruplan`,
  `tools/builder/pack`, `dist` and `dist_installer` to git — not even in the
  commit history. If they have already made it into the history, rewrite it
  before publishing.
- Do not publish links to third-party game images.

## 6. Updating the Release

When the port or the localization changes:

1. rebuild the installer (the script creates the exe, ZIP and
   `SHA256SUMS.txt`);
2. update the SHA256 values in the release description and in
   `docs/PAYLOAD.en.md`;
3. replace the asset in the existing release or publish a new tag;
4. do not change an already published tag unless necessary.
