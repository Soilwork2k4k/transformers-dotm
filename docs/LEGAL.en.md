[Русская версия](LEGAL.md)

# The legal boundary

This is an unofficial fan technical project. It is not affiliated with
Hasbro, Activision, High Moon Studios, Microsoft, the ReXGlue rights
holders or the owners of the Transformers trademarks.

## What is in the git repository

- our own host source code (`src/`), CMake files and scripts;
- the tools (`tools/`), documentation and config templates;
- the source and binary of the `DotmSetup.exe` launcher (it contains no
  game data);
- the 7-Zip SFX prefix.

Our own code is distributed under the MIT license (see
[LICENSE](../LICENSE)). Third-party components (ReXGlue SDK, 7-Zip SFX,
SDL3, Tracy, Python) remain under their own licenses; the full texts are in
[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and [`LICENSES/`](../LICENSES/)
and are installed with the game.

## What is in the Release asset

`DOTM_Installer.zip` (containing `DOTM_Installer.exe`) contains:

- the recompiled `transformers_dotm.exe` (a derivative of the game code);
- the `portplan` port plan — language-neutral PC changes (60 FPS and PC
  graphics settings in `Coalesced.ini`, the PC menu branch and settings
  screen in `UI_FrontEnd_m.xxx`, HUD key labels in `TransGame.xxx`), applied
  in both installer modes;
- the `ruplan` localization plan — translations, fonts, UI and Coalesced
  edits that are applied on top of the port plan to the files from **your**
  ISO in Russian mode;
- the installation tools, licenses and the bundled Python.

The asset contains no full game files (`default.xex`, `*.xxx`, `Coalesced.*`,
ISO): the installer creates them locally from your copy of the game.

`default.xex` is not included in the asset: the installer leaves the stock
file from the ISO, and the port applies the necessary edits in memory at
startup.

These are **derivatives of game data**. They are not part of git and are
not covered by MIT. The asset is published separately from the sources and
is intended only for owners of a legal copy of the game.

## Russian localization

There is no official Russian edition of Transformers: Dark of the Moon. The
text, fonts, settings screen and subtitles were created by the project
author by hand. Nevertheless, this is a derivative work with respect to the
game, so it is distributed under the same rules as the other modified
files: as part of the Release asset, not as content of the git repository.

## What the user must do

1. Have **their own legal copy** of the game for Xbox 360.
2. Use their own ISO/dump; the game image is not part of the release.
3. Understand that publishing derivative game files may infringe the
   rights of the rights holders in their jurisdiction.
4. If necessary, build the port, the plans and the payload themselves from
   their own copy — instructions are in [BUILD.md](BUILD.en.md) and
   [PAYLOAD.md](PAYLOAD.en.md).

## Risks for the repository owner

GitHub and the rights holders may view a Release asset with game files as
copyright infringement, even if the repository itself contains only code. A
DMCA complaint, hiding of the release or account suspension is possible.
The decision to publish the asset is made by the repository owner. It is
safer to keep only the sources and tools in git and not publish the
disputed files at all.

## Trademarks

`Transformers`, `Dark of the Moon` and related names belong to their rights
holders. The mention is only needed to describe compatibility and does not
imply endorsement.

## If you are a rights holder

If you believe that some file infringes your rights, contact the repository
owner: the disputed release or file will be removed. The git repository
deliberately contains no game assets.
