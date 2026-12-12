[English version](PAYLOAD.en.md)

# Payload, установщик и состав релиза

## 1. Что скачивает игрок

В разделе **Releases** лежит `DOTM_Setup.zip`; внутри — один файл,
`DOTM_Setup.exe`. Это самораспаковывающийся 7-Zip SFX-архив с внутренним
лаунчером `DotmSetup.exe` и папкой `payload`. ZIP — стандартная обёртка
релиза; повторно exe в нём не сжимается.

| Параметр | Значение |
|---|---|
| В ZIP | `DOTM_Setup.exe` (один файл) |
| Внутри exe | `DotmSetup.exe` + `payload/` (около 750 файлов) |
| Payload в распакованном виде | около 200 МБ |
| Игровые данные | нет `default.xex`, нет полных `*.xxx`, только delta-патчи |

Точные размеры и SHA256 указаны в описании релиза. Публикуемый
`DOTM_Setup.zip`: 91 931 032 байт (87,7 МБ), SHA256
`3a1462db090802476c9acf36c8a773a7813588967f7f34a8a4a12a144c0e2271`.
Вложенный `DOTM_Setup.exe`: 91 930 870 байт (87,7 МБ), SHA256
`46ec7fe73ee739edae06d3b2c5417ddbfcff2da82004722f1d131386e3a93e72`.
Проверка:

```bat
certutil -hashfile DOTM_Setup.zip SHA256
7z l DOTM_Setup.zip
7z x DOTM_Setup.zip -osetup
certutil -hashfile setup\DOTM_Setup.exe SHA256
7z l setup\DOTM_Setup.exe
7z t setup\DOTM_Setup.exe
```

Внутри служебного `DotmSetup.exe` игровых данных нет. В SFX-файле лежит
`payload` с перекомпилированным портом, delta-пакком и русскими правками.
Это производные игровых данных; см. [LEGAL.md](LEGAL.md). Установщик не
подписан, поэтому SmartScreen может предупредить.

## 2. Состав payload

| Папка | Содержимое |
|---|---|
| `payload/python/` | компактный Python 3.14: интерпретатор, DLL и стандартная библиотека |
| `payload/tools/` | `builder/build_game.py`, `builder/delta.py`, `builder/port_files.py`, `builder/toolchain.py`, `check_ru.py`, `update_runtime_hashes.py`, `switch_language.ps1`, `ru/coalx.py`, `xdvdfs.py` |
| `payload/port/` | `transformers_dotm.exe`, `rex*.dll`, SDL3/Tracy, MSVC runtime, `transformers_dotm.toml`; `dotm.ico`, если есть в сборке (иначе берётся из `assets/`). `texture_quality.cfg` в payload нет — его создаёт сам порт при первом изменении качества текстур |
| `payload/pack/` | `manifest.json` и 100 delta-патчей |
| `payload/examples/` | шаблон `transformers_dotm.toml` |
| `payload/assets/` | README и необязательная иконка |

`payload/pack` не содержит полных игровых файлов. Каждый патч — это дельта
между стоковым файлом из вашего ISO и русской версией; новые файлы
(`Startup_RUS.xxx`, `Coalesced.RUS`) хранятся в патче как сжатый литерал.
Поэтому setup нельзя использовать без вашего ISO.

## 3. Что делает установщик

1. Проверяет, что папка установки пуста или не существует.
2. Читает ISO через XDVDFS, находит XGD-раздел и корневую директорию.
3. Извлекает файлы игры (около 2331 файла), пропуская `$SystemUpdate`.
   `default.xex` остаётся ровно таким, каким был в ISO.
4. Сохраняет стоковые шрифты и 93 изменённых пакета субтитров в
   `<игра>/TransGame/CookedXenon/_lang_stock/`.
5. Применяет `payload/pack` к `<игра>/TransGame`: русские `Coalesced.ini`,
   `Coalesced.RUS`, `Startup_RUS.xxx`, шрифты и 93 пакета субтитров.
6. Сохраняет русские версии тех же файлов в `_lang_rus/` (на NTFS —
   жёсткими ссылками).
7. Считает SHA1 установленных `Coalesced.ini` и `Coalesced.int` и пишет их в
   `<игра>/dotm_runtime.ini`.
8. Копирует `payload/port/*` в `<игра>/Binaries/`. Из шаблона создаётся
   `Binaries/transformers_dotm.toml` с заменой `{{GAME_ROOT}}` на реальный
   путь и `user_language = 12`.
9. Копирует в корень игры `SwitchLanguage.ps1` и `SwitchLanguage.cmd` —
   переключатель языка без переустановки.
10. Дублирует ролики: для каждого `X.bik` создаёт `X_360.bik` и
    `X_360_INT.bik` — их ищет PC-ветка.
11. Создаёт ярлык на рабочем столе.
12. Запускает `tools/check_ru.py` и пишет лог `%TEMP%\DotmSetup.log`;
    последняя строка — `RESULT: OK` или `RESULT: FAIL`.

`default.xex` **не модифицируется** и не копируется из payload. Порт при
запуске сам подставляет в гостевую память строку платформы `WIN` и SHA1
Coalesced из `dotm_runtime.ini`. Патч swap/present уже вкомпилирован в
публичный порт, поэтому игроку не нужны ни `xextool`, ни патченный xex.

Путь установки может быть любым: TOML и `dotm_runtime.ini` генерируются под
него.

### Автоматический режим

```bat
7z x DOTM_Setup.exe -osetup
setup\DotmSetup.exe auto "<путь к ISO>" "<путь к папке установки>"
```

Лог: `%TEMP%\DotmSetup.log`. Код возврата 0 — успех.

### Смена языка

После установки в корне игры лежат `SwitchLanguage.cmd` и
`SwitchLanguage.ps1`. Скрипт меняет `user_language` и `Language=` в двух
блоках `Coalesced.ini`, возвращает нужные шрифты/субтитры из `_lang_stock`
или `_lang_rus` и пересчитывает `dotm_runtime.ini`. Поддерживаются
русский, английский, немецкий, французский, испанский и итальянский.
Подробности: [LANGUAGE.md](LANGUAGE.md).

## 4. Ручная установка без лаунчера

Если не хотите запускать неподписанный SFX:

1. Распакуйте `DOTM_Setup.zip` обычным ZIP-архиватором, затем
   `DOTM_Setup.exe` любым 7-Zip.
2. Запустите встроенный сборщик с тем же Python, который лежит в payload:

   ```bat
   cd setup
   payload\python\python.exe payload\tools\builder\build_game.py install ^
       --iso "<путь к ISO>" ^
       --out "<путь к папке установки>" ^
       --pack payload\pack ^
       --port-dir payload\port ^
       --no-runtime --language 12
   ```

3. Проверьте установку:

   ```bat
   payload\python\python.exe payload\tools\check_ru.py --game-root "<папка установки>"
   ```

`build_game.py` делает всё то же, что лаунчер: извлекает ISO, применяет
delta-пак, копирует порт, пишет `dotm_runtime.ini`, дублирует ролики и
проверяет результат.

## 5. Сборка payload из исходников

`payload` собирается из готовой сборки порта и уже созданного delta-пакка:

```bat
py -3 tools\make_payload.py ^
    --port-dir "out\build\win-amd64\Release" ^
    --pack tools\builder\pack ^
    --out payload
```

Скрипт:

- копирует exe, DLL и `dotm.ico`, если они есть в сборке порта (иконка
  берётся из порта, затем из `assets/dotm.ico`);
- добавляет DLL Visual C++ Runtime (автопоиск в Visual Studio, либо
  `--runtime-dir`, либо `--no-runtime`);
- создаёт `payload/port/transformers_dotm.toml` из
  `examples/transformers_dotm.toml` с `{{GAME_ROOT}}` и `user_language = 12`;
- копирует скрипты сборщика и проверки;
- копирует компактный Python (`--no-python` — для локального теста с
  системным Python);
- копирует delta-пакк без `__pycache__`;
- **не копирует** `default.xex`, ISO или полные игровые файлы.

Delta-пакк создаётся отдельно из вашего ISO и подготовленного русского
оверлея:

```bat
py -3 tools\builder\make_pack.py --iso "<путь к ISO>" --target-root "<оверлей>" ^
    --out tools\builder\pack
```

## 6. Сборка установщика

Сначала скомпилируйте лаунчер (нужен .NET Framework 4.x, он есть в Windows
10/11):

```bat
py -3 tools\installer\build_launcher.py
```

Затем соберите SFX:

```bat
py -3 tools\installer\make_setup.py --payload payload --out dist\DOTM_Setup.exe
```

Скрипт:

1. копирует `DotmSetup.exe` и `payload` во временную папку;
2. пакует в 7z (`-mx=9 -ms=on`, BCJ2);
3. проверяет наличие `payload/port/transformers_dotm.exe`,
   `payload/pack/manifest.json`, `payload/python/python.exe`,
   `payload/tools/builder/build_game.py` и отсутствие `payload/xex/default.xex`;
4. приклеивает SFX-префикс `sfx_prefix.bin`;
5. проверяет готовый exe через `7z t`;
6. создаёт рядом `DOTM_Setup.zip` с одним `DOTM_Setup.exe` (без повторного
   сжатия, `-mx=0`) и проверяет его содержимое через `7z l`.

Нужен 7-Zip (`7z.exe`) в `PATH` или `--sevenzip`. Флаг `--no-zip`
отключает ZIP, `--zip-out` задаёт другое имя.

## 7. Целостность

- SHA256 `DOTM_Setup.zip` и вложенного `DOTM_Setup.exe` — в описании
  релиза.
- `check_ru.py` проверяет наличие файлов, выбранный в TOML язык и
  соответствующие ему `Startup_*.xxx`/`Coalesced.*`, `Language=` в двух
  блоках `Coalesced.ini`, размер и сигнатуру стокового `default.xex`, а
  также совпадение SHA1 в `dotm_runtime.ini` с установленными
  `Coalesced.ini`/`.int`.
- Ключевые хэши русских файлов — в [RU.md](RU.md#2-состав-русских-файлов).

Если хэши не совпадают, файл повреждён или заменён. Переустановите игру из
исходного ISO и релизного установщика. Локальная пересборка setup из того же
payload может отличаться на несколько байт из-за меток времени 7-Zip — в
этом случае сверяйте список файлов и хэши ключевых файлов, а не хэш exe
или zip.

## 8. Что не публиковать в git

`payload`, `tools/builder/pack`, `RU_Pack`, `dist`, `DOTM_Setup.exe` и
`DOTM_Setup.zip` не коммитятся: в них производные игровых данных. Для
GitHub используйте Release-ассет, а не коммит. См. [LEGAL.md](LEGAL.md) и
[RELEASE.md](../RELEASE.md).
