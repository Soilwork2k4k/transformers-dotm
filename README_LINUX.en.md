[Русская версия](README_LINUX.md)

# Transformers: Dark of the Moon — Linux Port (beta 0.2)

An unofficial Linux port of **Transformers: Dark of the Moon** (Xbox 360) on
ReXGlue 0.15.0. This is beta release 0.2: the same port as on Windows,
built for Linux x86_64 and running through Vulkan.

## What's new in beta 0.2

- Fixed a mission-load crash that could be caused by the installer repacking
  localized packages.
- Includes the audio-thread race fix and improved stability diagnostics from
  the kernel hotfixes.
- Updated installation and verification tools.

The archive contains only the port, installer scripts and compact patch
plans. It carries no game data: the installer extracts the game from your own
ISO (base TU0) and applies the patches on your machine. `default.xex` stays
stock.

## Requirements

- Linux x86_64 with glibc 2.38+ and libstdc++ with `GLIBCXX_3.4.29+`:
  Ubuntu 24.04+, Debian 13+, Fedora 40+, Arch Linux and recent SteamOS
  qualify.
- A Vulkan-capable GPU with a Vulkan driver installed (Mesa RADV for AMD,
  ANV for Intel, proprietary NVIDIA). The `libvulkan.so.1` loader is
  required.
- X11/Wayland libraries: `libX11.so.6`, `libX11-xcb.so.1`, `libxcb.so.1`,
  `libwayland-client.so.0`. A normal desktop distribution already has them.
- Python 3.11 or newer (the built-in `tomllib` module is required). On
  Ubuntu: `sudo apt install python3`.
- 8 GB of RAM, about 10 GB of free space (the game takes roughly 8 GB) plus
  room for your ISO.
- Your own Xbox 360 game image (ISO, base TU0). The image is not included.

## Installation

1. Download `DOTM_Linux_beta_0.2.tar.gz` from **Releases** and unpack it:

   ```sh
   tar -xzf DOTM_Linux_beta_0.2.tar.gz
   cd DOTM_Linux_beta_0.2
   ```

2. Verify the archive checksum (the SHA256 is in `SHA256SUMS.txt` next to the
   archive in Releases):

   ```sh
   sha256sum DOTM_Linux_beta_0.2.tar.gz
   ```

3. Run the installer with the path to your ISO and an empty installation
   folder:

   ```sh
   ./Install.sh /path/to/game.iso "$HOME/Games/Transformers Dark of the Moon" ru
   ```

   The last argument is the mode: `ru` (Russian localization, default) or
   `original` (stock language files). If the installation folder is omitted,
   the installer reports an error.

   If the executable bit was lost while unpacking:

   ```sh
   chmod +x Install.sh
   ```

4. Wait for `RESULT: OK` at the end of the output. The installer:
   - extracts the game from the ISO;
   - applies the port plan (`portplan`): 60 FPS cap, PC graphics setup, PC
     menu branch and HUD key labels;
   - in `ru` mode also applies the localization (`ruplan`): Russian text,
     subtitles and fonts;
   - installs the port into `Binaries` and substitutes the real path into
     `Binaries/transformers_dotm.toml` with the `vulkan` driver;
   - writes the SHA1 of `Coalesced.ini`/`.int` into `dotm_runtime.ini`;
   - creates copies of the cutscenes `*_360.bik`;
   - creates the `Launch.sh` launcher in the game folder.

5. Start the game:

   ```sh
   "$HOME/Games/Transformers Dark of the Moon/Launch.sh"
   ```

   or run `Binaries/transformers_dotm` directly from the `Binaries` folder.

The installer log is written to `/tmp/DOTM_Builder.log` (the last line is
`RESULT: OK` or `RESULT: FAIL`).

You can verify the installation manually:

```sh
python3 tools/check_ru.py --game-root "$HOME/Games/Transformers Dark of the Moon"
```

## Settings and Controls

- Every port setting is in `Binaries/transformers_dotm.toml`; a template is
  provided in `examples/transformers_dotm.toml`. On Linux the graphics
  driver is `vulkan`; `d3d12` is not used.
- The graphics screen in the game menu (**Settings → Graphics**) works as
  on Windows: texture quality, resolution, fullscreen/windowed, VSync, FPS
  limit, anisotropic filtering.
- Native 1920×1080 rendering: the engine base is 960×540,
  `resolution_scale` ×2, FXAA, a 60 FPS cap, High textures, 16× anisotropy
  and a larger texture cache.
- Controls are keyboard and mouse; bindings are configurable in the TOML.

## Beta Differences from Windows

- There is no automatic desktop shortcut; `Launch.sh` is created in the
  game folder instead.
- There is no `SwitchLanguage` script: the language is chosen at install
  time (`ru` or `original`). To change it later, reinstall into another
  folder or edit `user_language` in the TOML and `Language=` in
  `Coalesced.ini` manually (see `docs/LANGUAGE.en.md` in the repository).
- Xbox Live online modes do not work: there is no Xbox Live infrastructure
  on PC.
- This is **beta 0.2**: problem reports are welcome; please include
  `/tmp/DOTM_Builder.log`, your distribution version, GPU driver version and
  the port log.

## Troubleshooting

| Symptom | Cause | Solution |
|---|---|---|
| `libvulkan.so.1: cannot open shared object file` | no Vulkan loader | install `libvulkan1` (Ubuntu/Debian) or `vulkan-icd-loader` (Fedora/Arch) and your GPU driver |
| `GLIBC_2.38 not found` or `GLIBCXX_3.4.29 not found` | distribution is too old | use a distribution with glibc 2.38+ and libstdc++ 13+ (Ubuntu 24.04+, Debian 13+, Fedora 40+) |
| `No module named tomllib` | Python older than 3.11 | install Python 3.11+ |
| Installer fails with `default.xex has unexpected size` | ISO from another game version | a base TU0 image is required |
| Black screen or window issues under Wayland | environment quirk | try an X11 session: `WAYLAND_DISPLAY= SDL_VIDEODRIVER=x11 ./Launch.sh` |
