[Русская версия](PAYLOAD.md)

# Payload, installer and release contents

## 1. What the player downloads

The **Releases** section contains `DOTM_Installer.zip`; inside it is a single
file, `DOTM_Installer.exe`. It is a self-extracting 7-Zip SFX archive with the
internal launcher `DotmSetup.exe` and a `payload` folder. The ZIP is the
standard release wrapper; the exe inside it is not compressed again.

| Parameter | Value |
|---|---|
| In the ZIP | `DOTM_Installer.exe` (a single file) |
| Inside the exe | `DotmSetup.exe` + `payload/` (770 files, 73 folders) |
| Payload unpacked | about 139 MB |
| Game data | no `default.xex`, no full `*.xxx`, no `Coalesced.*`; port changes are the `portplan` plan, localization is the `ruplan` plan |

Exact sizes and SHA256 values are in `SHA256SUMS.txt` next to the installer.
The current build: `DOTM_Installer.exe` — 29511554 bytes (28.1 MB), SHA256
`75220534a073fe461079d730626460ba037ca6c0d2bd5fa6b163523521cfe62e`;
`DOTM_Installer.zip` — 29511724 bytes (28.1 MB), SHA256
`185481df72b90b1fd4e76568b9ca4bec2102175c9c3d2e6ed25d66f5662ff33d`.
Verification:

```bat
certutil -hashfile DOTM_Installer.zip SHA256
7z l DOTM_Installer.zip
7z x DOTM_Installer.zip -osetup
certutil -hashfile setup\DOTM_Installer.exe SHA256
7z l setup\DOTM_Installer.exe
7z t setup\DOTM_Installer.exe
```

The internal `DotmSetup.exe` contains no game data. The SFX file holds a
`payload` with the recompiled port, the `portplan` port patches, the `ruplan`
localization plan and the installation tools. These are derivatives of game
data; see [LEGAL.en.md](LEGAL.en.md). The installer is not signed, so
SmartScreen may warn you.

## 2. Payload contents

| Folder | Contents |
|---|---|
| `payload/python/` | a compact Python 3.14: interpreter, DLLs and the standard library |
| `payload/tools/` | `builder/build_game.py`, `builder/port_files.py`, `builder/delta.py`, `builder/toolchain.py`, `builder/ui_strings.py`, `builder/ruplan.py`, `check_ru.py`, `xdvdfs.py`, `switch_language.ps1`, `ru/coalx.py`, `ru/pkg.py`, `ru/lzo1x.py`, `ru/subsrewrite.py`, `ru/upkprops.py` |
| `payload/port/` | `transformers_dotm.exe`, `rex*.dll`, SDL3/Tracy, the MSVC runtime, `transformers_dotm.toml`; `dotm.ico` if present in the build (otherwise it is taken from `assets/`). There is no `texture_quality.cfg` in the payload — the installer creates it with `2` (High) if the game has no saved choice yet |
| `payload/portplan/` | `manifest.json` and compact port data: `Coalesced.ini` 60 FPS/PC graphics setup, HUD key labels in `TransGame.xxx`, PC menu branch/settings screen in `UI_FrontEnd_m.xxx` |
| `payload/ruplan/` | `manifest.json` and compact localization data: 93 subtitle tables, 3 UI/font edit sets (`TransGame.xxx` font remap, `Startup_int.xxx`, `UI_TransEngineFonts_p.xxx`), 2 `Coalesced` edit sets, `Coalesced.RUS`, `Startup_RUS.xxx` derivation |
| `payload/examples/` | the `transformers_dotm.toml` template |
| `payload/LICENSES/`, notices | ReXGlue, SDL3, Tracy, Python and 7-Zip licenses and notices |

`portplan` and `ruplan` contain no full game files: only compact edits plus
SHA256 values of the stock and target files for validation. At install time
the plans are applied to the files from your ISO; if a hash does not match,
the installation stops. That is why the setup cannot be used without your
ISO.

## 3. What the installer does

1. Asks for the window language (Russian or English) and the game version:
   Russian localization or original language files.
2. Checks that the installation folder is empty or does not exist.
3. Reads the ISO through XDVDFS, finds the XGD partition and the root
   directory.
4. Extracts the game files (about 2331 files), skipping `$SystemUpdate`.
   `default.xex` stays exactly as it was in the ISO.
5. Applies `payload/portplan` in both modes: 60 FPS and the PC graphics
   setup in `Coalesced.ini`, the PC menu branch and settings screen in
   `UI_FrontEnd_m.xxx`, and HUD key labels in `TransGame.xxx`. In Russian
   mode it first saves the stock language files to
   `<game>/TransGame/CookedXenon/_lang_stock/`, applies the `ruplan`
   localization on top of `portplan` (subtitles, fonts, `Coalesced.RUS`,
   `Startup_RUS.xxx`, language selection) and saves the result to
   `_lang_rus/` (on NTFS — as hard links). In original mode the stock
   language files are left untouched.
6. Adds the PC settings screen labels to every stock language
   `Coalesced.*` (`int`, `DEU`, `FRA`, `ESN`, `ITA`), so the graphics menu
   works in all six languages. The Russian `Coalesced.RUS` already has them.
7. Computes the SHA1 of the installed `Coalesced.ini` and `Coalesced.int` and
   writes them to `<game>/dotm_runtime.ini`.
8. Copies `payload/port/*` to `<game>/Binaries/`. From the template it creates
   `Binaries/transformers_dotm.toml` replacing `{{GAME_ROOT}}` with the real
   path and setting the required `user_language` (12 for Russian, 1 for
   original).
9. Copies `SwitchLanguage.ps1` and `SwitchLanguage.cmd` to the game root —
   a language switcher without reinstalling.
10. Duplicates the videos: for each `X.bik` it creates `X_360.bik` and
    `X_360_INT.bik` — those are what the PC branch looks for.
11. Creates a desktop shortcut.
12. Runs `tools/check_ru.py` and writes the log `%TEMP%\DotmSetup.log`; the
    last line is `RESULT: OK` or `RESULT: FAIL`.

`default.xex` is **not modified** and is not copied from the payload. At
startup the port itself substitutes the `WIN` platform string and the
Coalesced SHA1 from `dotm_runtime.ini` into guest memory. The swap/present
patch is already compiled into the public port, so the player needs neither
`xextool` nor a patched xex.

The installation path can be anything: the TOML and `dotm_runtime.ini` are
generated for it.

### Automatic mode

```bat
7z x DOTM_Installer.exe -osetup
setup\DotmSetup.exe auto "<path to ISO>" "<path to installation folder>" ru
```

The last argument is `ru` or `original`; it defaults to `ru`. The window
language can be preselected with `--lang ru` or `--lang en`. Log:
`%TEMP%\DotmSetup.log`. Return code 0 means success.

### Switching the language

After installation the game root contains `SwitchLanguage.cmd` and
`SwitchLanguage.ps1`. The script changes `user_language` and `Language=` in
two blocks of `Coalesced.ini`, restores the required fonts/subtitles from
`_lang_stock` or `_lang_rus` and recalculates `dotm_runtime.ini`. Russian,
English, German, French, Spanish and Italian are supported; the PC settings
screen and 60 FPS cap from `portplan` keep working in every language.
Details: [LANGUAGE.en.md](LANGUAGE.en.md).

## 4. Manual installation without the launcher

If you do not want to run an unsigned SFX:

1. Unpack `DOTM_Installer.zip` with a regular ZIP archiver, then
   `DOTM_Installer.exe` with any 7-Zip.
2. Run the bundled builder with the same Python that is in the payload:

   ```bat
   cd setup
   payload\python\python.exe payload\tools\builder\build_game.py install ^
       --iso "<path to ISO>" ^
       --out "<path to installation folder>" ^
       --portplan payload\portplan ^
       --ruplan payload\ruplan ^
       --mode ru ^
       --port-dir payload\port ^
       --no-runtime --language 12
   ```

   For the original files: `--portplan payload\portplan --mode original
   --language 1` (without `--ruplan`). The port plan is applied in both
   modes, so the PC settings screen and 60 FPS cap work there too.

3. Verify the installation:

   ```bat
   payload\python\python.exe payload\tools\check_ru.py --game-root "<installation folder>"
   ```

`build_game.py` does everything the launcher does: extracts the ISO, applies
the port plan in both modes, layers the localization plan in Russian mode,
copies the port, writes `dotm_runtime.ini`, duplicates the videos and
verifies the result.

## 5. Building the plans and the installer

The port and localization plans are built from your ISO and a prepared
Russian overlay:

```bat
py -3 tools\builder\make_ruplan.py --iso "<path to ISO>" ^
    --overlay "<overlay>" --out payload_builder\ruplan ^
    --port-out payload_builder\portplan
```

The installer is built with one command from a finished port build:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

The script:

- rebuilds the launcher with `tools\installer\build_launcher.py` (the
  background is embedded as the `InstallBg` resource; `--skip-launcher`
  reuses the current exe);
- stages the payload: the port with runtime DLLs, `portplan`, `ruplan`, the
  builder modules, Python (`--no-python` — for a local test with the system
  Python) and the licenses;
- calls `tools\installer\make_setup.py`, which packs everything into 7z
  (`-mx=9 -ms=on`), checks the contents, attaches the `sfx_prefix.bin` SFX
  prefix and creates `DOTM_Installer.zip` (without recompression);
- checks that the payload has no game data and no local paths;
- writes `SHA256SUMS.txt`.

The default output is `dist_installer\DOTM_Installer.exe`,
`DOTM_Installer.zip` and `SHA256SUMS.txt`. 7-Zip (`7z.exe`) is required in
`PATH` or via `--sevenzip`.

The old delta pack and the `make_payload.py` + `make_setup.py` flow are kept
for compatibility with the old `DOTM_Setup.exe`; the current installer uses
`portplan` and `ruplan`.

## 6. Integrity

- The sizes and SHA256 of `DOTM_Installer.exe`/`.zip` are in
  `SHA256SUMS.txt` and in the release description.
- `check_ru.py` checks the presence of files, the language selected in the
  TOML and the matching `Startup_*.xxx`/`Coalesced.*`, `Language=` in two
  blocks of `Coalesced.ini`, the size and signature of the stock
  `default.xex`, and that the SHA1 in `dotm_runtime.ini` matches the
  installed `Coalesced.ini`/`.int`.
- The SHA256 values of the stock and target files are in
  [RU.en.md](RU.en.md#2-contents-of-the-port-and-localization-plans) and in
  `payload/portplan/manifest.json` / `payload/ruplan/manifest.json`.

If the hashes do not match, the file is corrupted or replaced. Reinstall the
game from the original ISO and the release installer. A local rebuild of the
setup from the same payload may differ by a few bytes because of 7-Zip
timestamps — in that case compare the file list and the hashes of the key
files rather than the exe or zip hash.

## 7. What not to publish in git

`payload`, `payload_builder`, `dist_installer`, `dist_builder`, `dist`,
`tools/builder/pack`, `portplan`, `ruplan`, `DOTM_Installer.exe` and
`DOTM_Installer.zip` are not committed: they contain derivatives of game
data. For GitHub use the release asset, not a commit. See
[LEGAL.en.md](LEGAL.en.md) and [RELEASE.en.md](../RELEASE.en.md).
