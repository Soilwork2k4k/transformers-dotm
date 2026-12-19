[English version](BUILD.en.md)

# Сборка из исходников

Порт собирается из **вашего** дампа: ReXGlue перекомпилирует игровые функции
в C++ и линкует их с хостом. Готовый `default.xex` и сгенерированный код в
репозиторий не входят.

## Что нужно

- Windows 10/11 x64 (поддерживаемая платформа; D3D12).
- Visual Studio 2022 (или новее) с компонентами:
  - «Desktop development with C++»;
  - Windows 10/11 SDK;
  - «C++ Clang tools for Windows» (LLVM).
- CMake 3.25+ и Ninja (обычно ставятся вместе с VS или CMake).
- ReXGlue SDK **0.15.0** (win-amd64).
- Python 3.11+ для скриптов из `tools/`.
- 7-Zip — только если собираете установщик.

Проверка окружения:

```bat
set REXSDK_DIR=<путь>\rexglue-sdk-0.15.0\win-amd64
check_env.cmd
```

## Окружение сборки

`build.cmd` сам ищет Visual Studio через `vswhere.exe`, CMake и Ninja в
составе VS, а также Windows SDK. Если компоненты лежат нестандартно, задайте
пути вручную:

```bat
set VS_PATH=<путь>\Microsoft Visual Studio\2022\Community
set WINSDK=<путь>\Windows Kits\10
set WINSDKARCH=<путь>\Windows Kits\10\Lib\<версия>\ucrt\x64
```

`build.cmd` вызывает `vcvars64.bat` **без перенаправления вывода**. Не
добавляйте `>nul` и не запускайте скрипт с общим `> log.txt`: `vcvars`
внутри сам захватывает stdout, и при перенаправлении `INCLUDE`/`LIB`
остаются пустыми. Симптом — `could not open 'kernel32.lib'`.

Если используется отдельный NuGet Windows SDK, укажите `WINSDK` (заголовки и
`ucrt`) и `WINSDKARCH` (библиотеки `x64`). `build.cmd` также подхватывает
папки `..\winsdk\sdk` и `..\winsdk\sdkx64` рядом с репозиторием.

## Дамп игры

Нужна ваша легальная копия игры для Xbox 360. Из неё нужны:

- `default.xex` (базовая версия, TU0);
- папка `TransGame` целиком.

Размер базового `default.xex` — 26 591 232 байта. Файл, извлечённый из ISO,
зашифрован и сжат (MD5 `edb34f6447e533b8e9ce405e4907c625`). Для codegen нужен
расшифрованный образ того же размера (MD5
`7b13fbf05f6e2bf692676d6b3fe049fd`). Подойдёт любой инструмент, который
умеет распаковывать XEX2; `xextool` — один из вариантов. В репозиторий он не
входит и игрокам не нужен.

Публичный порт уже собран из образа с патчем swap/present. Для локальной
сборки примените этот патч к расшифрованному файлу **до codegen**:

```bat
py -3 tools\patch_xex.py --input decrypted.xex --output build.xex
```

`patch_xex.py` меняет строку платформы и инструкцию swap; SHA1-слоты
Coalesced при сборке не нужны, потому что порт обновляет их в памяти из
`dotm_runtime.ini`. Исходный `default.xex` в папке игры при этом не
меняется.

Укажите манифесту папку игры и patched-xex для codegen:

```bat
py -3 tools\configure_manifest.py --game-root "<папка игры>" --xex build.xex
```

`game_root` нужен codegen для поиска ресурсов, `file_path` указывает на
`build.xex`. Оба пути записываются относительно
`transformers_dotm_manifest.toml`.

Если патчить xex не хочется, можно собрать порт из стокового
расшифрованного образа: строка платформы и SHA1 всё равно будут
исправлены при запуске, но режим презентации останется консольным. Для
публичного порта используется вариант с патчем swap.

## Сборка

Из обычного cmd (скрипт сам попробует найти MSVC через vswhere):

```bat
set REXSDK_DIR=<путь>\rexglue-sdk-0.15.0\win-amd64
build.cmd
```

Или вручную:

```bat
cmake --preset win-amd64 -DCMAKE_PREFIX_PATH="%REXSDK_DIR%"
cmake --build --preset win-amd64-release --parallel
```

Результат:

```
out\build\win-amd64\Release\transformers_dotm.exe
out\build\win-amd64\Release\*.dll
```

`rexglue codegen` запускается автоматически как часть сборки. Первый запуск
долгий: он анализирует xex и генерирует C++ в `generated/`. Папка
`generated/` не коммитится — она создаётся из вашего дампа. Сразу после
codegen, до компиляции, сборка применяет патч базы рендера на 960×540
через `tools/patch_render_540p.cmake`; он идемпотентен и применяется
заново автоматически, если сгенерированные исходники изменились.

## Если что-то не собирается

| Ошибка | Что проверить |
|---|---|
| `clang` not found | установить LLVM/Clang в VS или добавить `...\VC\Tools\Llvm\x64\bin` в `PATH` |
| `rexglueConfig.cmake` not found | `REXSDK_DIR` должен указывать на `...\rexglue-sdk-0.15.0\win-amd64` |
| codegen: unsupported xex / bad magic | взят TU1, зашифрованный файл или повреждённый дамп; нужен расшифрованный TU0 |
| ошибки про `generated/...` | удалить `out/` и `generated/`, перезапустить CMake |
| `could not open 'kernel32.lib'` | не задан Windows SDK: укажите `WINSDK`/`WINSDKARCH` или запустите из «x64 Native Tools Command Prompt» |
| `vswhere` ничего не находит | VS установлена нестандартно; задайте `VS_PATH` |
| `INCLUDE`/`LIB` пустые после vcvars | не перенаправляйте вывод `vcvars64.bat` (никаких `>nul`, `>log.txt`) |

## Иконка

`assets/dotm.ico` в репозитории нет: официальная иконка — игровой ресурс.
Если хотите свою, положите файл `assets/dotm.ico`; CMake подхватит его
автоматически, а `make_payload.py` положит его в `payload/port` для ярлыка.
Без иконки exe соберётся без иконки; установщик тогда возьмёт `dotm.ico` из
вашей установленной игры, если он там есть.

## Локальный запуск и установка

Собранный exe ищет `default.xex` в своей папке или на уровень выше, если
запущен из `Binaries`. Быстрый способ проверить полный цикл — собрать
установку из ISO во временную папку:

```bat
py -3 tools\builder\build_game.py install ^
    --iso "<путь к ISO>" ^
    --out "<временная папка>" ^
    --pack tools\builder\pack ^
    --port-dir "out\build\win-amd64\Release" ^
    --no-runtime --no-shortcut
```

Либо соберите payload и установщик по [PAYLOAD.md](PAYLOAD.md) и установите
игру как обычный игрок.
