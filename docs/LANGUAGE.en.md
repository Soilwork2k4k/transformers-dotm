[Русская версия](LANGUAGE.md)

# Switching the game language

The installer sets Russian by default. The stock Xbox 360 languages also
remain in the game: English, Deutsch, Français, Español, Italiano. You can
switch the language without reinstalling — with the `SwitchLanguage.cmd`
script, which is located in the root of the installed game. The PC settings
screen and the 60 FPS cap are port patches (`portplan`) installed in both
installer modes, and the screen's labels are added to every stock language
`Coalesced.*`; therefore the graphics menu works the same in all six
languages.

## 1. What you need

- An installed game (after installing from `DOTM_Installer.zip`).
- Nothing else needs to be installed: the script uses PowerShell, which is
  included in Windows 10/11.
- If the game is installed in `Program Files` or another protected folder,
  run `SwitchLanguage.cmd` as administrator.

## 2. How to switch

1. Open the game folder (the one the installer pointed to).
2. Double-click `SwitchLanguage.cmd`.
3. Choose the language number and press Enter.
4. Start the game again.

You can also skip the menu by passing the language code:

```bat
SwitchLanguage.cmd rus
SwitchLanguage.cmd en
SwitchLanguage.cmd de
SwitchLanguage.cmd fr
SwitchLanguage.cmd es
SwitchLanguage.cmd it
```

Or directly through PowerShell:

```bat
powershell -NoProfile -ExecutionPolicy Bypass -File SwitchLanguage.ps1 -Language deu
```

### Supported languages

| Code | Aliases | Language | `user_language` | Files |
|---|---|---|---:|---|
| `rus` | `ru`, `рус` | Russian | 12 | `Startup_RUS.xxx`, `Coalesced.RUS` |
| `int` | `en`, `eng` | English | 1 | `Startup_int.xxx`, `Coalesced.int` |
| `deu` | `de` | Deutsch | 3 | `Startup_DEU.xxx`, `Coalesced.DEU` |
| `fra` | `fr`, `fre` | Français | 4 | `Startup_FRA.xxx`, `Coalesced.FRA` |
| `esn` | `es`, `spa` | Español | 5 | `Startup_ESN.xxx`, `Coalesced.ESN` |
| `ita` | `it` | Italiano | 6 | `Startup_ITA.xxx`, `Coalesced.ITA` |

## 3. What the script does

1. Checks that the installation has the required `Startup_*.xxx` and
   `Coalesced.*`.
2. When switching between Russian and the other languages, restores from
   the installer's backups:
   - `UI_TransEngineFonts_p.xxx` — font tables for the required code page;
   - for Russian and English — 93 modified `*_LOC_int.xxx` packages with
     subtitles (the other 8 packages in the installation are already
     stock).
3. Changes `user_language` in `Binaries/transformers_dotm.toml`.
4. Changes `Language=` in the two engine blocks of `Coalesced.ini`
   (`TransEngine.ini` and `Xe-TransEngine.ini`). The port settings from
   `portplan` (60 FPS, shadows, texture cache and pool size) stay in place.
5. Recalculates `dotm_runtime.ini` — the SHA1 of `Coalesced.ini` and
   `Coalesced.int`, which the port substitutes into memory at startup.
6. Leaves the backups `transformers_dotm.toml.bak` and
   `Coalesced.ini.bak`.

The language file backups are stored inside the installation:

```
TransGame\CookedXenon\_lang_stock\    stock files from your ISO
TransGame\CookedXenon\_lang_rus\      Russian files from the installer
```

On NTFS these are hard links, so at first they take almost no space. After
the first language switch the files become regular copies — about 130 MB in
total for both folders. On exFAT/FAT32 the installer makes the copies right
away. Do not delete these folders: without them, language switching will
not be able to restore the required files.

## 4. Limitations

The localization was made for Russian, so when switching to another
language some shared elements remain in Russian:

- individual labels in the menu graphics `UI_FrontEnd_m.xxx`;
- the loading screen font from `TransGame.xxx` (in the in-game subtitles
  and menus the correct font table is already used).

The PC settings screen is language-neutral: its labels (Display Mode, FPS
Limit, Texture Filtering, etc.) are taken from the selected language
`Coalesced` file, which receives them during installation. The 60 FPS cap
and the other `portplan` settings in `Coalesced.ini` are language-neutral
and are not changed by switching.

The interface text and subtitles in this case come from the selected
language: `Coalesced.<language>` and the `*_LOC_<language>.xxx` packages.
For English the stock `*_LOC_int.xxx` are restored, for Russian — the
Russian subtitles from the installer.

There is no Russian voice-over for the cutscenes: the `.bik` files only
contain English, French, Italian, German and Spanish voice tracks. In
Russian mode the port routes RUS to the English track, so the voice in the
cutscenes is English (as in the original game), while the music and effects
are unchanged. How this is done: [PATCHES.md](PATCHES.en.md), section 2.4.

Language switching does not affect achievements, saves or graphics
settings.

## 5. Manual switching

If the script is not available, the language can be changed manually. You
will need Python and the tools from the repository (they are not included
in the installation).

1. Make backups of `transformers_dotm.toml` and `Coalesced.ini`.
2. In `Binaries/transformers_dotm.toml` set the required `user_language`
   from the table above.
3. Unpack `Coalesced.ini`:

   ```bat
   py -3 tools\ru\coalx.py decrypt Coalesced.ini Coalesced.ini.txt
   ```

4. Replace `Language=rus` with the required code (`int`, `deu`, `fra`,
   `esn`, `ita`, `rus`) in **two** places and pack it back:

   ```bat
   py -3 tools\ru\coalx.py encrypt Coalesced.ini.txt Coalesced.ini
   ```

5. For a non-Russian language, replace `UI_TransEngineFonts_p.xxx` and
   `Startup_int.xxx` with the files from
   `TransGame\CookedXenon\_lang_stock\`; for English, also all
   `*_LOC_int.xxx` from the same folder. To return to Russian, take the
   files from `_lang_rus`.
6. Recalculate the digests:

   ```bat
   py -3 tools\update_runtime_hashes.py --game-root "<game folder>"
   ```

7. Check the installation:

   ```bat
   py -3 tools\check_ru.py --game-root "<game folder>"
   ```

## 6. If something went wrong

| Symptom | Solution |
|---|---|
| "Backup folder not found" | reinstall the game: the `_lang_stock`/`_lang_rus` folders are created by the installer |
| "No access to the game folder" | run `SwitchLanguage.cmd` as administrator or reinstall the game into a user folder |
| Dirty Disc after switching the language | run the script again or `update_runtime_hashes.py`; do not edit `Coalesced.ini` without recalculating |
| Squares or Cyrillic instead of ä/é/ñ | `UI_TransEngineFonts_p.xxx` was not restored; return it from `_lang_stock` or reinstall the game |
| The language did not change | close the game completely and start it again; check `user_language` in the TOML and `Language=` in `Coalesced.ini` |
