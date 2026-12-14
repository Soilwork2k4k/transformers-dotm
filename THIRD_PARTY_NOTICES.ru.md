[English version](THIRD_PARTY_NOTICES.md)

# Уведомления о сторонних компонентах

Проект включает стороннее программное обеспечение. Полные тексты лицензий
находятся в каталоге [`LICENSES/`](LICENSES/) и устанавливаются рядом с игрой
в каталог `LICENSES/`. Собственный код проекта распространяется по
[лицензии MIT](LICENSE).

Этот файл не распространяется на саму игру и производные от неё файлы. См.
[docs/LEGAL.md](docs/LEGAL.md).

## ReXGlue SDK 0.12.0

Порт собран с использованием ReXGlue SDK. Библиотеки SDK и runtime
распространяются по лицензии BSD 3-Clause:

> Copyright (c) 2026, Tom Clay <tomc@tctechstuff.com>
>
> Portions of this software are derived from the Xenia project:
> Copyright (c) 2022, Ben Vanik and Xenia project contributors
> (https://xenia.jp)

Полный текст: [`LICENSES/ReXGlue-LICENSE.txt`](LICENSES/ReXGlue-LICENSE.txt).
Дополнительные уведомления:
[`LICENSES/ReXGlue-NOTICE.txt`](LICENSES/ReXGlue-NOTICE.txt) и
[`LICENSES/ReXGlue/`](LICENSES/ReXGlue/) (MoltenVK, ProggyFonts,
Vulkan-Loader, disasm, dxbc, dxc, RenderDoc, stb, tlsf).

Инструмент кодогенерации ReXGlue в поставку не входит. Runtime и собранные
с SDK игры не компонуются с его дизассемблером под GPL; см. файл NOTICE.

## SDL3

Порт использует SDL3. SDL3 распространяется по лицензии zlib:

> Copyright (C) 1997-2026 Sam Lantinga <slouken@libsdl.org>

Полный текст: [`LICENSES/SDL3-LICENSE.txt`](LICENSES/SDL3-LICENSE.txt).

## Tracy Profiler

В состав порта входит Tracy. Tracy распространяется по лицензии BSD 3-Clause:

> Copyright (c) 2017-2026, Bartosz Taudul <wolf@nereid.pl>
> All rights reserved.

Полный текст: [`LICENSES/Tracy-LICENSE.txt`](LICENSES/Tracy-LICENSE.txt).

## 7-Zip SFX

`DOTM_Installer.exe` — самораспаковывающийся архив, собранный с модулем 7-Zip
SFX. 7-Zip: Copyright (C) 1999-2026 Igor Pavlov; распространяется по GNU
LGPL, с ограничением unRAR для части кода в `7z.dll` и частями под BSD.
При распространении в бинарном виде необходимо воспроизвести сведения о
лицензиях из файла лицензии 7-Zip.

Полный текст: [`LICENSES/7-Zip-License.txt`](LICENSES/7-Zip-License.txt).
Официальный сайт: https://www.7-zip.org/

## Python 3.14

Установщик содержит портативный Python runtime для запуска скриптов сборки.
Python распространяется по лицензии Python Software Foundation.

Полный текст: [`LICENSES/Python-LICENSE.txt`](LICENSES/Python-LICENSE.txt).
Официальный сайт: https://www.python.org/

## Microsoft Visual C++ Runtime

Порт включает runtime-DLL Microsoft Visual C++ Redistributable
(`vcruntime140*.dll`, `msvcp140*.dll`, `concrt140.dll`). Они
распространяются по условиям лицензии Microsoft Visual Studio.

Copyright (c) Microsoft Corporation. All rights reserved.
Условия: https://visualstudio.microsoft.com/license-terms/

## Игровые данные

`transformers_dotm.exe`, delta-патчи и русская локализация являются
производными игровых данных и не покрываются какой-либо открытой лицензией.
Они распространяются только в Release-ассете и только для владельцев
легальной копии игры. См. [docs/LEGAL.md](docs/LEGAL.md).
