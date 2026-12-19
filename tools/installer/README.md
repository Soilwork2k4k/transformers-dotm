[English version](README.en.md)

# Установщик

`DotmSetup.exe` — небольшой .NET-лаунчер в стиле главного меню игры. Он:

- предлагает выбрать язык окна: русский или английский;
- показывает выбор ISO, папки установки и версии игры: русская локализация
  или оригинальные файлы (либо работает в режиме `auto`);
- запускает встроенный `payload/tools/builder/build_game.py`;
- показывает лог установки и пишет `%TEMP%\DotmSetup.log`.

Сам лаунчер не читает ISO и не копирует игровые файлы. Всю работу делает
сборщик:

- извлекает файлы игры из ISO;
- в обоих режимах применяет `payload/portplan` (PC-настройки графики/60 FPS
  в `Coalesced.ini`, PC-ветка меню и экран настроек, подписи клавиш HUD);
- добавляет подписи PC-экрана настроек в каждый стоковый `Coalesced.*`,
  чтобы экран графики работал на всех шести языках;
- сохраняет стоковые и русские языковые файлы в `_lang_stock`/`_lang_rus`;
- в русском режиме поверх накладывает `payload/ruplan` (субтитры, шрифты,
  `Coalesced.RUS`, `Startup_RUS.xxx`, выбор языка);
- в режиме оригинала оставляет стоковые языковые файлы;
- копирует `payload/port` в `Binaries`;
- пишет `dotm_runtime.ini` с SHA1 `Coalesced.ini`/`.int`;
- кладёт в корень игры `SwitchLanguage.cmd` для смены языка;
- дублирует ролики `X.bik` → `X_360.bik` и `X_360_INT.bik`;
- создаёт ярлык и проверяет установку.

## Требования к ПК игрока

Лаунчер и игра рассчитаны на:

- Windows 10 (1909+) или Windows 11, x64;
- процессор с AVX (Intel Haswell / AMD Bulldozer или новее);
- видеокарту и драйвер с Direct3D 12 (Shader Model 6.0);
- 8 ГБ оперативной памяти;
- около 10 ГБ свободного места для игры (плюс место под ISO и временную
  распаковку payload в `%TEMP%`).

Дополнительно ставить ничего не нужно:

- Python 3.14 и Visual C++ Runtime входят в payload;
- 7-Zip не нужен — установщик самораспаковывающийся;
- .NET Framework 4.x уже есть в Windows 10/11 — он нужен только самому
  лаунчеру.

Если игра ставится в `Program Files`, для смены языка запускайте
`SwitchLanguage.cmd` от имени администратора.

`default.xex` **не заменяется** и не входит в payload. Порт применяет
строку платформы и SHA1 в памяти при запуске.

Исходник лаунчера — `DotmSetup.cs`; фон окна встроен ресурсом `InstallBg`
из `assets/installer/background.png`. Игровых данных в нём нет. Готовый
`DOTM_Installer.zip` (внутри — `DOTM_Installer.exe`) содержит производные
игровых файлов (порт, патчи порта `portplan` и план локализации `ruplan`),
поэтому это Release-ассет, а не содержимое git-репозитория.
См. [../../docs/LEGAL.md](../../docs/LEGAL.md).

## Режимы

- GUI: запустить SFX `DOTM_Installer.exe`, выбрать язык окна, ISO, пустую
  папку и версию игры.
- Автоматический режим внутреннего лаунчера:

  ```bat
  7z x DOTM_Installer.exe -osetup
  setup\DotmSetup.exe auto "<путь к ISO>" "<путь к папке установки>" ru
  ```

  Последний аргумент — `ru` или `original`; по умолчанию `ru`. Язык окна
  задаётся через `--lang ru` или `--lang en` перед `auto`.
  Лог: `%TEMP%\DotmSetup.log`, последняя строка — `RESULT: OK`/`RESULT: FAIL`.
  Код возврата 0 — успех.

## Сборка лаунчера

Нужен .NET Framework 4.x (есть в Windows 10/11):

```bat
py -3 tools\installer\build_launcher.py
```

Скрипт компилирует `DotmSetup.cs` в `DotmSetup.exe` через `csc.exe`, встраивает
фон `assets/installer/background.png` как ресурс `InstallBg` и не добавляет
отладочную информацию.

## Сборка установщика

Рекомендуемый способ — одна команда из корня проекта:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

Скрипт сам пересобирает лаунчер, готовит payload с портом, `portplan`,
`ruplan`, Python и лицензиями, затем вызывает `make_setup.py`. Результат:
`dist_installer\DOTM_Installer.exe`, `DOTM_Installer.zip` и
`SHA256SUMS.txt`.

Можно собрать SFX и вручную, если payload уже подготовлен:

```bat
py -3 tools\installer\make_setup.py --payload payload --out dist_installer\DOTM_Installer.exe
```

Что делает `make_setup.py`:

1. копирует `DotmSetup.exe` и `payload` во временную папку;
2. упаковывает их в 7z (`-mx=9 -ms=on`, с BCJ2);
3. проверяет, что в архиве есть `DotmSetup.exe` в корне,
   `payload/port/transformers_dotm.exe`, `payload/portplan/manifest.json`,
   `payload/ruplan/manifest.json` (или `payload/pack/manifest.json` для
   старого delta-пака),
   `payload/python/python.exe`, `payload/tools/builder/build_game.py`, и что
   в payload нет игровых данных и локальных путей;
4. приклеивает `sfx_prefix.bin` к архиву;
5. проверяет готовый exe через `7z t`;
6. создаёт рядом `DOTM_Installer.zip` с одним `DOTM_Installer.exe` (`-mx=0`)
   и проверяет его листинг.

ZIP можно отключить флагом `--no-zip` или переименовать через `--zip-out`.

`sfx_prefix.bin` — 7-Zip SFX-модуль с конфигом:

```
;!@Install@!UTF-8!
RunProgram="DotmSetup.exe"
;!@InstallEnd@!
```

Он распаковывает архив во временную папку и запускает `DotmSetup.exe`.

## Требования

- 7-Zip (`7z.exe`) в `PATH` или `--sevenzip "C:\Program Files\7-Zip\7z.exe"`.
- Собранный порт, `payload_builder/portplan` и `payload_builder/ruplan`
  (см. `tools/make_installer.py`).
- .NET Framework 4.x для компиляции лаунчера.

## SmartScreen

Установщик не подписан, поэтому Windows может показать предупреждение.
Распакуйте `DOTM_Installer.zip` и проверьте содержимое так:

```bat
7z l DOTM_Installer.exe
7z x DOTM_Installer.exe -ocheck
```

Внутри будут только `DotmSetup.exe` и папка `payload`.
