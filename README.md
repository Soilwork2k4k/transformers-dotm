[Русская версия](README.ru.md)

# Transformers: Dark of the Moon — PC Port on ReXGlue

<a href="https://recomplauncher.com/game/transformers-dotm"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

> **Not using RecompLauncher?** Download the standalone release
> [`v1.1.6`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/v1.1.6)
> and run its `DOTM_Installer.zip`. The `v1.2.0` archives are RecompLauncher
> builds only: their `DOTM.exe` / `dotm.sh` is just a wrapper and will not
> open the game without RecompLauncher Set Up. The same `DOTM_Installer.zip`
> is also attached to `v1.2.0` for convenience.

An unofficial PC port of **Transformers: Dark of the Moon** (Xbox 360) built on
[ReXGlue](https://github.com/rexglue/rexglue) 0.15.0 with a fully Russian
interface, subtitles and fonts. No official Russian edition of the game
exists: the text, fonts and UI packages were prepared by hand.

**For players:** a ready-made installer is available in the standalone
[`v1.1.6`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/v1.1.6)
release (`DOTM_Installer.zip`, which contains `DOTM_Installer.exe`). It
extracts the game from your ISO, installs the port and either applies the
Russian localization or keeps the original language files; it also creates a
shortcut and writes a log. `default.xex` stays stock: all the necessary
patches are applied by the port in memory at launch. Details:
[README_INSTALLER.en.md](README_INSTALLER.en.md).

**RecompLauncher:** the port is available on
[RecompLauncher](https://recomplauncher.com/game/transformers-dotm). The
launcher archives ship `recomplauncher.json` next to the port and unpack the
game from your own base `.iso` during Set Up. Details:
[README_RECOMPLAUNCHER.en.md](README_RECOMPLAUNCHER.en.md).

**Linux:** a separate prerelease
[`beta-0.2`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/beta-0.2)
provides `DOTM_Linux_beta_0.2.tar.gz` with the Linux port (Vulkan);
requirements and steps: [README_LINUX.en.md](README_LINUX.en.md).

> **The git repository contains no game data.** There is no `default.xex`, ISO,
> `*.xxx`, `Coalesced.*`, prebuilt `payload` or compiled port exe. The
> repository holds only the port sources, tools, documentation and an
> installer without game files. Game files and the localization are
> distributed as a separate release; details are in
> [docs/LEGAL.en.md](docs/LEGAL.en.md).

## Features

- ReXGlue 0.15.0, Windows x64, D3D12.
- Native 1920×1080 rendering: the engine base is 960×540 and
  `resolution_scale` ×2 gives 1920×1080, with FXAA, a 60 fps cap, High
  textures, 16× anisotropic filtering and a larger texture cache.
- Keyboard and mouse; all bindings are configurable in
  `Binaries/transformers_dotm.toml`.
- The graphics screen in the game menu (**Settings → Graphics**, in the
  Russian interface — «Настройки» → «Графика»): texture quality
  Low/Medium/High, resolution, fullscreen/windowed, VSync, FPS limit,
  anisotropic filtering. The screen and the 60 FPS cap work in every
  language: English, Deutsch, Français, Español, Italiano and Russian.
  The selection is saved to `Binaries/transformers_dotm.toml`, texture
  quality — to `Binaries/texture_quality.cfg` (applied after a restart).
- Port settings panel on **F3** (ReXGlue): every TOML key, including MSAA,
  FXAA and the render scale; changes apply immediately, and are written to
  disk with the **Save to config** button.
- PC menu branch (`mc_menuMainPC`) and a language-neutral PC settings menu
  with labels in all six languages.
- Russian throughout: menus, HUD, challenges, achievements, weapon and
  character descriptions, subtitles for 93 translated packages (all 101 were
  checked), Cyrillic fonts.
- Voice in cutscenes: a Russian dub does not exist, so the Russian mode uses
  the original English voice track (music and effects are unchanged).
- Installer with automatic installation from an ISO into any folder, a choice
  of the window language and the game version (Russian localization or
  original files): the path is substituted into the TOML, the shortcut is
  created automatically.
- Language switching after installation: `SwitchLanguage.cmd` (Russian,
  English, German, French, Spanish, Italian).

Xbox Live online modes do not work: there is no Xbox Live infrastructure on
PC.

## For Players: Installation

### Requirements

- Windows 10 (1909 or newer) / Windows 11 x64.
- A CPU with AVX support (Intel Haswell / AMD Bulldozer or newer).
- A GPU and driver with Direct3D 12 support (Shader Model 6.0).
- 8 GB of RAM.
- About 10 GB of free space for the installation (the game takes roughly
  8 GB) plus room for your ISO. The installer temporarily unpacks the payload
  into `%TEMP%`.
- Your own Xbox 360 game image (ISO, base version TU0). The image is not
  included.
- Python, 7-Zip, Visual C++ Redistributable and .NET do not need to be
  installed separately: Python and the runtime libraries are bundled with the
  installer, .NET Framework 4.x is already present in Windows 10/11, and the
  installer is self-extracting.

### Steps

1. Download `DOTM_Installer.zip` from **Releases** and unpack it.
2. Verify the checksum of the archive:

   ```bat
   certutil -hashfile DOTM_Installer.zip SHA256
   ```

   The SHA256 values are listed in `SHA256SUMS.txt` next to the installer.

3. Optionally, verify the installer itself as well:

   ```bat
   certutil -hashfile DOTM_Installer.exe SHA256
   ```

4. Run `DOTM_Installer.exe`.
5. Choose the installer window language: Russian or English.
6. Specify the game ISO and an empty installation folder, for example
   `<drive>\Games\Transformers Dark of the Moon`.
7. Choose the game version: **Russian localization** or **original files**,
   then click **Install**.
8. Wait for the success message and launch the desktop shortcut or
   `<game>\Binaries\transformers_dotm.exe`.

The installer automatically:

- reads the ISO and extracts the game files;
- **does not replace** `default.xex`: it stays exactly as it was in the ISO;
- applies the `portplan` port patches in both modes: 60 FPS and the PC
  graphics setup in `Coalesced.ini`, the PC menu branch, and HUD key labels;
- in Russian mode also applies the `ruplan` localization (`Coalesced.RUS`,
  `Startup_RUS.xxx`, fonts, 93 modified subtitle packages); in original
  mode keeps the stock English, Deutsch, Français, Español and Italiano
  files;
- adds the PC settings labels to every stock language `Coalesced.*`, so
  the graphics screen works in all languages, not only Russian;
- installs the port into `Binaries` and substitutes the real path into the
  TOML;
- writes the SHA1 of `Coalesced.ini`/`.int` into `dotm_runtime.ini` — the port
  applies them in memory at startup;
- creates copies of the cutscenes `*_360.bik` that the PC branch looks for;
- saves the language files in `_lang_stock`/`_lang_rus` and places
  `SwitchLanguage.cmd` in the game root for switching languages;
- creates a shortcut and writes a log to `%TEMP%\DotmSetup.log` (the last line
  is `RESULT: OK` or `RESULT: FAIL`).

For a fully automatic installation without dialogs, unpack the release ZIP,
then the SFX itself, and run the inner launcher:

```bat
7z x DOTM_Installer.exe -osetup
setup\DotmSetup.exe auto "<path to ISO>" "<path to installation folder>" ru
```

The last argument is `ru` or `original`; it defaults to `ru`.

## Default Controls

| Action | Keys |
|---|---|
| Movement | W / A / S / D |
| Camera | mouse |
| Fire / aim | LMB / RMB |
| Jump / action (A) | Space |
| Switch weapon (Y) | Q |
| Interact (X) | R or E |
| Left stick click | F |
| Left / right bumper | C / X |
| D-pad | H / B / V / T |
| Right stick | arrow keys |
| Right stick click | middle mouse button |
| Pause / back (B) | Esc or G |
| Menu / Start | Enter |
| Port settings panel (ReXGlue) | F3 |
| Console | F2 |
| Achievements | F4 |

All bindings are configurable in `Binaries/transformers_dotm.toml`; a template
is provided in `examples/transformers_dotm.toml`. All graphics keys (MSAA,
FXAA, render scale, anisotropy, FPS limit, resolution), saving of settings and
presets for low-end PCs: [docs/GRAPHICS.en.md](docs/GRAPHICS.en.md).

## Russian Language

The localization was created from scratch and is bundled with the installer.
It is not in the git repository, because it is derived from game data.
Briefly, this is what is used:

- `user_language = 12` in `Binaries/transformers_dotm.toml`;
- `TransGame/CookedXenon/Startup_RUS.xxx`;
- `TransGame/Localization/Cooked/Xenon/Coalesced.RUS`;
- `Language=rus` in two `Coalesced.ini` blocks;
- Cyrillic fonts and translated UI packages;
- the SHA1 of `Coalesced.ini`/`.int` from `dotm_runtime.ini`, which the port
  substitutes into guest memory at launch.

The full guide to creating the localization, editing `Coalesced.ini`/`.int`,
the fonts, `.xxx` and the SHA1 slots: [docs/RU.en.md](docs/RU.en.md).

## Switching Languages

The installation keeps the stock English, Deutsch, Français, Español and
Italiano. You can switch without reinstalling: `SwitchLanguage.cmd` is placed
in the game root.

1. Close the game.
2. Run `SwitchLanguage.cmd` (as administrator if the game is installed in a
   protected folder).
3. Choose a language: `rus`, `en`, `de`, `fr`, `es` or `it`.
4. Start the game again.

The script changes `user_language` and `Language=` in the two `Coalesced.ini`
blocks, restores the required fonts/subtitles from the installer's backups
and recalculates `dotm_runtime.ini`. The PC settings screen and the 60 FPS
cap are port patches and keep working in every language. Details, language
codes and limitations: [docs/LANGUAGE.en.md](docs/LANGUAGE.en.md).

## Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| SmartScreen/antivirus complains about setup | the exe is not signed | More info → Run anyway, or build it yourself |
| Dirty Disc after ~0.5 s | `dotm_runtime.ini` is missing or the SHA1 does not match `Coalesced.ini`/`.int` | reinstall; do not edit Coalesced without updating `dotm_runtime.ini` |
| English interface | `Startup_RUS.xxx`, `Coalesced.RUS` missing or `user_language` is not 12 | run `py -3 tools\check_ru.py --game-root "<game>"` |
| Squares instead of letters | Cyrillic fonts are missing | check `Startup_int.xxx`, `TransGame.xxx`, `UI_TransEngineFonts_p.xxx` |
| Black screen / no window | no D3D12, an old driver, missing DLLs | update the driver, check `Binaries\*.dll`, run from `Binaries` |
| The installer does not see the ISO | a folder or a damaged image was selected instead of an ISO; GoD container | point it to a full raw Xbox 360 ISO (ISO/XSF/XGD are supported); unpack GoD first |
| The installation was interrupted | not enough space or antivirus | free up space, check `%TEMP%\DotmSetup.log` |
| Graphics settings are not saved | the game folder is read-only / antivirus | run as administrator, check permissions; log `%TEMP%\dotm_menu.log`, see [docs/GRAPHICS.en.md](docs/GRAPHICS.en.md) |
| `SwitchLanguage.cmd` does not work | the game is in a protected folder or `_lang_stock`/`_lang_rus` were deleted | run as administrator; if the backups were deleted, reinstall the game |
| Wrong language or squares after switching | `dotm_runtime.ini` or the font was not updated | run `SwitchLanguage.cmd` again; see [docs/LANGUAGE.en.md](docs/LANGUAGE.en.md) |
| The game crashes after a few minutes of loading screens and cutscenes | the config does not lift the ReXGlue title memory cap (480 MiB) | with the game closed, add `[runtime]` with `title_memory_mb = 0` to `Binaries/transformers_dotm.toml`, or reinstall the port; see [docs/GRAPHICS.en.md](docs/GRAPHICS.en.md) |

## Building from Sources

The port is built from **your** dump: ReXGlue recompiles the game functions. A
ready-made `default.xex` is not included in the repository.

Codegen requires a decrypted TU0 image with the swap/present patch applied to
it (it affects the recompiled code, so it is applied before the build):

```bat
py -3 tools\patch_xex.py --input decrypted.xex --output build.xex
py -3 tools\configure_manifest.py --game-root "<game folder>" --xex build.xex
set REXSDK_DIR=<path>\rexglue-sdk-0.15.0\win-amd64
build.cmd
```

The public installer already contains a ready-made port; players do not need
to patch anything. In detail: [docs/BUILD.en.md](docs/BUILD.en.md).

Building the installer:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

`make_installer.py` builds the launcher, stages the payload with the port,
`portplan`, `ruplan`, Python and licenses, then creates `dist_installer\DOTM_Installer.exe`,
`DOTM_Installer.zip` and `SHA256SUMS.txt` next to it for publishing in
Releases.

## Repository Structure

```
src/                     host: main, hooks, graphics menu bridge
tools/
  builder/               install builder, delta pack, verification
  patch_xex.py           patches the decrypted xex for codegen (not for players)
  make_payload.py        prepares the installer payload (delta pack)
  make_installer.py      builds DOTM_Installer.exe + zip from portplan + ruplan
  make_builder.py        builds the builder edition from sources
  check_ru.py            verifies the installation and the selected language
  switch_language.ps1    switches the language in an installed game
  configure_manifest.py  dump path in the ReXGlue manifest
  xdvdfs.py              ISO reading (XDVDFS)
  ue3pkg.py              UE3 .xxx reading
  ue3unpack.py           unpacking compressed .xxx
  installer/             launcher source, SFX prefix, setup build
docs/                    build, installation, graphics, RU, patches, legal boundary
examples/                transformers_dotm.toml template
```

## Documentation

- [docs/BUILD.en.md](docs/BUILD.en.md) — building from sources.
- [README_INSTALLER.en.md](README_INSTALLER.en.md) — installer,
  requirements and automatic mode.
- [docs/GRAPHICS.en.md](docs/GRAPHICS.en.md) — the graphics screen, the F3
  panel, all TOML keys, presets.
- [docs/PAYLOAD.en.md](docs/PAYLOAD.en.md) — release contents, installation,
  hashes.
- [docs/RU.en.md](docs/RU.en.md) — how the Russian localization was created.
- [docs/LANGUAGE.en.md](docs/LANGUAGE.en.md) — switching languages and
  limitations.
- [docs/PATCHES.en.md](docs/PATCHES.en.md) — xex, `.xxx` and runtime patches.
- [docs/LEGAL.en.md](docs/LEGAL.en.md) — legal boundary and distribution.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — third-party licenses and
  notices.
- [RELEASE.en.md](RELEASE.en.md) — how to publish the project and a release on
  GitHub.

## Credits

- [ReXGlue](https://github.com/rexglue/rexglue) — recompiler and runtime.
- 7-Zip / 7z SFX — self-extracting installer.
- SDL3 and Tracy — as part of the ReXGlue SDK.

## License

Own code and scripts are MIT, see [LICENSE](LICENSE). Third-party components
remain under their own licenses; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [`LICENSES/`](LICENSES/).
Game data is not part of the git repository and is not covered by MIT.
