[Русская версия](THIRD_PARTY_NOTICES.ru.md)

# Third-Party Notices

This project includes third-party software. The full license texts are in
the [`LICENSES/`](LICENSES/) directory and are also installed next to the
game as `LICENSES/`. The project's own code is covered by the
[MIT License](LICENSE).

This file does not cover the game itself or files derived from it. See
[docs/LEGAL.en.md](docs/LEGAL.en.md).

## ReXGlue SDK 0.12.0

The port is built with the ReXGlue SDK. The SDK libraries and runtime are
distributed under the BSD 3-Clause License:

> Copyright (c) 2026, Tom Clay <tomc@tctechstuff.com>
>
> Portions of this software are derived from the Xenia project:
> Copyright (c) 2022, Ben Vanik and Xenia project contributors
> (https://xenia.jp)

Full text: [`LICENSES/ReXGlue-LICENSE.txt`](LICENSES/ReXGlue-LICENSE.txt).
Additional notices: [`LICENSES/ReXGlue-NOTICE.txt`](LICENSES/ReXGlue-NOTICE.txt)
and [`LICENSES/ReXGlue/`](LICENSES/ReXGlue/) (MoltenVK, ProggyFonts,
Vulkan-Loader, disasm, dxbc, dxc, RenderDoc, stb, tlsf).

The ReXGlue code-generation tool is not part of this distribution. The
runtime and the titles built with the SDK are not linked against its
GPL-licensed disassembler; see the NOTICE file.

## SDL3

The port uses SDL3. SDL3 is distributed under the zlib license:

> Copyright (C) 1997-2026 Sam Lantinga <slouken@libsdl.org>

Full text: [`LICENSES/SDL3-LICENSE.txt`](LICENSES/SDL3-LICENSE.txt).

## Tracy Profiler

The port includes Tracy. Tracy is distributed under the BSD 3-Clause
License:

> Copyright (c) 2017-2026, Bartosz Taudul <wolf@nereid.pl>
> All rights reserved.

Full text: [`LICENSES/Tracy-LICENSE.txt`](LICENSES/Tracy-LICENSE.txt).

## 7-Zip SFX

`DOTM_Installer.exe` is a self-extracting archive built with the 7-Zip SFX
module. 7-Zip is Copyright (C) 1999-2026 Igor Pavlov and is distributed
under the GNU LGPL, with the unRAR restriction for some code in `7z.dll`
and BSD-licensed parts. Binary redistributions must reproduce the related
license information from the 7-Zip license file.

Full text: [`LICENSES/7-Zip-License.txt`](LICENSES/7-Zip-License.txt).
Upstream: https://www.7-zip.org/

## Python 3.14

The installer bundles a portable Python runtime to run the build scripts.
Python is distributed under the Python Software Foundation License.

Full text: [`LICENSES/Python-LICENSE.txt`](LICENSES/Python-LICENSE.txt).
Upstream: https://www.python.org/

## Microsoft Visual C++ Runtime

The port includes the Microsoft Visual C++ Redistributable runtime DLLs
(`vcruntime140*.dll`, `msvcp140*.dll`, `concrt140.dll`). They are
redistributed under the Microsoft Visual Studio license terms.

Copyright (c) Microsoft Corporation. All rights reserved.
Terms: https://visualstudio.microsoft.com/license-terms/

## Game data

`transformers_dotm.exe`, the delta patches and the Russian localization are
derived from the game and are not covered by any open-source license. They
are distributed only in the Release asset, for owners of a legal copy of
the game. See [docs/LEGAL.en.md](docs/LEGAL.en.md).
