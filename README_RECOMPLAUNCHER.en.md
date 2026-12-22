# Transformers: Dark of the Moon — RecompLauncher build

This archive is the RecompLauncher build of the native PC port. It contains the
port, the setup script and the patch plans only. The game data is unpacked from
your own Xbox 360 disc image during setup and is never included in the release.

## Requirements

**Windows**

- Windows 10 (version 1909) or Windows 11, 64-bit
- CPU with AVX support (Intel Haswell or AMD Bulldozer and newer)
- GPU and driver with Direct3D 12 support (Shader Model 6.0)
- 8 GB RAM
- About 10 GB of free space (the installed game takes roughly 8 GB) plus room
  for your ISO

**Linux**

- x86_64 Linux with glibc 2.38+ and libstdc++ with GLIBCXX_3.4.29+
  (Ubuntu 24.04+, Debian 13+, Fedora 40+, Arch Linux and recent SteamOS)
- Vulkan-capable GPU and driver (Mesa RADV, ANV or proprietary NVIDIA), the
  `libvulkan.so.1` loader and the X11/Wayland libraries
- Python 3.11+ with `tomllib` on the system for the setup step
- 8 GB RAM
- About 10 GB of free space (the installed game takes roughly 8 GB) plus room
  for your ISO

Setup under Flatpak is not supported, because the sandbox cannot run the
system Python interpreter.

## Installing

1. Install the game from RecompLauncher.
2. When Set Up asks for the disc image, pick a raw `.iso` of the base game
   (title ID `415608A4`, base TU0). Title updates and Games on Demand
   containers are not supported.
3. Optionally tick **Keep the original English language files** to skip the
   Russian localization. The default is Russian.
4. Wait for setup to unpack the disc, apply the patches and check the
   installation.

Setup writes everything under the launcher's data folder (`recompdata`):

- `game` — the unpacked and patched game;
- `user` — saves and user data;
- `logs` — port logs;
- `cache` — shader and texture caches.

The RecompLauncher menu has buttons to open the game, saves and logs folders.

## Settings

Graphics settings are available in RecompLauncher and are stored in
`game/Binaries/transformers_dotm.toml`:

- render resolution (960x540, 1920x1080, 2880x1620, 3840x2160), applied after
  a restart;
- anti-aliasing (Off, FXAA, FXAA Extreme);
- frame limit (30, 60, 120 FPS or unlimited);
- vertical sync;
- anisotropic filtering.

The same file holds keyboard and mouse bindings. Texture quality is stored in
`game/Binaries/texture_quality.cfg` (2 by default for full-resolution).

## Updates

RecompLauncher updates the port files over the installed copy. On the next
Set Up:

- if the build is already current, setup reports `Already built` and finishes
  without asking for the disc image again;
- if only the port files changed, setup updates them without the disc image;
- if the patched game files changed, setup asks for the base ISO again.

## Notes

- Xbox Live online modes are not available on PC.
- Do not copy the release archive over an existing portable installation; this
  build keeps its data in `recompdata` inside the RecompLauncher game folder.
- If setup or the port fails, open the logs folder from RecompLauncher and
  include `transformers_dotm_*.log` and the setup output in a report.
