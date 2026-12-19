[English version](PAYLOAD.en.md)

# Payload, установщик и состав релиза

## 1. Что скачивает игрок

В разделе **Releases** лежит `DOTM_Installer.zip`; внутри — один файл,
`DOTM_Installer.exe`. Это самораспаковывающийся 7-Zip SFX-архив с внутренним
лаунчером `DotmSetup.exe` и папкой `payload`. ZIP — стандартная обёртка
релиза; повторно exe в нём не сжимается.

| Параметр | Значение |
|---|---|
| В ZIP | `DOTM_Installer.exe` (один файл) |
| Внутри exe | `DotmSetup.exe` + `payload/` (770 файлов, 73 папки) |
| Payload в распакованном виде | около 139 МБ |
| Игровые данные | нет `default.xex`, нет полных `*.xxx`, нет `Coalesced.*`; патчи порта — план `portplan`, локализация — план `ruplan` |

Точные размеры и SHA256 лежат в `SHA256SUMS.txt` рядом с установщиком.
Текущая сборка: `DOTM_Installer.exe` — 29 532 081 байт (28,2 МБ), SHA256
`77301763977f0187b9e1adad64da737875dac31aaa2f155a6c21a5a87ec0c917`;
`DOTM_Installer.zip` — 29 532 251 байт (28,2 МБ), SHA256
`def1d348a38ad1f3f7623a628fe02b5d70d123f93f62fc9d0d234030c8b97f0d`.
Проверка:

```bat
certutil -hashfile DOTM_Installer.zip SHA256
7z l DOTM_Installer.zip
7z x DOTM_Installer.zip -osetup
certutil -hashfile setup\DOTM_Installer.exe SHA256
7z l setup\DOTM_Installer.exe
7z t setup\DOTM_Installer.exe
```

Внутри служебного `DotmSetup.exe` игровых данных нет. В SFX-файле лежит
`payload` с перекомпилированным портом, патчами порта `portplan`, планом
локализации `ruplan` и инструментами установки. Это производные игровых
данных; см. [LEGAL.md](LEGAL.md).
Установщик не подписан, поэтому SmartScreen может предупредить.

## 2. Состав payload

| Папка | Содержимое |
|---|---|
| `payload/python/` | компактный Python 3.14: интерпретатор, DLL и стандартная библиотека |
| `payload/tools/` | `builder/build_game.py`, `builder/port_files.py`, `builder/delta.py`, `builder/toolchain.py`, `builder/ui_strings.py`, `builder/ruplan.py`, `check_ru.py`, `xdvdfs.py`, `switch_language.ps1`, `ru/coalx.py`, `ru/pkg.py`, `ru/lzo1x.py`, `ru/subsrewrite.py`, `ru/upkprops.py` |
| `payload/port/` | `transformers_dotm.exe`, `rex*.dll`, SDL3/Tracy, MSVC runtime, `transformers_dotm.toml`; `dotm.ico`, если есть в сборке (иначе берётся из `assets/`). `texture_quality.cfg` в payload нет — установщик создаёт его со значением `2` (High), если в игре ещё нет сохранённого выбора |
| `payload/portplan/` | `manifest.json` и компактные патчи порта: 60 FPS/PC-настройки графики в `Coalesced.ini`, подписи клавиш HUD в `TransGame.xxx`, PC-ветка меню и экран настроек в `UI_FrontEnd_m.xxx` |
| `payload/ruplan/` | `manifest.json` и компактные данные локализации: 93 таблицы субтитров, 3 набора правок UI/шрифтов (`TransGame.xxx`, `Startup_int.xxx`, `UI_TransEngineFonts_p.xxx`), 2 набора правок `Coalesced`, `Coalesced.RUS`, построение `Startup_RUS.xxx` |
| `payload/examples/` | шаблон `transformers_dotm.toml` |
| `payload/LICENSES/`, notices | лицензии ReXGlue, SDL3, Tracy, Python, 7-Zip и уведомления |

`portplan` и `ruplan` не содержат полных игровых файлов: только компактные
правки и SHA256 стоковых и целевых файлов для проверки. При установке
планы применяются к файлам из вашего ISO; при несовпадении хэшей установка
останавливается. Поэтому setup нельзя использовать без вашего ISO.

## 3. Что делает установщик

1. Спрашивает язык окна (русский или английский) и версию игры: русская
   локализация или оригинальные языковые файлы.
2. Проверяет, что папка установки пуста или не существует.
3. Читает ISO через XDVDFS, находит XGD-раздел и корневую директорию.
4. Извлекает файлы игры (около 2331 файла), пропуская `$SystemUpdate`.
   `default.xex` остаётся ровно таким, каким был в ISO.
5. В обоих режимах применяет `payload/portplan`: 60 FPS и PC-настройки
   графики в `Coalesced.ini`, PC-ветку меню и экран настроек в
   `UI_FrontEnd_m.xxx`, подписи клавиш HUD в `TransGame.xxx`. В русском
   режиме сначала сохраняет стоковые языковые файлы в
   `<игра>/TransGame/CookedXenon/_lang_stock/`, затем поверх `portplan`
   применяет локализацию `ruplan` (субтитры, шрифты, `Coalesced.RUS`,
   `Startup_RUS.xxx`, выбор языка) и сохраняет результат в `_lang_rus/`
   (на NTFS — жёсткими ссылками). В режиме оригинала языковые файлы не
   меняются.
6. Добавляет подписи PC-экрана настроек в каждый стоковый `Coalesced.*`
   (`int`, `DEU`, `FRA`, `ESN`, `ITA`), чтобы меню графики работало на всех
   шести языках. В русском `Coalesced.RUS` они уже есть.
7. Считает SHA1 установленных `Coalesced.ini` и `Coalesced.int` и пишет их в
   `<игра>/dotm_runtime.ini`.
8. Копирует `payload/port/*` в `<игра>/Binaries/`. Из шаблона создаётся
   `Binaries/transformers_dotm.toml` с заменой `{{GAME_ROOT}}` на реальный
   путь и нужным `user_language` (12 для русского, 1 для оригинала).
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
7z x DOTM_Installer.exe -osetup
setup\DotmSetup.exe auto "<путь к ISO>" "<путь к папке установки>" ru
```

Последний аргумент — `ru` или `original`; по умолчанию `ru`. Язык окна
можно задать заранее через `--lang ru` или `--lang en`. Лог:
`%TEMP%\DotmSetup.log`. Код возврата 0 — успех.

### Смена языка

После установки в корне игры лежат `SwitchLanguage.cmd` и
`SwitchLanguage.ps1`. Скрипт меняет `user_language` и `Language=` в двух
блоках `Coalesced.ini`, возвращает нужные шрифты/субтитры из `_lang_stock`
или `_lang_rus` и пересчитывает `dotm_runtime.ini`. Поддерживаются
русский, английский, немецкий, французский, испанский и итальянский;
PC-экран настроек и ограничение 60 FPS из `portplan` продолжают работать
на любом языке. Подробности: [LANGUAGE.md](LANGUAGE.md).

## 4. Ручная установка без лаунчера

Если не хотите запускать неподписанный SFX:

1. Распакуйте `DOTM_Installer.zip` обычным ZIP-архиватором, затем
   `DOTM_Installer.exe` любым 7-Zip.
2. Запустите встроенный сборщик с тем же Python, который лежит в payload:

   ```bat
   cd setup
   payload\python\python.exe payload\tools\builder\build_game.py install ^
       --iso "<путь к ISO>" ^
       --out "<путь к папке установки>" ^
       --portplan payload\portplan ^
       --ruplan payload\ruplan ^
       --mode ru ^
       --port-dir payload\port ^
       --no-runtime --language 12
   ```

   Для оригинальных файлов: `--portplan payload\portplan --mode original
   --language 1` (без `--ruplan`). План порта применяется в обоих режимах,
   поэтому PC-экран настроек и 60 FPS работают и там.

3. Проверьте установку:

   ```bat
   payload\python\python.exe payload\tools\check_ru.py --game-root "<папка установки>"
   ```

`build_game.py` делает всё то же, что лаунчер: извлекает ISO, применяет
план порта в обоих режимах, в русском режиме накладывает план локализации,
копирует порт, пишет `dotm_runtime.ini`, дублирует ролики и проверяет
результат.

## 5. Сборка планов и установщика

Планы порта и локализации собираются из вашего ISO и подготовленного
русского оверлея:

```bat
py -3 tools\builder\make_ruplan.py --iso "<путь к ISO>" ^
    --overlay "<оверлей>" --out payload_builder\ruplan ^
    --port-out payload_builder\portplan
```

Установщик собирается одной командой из готовой сборки порта:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

Скрипт:

- пересобирает лаунчер `tools\installer\build_launcher.py` (фон встроен
  ресурсом `InstallBg`; `--skip-launcher` оставляет текущий exe);
- готовит payload: порт с runtime DLL, `portplan`, `ruplan`, модули сборщика,
  Python (`--no-python` — для локального теста с системным Python),
  лицензии;
- вызывает `tools\installer\make_setup.py`, который пакует всё в 7z
  (`-mx=9 -ms=on`), проверяет состав, приклеивает SFX-префикс
  `sfx_prefix.bin` и создаёт `DOTM_Installer.zip` (без повторного сжатия);
- проверяет отсутствие игровых данных и локальных путей в payload;
- пишет `SHA256SUMS.txt`.

Результат по умолчанию: `dist_installer\DOTM_Installer.exe`,
`DOTM_Installer.zip` и `SHA256SUMS.txt`. Нужен 7-Zip (`7z.exe`) в `PATH`
или `--sevenzip`.

Старый delta-пак и сборка `make_payload.py` + `make_setup.py` сохранены для
совместимости со старым `DOTM_Setup.exe`; текущий установщик использует
`portplan` и `ruplan`.

## 6. Целостность

- Размеры и SHA256 `DOTM_Installer.exe`/`.zip` — в `SHA256SUMS.txt` и в
  описании релиза.
- `check_ru.py` проверяет наличие файлов, выбранный в TOML язык и
  соответствующие ему `Startup_*.xxx`/`Coalesced.*`, `Language=` в двух
  блоках `Coalesced.ini`, размер и сигнатуру стокового `default.xex`, а
  также совпадение SHA1 в `dotm_runtime.ini` с установленными
  `Coalesced.ini`/`.int`.
- SHA256 стоковых и целевых файлов — в
  [RU.md](RU.md#2-состав-планов-порта-и-локализации) и в
  `payload/portplan/manifest.json` / `payload/ruplan/manifest.json`.

Если хэши не совпадают, файл повреждён или заменён. Переустановите игру из
исходного ISO и релизного установщика. Локальная пересборка setup из того же
payload может отличаться на несколько байт из-за меток времени 7-Zip — в
этом случае сверяйте список файлов и хэши ключевых файлов, а не хэш exe
или zip.

## 7. Что не публиковать в git

`payload`, `payload_builder`, `dist_installer`, `dist_builder`, `dist`,
`tools/builder/pack`, `portplan`, `ruplan`, `DOTM_Installer.exe` и
`DOTM_Installer.zip` не коммитятся: в них производные игровых данных. Для
GitHub используйте Release-ассет, а не коммит. См. [LEGAL.md](LEGAL.md) и
[RELEASE.md](../RELEASE.md).
