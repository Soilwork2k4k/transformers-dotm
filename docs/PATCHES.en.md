[Русская версия](PATCHES.md)

# Patching `default.xex` and `.xxx`

All offsets are for the base version of the game (**TU0**, `default.xex`
26 591 232 bytes). In Title Update 1 the addresses are different; this set
does not work for TU1.

## 1. Two different scenarios

**Player.** The installer does not modify `default.xex`. At startup the port
itself injects the `WIN` platform string and the Coalesced SHA1 from
`dotm_runtime.ini` into guest memory. The swap/present patch is already
compiled into the public port. The player therefore needs neither `xextool`
nor a patched xex.

**Port builder.** ReXGlue recompiles the code ahead of time, so the
swap/present patch has to be applied to the decrypted xex **before codegen**.
That is what `tools/patch_xex.py` is for. The public port was built exactly
this way.

`default.xex` extracted from the ISO is encrypted and compressed:

- size 26 591 232 bytes;
- MD5 `edb34f6447e533b8e9ce405e4907c625`;
- it contains no plaintext strings, so it cannot be patched at these offsets.

For codegen you need a decrypted image of the same size (MD5
`7b13fbf05f6e2bf692676d6b3fe049fd`). Any XEX2 unpacking tool will do;
`xextool` is one of the options and is not part of the repository. For
example:

```bat
xextool -e u default.xex
```

The `-e u -c b` and `-e u -c c` variants produce files of a different size and
do not work.

## 2. xex patches

### 2.1. Scaleform platform string

- File: `0x3CD3F8` (guest address `0x823C93F8`), 16 bytes.
- Before: `"XBOX360 8,0,0,0\0"`.
- After: `"WIN 8,0,0,0"` + 5 zero bytes.

The string is read by the AS2 code of the menu
(`System.capabilities.version`). After the change the UI takes the PC branch.
The port finds this string in guest memory and replaces it at startup (hook
in `src/xex_runtime_patch.cpp`), so the file on disk remains stock.

### 2.2. swap/present mode

- File: `0x50E0F4..0x50E0F7` (guest address `0x825120F4`).
- Before: `39 60 00 02` (`li r11, 2`).
- After: `39 60 00 01` (`li r11, 1`).

This is the internal frame presentation mode of the guest D3D9. The
instruction lives in recompiled code, so the change is applied to the
decrypted xex before codegen. In the public port it is already taken into
account; the patched xex is never copied to the player's disk.

### 2.3. Coalesced SHA1 slots

- `Coalesced.ini`: `0x18E400E`, 20 bytes.
- `Coalesced.int`: `0x18E4030`, 20 bytes.

The slot receives the SHA1 of the file **as it lies on disk**: with the
Coalesced XOR obfuscation, before `coalx.py decrypt`. Not the SHA1 of the
text and not the SHA1 after decryption.

The installer does not patch the xex. It computes the SHA1 of the installed
files and writes them to `<game>/dotm_runtime.ini`:

```ini
ini_sha1=87b3db0c6ce68955648529930c019f6311a68e12
int_sha1=9ba84f862142dc6486151a9d2e22484df463705b
```

The port reads this file and injects both digests into guest memory right
after the header is loaded (`src/xex_runtime_patch.cpp`).

| File | SHA1 | What the port writes |
|---|---|---|
| `Coalesced.ini` | `87b3db0c6ce68955648529930c019f6311a68e12` | updated digest |
| `Coalesced.int` | `9ba84f862142dc6486151a9d2e22484df463705b` | digest after the PC strings are injected |
| `Coalesced.RUS` | `79b1b9d8712967576ba925c92369cbe1f7bc153b` | not involved in the slots |

The values above are for the current delta pack. The installer adds
graphics-screen labels (`DisplayModeButton` etc.) to `Coalesced.int`, which is
why the digest differs from the stock file from the ISO.

If the digest does not match the file, after about half a second the game
calls `XamShowDirtyDiscErrorUI` (Dirty Disc). The procedure:

1. edit Coalesced (with a backup);
2. build the file;
3. recompute `dotm_runtime.ini`:

   ```bat
   py -3 tools\update_runtime_hashes.py --game-root "<game folder>"
   ```

4. verify:

   ```bat
   py -3 tools\check_ru.py --game-root "<game folder>"
   ```

To build the port from the decrypted xex, `patch_xex.py` can write the same
digests straight into the image (`--ini`, `--int`), but the public installer
does not need this. The total set of edits to the decrypted image for codegen:
12 bytes of the platform string, 1 byte of the swap instruction and, if
desired, 20 bytes of the `Coalesced.ini` slot.

### 2.4. Voice in cutscenes for RUS and POL

The `.bik` videos have ten audio tracks: 0–4 are music and effects, 5–9 are
the ENG, FRA, ITA, DEU, ESN voices. There is no Russian or Polish voice-over
in the files.

The game builds the track list as 0–4 plus “language index + 5”. The function
`sub_828DBC38` (guest address `0x828DBC38`) returns this index from the
language string: FRA=1, ITA=2, DEU=3, ESN=4, RUS=5, POL=6, everything else 0.
For RUS and POL this yields tracks 10 and 11, which do not exist in the
videos, and the voice stays silent.

The port intercepts `sub_828DBC38` with a `REX_DETOUR` hook in
`src/transformers_dotm_hooks.cpp`: indices 5 and 6 are replaced with 0, that
is, the videos use English track 5. The other languages are unchanged.
Patching the image in memory is pointless: ReXGlue executes precompiled code,
so the change is made at the level of the recompiled function.

## 3. Language: how Russian is enabled

There is no separate “Russian” flag in the xex. The table of 13 languages is
located at guest address `0x838B7938`:

- 0/1 — INT, 2 — JPN, 3 — DEU, 4 — FRA, 5 — ESN, 6 — ITA, 7 — KOR,
  8 — CHI;
- 9–12 are filled in at startup: `[9]` POR, `[10]` INT, `[11]` INT,
  `[12]` RUS.

`user_language = 12` in the TOML selects RUS. At startup the game looks for
`..\..\%sGame\CookedXenon\Startup_%s.xxx`. If `Startup_RUS.xxx` is missing,
selection 12 falls back DEU → ESN → INT. Therefore you need all of the
following at once:

- `user_language = 12`;
- `Startup_RUS.xxx`;
- `Coalesced.RUS` and `Language=rus` in the ini;
- a matching `Coalesced.ini` SHA1 in `dotm_runtime.ini`.

## 4. `.xxx` patches

`.xxx` files are UE3 Xenon packages: header, chunk table, LZO blocks. The
edits are made in the decompressed logical image, and then only the affected
chunks are rebuilt. Tools: `tools/ru/pkg.py`, `tools/ru/lzo1x.py`,
`tools/ru/upkprops.py`, `tools/ru/subsrewrite.py`.

```bat
py -3 tools\ru\pkg.py check Package.xxx
py -3 tools\ru\pkg.py dump  Package.xxx Package.logical
py -3 tools\ru\pkg.py build Package.xxx Package.logical Package.new.xxx 0xFROM 0xTO
```

`build` rebuilds the chunks that overlap `[FROM, TO)` and verifies the
reverse decompression.

### 4.1. `Startup_int.xxx` — Cyrillic in fonts

- Inside the package is the Scaleform library `Fonts_EFIGS.gfx`.
- Cyrillic glyphs 283–348 (`Ё`, `ё`, `А..я`) and a remap to 371 entries have
  been added; the font is `Distilla Cyrillic Regular`.
- The package was rebuilt over the chunks covering the GFX.
- Result: 8 295 533 bytes, MD5 `da098706f8237744758d0e60a06ba265`.

### 4.2. `Startup_RUS.xxx` — Russian startup package

A copy of `Startup_int.xxx` plus two `NA\0` → `ZZ\0` edits in the logical
image:

| Offset | Before | After |
|---|---|---|
| `0x564837` | `4E 41 00` | `5A 5A 00` |
| `0x586A75` | `4E 41 00` | `5A 5A 00` |

Reason: the `NA` branch references a non-existent
`TransformersTF3LogoTM_INT`. The code `ZZ` diverts to the branch with
`TransformersTF3Logo_INT`. Result: 8 224 538 bytes, MD5
`a9659a39841a6a987e3b6fbc7131047e`.

### 4.3. `UI_TransEngineFonts_p.xxx` — font remap

The file is uncompressed (32 768 bytes), the edits are of the same size:

- `MarkerFont`: count at `0x277B`, 371 `u16` pairs at `0x277F`;
- `SubtitleFont`: count at `0x4F4B`, 371 `u16` pairs at `0x4F4F`.

The second `u16` of each pair is replaced with the glyph index:

| cp1251 | Index |
|---|---|
| `0xA8` | 283 (`Ё`) |
| `0xB8` | 348 (`ё`) |
| `0xC0..0xDF` | 284 + (b − 0xC0) |
| `0xE0..0xFF` | 316 + (b − 0xE0) |

Result: MD5 `179ea2915d105b812f7cefd0e9af0fc3`.

### 4.4. `TransGame.xxx`

1. `MarkerFont`: remap to 371 entries (the same indices 283–348). The table
   offset is located by the UFont parser; the package is rebuilt.
2. CDO `Default__TnPlayerTargeting`:

   | Offset | Before | After | Field |
   |---|---|---|---|
   | `0x6F29DE` | `00 00 00 01` | `00 00 00 00` | `bEnableStrafeStickiness` |
   | `0x6F29FA` | `00 00 00 01` | `00 00 00 00` | `bEnablePanStickiness` |
   | `0x6F2A16` | `40 00 00 00` | `3F 80 00 00` | `JumpExpansionFactor` 2.0→1.0 |

   Rebuild range: `0x6F29A6..0x6F2A34`.

3. CDO `TnPanStickyAdjuster` / `TnTargetCirclePositionAdjuster`:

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

   Rebuild range: `0x698170..0x6EF540`.

Result: 13 412 280 bytes, MD5 `b817250c88e0c093ef93d8deebc2124b`.

### 4.5. `UI_FrontEnd_m.xxx`

1. `SettingsMenu.gfx` is replaced with the Russian version at offset
   `0x44FA27` (a slot of the original length, zero-padded).
2. In the `FrontEnd_GFX.gfx` pool (pool `0x17D74` inside the SWF) the string
   `mc_menuMain360` is replaced with `mc_menuMainPC`.
3. The `NA` literal at offset `0x4018A5` is replaced with `ZZ`.

Result: 9 821 698 bytes, MD5 `cd2b1304edea2d7aa83c38b7ad53e5b0`.

### 4.6. 93 `*_LOC_int.xxx` packages

The subtitle strings in `SoundNodeWaveEx` have been rewritten (`ArrayProperty
Subtitles`, `SubtitleCue` structure). When the length changes, the sizes of
the FString, the tags, the `ArrayProperty`, the export
`SerialSize`/`SerialOffset` and the chunk table are updated. This is done by
`tools/ru/subsrewrite.py` (UTF-8 TSV `original<TAB>translation`, the
translation is written in cp1251). All 101 packages were checked, 93 were
modified, the other 8 matched the stock ones; the release ships the ready-made
files.

### 4.7. Beware of repacking

On this title, chunk 33 and chunks 5–7 were safely recompressed. Chunks 8–32
caused a crash at startup when fully repacked. Do not rebuild the whole
package “just in case”: only the edited range and with decompression
verification.

## 5. What is in the git repository and what is in the release

Git does not contain `default.xex`, `Coalesced.*`, `*.xxx`, the ISO, the
`payload`, the delta pack or the built installer. The sources, tools and
documentation are there. The ready-made game files and the localization are
only in the Release asset `DOTM_Installer.zip`. See [LEGAL.md](LEGAL.en.md).
