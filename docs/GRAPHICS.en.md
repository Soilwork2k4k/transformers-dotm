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

The default profile targets a 6 GB GPU: High textures, 16× anisotropy,
native 1920×1080 rendering (a 960×540 engine base with `resolution_scale`
set to 2, no downsampling), FXAA, VSync off and a 60 FPS cap. The engine
base was lowered from 1280×720 to 960×540 so that scale 2 renders exactly
1080p; this removes the extra 1440p supersampling load while keeping the
image sharp. The port also runs at Above Normal priority so background tasks
do not cause frame hitches. Ready-made presets for weak GPUs (2 GB) and for
maximum quality are in section 5.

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

The Antialiasing item on that screen controls the render scale
(supersampling): `1×`–`4×` in the menu map to `resolution_scale` 1–4. With
the 960×540 engine base, `2×` is native 1920×1080, `1×` is 960×540 stretched
to the window, and `3×`/`4×` supersample above 1080p. MSAA and FXAA are not
changed by it — they are set in the TOML (`native_2x_msaa`,
`swap_post_effect`, section 3).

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
| `vsync` | `false` | vertical sync. With it off, a missed frame no longer "sticks" to 30 FPS — slowdowns are smooth, 40–60 FPS; with it on, any missed frame triples the frame time (30 FPS) |
| `frame_limit` | `60.000` | maximum frames per second; `0` — no limit ("Unlimited" in the menu) |
| `resolution_scale_x` | `2` | render scale along X, 1–8; higher — sharper and heavier; requires a restart ([details](#render-scale-resolution_scale)) |
| `resolution_scale_y` | `2` | the same along Y; keep it equal to `resolution_scale_x` |
| `anisotropic_override` | `5` | anisotropic filtering: `-1` — as in the game, `0` — off, `1`–`5` — from 1× to 16× |

### Render scale (resolution_scale)

`resolution_scale_x` and `resolution_scale_y` set the render resolution as a
multiple of the engine base. The port lowers the game's logical render base
from the stock 1280×720 to 960×540; the frame is rendered at
`960 × scale_x` by `540 × scale_y` pixels and then presented to the window
from `[ui] resolution`.

- `1` — 960×540, stretched to the window: soft, the lowest load;
- `2` — 1920×1080, native 1080p without scaling: the default; on the
  reference RX 5600 XT it holds 60 FPS with headroom, and FXAA smooths the
  edges;
- `3` and above — supersampling above 1080p: `3` — 2880×1620, `4` —
  3840×2160. The load grows quadratically and video memory for frame buffers
  grows with it, so values above 3–4 are usually not justified.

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
resolution: going `2 → 1` cuts pixel work to a quarter, while the screen and
UI resolution stays the same. If, on the contrary, you have performance
headroom, raise the scale to `3` and compare the image. Scale adds up with
MSAA and FXAA in cost: for a weak PC set `1` and disable MSAA/FXAA
(ready-made presets are in section 5).

### [gpu.xenos]

| Key | In the template | What it does |
|---|---|---|
| `async_shader_compilation` | `true` | compile shaders and pipelines on background threads: fewer hitches when an effect first appears |
| `native_2x_msaa` | `false` | hardware MSAA 2×. In this port ReXGlue emulates it with two samples of 4× MSAA — expensive and almost invisible on top of FXAA or supersampling, so it is off |
| `present_dither` | `false` | dither when presenting to an 8-bit swap chain. Off: at native 1080p with FXAA the banding in gradients is barely noticeable, and dither costs some GPU time |
| `present_safe_area_x` | `100` | output safe area in percent; `100` — full frame; do not change unless necessary |
| `present_safe_area_y` | `100` | the same vertically |
| `store_shaders` | `true` | keep compiled shaders on disk and load them on later runs: no repeated compilation |
| `swap_post_effect` | `'fxaa'` | post-processing at presentation: `'fxaa'` smooths edges at native 1080p, `'fxaa_extreme'` is stronger; `'none'` disables it (useful on a weak PC or with scale 3 and above) |
| `texture_cache_memory_limit_hard` | `2048` | hard texture cache limit, MB: once exceeded, old textures are evicted immediately |
| `texture_cache_memory_limit_render_to_texture` | `96` | render-to-texture cache limit, MB; at a render scale above 1 it is added to soft/hard |
| `texture_cache_memory_limit_soft` | `1280` | soft texture cache limit, MB: above it, textures unused for longer than `soft_lifetime` are evicted |
| `texture_cache_memory_limit_soft_lifetime` | `60` | how many seconds a texture may stay idle above the soft limit |
| `clear_memory_page_state` | `false` | reset guest memory page state before a frame. Disabling it noticeably lowers CPU load in heavy scenes; set `true` only if you see texture artifacts |

The larger texture cache is the main performance reserve with High textures:
the game stops constantly evicting and reloading the same textures, so there
are fewer streaming hitches. The values target a 6 GB GPU and 8 GB of RAM. If
you have less than 4 GB of VRAM or the game runs out of memory, lower
`soft`/`hard` to `768`/`1536` and `render_to_texture` to `64`. With plenty of
memory, you can raise `soft`/`hard` to `1536`/`2560`.

### [gpu.d3d12]

| Key | In the template | What it does |
|---|---|---|
| `use_fuzzy_alpha_epsilon` | `true` | compare alpha test values with a 0.001 tolerance so leaves, fences and hair do not flicker on NVIDIA GPUs; the difference is invisible on other GPUs |
| `pipeline_creation_threads` | `4` | background D3D12 pipeline build threads; `-1` — auto; 4 removes hitches when an effect first appears |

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
action table are in [README](../README.md#default-controls).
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

### [runtime]

| Key | In the template | What it does |
|---|---|---|
| `title_memory_mb` | `0` | title memory limit in MiB. `0` removes the cap; ReXGlue defaults to 480 MiB for the title, `512` is the console's entire physical memory. With the cap in place the game runs out of title memory after a few loading screens and cutscenes and aborts: the port log shows `BaseHeap::Alloc over the title memory budget` and `PhysicalHeap::AllocRange unable to alloc physical memory in parent heap`, then the game prints `OOM trying to allocate ...` and closes with `ACCESS_VIOLATION` |

## 4. texture_quality.cfg

Texture quality is stored separately from the TOML: a single digit in the
`Binaries/texture_quality.cfg` file next to the exe.

| Value | Level |
|---|---|
| `0` | Low |
| `1` | Medium |
| `2` | High (default) |

- The installer creates the file with `2` (High) if the game has no saved
  choice yet. The port also uses High when the file is missing.
- On the game's graphics screen the choice is saved to this file
  automatically.
- The selected level is applied on the next game launch: the port passes it to
  the game through its own setter, because the stock settings loading does not
  work in this build.
- The file can also be edited manually (with the game closed): write a single
  number `0`, `1` or `2`.
- If the game folder is read-only, the port will not be able to save the
  choice — run the game as administrator or move it to a writable folder.

## 5. Ready-made presets

Weak PC (low load):

```toml
[gpu]
vsync = false
frame_limit = 40.000
resolution_scale_x = 1
resolution_scale_y = 1
anisotropic_override = 0

    [gpu.xenos]
    native_2x_msaa = false
    swap_post_effect = 'none'
    clear_memory_page_state = false
    texture_cache_memory_limit_hard = 1024
    texture_cache_memory_limit_render_to_texture = 64
    texture_cache_memory_limit_soft = 768
    texture_cache_memory_limit_soft_lifetime = 30

[ui]
resolution = '1280x720'
video_mode_width = 1280
video_mode_height = 720
fullscreen = true
```

Maximum sharpness (if you have GPU headroom):

```toml
[gpu]
vsync = false
frame_limit = 60.000
resolution_scale_x = 3
resolution_scale_y = 3
anisotropic_override = 5

    [gpu.xenos]
    native_2x_msaa = false
    swap_post_effect = 'none'
    clear_memory_page_state = false
    texture_cache_memory_limit_hard = 2560
    texture_cache_memory_limit_render_to_texture = 128
    texture_cache_memory_limit_soft = 1536
    texture_cache_memory_limit_soft_lifetime = 90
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
| Texture quality is Low again after a restart | `texture_quality.cfg` contains `0` or is not writable | write `2`, check permissions; select High on the graphics screen once more |
| Resolution/window is not what is in the TOML | the game was running during the edit and overwrote the file | close the game and fix it again |
| Changes from the F3 panel are gone after exit | **Save to config** was not pressed | press it before exiting or edit the TOML manually |
| The F3 panel does not open | the `settings` bind in `[ui.bind]` was changed | press the new key or restore `'F3'` |
| Black screen / file error after moving the game folder | `root`/`game_root` in the TOML are stale | reinstall the port into the new folder |
| The game crashes after a few minutes of loading screens and cutscenes (`ACCESS_VIOLATION`, log shows `BaseHeap::Alloc over the title memory budget`) | the TOML has no `[runtime] title_memory_mb = 0` (old config) | with the game closed, add a `[runtime]` section with `title_memory_mb = 0` to `Binaries/transformers_dotm.toml`, or reinstall the port |
