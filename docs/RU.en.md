[Русская версия](RU.md)

# Russian localization: how it was made

An official Russian edition of Transformers: Dark of the Moon does not exist.
All the localization in this project was created from scratch:
`Coalesced.RUS` was translated (menus, HUD, challenges, achievements,
descriptions; on disk next to the stock `Coalesced.int`), the subtitles of 93
modified `*_LOC_int.xxx` packages were translated (all 101 were checked), the
fonts were redrawn, the `SettingsMenu` settings screen was translated, and a
Russian startup package `Startup_RUS.xxx` was added.

The ready-made files are part of the `DOTM_Installer.zip` installer
(containing `DOTM_Installer.exe` and the `ruplan` localization plan, Releases
section). They are not in the git repository: they
are derived from game data. This document describes exactly what was changed
and with which tools, so that the changes can be understood, verified and
reproduced.

## 1. How the game selects the language

Four conditions are required at the same time:

1. `user_language = 12` in `Binaries/transformers_dotm.toml`.
2. `TransGame/CookedXenon/Startup_RUS.xxx` — without it, language selection 12
   falls back DEU → ESN → INT.
3. `Language=rus` in the two engine blocks of `Coalesced.ini` (see below).
4. `TransGame/Localization/Cooked/Xenon/Coalesced.RUS` — the Russian text.

`Coalesced.RUS` is not part of the SHA1 check. Only `Coalesced.ini` and
`Coalesced.int` have digests; they live in `dotm_runtime.ini`, and the port
injects them into memory at startup. `default.xex` is not modified by this.

If the player wants to play in another language, reinstalling is not
necessary: `SwitchLanguage.cmd` sits in the game root. It changes
`user_language` and both `Language=` lines, restores the required fonts and
subtitles from the installer's backups and recomputes `dotm_runtime.ini`. See
[LANGUAGE.md](LANGUAGE.en.md).

## 2. Contents of the port and localization plans

The ready-made data is part of the `DOTM_Installer.zip` installer
(containing `DOTM_Installer.exe`, the `portplan` and `ruplan` plans, Releases
section). It is not in the git repository: it is derived from game data.
Neither plan contains full game files — only compact edits and SHA256 values
of the stock and target files; at install time they are applied to the files
from **your** ISO.

| Plan | Files | What it changes | When it is applied |
|---|---|---|---|
| `portplan` | `Coalesced.ini`, `UI_FrontEnd_m.xxx`, `TransGame.xxx` | 60 FPS and PC graphics settings, the PC menu branch and settings screen, HUD key labels | in both modes, before `ruplan` |
| `ruplan` | `Coalesced.ini`, `Startup_int.xxx`, `Startup_RUS.xxx`, `UI_TransEngineFonts_p.xxx`, `TransGame.xxx`, `Coalesced.RUS`, 93 `*_LOC_int.xxx` packages | `rus` language, Cyrillic fonts, Marker/Subtitle font remap, Russian text and subtitles | Russian mode only, on top of `portplan` |

In addition, in both modes the installer adds the graphics-screen labels
(`DisplayModeButton` etc.) to every stock `Coalesced.*` (`int`, `DEU`, `FRA`,
`ESN`, `ITA`), so the graphics screen works in all six languages. The
Russian `Coalesced.RUS` already has these strings.

`default.xex` is not part of the plans: the installer leaves the stock
encrypted file in place (26 591 232 bytes, MD5
`edb34f6447e533b8e9ce405e4907c625`), and the port applies the
`Coalesced.ini`/`Coalesced.int` digests from `dotm_runtime.ini` in memory at
startup.

Exact SHA256 values of the stock and target files for a specific build are in
`payload/portplan/manifest.json`, `payload/ruplan/manifest.json` and
`SHA256SUMS.txt` next to the installer.

## 3. Coalesced: format and tool

`Coalesced.ini`, `Coalesced.int` and `Coalesced.RUS` are not text but a
big-endian list of blocks:

- `u32` block count;
- for each block a `u32` size, `size` bytes of data, `NUL`;
- the data is XORed with the key
  `as;dwepo2345098]qw]{}p2039458pseasdfzcvvp;aseiurwefsdcfszdcvn`;
- after decryption you get `..BE` + blocks separated by `ENDBLOCK`;
- an empty block is `EMPTYBLOCK`.

`Coalesced.ini` has 30 blocks, `Coalesced.int`/`.RUS` have 58. Inside
`Coalesced.ini` lines end with `CRLF`, inside `Coalesced.int`/`.RUS` with
`LF`. This matters: do not change line endings without need.

Tool: `tools/ru/coalx.py`.

```bat
py -3 tools\ru\coalx.py decrypt Coalesced.int Coalesced.int.txt
py -3 tools\ru\coalx.py encrypt Coalesced.int.txt Coalesced.RUS
py -3 tools\ru\coalx.py roundtrip Coalesced.RUS
```

`roundtrip` must print `roundtrip identical: True`. Always make a backup.

### 3.1. Procedure for editing `Coalesced.ini` and `Coalesced.int`

1. Make a backup copy of the file.
2. Unpack it to text:

   ```bat
   py -3 tools\ru\coalx.py decrypt Coalesced.ini Coalesced.ini.txt
   py -3 tools\ru\coalx.py decrypt Coalesced.int Coalesced.int.txt
   ```

3. Edit the `.txt` with any editor that supports cp1251. In `Coalesced.ini`
   keep `CRLF`, in `Coalesced.int` keep `LF`; do not change sections and keys
   without need.
4. Pack it back and replace the original file:

   ```bat
   py -3 tools\ru\coalx.py encrypt Coalesced.ini.txt Coalesced.ini
   py -3 tools\ru\coalx.py encrypt Coalesced.int.txt Coalesced.int
   ```

5. Recompute `dotm_runtime.ini` (it updates the digests of both files):

   ```bat
   py -3 tools\update_runtime_hashes.py --game-root "<game folder>"
   ```

6. Verify the installation with `check_ru.py` (see section 9).

In Russian mode `ruplan` does not change the text of `Coalesced.int`: the
Russian text lives in `Coalesced.RUS`. But in both modes the installer adds
the PC graphics-screen labels to `Coalesced.int` (and the other stock
`Coalesced.*`), so after installation it is no longer fully stock. If you
only edit `Coalesced.ini`, do not touch the files in
`TransGame\Localization\Cooked\Xenon` — they are not related to the ini. If
you do edit `.int`, it is safer to change values of **the same length** as in
the original file. The Coalesced format allows a different length, but for
`.int` this is an unnecessary risk, and after any edit the digest in
`dotm_runtime.ini` still has to be recomputed, otherwise you get Dirty Disc.

## 4. Coalesced.ini: exact changes

File: `TransGame/Config/Xenon/Cooked/Coalesced.ini`. The changes are split
between two plans: `portplan` (9 edits, applied in both modes) and `ruplan`
(2 edits, Russian mode only). The blocks are the internal `.ini` files.

### 4.1. Graphics and 60 FPS (`portplan`)

`TransEngine.ini` (block 11) and `Xe-TransEngine.ini` (block 23):

| Key | Before | After |
|---|---|---|
| `MaxSmoothedFrameRate` | `30` | `60` |
| `PoolSize` | `200` / `160` | `256` |
| `MinShadowResolution` | `32` | `64` |
| `MaxShadowResolution` | `800` | `1024` |
| `MaxWholeSceneDominantShadowResolution` | `1024` | `1344` |
| `ShadowTexelsPerPixel` | `1.500000` | `2.000000` |
| `UserMaxTextureSize` (only `Xe-TransEngine.ini`) | `2048` | `4096` |

### 4.2. Language (`ruplan`)

In both blocks (`TransEngine.ini`, `Xe-TransEngine.ini`) the line
`Language=int` is changed to `Language=rus`. After installation
`SwitchLanguage.cmd` changes it; the settings from 4.1 are preserved when
switching languages.

### 4.3. Mouse binding in menus

The PC menu branch uses the `[GFxUI.GamepadMouse]` block in
`Xe-TransInput.ini` (block 27). This is part of the PC menu, not the Russian
translation.

### 4.4. SHA1 after editing

After any change to `Coalesced.ini`, recompute `dotm_runtime.ini`:

```bat
py -3 tools\update_runtime_hashes.py --game-root "<game folder>"
```

The `Coalesced.int` digest stays the same if `.int` itself was not modified
(in this project it is stock). Otherwise the game shows Dirty Disc after about
half a second. The xex is not edited: the port applies the digests in memory.

## 5. Coalesced.RUS: how the translation was made

1. The stock `Coalesced.int` (58 blocks) was taken as the base. Keys, sections
   and block order were preserved.
2. The values were translated into Russian and encoded in **cp1251**. String
   lengths may change: the Coalesced format allows this (unlike strings inside
   `.xxx` packages, where the length has to be fixed separately).
3. The PC key labels were additionally translated: `ПРОБЕЛ`, `Мышь`,
   `Колесо прокрутки`, `ЛКМ`/`ПКМ`, `Esc` and so on, as well as HUD hints
   (for example, «нажмите G»).
4. The logical size grew from 261 841 to 265 964 bytes; on disk
   `Coalesced.RUS` occupies 265 787 bytes.
5. The file was built with `coalx.py encrypt` and placed next to
   `Coalesced.int` under the name `Coalesced.RUS` (case matters).

About 1500 keys were translated. Main sections: `Tutorials`, `Errors`,
`ContextualCommands`, `Objects`, `Subtitles`, `Objectives`,
`MessagePrompts`, `TnPlayerInput`, `TnOnlineGameSettings*`, the names of
challenges, weapons, abilities and characters.

### The uppercase «Я»

In cp1251 the lowercase `я` is `0xFF`, while the built-in upper-case mapping
gives `0x9F`, for which the font has no glyph. Therefore in strings where the
engine applies uppercase, a capital `Я` (`0xDF`) is written in advance: for
example, `МиссиЯ`, `ТекущаЯ задача`. The finished `Coalesced.RUS` has 76 such
places. This is not a typo but a workaround for a font quirk. The edit must be
of the same length, otherwise the offsets will shift.

## 6. Startup_RUS.xxx and the logo

`Startup_RUS.xxx` is a copy of `Startup_int.xxx` (already with Cyrillic fonts)
plus two 2-byte edits in the logical image:

| Offset | Before | After | Why |
|---|---|---|---|
| `0x564837` | `NA\0` | `ZZ\0` | remove the branch with the non-existent logo |
| `0x586A75` | `NA\0` | `ZZ\0` | the same for the second loading screen |

In the GFx code the region is compared against the `NA` literal; the `NA`
branch references the typo `TransformersTF3LogoTM_INT`, which does not exist.
The code `ZZ` is not used by any language and diverts execution to the branch
with the existing `TransformersTF3Logo_INT`. The string size does not change.

Without `Startup_RUS.xxx` the game falls back to DEU/ESN/INT, so the file is
mandatory.

## 7. Fonts and `.xxx` packages

`.xxx` files are UE3 Xenon packages: header, chunk table, LZO blocks. The
edits are made in the unpacked logical image, and then only the affected
chunks are rebuilt. Tools: `tools/ru/pkg.py` (pure Python, no external
minilzo) and `tools/ru/lzo1x.py`.

```bat
py -3 tools\ru\pkg.py check Startup_int.xxx
py -3 tools\ru\pkg.py dump  Startup_int.xxx Startup_int.logical
py -3 tools\ru\pkg.py build Startup_int.xxx Startup_int.logical Startup_int.new.xxx 0 999999999
```

`build` verifies that the new package decompresses to exactly the edited
image.

### 7.1. Startup_int.xxx — fonts with Cyrillic

Inside is the Scaleform library `Fonts_EFIGS.gfx`. Cyrillic glyphs (codes
283–348) and a remap table of 371 entries have been added to it; the font is
`Distilla Cyrillic Regular`. The resulting `Startup_int.xxx` was rebuilt over
the affected chunks. The ready file is part of the release; the hash is in the
the plan manifest.

### 7.2. UI_TransEngineFonts_p.xxx — Marker/Subtitle remap

The file is uncompressed (32 768 bytes), so the edits are made directly at the
offsets. Two tables of 371 `u16` pairs:

- `MarkerFont` — at offset `0x277B` (count), pairs from `0x277F`;
- `SubtitleFont` — at offset `0x4F4B` (count), pairs from `0x4F4F`.

In each pair the second `u16` is replaced with the index of the Cyrillic glyph:

| cp1251 byte | Glyph |
|---|---|
| `0xA8` | 283 (`Ё`) |
| `0xB8` | 348 (`ё`) |
| `0xC0..0xDF` | 284 + (b − 0xC0) (`А..Я`) |
| `0xE0..0xFF` | 316 + (b − 0xE0) (`а..я`) |

### 7.3. TransGame.xxx — HUD labels and loading font

The file is split between the plans:

- `portplan` — 4 point edits of HUD key labels (2 bytes each) in the logical
  image; the package is rebuilt over the affected chunks (`partial_blocks`);
- `ruplan` — 316 `MarkerFont` edits (the same 371-entry remap with glyph
  indices 283–348) in the ranges `0x3C0000..0x3D0000` and
  `0x7C0000..0x7D0000`. The table offset is located by the UFont parser.

`ruplan` expects `portplan` to be applied first and validates its SHA256
result. The aiming CDO edits from earlier builds are not part of the current
plans.

### 7.4. UI_FrontEnd_m.xxx — PC menu and settings screen (`portplan`)

The whole file belongs to `portplan`, so it is applied in both modes and works
in all languages. The main logical-image edits:

1. `SettingsMenu.gfx` — the language-neutral PC settings screen (slot at
   offset `0x44FA27`; the new GFX is no longer than the original and is
   zero-padded). The screen labels come from the selected language
   `Coalesced.*`.
2. In the constant pool `FrontEnd_GFX.gfx` (the pool at offset `0x17D74`
   inside the SWF) the string `mc_menuMain360` is replaced with
   `mc_menuMainPC` — the PC menu branch is enabled. The string length is the
   same.
3. The `NA` literal at offset `0x4018A5` is replaced with `ZZ` — so that the
   menu has a logo (the same reason as in `Startup_RUS.xxx`).

The affected chunks were rebuilt and verified by decompression.

### 7.5. 93 `*_LOC_int.xxx` packages — subtitles

The subtitles live in the `SoundNodeWaveEx` exports: `ArrayProperty Subtitles`
made of `SubtitleCue { FString Text; float Time; }` structures. When a string
length changes, you need to update:

- the length of the `FString` and the size of the `StrProperty` tag;
- the size of the `ArrayProperty`;
- the `SerialSize`/`SerialOffset` of all subsequent exports;
- the LZO chunk table.

This is done by `tools/ru/subsrewrite.py`:

```bat
py -3 tools\ru\subsrewrite.py L1_SAmerica_Base_m_LOC_int.xxx ^
    L1_SAmerica_Base_m_LOC_int.ru.xxx ru.tsv
```

The TSV is UTF-8, one pair per line: `original<TAB>translation`. The
translation is encoded in cp1251, and only exact matches are applied. The
script itself verifies that the new package decompresses to the expected
image. All 101 packages were checked, 93 contained strings to translate, and 8
remained identical to the stock ones. The sizes of the modified files may
differ from the stock ones, which is why the release ships the ready result
rather than a binary patch.

### 7.6. Repacking limitation

On this title only chunk 33 and chunks 5–7 were safely recompressed; chunks
8–32 caused a crash at startup when fully repacked. That is why you must not
“repack the whole package just in case”: rebuild only the range you actually
edited, and verify decompression. The release files are already built with
this limitation in mind.

## 8. Edits without which Russian does not work

The detailed offsets are in [PATCHES.md](PATCHES.en.md). For Russian, the
following matter:

1. The `WIN` platform string (`0x3CD3F8`) — the port injects it into memory.
   The swap patch (`0x50E0F4`) is already compiled into the public port.
2. The SHA1 of `Coalesced.ini` in `dotm_runtime.ini` — mandatory, because the
   ini contains `Language=rus`.
3. The SHA1 of `Coalesced.int` in `dotm_runtime.ini` — the installer changes
   it (PC graphics strings are added to it and the other stock
   `Coalesced.*`), so the digest is recomputed in both modes.
4. `Coalesced.RUS` is not part of the SHA1 check.

The installer **does not modify** `default.xex`: the game keeps the stock
encrypted file (26 591 232 bytes, MD5
`edb34f6447e533b8e9ce405e4907c625`). The player does not need `xextool` or a
patched xex. The patched decrypted image is needed only by the port builder
before codegen; see [BUILD.md](BUILD.en.md).

## 9. Verification

```bat
py -3 tools\check_ru.py --game-root "<game folder>"
```

The script checks that the files are present, `user_language=12`, the size and
signature of the stock `default.xex`, and that the SHA1 in `dotm_runtime.ini`
matches `Coalesced.ini`/`.int`. Optionally you can verify SHA256 values from
the plan `manifest.json` files and `SHA256SUMS.txt`.

## 10. Common mistakes

| Symptom | Cause | What to do |
|---|---|---|
| Dirty Disc after ~0.5 s | the SHA1 in `dotm_runtime.ini` does not match the file | recompute with `update_runtime_hashes.py` |
| UI is English | no `Startup_RUS.xxx`, no `Coalesced.RUS`, or `user_language` is not 12 | check all four conditions |
| Text appears but shows boxes | no Cyrillic glyphs | restore `Startup_int.xxx`, `TransGame.xxx`, `UI_TransEngineFonts_p.xxx` from the release |
| The uppercase «Я» disappears | cp1251 upper-case | write `0xDF` in the original string (same length) |
| The game crashes after repacking `.xxx` | “bad” chunks were recompressed | do not repack 8–32; restore the original package |
| Russian works but there is no logo | `NA` was not replaced with `ZZ` | check `Startup_RUS.xxx` and `UI_FrontEnd_m.xxx` |
| Menu without mouse | no `[GFxUI.GamepadMouse]` | add the block to `Xe-TransInput.ini` |

## 11. Legal notice

The localization and the modified `.xxx` files are derived from game data.
They are distributed only together with the installer in the Releases section
and only to owners of a legitimate copy of the game. More details:
[LEGAL.md](LEGAL.en.md).
