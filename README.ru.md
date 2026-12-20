[English version](README.md)

# Transformers: Dark of the Moon — PC-порт на ReXGlue

<a href="https://recomplauncher.com/game/transformers-dotm"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

> **Не используете RecompLauncher?** Скачайте standalone-релиз
> [`v1.1.6`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/v1.1.6)
> и запустите его `DOTM_Installer.zip`. Архивы `v1.2.0` — это сборки только
> для RecompLauncher: их `DOTM.exe` / `dotm.sh` — обёртка, которая без
> Set Up в RecompLauncher игру не откроет. Тот же `DOTM_Installer.zip`
> прикреплён к `v1.2.0` для удобства.

Неофициальный PC-порт **Transformers: Dark of the Moon** (Xbox 360) на
[ReXGlue](https://github.com/rexglue/rexglue) 0.15.0 с полностью русским
интерфейсом, субтитрами и шрифтами. Официального русского издания игры не
существует: текст, шрифты и UI-пакеты подготовлены вручную.

**Для игроков:** готовый установщик лежит в standalone-релизе
[`v1.1.6`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/v1.1.6)
(`DOTM_Installer.zip`, внутри — `DOTM_Installer.exe`). Он извлекает игру из
вашего ISO, ставит порт и по выбору применяет русскую локализацию или
оставляет оригинальные языки; создаёт ярлык и пишет лог. `default.xex`
остаётся стоковым: все необходимые правки порт применяет в памяти при
запуске. Подробно: [README_INSTALLER.md](README_INSTALLER.md).

**RecompLauncher:** порт доступен в
[RecompLauncher](https://recomplauncher.com/game/transformers-dotm). В архивах
для лаунчера рядом с портом лежит `recomplauncher.json`, а игра
распаковывается из вашего базового `.iso` на шаге Set Up. Подробно:
[README_RECOMPLAUNCHER.md](README_RECOMPLAUNCHER.md).

**Linux:** отдельный предварительный релиз
[`beta-0.2`](https://github.com/Soilwork2k4k/transformers-dotm/releases/tag/beta-0.2)
содержит `DOTM_Linux_beta_0.2.tar.gz` — Linux-порт (Vulkan); требования и
установка: [README_LINUX.md](README_LINUX.md).

> **В git-репозитории нет игровых данных.** Нет `default.xex`, ISO, `*.xxx`,
> `Coalesced.*`, готового `payload` и собранного exe порта. В репозитории
> только исходники порта, инструменты, документация и установщик без игровых
> файлов. Игровые файлы и локализация распространяются отдельным релизом;
> подробности — в [docs/LEGAL.md](docs/LEGAL.md).

## Возможности

- ReXGlue 0.15.0, Windows x64, D3D12.
- Рендер 1920×1080 нативно: база движка 960×540, `resolution_scale` ×2
  даёт 1920×1080, FXAA, ограничение 60 fps, текстуры High, анизотропия 16×
  и увеличенный кэш текстур.
- Клавиатура и мышь; все бинды меняются в `Binaries/transformers_dotm.toml`.
- Экран графики в меню игры (**Settings → Graphics**, в русском интерфейсе —
  «Настройки» → «Графика»): качество текстур Low/Medium/High, разрешение,
  полный экран/окно, VSync, лимит FPS, анизотропная фильтрация. Экран
  настроек и ограничение 60 FPS работают на всех языках: English, Deutsch,
  Français, Español, Italiano и русском. Выбор сохраняется в
  `Binaries/transformers_dotm.toml`, качество текстур — в
  `Binaries/texture_quality.cfg` (применяется после перезапуска).
- Панель настроек порта по **F3** (ReXGlue): все ключи TOML, включая MSAA,
  FXAA и масштаб отрисовки; изменения применяются сразу, на диск — кнопкой
  **Save to config**.
- PC-ветка меню (`mc_menuMainPC`) и общее для всех языков PC-меню настроек
  с подписями на шести языках.
- Русский язык целиком: меню, HUD, испытания, достижения, описания оружия и
  персонажей, субтитры 93 переведённых пакетов (проверены все 101),
  кириллические шрифты.
- Голос в роликах: русской озвучки не существует, поэтому в русском режиме
  используется оригинальная английская голосовая дорожка (музыка и эффекты
  не меняются).
- Установщик с автоматической установкой из ISO в любую папку, с выбором
  языка окна и версии игры (русская локализация или оригинальные файлы):
  путь подставляется в TOML, ярлык создаётся сам.
- Смена языка после установки: `SwitchLanguage.cmd` (русский, английский,
  немецкий, французский, испанский, итальянский).

Онлайн-режимы Xbox Live не работают: на PC нет инфраструктуры Xbox Live.

## Для игроков: установка

### Что нужно

- Windows 10 (1909 или новее) / Windows 11 x64.
- Процессор с поддержкой AVX (Intel Haswell / AMD Bulldozer или новее).
- Видеокарта и драйвер с поддержкой Direct3D 12 (Shader Model 6.0).
- 8 ГБ оперативной памяти.
- Около 10 ГБ свободного места для установки (игра занимает примерно
  8 ГБ) плюс место под ваш ISO. Установщик временно распаковывает payload
  в `%TEMP%`.
- Собственный образ игры для Xbox 360 (ISO, базовая версия TU0). Образ в
  комплект не входит.
- Python, 7-Zip, Visual C++ Redistributable и .NET отдельно ставить не
  нужно: Python и runtime-библиотеки входят в установщик, .NET Framework
  4.x уже есть в Windows 10/11, а установщик самораспаковывающийся.

### Шаги

1. Скачайте `DOTM_Installer.zip` из **Releases** и распакуйте его.
2. Проверьте контрольную сумму архива:

   ```bat
   certutil -hashfile DOTM_Installer.zip SHA256
   ```

   SHA256 файлов лежат в `SHA256SUMS.txt` рядом с установщиком.

3. При желании проверьте и сам установщик:

   ```bat
   certutil -hashfile DOTM_Installer.exe SHA256
   ```

4. Запустите `DOTM_Installer.exe`.
5. Выберите язык окна установки — русский или английский.
6. Укажите ISO игры и пустую папку установки, например
   `<диск>\Games\Transformers Dark of the Moon`.
7. Выберите версию игры: **русская локализация** или **оригинальные
   файлы**, затем нажмите **Установить**.
8. Дождитесь сообщения об успехе и запустите ярлык на рабочем столе или
   `<игра>\Binaries\transformers_dotm.exe`.

Установщик сам:

- читает ISO и извлекает файлы игры;
- **не заменяет** `default.xex`: он остаётся таким, каким был в ISO;
- в обоих режимах применяет патчи порта из `portplan`: 60 FPS и PC-настройки
  графики в `Coalesced.ini`, PC-ветку меню и подписи клавиш HUD;
- в русском режиме дополнительно накладывает локализацию из `ruplan`
  (`Coalesced.RUS`, `Startup_RUS.xxx`, шрифты, 93 изменённых пакета
  субтитров); в режиме оригинала оставляет стоковые файлы English, Deutsch,
  Français, Español и Italiano;
- добавляет подписи PC-экрана настроек в каждый стоковый `Coalesced.*`,
  поэтому экран графики работает на всех языках, а не только в русском;
- ставит порт в `Binaries` и подставляет реальный путь в TOML;
- записывает SHA1 `Coalesced.ini`/`.int` в `dotm_runtime.ini` — порт
  применяет их в памяти при старте;
- создаёт копии роликов `*_360.bik`, которые ищет PC-ветка;
- сохраняет языковые файлы в `_lang_stock`/`_lang_rus` и кладёт в корень
  игры `SwitchLanguage.cmd` для смены языка;
- создаёт ярлык и пишет лог в `%TEMP%\DotmSetup.log` (последняя строка —
  `RESULT: OK` или `RESULT: FAIL`).

Для автоматической установки без диалогов распакуйте ZIP с релизом, затем
сам SFX и запустите внутренний лаунчер:

```bat
7z x DOTM_Installer.exe -osetup
setup\DotmSetup.exe auto "<путь к ISO>" "<путь к папке установки>" ru
```

Последний аргумент — `ru` или `original`; по умолчанию `ru`.

## Управление по умолчанию

| Действие | Клавиши |
|---|---|
| Движение | W / A / S / D |
| Камера | мышь |
| Огонь / прицел | ЛКМ / ПКМ |
| Прыжок / действие (A) | Space |
| Смена оружия (Y) | Q |
| Взаимодействие (X) | R или E |
| Нажатие левого стика | F |
| Левый / правый бампер | C / X |
| D-pad | H / B / V / T |
| Правый стик | стрелки |
| Нажатие правого стика | средняя кнопка мыши |
| Пауза / назад (B) | Esc или G |
| Меню / Start | Enter |
| Панель настроек порта (ReXGlue) | F3 |
| Консоль | F2 |
| Достижения | F4 |

Все бинды меняются в `Binaries/transformers_dotm.toml`; шаблон лежит в
`examples/transformers_dotm.toml`. Все ключи графики (MSAA, FXAA, масштаб,
анизотропия, лимит FPS, разрешение), сохранение настроек и пресеты для
слабого ПК: [docs/GRAPHICS.md](docs/GRAPHICS.md).

## Русский язык

Локализация создана с нуля и входит в установщик. В git-репозитории её нет,
потому что это производные игровых данных. Кратко, что используется:

- `user_language = 12` в `Binaries/transformers_dotm.toml`;
- `TransGame/CookedXenon/Startup_RUS.xxx`;
- `TransGame/Localization/Cooked/Xenon/Coalesced.RUS`;
- `Language=rus` в двух блоках `Coalesced.ini`;
- кириллические шрифты и переведённые UI-пакеты;
- SHA1 `Coalesced.ini`/`.int` из `dotm_runtime.ini`, которые порт
  подставляет в гостевую память при запуске.

Полная инструкция по созданию локализации, правке `Coalesced.ini`/`.int`,
шрифтов, `.xxx` и слотов SHA1: [docs/RU.md](docs/RU.md).

## Смена языка

В установке остаются стоковые English, Deutsch, Français, Español и
Italiano. Переключиться можно без переустановки: в корне игры лежит
`SwitchLanguage.cmd`.

1. Закройте игру.
2. Запустите `SwitchLanguage.cmd` (при установке в защищённую папку — от
   имени администратора).
3. Выберите язык: `rus`, `en`, `de`, `fr`, `es` или `it`.
4. Запустите игру заново.

Скрипт меняет `user_language` и `Language=` в двух блоках
`Coalesced.ini`, возвращает нужные шрифты/субтитры из резервных копий
установщика и пересчитывает `dotm_runtime.ini`. PC-экран настроек и лимит
60 FPS — патчи порта, они продолжают работать на любом выбранном языке.
Подробности, коды языков и ограничения: [docs/LANGUAGE.md](docs/LANGUAGE.md).

## Если что-то не работает

| Симптом | Причина | Решение |
|---|---|---|
| SmartScreen/антивирус ругается на setup | exe не подписан | «Подробнее» → «Выполнить всё равно» или собрать самому |
| Dirty Disc через ~0.5 с | `dotm_runtime.ini` отсутствует или SHA1 не совпадает с `Coalesced.ini`/`.int` | переустановить; не править Coalesced без обновления `dotm_runtime.ini` |
| Английский интерфейс | нет `Startup_RUS.xxx`, `Coalesced.RUS` или `user_language` не 12 | запустить `py -3 tools\check_ru.py --game-root "<игра>"` |
| Квадраты вместо букв | не хватает кириллических шрифтов | проверить `Startup_int.xxx`, `TransGame.xxx`, `UI_TransEngineFonts_p.xxx` |
| Чёрный экран / нет окна | нет D3D12, старый драйвер, отсутствуют DLL | обновить драйвер, проверить `Binaries\*.dll`, запускать из `Binaries` |
| Установщик не видит ISO | выбран не ISO, а папка/повреждённый образ; GoD-контейнер | указать полный raw ISO Xbox 360 (поддерживаются ISO/XSF/XGD); GoD предварительно распаковать |
| Установка прервалась | мало места или антивирус | освободить место, посмотреть `%TEMP%\DotmSetup.log` |
| Настройки графики не сохраняются | папка игры только для чтения / антивирус | запустить от администратора, проверить права; лог `%TEMP%\dotm_menu.log`, см. [docs/GRAPHICS.md](docs/GRAPHICS.md) |
| Не работает `SwitchLanguage.cmd` | игра в защищённой папке или удалены `_lang_stock`/`_lang_rus` | запустить от администратора; при удалённых резервных копиях переустановить игру |
| После смены языка не тот язык/квадраты | не обновился `dotm_runtime.ini` или шрифт | запустить `SwitchLanguage.cmd` ещё раз; см. [docs/LANGUAGE.md](docs/LANGUAGE.md) |
| Игра вылетает через несколько минут загрузок и роликов | в конфиге не снят лимит памяти заголовка ReXGlue (480 МиБ) | при закрытой игре добавить `[runtime]` с `title_memory_mb = 0` в `Binaries/transformers_dotm.toml` или переустановить порт; см. [docs/GRAPHICS.md](docs/GRAPHICS.md) |

## Сборка из исходников

Порт собирается из **вашего** дампа: ReXGlue перекомпилирует игровые функции.
Готовый `default.xex` в репозиторий не входит.

Для codegen нужен расшифрованный образ TU0 и применённый к нему патч
swap/present (он влияет на перекомпилированный код, поэтому применяется до
сборки):

```bat
py -3 tools\patch_xex.py --input decrypted.xex --output build.xex
py -3 tools\configure_manifest.py --game-root "<папка игры>" --xex build.xex
set REXSDK_DIR=<путь>\rexglue-sdk-0.15.0\win-amd64
build.cmd
```

Публичный установщик уже содержит готовый порт; игрокам ничего патчить не
нужно. Подробно: [docs/BUILD.md](docs/BUILD.md).

Сборка установщика:

```bat
py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
```

`make_installer.py` собирает лаунчер, готовит payload с портом, `portplan`,
`ruplan`, Python и лицензиями, затем создаёт `dist_installer\DOTM_Installer.exe`,
рядом `DOTM_Installer.zip` и `SHA256SUMS.txt` для публикации в Releases.

## Структура репозитория

```
src/                     хост: main, хуки, мост меню графики
tools/
  builder/               сборщик установки, delta-пак, проверка
  patch_xex.py           патч decrypted xex для codegen (не для игроков)
  make_payload.py        подготовка payload установщика (delta-пак)
  make_installer.py      сборка DOTM_Installer.exe + zip по планам portplan + ruplan
  make_builder.py        сборка builder-издания из исходников
  check_ru.py            проверка установки и выбранного языка
  switch_language.ps1    смена языка в установленной игре
  configure_manifest.py  путь к дампу в манифесте ReXGlue
  xdvdfs.py              чтение ISO (XDVDFS)
  ue3pkg.py              чтение UE3 .xxx
  ue3unpack.py           распаковка сжатых .xxx
  installer/             исходник лаунчера, SFX-префикс, сборка setup
docs/                    сборка, установка, графика, RU, патчи, правовая граница
examples/                шаблон transformers_dotm.toml
```

## Документация

- [docs/BUILD.md](docs/BUILD.md) — сборка из исходников.
- [README_INSTALLER.md](README_INSTALLER.md) — установщик, требования и
  автоматический режим.
- [docs/GRAPHICS.md](docs/GRAPHICS.md) — экран графики, панель F3, все ключи
  TOML, пресеты.
- [docs/PAYLOAD.md](docs/PAYLOAD.md) — состав релиза, установка, хэши.
- [docs/RU.md](docs/RU.md) — как создавалась русская локализация.
- [docs/LANGUAGE.md](docs/LANGUAGE.md) — смена языка и ограничения.
- [docs/PATCHES.md](docs/PATCHES.md) — правки xex, `.xxx` и runtime-патчи.
- [docs/LEGAL.md](docs/LEGAL.md) — правовая граница и распространение.
- [THIRD_PARTY_NOTICES.ru.md](THIRD_PARTY_NOTICES.ru.md) — лицензии и
  уведомления сторонних компонентов.
- [RELEASE.md](RELEASE.md) — как выложить проект и релиз на GitHub.

## Благодарности

- [ReXGlue](https://github.com/rexglue/rexglue) — перекомпилятор и runtime.
- 7-Zip / 7z SFX — самораспаковывающийся установщик.
- SDL3 и Tracy — в составе ReXGlue SDK.

## Лицензия

Собственный код и скрипты — MIT, см. [LICENSE](LICENSE). Сторонние
компоненты остаются под своими лицензиями; см.
[THIRD_PARTY_NOTICES.ru.md](THIRD_PARTY_NOTICES.ru.md) и [`LICENSES/`](LICENSES/).
Игровые данные не входят в git-репозиторий и не покрываются MIT.
