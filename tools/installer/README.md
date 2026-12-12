[English version](README.en.md)

# Установщик

`DotmSetup.exe` — небольшой .NET-лаунчер. Он:

- показывает выбор ISO и папки установки (или работает в режиме `auto`);
- запускает встроенный `payload/tools/builder/build_game.py`;
- показывает лог установки и пишет `%TEMP%\DotmSetup.log`.

Сам лаунчер не читает ISO и не копирует игровые файлы. Всю работу делает
сборщик:

- извлекает файлы игры из ISO;
- сохраняет стоковые и русские языковые файлы в `_lang_stock`/`_lang_rus`;
- применяет `payload/pack` к `TransGame` (русские `Coalesced.ini`,
  `Coalesced.RUS`, `Startup_RUS.xxx`, шрифты, субтитры);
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

Исходник лаунчера — `DotmSetup.cs`. Игровых данных в нём нет. Готовый
`DOTM_Setup.zip` (внутри — `DOTM_Setup.exe`) содержит производные игровых
файлов (delta-патчи и локализацию), поэтому это Release-ассет, а не
содержимое git-репозитория.
См. [../../docs/LEGAL.md](../../docs/LEGAL.md).

## Режимы

- GUI: запустить SFX `DOTM_Setup.exe`, выбрать ISO и пустую папку.
- Автоматический режим внутреннего лаунчера:

  ```bat
  7z x DOTM_Setup.exe -osetup
  setup\DotmSetup.exe auto "<путь к ISO>" "<путь к папке установки>"
  ```

  Лог: `%TEMP%\DotmSetup.log`, последняя строка — `RESULT: OK`/`RESULT: FAIL`.
  Код возврата 0 — успех.

## Сборка лаунчера

Нужен .NET Framework 4.x (есть в Windows 10/11):

```bat
py -3 tools\installer\build_launcher.py
```

Скрипт компилирует `DotmSetup.cs` в `DotmSetup.exe` через `csc.exe` и не
добавляет отладочную информацию.

## Сборка setup

Сначала соберите payload по [../../docs/PAYLOAD.md](../../docs/PAYLOAD.md),
затем:

```bat
py -3 tools\installer\make_setup.py --payload payload --out dist\DOTM_Setup.exe
```

Что делает скрипт:

1. копирует `DotmSetup.exe` и `payload` во временную папку;
2. упаковывает их в 7z (`-mx=9 -ms=on`, с BCJ2);
3. проверяет, что в архиве есть `DotmSetup.exe` в корне,
   `payload/port/transformers_dotm.exe`, `payload/pack/manifest.json`,
   `payload/python/python.exe`, `payload/tools/builder/build_game.py`, и что
   в payload нет `payload/xex/default.xex`;
4. приклеивает `sfx_prefix.bin` к архиву;
5. проверяет готовый exe через `7z t`;
6. создаёт рядом `DOTM_Setup.zip` с одним `DOTM_Setup.exe` (`-mx=0`) и
   проверяет его листинг.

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
- Собранный `payload` (см. `tools/make_payload.py`).
- .NET Framework 4.x для компиляции лаунчера.

## SmartScreen

Установщик не подписан, поэтому Windows может показать предупреждение.
Распакуйте `DOTM_Setup.zip` и проверьте содержимое так:

```bat
7z l DOTM_Setup.exe
7z x DOTM_Setup.exe -ocheck
```

Внутри будут только `DotmSetup.exe` и папка `payload`.
