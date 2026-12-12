[Русская версия](GRAPHICS.md)

# Graphics and transformers_dotm.toml

All port graphics settings are stored in `Binaries/transformers_dotm.toml` —
this is the ReXGlue settings file from which the exe reads parameters at
startup. You can change them in these ways:

- in game — the **Settings → Graphics** screen (recommended): texture
  quality, resolution, screen mode, VSync, FPS limit, filtering;
- in game — the port settings panel on **F3**: all TOML keys;
- manually — edit `Binaries/transformers_dotm.toml` with the game closed.

The game's graphics screen writes changes to the TOML immediately; the F3
panel only via the **Save to config** button. Manual editing and the menu work
with the same file, so do not edit the TOML while the game is running. The
exception is texture quality: it is stored separately, in
`Binaries/texture_quality.cfg` (section 4).

## 1. Which files are responsible for this

| File | Purpose |
|---|---|
| `Binaries/transformers_dotm.toml` | all port settings: graphics, resolution, binds, language |
| `Binaries/texture_quality.cfg` | the selected texture quality (a single number) |
| `Binaries/dotm_runtime.ini` | SHA1 of `Coalesced.ini`/`.int` for the port; **not** graphics settings, do not edit |
| `examples/transformers_dotm.toml` | the TOML template in the repository; the installer creates the working file from it |

## 2. The in-game graphics screen and the F3 panel

### 2.1. The graphics screen in the game menu

Open **Settings → Graphics** in the game (in the Russian interface —
«Настройки» → «Графика»).
This screen changes:

- texture quality — Low / Medium / High;
- resolution;
- screen mode — fullscreen or windowed;
- vertical sync (VSync);
- FPS limit;
- anisotropic filtering (Texture Filtering).

Changes apply immediately and are written to `transformers_dotm.toml`.
Texture quality is saved to `texture_quality.cfg` and takes effect after a
restart: the game shows a restart prompt.

The Antialiasing item on that screen is not wired to the port — MSAA and FXAA
are set in the TOML (`native_2x_msaa`, `swap_post_effect`, section 3).

### 2.2. The port settings panel (F3)

**F3** opens the built-in ReXGlue panel (ImGui, labels in English) — an editor
for all TOML keys: driver, VSync, FPS limit, render scale, anisotropy, MSAA,
FXAA, resolution and the rest. Some values apply immediately;
`resolution_scale_*` with a restart note takes effect after the game restarts.
The panel cannot change `gpu.driver` — it is set only at startup, in the TOML
or on the command line. Changes last until you exit the game; to write them to
`transformers_dotm.toml`, press **Save to config** in the panel. The key can
be changed: `[ui.bind] settings` in the TOML.

Texture quality is not in the F3 panel: it is not a ReXGlue setting and is
changed on the game's graphics screen (section 2.1).

## 3. Editing transformers_dotm.toml manually

Rules:

1. Close the game — on exit the port may overwrite the file.
2. Change only values, not key names or section headers.
3. Strings go in quotes: `resolution = '1920x1080'`.
4. After editing, start the game again: some keys are read only at startup
   (`driver`, `resolution_scale_*`).
5. The `[app]` and `[title]` sections (`root`, `game_root`) are filled in by
   the installer — do not touch them, otherwise the exe will not find the
   game. If you moved the game to another folder, reinstalling the port is
   easier than editing the paths by hand.
6. Change the language (`[kernel] user_language`) via `SwitchLanguage.cmd`,
   not by hand: the script edits `Coalesced.ini` and `dotm_runtime.ini` in
   sync.

### [gpu]

| Key | In the template | What it does |
|---|---|---|
| `driver` | `'d3d12'` | ReXGlue graphics backend (`d3d12` or `vulkan`); startup only |
| `vsync` | `true` | wait for vertical sync when presenting the frame |
| `frame_limit` | `60.000` | maximum frames per second; `0` — no limit ("Unlimited" in the menu) |
| `resolution_scale_x` | `2` | render scale along X, 1–8; higher — sharper and heavier; requires a restart ([details](#render-scale-resolution_scale)) |
| `resolution_scale_y` | `2` | the same along Y; keep it equal to `resolution_scale_x` |
| `anisotropic_override` | `4` | anisotropic filtering: `-1` — as in the game, `0` — off, `1`–`5` — from 1× to 16× |

### Render scale (resolution_scale)

`resolution_scale_x` and `resolution_scale_y` are supersampling. The game
renders the frame not at the window resolution but at `width × scale_x` by
`height × scale_y` pixels, after which the frame is downsampled to the
resolution from `[ui] resolution`. For example, at `1920x1080` and scale `2`
the scene is rendered at 3840×2160 and squeezed down to 1920×1080. Edges and
fine details (wires, grilles, fences, subtitles) become cleaner, the
"staircase" disappears — this anti-aliasing works on top of MSAA and FXAA.

- `1` — the frame is rendered at window resolution, the lowest load;
- `2` — the template value: four times more frame pixels (2× on each axis),
  a noticeably cleaner image;
- `3` and above — even sharper, but the load grows quadratically: `3` — 9× the
  pixels, `4` — 16×. Video memory for frame buffers grows with it, so values
  above 3–4 are usually not justified.

Both keys are integers from `1` to `8`, and `resolution_scale_x` must equal
`resolution_scale_y`: with different values the frame is stretched or squeezed
along one axis.

How to use it:

- in the **F3** panel — the keys `gpu.resolution_scale_x`/`_y`; the new value
  takes effect after a restart, and to write it to the TOML press
  **Save to config**;
- manually in `transformers_dotm.toml` with the game closed (step 4 of the
  rules above — the scale is read only at startup);
- the game's graphics screen has no such item.

If you are short on FPS, lower the scale first rather than the window
resolution: going `2 → 1` removes three quarters of the pixel work, while the
screen and UI resolution stays the same. If, on the contrary, you have
performance headroom, raise the scale to `3` and compare the image. Scale adds
up with MSAA and FXAA in cost: for a weak PC set `1` and disable MSAA/FXAA
(ready-made presets are in section 5).

### [gpu.xenos]

| Key | In the template | What it does |
|---|---|---|
| `native_2x_msaa` | `true` | hardware MSAA 2×; on a weak GPU disable it (`false`) |
| `swap_post_effect` | `'fxaa'` | post-processing anti-aliasing: `'fxaa'`, the stronger `'fxaa_extreme'`; any other value (for example `'none'`) disables the post effect |
| `present_safe_area_x` | `100` | output safe area in percent; `100` — full frame; do not change unless necessary |
| `present_safe_area_y` | `100` | the same vertically |

### [ui]

| Key | In the template | What it does |
|---|---|---|
| `title` | `'TRANSFORMERS 3'` | window title |
| `resolution` | `'1920x1080'` | window/screen resolution in `WxH` format |
| `video_mode_width` | `1920` | the resolution the game sees; the menu changes it together with `resolution` |
| `video_mode_height` | `1080` | the same for height |
| `fullscreen` | `true` | fullscreen (`false` — windowed) |
| `cursor_timeout` | `2.0` | seconds before the cursor is hidden; `0` — never hide |

### [hid]

Keyboard and mouse:

| Key | In the template | What it does |
|---|---|---|
| `mnk_mode` | `true` | enable keyboard and mouse control |
| `mnk_mouse` | `true` | the mouse controls the camera |
| `mnk_sensitivity` | `5.0` | mouse sensitivity |

The `keybind_*` keys assign individual actions; their values and the default
action table are in [README](../README.en.md#default-controls).
Several keys for one action are listed comma-separated: `'Escape,G'`.

### [ui.bind]

| Key | In the template | What it opens |
|---|---|---|
| `debug` | `'F1'` | frame statistics (debug) |
| `console` | `'F2'` | console: log and settings commands |
| `settings` | `'F3'` | ReXGlue port settings panel |
| `achievements` | `'F4'` | achievements |

### [kernel]

`user_language = 12` selects Russian. Change it only via `SwitchLanguage.cmd`
in the game root — see [LANGUAGE.en.md](LANGUAGE.en.md).

## 4. texture_quality.cfg

Texture quality is stored separately from the TOML: a single digit in the
`Binaries/texture_quality.cfg` file next to the exe.

| Value | Level |
|---|---|
| `0` | Low (default) |
| `1` | Medium |
| `2` | High |

- On the game's graphics screen the choice is saved to this file
  automatically.
- The selected level is applied on the next game launch: the port passes it to
  the game through its own setter, because the stock settings loading does not
  work in this build.
- The file can also be edited manually (with the game closed): write a single
  number `0`, `1` or `2`. If the file is missing, Low is assumed.
- If the game folder is read-only, the port will not be able to save the
  choice — run the game as administrator or move it to a writable folder.

## 5. Ready-made presets

Weak PC (low load):

```toml
[gpu]
vsync = true
frame_limit = 40.000
resolution_scale_x = 1
resolution_scale_y = 1
anisotropic_override = 0

    [gpu.xenos]
    native_2x_msaa = false
    swap_post_effect = 'none'

[ui]
resolution = '1280x720'
video_mode_width = 1280
video_mode_height = 720
fullscreen = true
```

Quality over frame rate:

```toml
[gpu]
vsync = false
frame_limit = 0.000
resolution_scale_x = 3
resolution_scale_y = 3
anisotropic_override = 5

    [gpu.xenos]
    native_2x_msaa = true
    swap_post_effect = 'fxaa_extreme'
```

Restart the game after editing. Texture quality is set separately: `2` in
`texture_quality.cfg` or High on the game's graphics screen (also with a
restart).

## 6. Diagnostics

The port writes a breakdown of the game's graphics screen calls to
`%TEMP%\dotm_menu.log` (for example, writing the texture quality value or a
TOML write error).

| Symptom | Cause | Solution |
|---|---|---|
| Settings from the graphics screen are not saved | the folder is read-only, antivirus | run as administrator, check permissions on `Binaries` |
| Texture quality is Low again after a restart | `texture_quality.cfg` is missing or not writable | check the file and permissions; select the quality on the graphics screen once more |
| Resolution/window is not what is in the TOML | the game was running during the edit and overwrote the file | close the game and fix it again |
| Changes from the F3 panel are gone after exit | **Save to config** was not pressed | press it before exiting or edit the TOML manually |
| The F3 panel does not open | the `settings` bind in `[ui.bind]` was changed | press the new key or restore `'F3'` |
| Black screen / file error after moving the game folder | `root`/`game_root` in the TOML are stale | reinstall the port into the new folder |
