[Русская версия](PAYLOAD.md)

# Payload, installer and release contents

## 1. What the player downloads

The **Releases** section contains `DOTM_Setup.zip`; inside it is a single
file, `DOTM_Setup.exe`. It is a self-extracting 7-Zip SFX archive with the
internal launcher `DotmSetup.exe` and a `payload` folder. The ZIP is the
standard release wrapper; the exe inside it is not compressed again.

| Parameter | Value |
|---|---|
| In the ZIP | `DOTM_Setup.exe` (a single file) |
| Inside the exe | `DotmSetup.exe` + `payload/` (about 750 files) |
| Payload unpacked | about 200 MB |
| Game data | no `default.xex`, no full `*.xxx`, only delta patches |

Exact sizes and SHA256 values are given in the release description. The
published `DOTM_Setup.zip`: 91 908 472 bytes (87.7 MB), SHA256
`ff7268fb6c2eadab1cda2fc65ec2cfa58ebadbc6bfe7f0c0f873416f02f798c9`.
The enclosed `DOTM_Setup.exe`: 91 908 310 bytes (87.7 MB), SHA256
`2bdcb8c3f1b8b74e53b9504d23357ea65804fd00d66b94e4efbfd6d7bf2f499f`.
Verification:

```bat
certutil -hashfile DOTM_Setup.zip SHA256
7z l DOTM_Setup.zip
7z x DOTM_Setup.zip -osetup
certutil -hashfile setup\DOTM_Setup.exe SHA256
7z l setup\DOTM_Setup.exe
7z t setup\DOTM_Setup.exe
```

The internal `DotmSetup.exe` contains no game data. The SFX file holds a
`payload` with the recompiled port, the delta pack and the Russian edits.
These are derivatives of game data; see [LEGAL.en.md](LEGAL.en.md). The
installer is not signed, so SmartScreen may warn you.

## 2. Payload contents

| Folder | Contents |
|---|---|
| `payload/python/` | a compact Python 3.14: interpreter, DLLs and the standard library |
| `payload/tools/` | `builder/build_game.py`, `builder/delta.py`, `builder/port_files.py`, `builder/toolchain.py`, `check_ru.py`, `update_runtime_hashes.py`, `switch_language.ps1`, `ru/coalx.py`, `xdvdfs.py` |
| `payload/port/` | `transformers_dotm.exe`, `rex*.dll`, SDL3/Tracy, the MSVC runtime, `transformers_dotm.toml`; `dotm.ico` if present in the build (otherwise it is taken from `assets/`). There is no `texture_quality.cfg` in the payload — the port itself creates it on the first texture quality change |
| `payload/pack/` | `manifest.json` and 100 delta patches |
| `payload/examples/` | the `transformers_dotm.toml` template |
| `payload/assets/` | a README and an optional icon |

`payload/pack` contains no full game files. Each patch is the delta between a
stock file from your ISO and the Russian version; new files
(`Startup_RUS.xxx`, `Coalesced.RUS`) are stored in the patch as compressed
literals. That is why the setup cannot be used without your ISO.

## 3. What the installer does

1. Checks that the installation folder is empty or does not exist.
2. Reads the ISO through XDVDFS, finds the XGD partition and the root
   directory.
3. Extracts the game files (about 2331 files), skipping `$SystemUpdate`.
   `default.xex` stays exactly as it was in the ISO.
4. Saves the stock fonts and 93 modified subtitle packages to
   `<game>/TransGame/CookedXenon/_lang_stock/`.
5. Applies `payload/pack` to `<game>/TransGame`: the Russian `Coalesced.ini`,
   `Coalesced.RUS`, `Startup_RUS.xxx`, fonts and 93 subtitle packages.
6. Saves the Russian versions of the same files to `_lang_rus/` (on NTFS — as
   hard links).
7. Computes the SHA1 of the installed `Coalesced.ini` and `Coalesced.int` and
   writes them to `<game>/dotm_runtime.ini`.
8. Copies `payload/port/*` to `<game>/Binaries/`. From the template it creates
   `Binaries/transformers_dotm.toml` replacing `{{GAME_ROOT}}` with the real
   path and `user_language = 12`.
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
7z x DOTM_Setup.exe -osetup
setup\DotmSetup.exe auto "<path to ISO>" "<path to installation folder>"
```

Log: `%TEMP%\DotmSetup.log`. Return code 0 means success.

### Switching the language

After installation the game root contains `SwitchLanguage.cmd` and
`SwitchLanguage.ps1`. The script changes `user_language` and `Language=` in
two blocks of `Coalesced.ini`, restores the required fonts/subtitles from
`_lang_stock` or `_lang_rus` and recalculates `dotm_runtime.ini`. Russian,
English, German, French, Spanish and Italian are supported.
Details: [LANGUAGE.en.md](LANGUAGE.en.md).

## 4. Manual installation without the launcher

If you do not want to run an unsigned SFX:

1. Unpack `DOTM_Setup.zip` with a regular ZIP archiver, then
   `DOTM_Setup.exe` with any 7-Zip.
2. Run the bundled builder with the same Python that is in the payload:

   ```bat
   cd setup
   payload\python\python.exe payload\tools\builder\build_game.py install ^
       --iso "<path to ISO>" ^
       --out "<path to installation folder>" ^
       --pack payload\pack ^
       --port-dir payload\port ^
       --no-runtime --language 12
   ```

3. Verify the installation:

   ```bat
   payload\python\python.exe payload\tools\check_ru.py --game-root "<installation folder>"
   ```

`build_game.py` does everything the launcher does: extracts the ISO, applies
the delta pack, copies the port, writes `dotm_runtime.ini`, duplicates the
videos and verifies the result.

## 5. Building the payload from sources

`payload` is built from a finished port build and an already created delta
pack:

```bat
py -3 tools\make_payload.py ^
    --port-dir "out\build\win-amd64\Release" ^
    --pack tools\builder\pack ^
    --out payload
```

The script:

- copies the exe, the DLLs and `dotm.ico` if they are present in the port
  build (the icon is taken from the port, then from `assets/dotm.ico`);
- adds the Visual C++ Runtime DLLs (auto-detected in Visual Studio, or via
  `--runtime-dir`, or `--no-runtime`);
- creates `payload/port/transformers_dotm.toml` from
  `examples/transformers_dotm.toml` with `{{GAME_ROOT}}` and
  `user_language = 12`;
- copies the builder and check scripts;
- copies the compact Python (`--no-python` — for a local test with the system
  Python);
- copies the delta pack without `__pycache__`;
- does **not copy** `default.xex`, the ISO or full game files.

The delta pack is created separately from your ISO and a prepared Russian
overlay:

```bat
py -3 tools\builder\make_pack.py --iso "<path to ISO>" --target-root "<overlay>" ^
    --out tools\builder\pack
```

## 6. Building the installer

First compile the launcher (.NET Framework 4.x is required, it is present in
Windows 10/11):

```bat
py -3 tools\installer\build_launcher.py
```

Then build the SFX:

```bat
py -3 tools\installer\make_setup.py --payload payload --out dist\DOTM_Setup.exe
```

The script:

1. copies `DotmSetup.exe` and `payload` to a temporary folder;
2. packs them into 7z (`-mx=9 -ms=on`, BCJ2);
3. checks for the presence of `payload/port/transformers_dotm.exe`,
   `payload/pack/manifest.json`, `payload/python/python.exe`,
   `payload/tools/builder/build_game.py` and the absence of
   `payload/xex/default.xex`;
4. attaches the `sfx_prefix.bin` SFX prefix;
5. verifies the finished exe with `7z t`;
6. creates `DOTM_Setup.zip` next to it with a single `DOTM_Setup.exe` (without
   recompression, `-mx=0`) and verifies its contents with `7z l`.

7-Zip (`7z.exe`) is required in `PATH` or via `--sevenzip`. The `--no-zip`
flag disables the ZIP, `--zip-out` sets a different name.

## 7. Integrity

- The SHA256 of `DOTM_Setup.zip` and of the enclosed `DOTM_Setup.exe` are in
  the release description.
- `check_ru.py` checks the presence of files, the language selected in the
  TOML and the matching `Startup_*.xxx`/`Coalesced.*`, `Language=` in two
  blocks of `Coalesced.ini`, the size and signature of the stock
  `default.xex`, and that the SHA1 in `dotm_runtime.ini` matches the
  installed `Coalesced.ini`/`.int`.
- The key hashes of the Russian files are in
  [RU.en.md](RU.en.md#2-contents-of-the-russian-files).

If the hashes do not match, the file is corrupted or replaced. Reinstall the
game from the original ISO and the release installer. A local rebuild of the
setup from the same payload may differ by a few bytes because of 7-Zip
timestamps — in that case compare the file list and the hashes of the key
files rather than the exe or zip hash.

## 8. What not to publish in git

`payload`, `tools/builder/pack`, `RU_Pack`, `dist`, `DOTM_Setup.exe` and
`DOTM_Setup.zip` are not committed: they contain derivatives of game data.
For GitHub use the release asset, not a commit. See [LEGAL.en.md](LEGAL.en.md)
and [RELEASE.en.md](../RELEASE.en.md).
