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

## 2. Contents of the Russian files

The installer contains 103 Russian files (100 modified/new and 3 unchanged
stock files added for the overlay to be complete):

| Group | Count | What it is |
|---|---:|---|
| `Coalesced.ini` | 1 | language, graphics, aiming, `[GFxUI.GamepadMouse]` |
| `Coalesced.RUS` | 1 | UI and subtitle translation |
| `Coalesced.int` | 1 | the installer adds the PC strings of the graphics screen |
| `Startup_int.xxx` | 1 | fonts with Cyrillic |
| `Startup_RUS.xxx` | 1 | Russian startup package |
| `TransGame.xxx` | 1 | aiming CDO, loading font |
| `UI_FrontEnd_m.xxx` | 1 | Russian settings, PC menu branch, logo |
| `UI_TransEngineFonts_p.xxx` | 1 | Marker/Subtitle font remap |
| `EngineFonts.xxx`, `UI_GFxFonts_p.xxx` | 2 | stock, not modified |
| `*_LOC_int.xxx` | 93 | translated subtitles (8 more unchanged) |

Key hashes (MD5 / SHA1 / size):

`default.xex` is not part of this list: the installer leaves the stock
encrypted file in place (26 591 232 bytes, MD5
`edb34f6447e533b8e9ce405e4907c625`).

After installation `Coalesced.int` is no longer stock: the installer adds the
PC strings of the graphics screen to it (`DisplayModeButton` etc.). The
resulting file is 262 212 bytes, MD5 `4f278da80155403d11a3fa623c425e71`, SHA1
`9ba84f862142dc6486151a9d2e22484df463705b`; it is exactly this SHA1 that lands
in `dotm_runtime.ini`.

The table below shows the hashes of the files in the installed game.

| File | MD5 | SHA1 | Size |
|---|---|---|---|
| `Coalesced.ini` | `d76648f1115a7ef4d555676a0ac0eb7a` | `87b3db0c6ce68955648529930c019f6311a68e12` | 281 625 |
| `Coalesced.int` | `4f278da80155403d11a3fa623c425e71` | `9ba84f862142dc6486151a9d2e22484df463705b` | 262 212 |
| `Coalesced.RUS` | `54499cc4e1df88b347646e9103ff981c` | `79b1b9d8712967576ba925c92369cbe1f7bc153b` | 265 787 |
| `Startup_int.xxx` | `da098706f8237744758d0e60a06ba265` | `d00becb576ff38c9a19335c97fef8616b90a0fab` | 8 295 533 |
| `Startup_RUS.xxx` | `a9659a39841a6a987e3b6fbc7131047e` | `e0ac9ea6e305ab248ffd9181568b767f8285e6f9` | 8 224 538 |
| `TransGame.xxx` | `b817250c88e0c093ef93d8deebc2124b` | `34fff7c38c828ba563fb9c036dfe735c22f245bb` | 13 412 280 |
| `UI_FrontEnd_m.xxx` | `cd2b1304edea2d7aa83c38b7ad53e5b0` | `b47bba50f9f6a59291266d0cec13d98fd91f604e` | 9 821 698 |
| `UI_TransEngineFonts_p.xxx` | `179ea2915d105b812f7cefd0e9af0fc3` | `7a8f98e1e315fcf52e71bc9e3db8c2bf8a7f4771` | 32 768 |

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

In this project `Coalesced.int` stays stock English: the Russian text lives in
`Coalesced.RUS`. If you only edit `Coalesced.ini`, do not touch the files in
`TransGame\Localization\Cooked\Xenon` — they are not related to the ini. If
you do edit `.int`, it is safer to change values of **the same length** as in
the original file. The Coalesced format allows a different length, but for
`.int` this is an unnecessary risk, and after any edit the digest in
`dotm_runtime.ini` still has to be recomputed, otherwise you get Dirty Disc.

## 4. Coalesced.ini: exact changes

File: `TransGame/Config/Xenon/Cooked/Coalesced.ini`. 21 values changed and 4
lines added. The blocks are the internal `.ini` files.

### 4.1. Language and graphics

`TransEngine.ini` (block 11) and `Xe-TransEngine.ini` (block 23):

| Key | Before | After |
|---|---|---|
| `Language` | `int` | `rus` |
| `MaxSmoothedFrameRate` | `30` | `60` |
| `PoolSize` | `200` / `160` | `256` |
| `MinShadowResolution` | `32` | `64` |
| `MaxShadowResolution` | `800` | `1024` |
| `MaxWholeSceneDominantShadowResolution` | `1024` | `1344` |
| `ShadowTexelsPerPixel` | `1.500000` | `2.000000` |
| `UserMaxTextureSize` (only `Xe-TransEngine.ini`) | `2048` | `4096` |

### 4.2. Aiming and reticle “stickiness”

`Xe-TransGame.ini` (block 25):

| Section / key | Before | After |
|---|---|---|
| `[TransGame.TnPlayerTargeting] JumpExpansionFactor` | `2.0` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] MovingStickyFactor` | `0.9` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] BothMovingStickyFactor` | `0.9` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] JumpStickyFactor` | `1.5` | `1.0` |
| `[TransGame.TnTargetCirclePositionAdjuster] MaxStrafeSticky` | `0.99` | `0.00` |
| `[TransGame.TnFineAimManager] _TargetSnapTimeout` | `1.0` | `0.0` |

Some of these values are duplicated in the CDO inside `TransGame.xxx` (see
section 7): the engine uses the CDO by default and the ini for specific modes,
so the edits are needed in both places.

### 4.3. Mouse in menus

Four lines are added at the end of `Xe-TransInput.ini` (block 27):

```ini

[GFxUI.GamepadMouse]
X=XboxTypeS_RightX
Y=XboxTypeS_RightY
```

This binds the mouse axes to the right stick in the Scaleform menus.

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
table above.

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

### 7.3. TransGame.xxx — loading font and aiming CDO

1. `MarkerFont` (the loading screen font): the same remap table of 371 entries
   as above. The table offset is computed by the UFont parser, after which the
   package is rebuilt.
2. CDO `Default__TnPlayerTargeting`:

   | Offset | Before | After | Field |
   |---|---|---|---|
   | `0x6F29DE` | `00 00 00 01` | `00 00 00 00` | `bEnableStrafeStickiness` |
   | `0x6F29FA` | `00 00 00 01` | `00 00 00 00` | `bEnablePanStickiness` |
   | `0x6F2A16` | `40 00 00 00` (2.0) | `3F 80 00 00` (1.0) | `JumpExpansionFactor` |

   Rebuild: the logical range `0x6F29A6..0x6F2A34`.

3. CDO `TnPanStickyAdjuster` and `TnTargetCirclePositionAdjuster`:

   | Offset | Before | After | Field |
   |---|---|---|---|
   | `0x69819F` | 0.9 | 1.0 | `MovingStickyFactor` |
   | `0x6981BB` | 0.9 | 1.0 | `BothMovingStickyFactor` |
   | `0x6981D7` | 1.5 | 1.0 | `JumpStickyFactor` |
   | `0x6EF3CD` | 0.1 | 0.0 | `JumpStrafeStickyFactor` |
   | `0x6EF449` | 0.99 | 0.0 | `MaxStrafeSticky` |
   | `0x6EF481` | 1.0 | 0.0 | `BothMovingStrafeStickyFactor` |
   | `0x6EF4B9` | 0.05 | 0.0 | `ZeroDistanceStrafePitchFactor` |
   | `0x6EF529` | 1.0 | 0.0 | `FullStrafeArea` |

   Rebuild: `0x698170..0x6EF540`.

### 7.4. UI_FrontEnd_m.xxx — menu and logo

Three edits in the logical image:

1. `SettingsMenu.gfx` is replaced with the Russian version. The slot starts at
   offset `0x44FA27`; the new GFX is shorter than or equal to the original and
   is zero-padded to the original length so that the rest of the data does not
   move.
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
3. The SHA1 of `Coalesced.int` in `dotm_runtime.ini` — the file is modified by
   the installer (the graphics PC strings are added), so the digest is
   different too (`9ba84f862142dc6486151a9d2e22484df463705b`).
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
matches `Coalesced.ini`/`.int`. Optionally you can compare the hashes from the
table above.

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
