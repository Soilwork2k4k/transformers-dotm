[English version](RU.en.md)

# Русская локализация: как она сделана

Официального русского издания Transformers: Dark of the Moon не существует.
Вся локализация в этом проекте создана с нуля: переведён `Coalesced.RUS`
(меню, HUD, испытания, достижения, описания; на диске рядом со стоковым
`Coalesced.int`), субтитры 93 изменённых пакетов `*_LOC_int.xxx`
(проверены все 101),
перерисованы шрифты, переведён экран настроек `SettingsMenu`, добавлен
русский стартовый пакет `Startup_RUS.xxx`.

Готовые файлы входят в установщик `DOTM_Installer.zip` (внутри —
`DOTM_Installer.exe` и план локализации `ruplan`, раздел Releases). В
git-репозитории их нет: это производные игровых данных. Здесь описано, что
именно изменено и какими инструментами, чтобы изменения можно было понять,
проверить и повторить.

## 1. Как игра выбирает язык

Нужны одновременно четыре условия:

1. `user_language = 12` в `Binaries/transformers_dotm.toml`.
2. `TransGame/CookedXenon/Startup_RUS.xxx` — без него выбор языка 12
   откатывается DEU → ESN → INT.
3. `Language=rus` в двух движковых блоках `Coalesced.ini` (см. ниже).
4. `TransGame/Localization/Cooked/Xenon/Coalesced.RUS` — русский текст.

`Coalesced.RUS` не участвует в проверке SHA1. Дайджесты есть только у
`Coalesced.ini` и `Coalesced.int`; они лежат в `dotm_runtime.ini`, и порт
подставляет их в память при запуске. `default.xex` при этом не меняется.

Если игрок хочет играть на другом языке, переустановка не нужна: в корне
игры лежит `SwitchLanguage.cmd`. Он меняет `user_language` и обе строки
`Language=`, возвращает нужные шрифты и субтитры из резервных копий
установщика и пересчитывает `dotm_runtime.ini`. См.
[LANGUAGE.md](LANGUAGE.md).

## 2. Состав русских файлов

В установщике 103 русских файла (100 изменённых/новых и 3 неизменённых
стоковых, добавленных для полноты оверлея):

| Группа | Кол-во | Что это |
|---|---:|---|
| `Coalesced.ini` | 1 | язык, графика, аим, `[GFxUI.GamepadMouse]` |
| `Coalesced.RUS` | 1 | перевод интерфейса и субтитров |
| `Coalesced.int` | 1 | PC-строки экрана графики добавляет установщик |
| `Startup_int.xxx` | 1 | шрифты с кириллицей |
| `Startup_RUS.xxx` | 1 | русский стартовый пакет |
| `TransGame.xxx` | 1 | CDO аима, шрифт загрузки |
| `UI_FrontEnd_m.xxx` | 1 | русские настройки, PC-ветка меню, логотип |
| `UI_TransEngineFonts_p.xxx` | 1 | remap шрифтов Marker/Subtitle |
| `EngineFonts.xxx`, `UI_GFxFonts_p.xxx` | 2 | стоковые, не изменены |
| `*_LOC_int.xxx` | 93 | переведённые субтитры (ещё 8 без изменений) |

Ключевые хэши (MD5 / SHA1 / размер):

`default.xex` в этот список не входит: установщик оставляет стоковый
зашифрованный файл (26 591 232 байта, MD5
`edb34f6447e533b8e9ce405e4907c625`).

После установки `Coalesced.int` уже не стоковый: установщик добавляет в
него PC-строки экрана графики (`DisplayModeButton` и т. п.). Итоговый файл —
262 212 байт, MD5 `4f278da80155403d11a3fa623c425e71`, SHA1
`9ba84f862142dc6486151a9d2e22484df463705b`; именно этот SHA1 попадает в
`dotm_runtime.ini`.

В таблице ниже — хэши файлов в установленной игре.

| Файл | MD5 | SHA1 | Размер |
|---|---|---|---|
| `Coalesced.ini` | `d76648f1115a7ef4d555676a0ac0eb7a` | `87b3db0c6ce68955648529930c019f6311a68e12` | 281 625 |
| `Coalesced.int` | `4f278da80155403d11a3fa623c425e71` | `9ba84f862142dc6486151a9d2e22484df463705b` | 262 212 |
| `Coalesced.RUS` | `54499cc4e1df88b347646e9103ff981c` | `79b1b9d8712967576ba925c92369cbe1f7bc153b` | 265 787 |
| `Startup_int.xxx` | `da098706f8237744758d0e60a06ba265` | `d00becb576ff38c9a19335c97fef8616b90a0fab` | 8 295 533 |
| `Startup_RUS.xxx` | `a9659a39841a6a987e3b6fbc7131047e` | `e0ac9ea6e305ab248ffd9181568b767f8285e6f9` | 8 224 538 |
| `TransGame.xxx` | `b817250c88e0c093ef93d8deebc2124b` | `34fff7c38c828ba563fb9c036dfe735c22f245bb` | 13 412 280 |
| `UI_FrontEnd_m.xxx` | `cd2b1304edea2d7aa83c38b7ad53e5b0` | `b47bba50f9f6a59291266d0cec13d98fd91f604e` | 9 821 698 |
| `UI_TransEngineFonts_p.xxx` | `179ea2915d105b812f7cefd0e9af0fc3` | `7a8f98e1e315fcf52e71bc9e3db8c2bf8a7f4771` | 32 768 |

## 3. Coalesced: формат и инструмент

`Coalesced.ini`, `Coalesced.int` и `Coalesced.RUS` — не текст, а
big-endian список блоков:

- `u32` число блоков;
- для каждого блока `u32` размер, `размер` байт данных, `NUL`;
- данные заксорены ключом
  `as;dwepo2345098]qw]{}p2039458pseasdfzcvvp;aseiurwefsdcfszdcvn`;
- после расшифровки получается `..BE` + блоки, разделённые `ENDBLOCK`;
- пустой блок — `EMPTYBLOCK`.

В `Coalesced.ini` 30 блоков, в `Coalesced.int`/`.RUS` — 58. Внутри
`Coalesced.ini` строки заканчиваются `CRLF`, внутри `Coalesced.int`/`.RUS` —
`LF`. Это важно: не меняйте переводы строк без необходимости.

Инструмент: `tools/ru/coalx.py`.

```bat
py -3 tools\ru\coalx.py decrypt Coalesced.int Coalesced.int.txt
py -3 tools\ru\coalx.py encrypt Coalesced.int.txt Coalesced.RUS
py -3 tools\ru\coalx.py roundtrip Coalesced.RUS
```

`roundtrip` должен напечатать `roundtrip identical: True`. Всегда делайте
резервную копию.

### 3.1. Порядок правки `Coalesced.ini` и `Coalesced.int`

1. Сделайте резервную копию файла.
2. Распакуйте его в текст:

   ```bat
   py -3 tools\ru\coalx.py decrypt Coalesced.ini Coalesced.ini.txt
   py -3 tools\ru\coalx.py decrypt Coalesced.int Coalesced.int.txt
   ```

3. Правьте `.txt` любым редактором, который умеет cp1251. В
   `Coalesced.ini` сохраняйте `CRLF`, в `Coalesced.int` — `LF`; не меняйте
   секции и ключи без необходимости.
4. Соберите обратно и замените исходный файл:

   ```bat
   py -3 tools\ru\coalx.py encrypt Coalesced.ini.txt Coalesced.ini
   py -3 tools\ru\coalx.py encrypt Coalesced.int.txt Coalesced.int
   ```

5. Пересчитайте `dotm_runtime.ini` (он обновит дайджесты обоих файлов):

   ```bat
   py -3 tools\update_runtime_hashes.py --game-root "<папка игры>"
   ```

6. Проверьте установку через `check_ru.py` (см. раздел 9).

В этом проекте `Coalesced.int` остаётся стоковым английским: русский текст
лежит в `Coalesced.RUS`. Если правите только `Coalesced.ini`, не трогайте
файлы в `TransGame\Localization\Cooked\Xenon` — они не связаны с ini.
Если всё же правите `.int`, безопаснее менять значения **той же длины**,
как и в исходном файле. Формат Coalesced допускает другую длину, но для
`.int` это лишний риск, а после любой правки дайджест в `dotm_runtime.ini`
всё равно нужно пересчитать, иначе будет Dirty Disc.

## 4. Coalesced.ini: точные изменения

Файл: `TransGame/Config/Xenon/Cooked/Coalesced.ini`. Изменено 21 значение и
добавлены 4 строки. Блоки — это внутренние `.ini`-файлы.

### 4.1. Язык и графика

`TransEngine.ini` (блок 11) и `Xe-TransEngine.ini` (блок 23):

| Ключ | Было | Стало |
|---|---|---|
| `Language` | `int` | `rus` |
| `MaxSmoothedFrameRate` | `30` | `60` |
| `PoolSize` | `200` / `160` | `256` |
| `MinShadowResolution` | `32` | `64` |
| `MaxShadowResolution` | `800` | `1024` |
| `MaxWholeSceneDominantShadowResolution` | `1024` | `1344` |
| `ShadowTexelsPerPixel` | `1.500000` | `2.000000` |
| `UserMaxTextureSize` (только `Xe-TransEngine.ini`) | `2048` | `4096` |

### 4.2. Аим и «липкость» прицела

`Xe-TransGame.ini` (блок 25):

| Секция / ключ | Было | Стало |
|---|---|---|
| `[TransGame.TnPlayerTargeting] JumpExpansionFactor` | `2.0` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] MovingStickyFactor` | `0.9` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] BothMovingStickyFactor` | `0.9` | `1.0` |
| `[TransGame.TnPanStickyAdjuster] JumpStickyFactor` | `1.5` | `1.0` |
| `[TransGame.TnTargetCirclePositionAdjuster] MaxStrafeSticky` | `0.99` | `0.00` |
| `[TransGame.TnFineAimManager] _TargetSnapTimeout` | `1.0` | `0.0` |

Часть этих значений продублирована в CDO внутри `TransGame.xxx` (см. раздел
7): движок использует CDO по умолчанию, а ini — для конкретных режимов,
поэтому правки нужны в обоих местах.

### 4.3. Мышь в меню

В конец `Xe-TransInput.ini` (блок 27) добавлены 4 строки:

```ini

[GFxUI.GamepadMouse]
X=XboxTypeS_RightX
Y=XboxTypeS_RightY
```

Это привязывает оси мыши к правому стику в Scaleform-меню.

### 4.4. SHA1 после правки

После любого изменения `Coalesced.ini` пересчитайте `dotm_runtime.ini`:

```bat
py -3 tools\update_runtime_hashes.py --game-root "<папка игры>"
```

Дайджест `Coalesced.int` при этом останется прежним, если сам `.int` не
менялся (в этом проекте он стоковый). Иначе игра покажет Dirty Disc примерно
через полсекунды. Xex не редактируется: порт применяет дайджесты в памяти.

## 5. Coalesced.RUS: как создавался перевод

1. За основу взят стоковый `Coalesced.int` (58 блоков). Ключи, секции и
   порядок блоков сохранены.
2. Значения переведены на русский и закодированы в **cp1251**. Длина строк
   может меняться: формат Coalesced это допускает (в отличие от строк внутри
   `.xxx`-пакетов, где длину нужно править отдельно).
3. Дополнительно переведены подписи PC-клавиш: `ПРОБЕЛ`, `Мышь`,
   `Колесо прокрутки`, `ЛКМ`/`ПКМ`, `Esc` и т.п., а также подсказки HUD
   (например, «нажмите G»).
4. Логический объём вырос с 261 841 до 265 964 байт; на диске
   `Coalesced.RUS` занимает 265 787 байт.
5. Файл собран `coalx.py encrypt` и положен рядом с `Coalesced.int` под
   именем `Coalesced.RUS` (регистр важен).

Переведено около 1500 ключей. Основные разделы: `Tutorials`, `Errors`,
`ContextualCommands`, `Objects`, `Subtitles`, `Objectives`,
`MessagePrompts`, `TnPlayerInput`, `TnOnlineGameSettings*`, названия
испытаний, оружия, способностей и персонажей.

### Заглавная «Я»

В cp1251 строчная `я` — `0xFF`, а встроенный upper-case даёт `0x9F`, для
которого в шрифте нет глифа. Поэтому в строках, где движок делает uppercase,
заранее записана заглавная `Я` (`0xDF`): например, `МиссиЯ`, `ТекущаЯ
задача`. В готовом `Coalesced.RUS` таких мест 76. Это не опечатка, а обход
особенности шрифта. Правка должна быть той же длины, иначе поедут смещения.

## 6. Startup_RUS.xxx и логотип

`Startup_RUS.xxx` — копия `Startup_int.xxx` (уже с кириллическими шрифтами)
плюс две правки по 2 байта в логическом образе:

| Смещение | Было | Стало | Зачем |
|---|---|---|---|
| `0x564837` | `NA\0` | `ZZ\0` | убрать ветку с несуществующим логотипом |
| `0x586A75` | `NA\0` | `ZZ\0` | то же для второго загрузочного экрана |

В GFx-коде регион сравнивается с литералом `NA`; ветка `NA` ссылается на
опечатку `TransformersTF3LogoTM_INT`, которой нет. Код `ZZ` не используется
ни одним языком и уводит выполнение в ветку с существующим
`TransformersTF3Logo_INT`. Размер строки не меняется.

Без `Startup_RUS.xxx` игра откатывается на DEU/ESN/INT, поэтому файл
обязателен.

## 7. Шрифты и `.xxx`-пакеты

`.xxx` — UE3-пакеты Xenon: заголовок, таблица чанков, LZO-блоки. Правки
делаются в распакованном логическом образе, затем пересобираются только
затронутые чанки. Инструменты: `tools/ru/pkg.py` (чистый Python, без
внешнего minilzo) и `tools/ru/lzo1x.py`.

```bat
py -3 tools\ru\pkg.py check Startup_int.xxx
py -3 tools\ru\pkg.py dump  Startup_int.xxx Startup_int.logical
py -3 tools\ru\pkg.py build Startup_int.xxx Startup_int.logical Startup_int.new.xxx 0 999999999
```

`build` проверяет, что новый пакет разжимается ровно в отредактированный
образ.

### 7.1. Startup_int.xxx — шрифты с кириллицей

Внутри лежит Scaleform-библиотека `Fonts_EFIGS.gfx`. В неё добавлены
кириллические глифы (коды 283–348) и remap-таблица на 371 запись; шрифт —
`Distilla Cyrillic Regular`. Итоговый `Startup_int.xxx` пересобран по
затронутым чанкам. Готовый файл входит в релиз; хэш — в таблице выше.

### 7.2. UI_TransEngineFonts_p.xxx — remap Marker/Subtitle

Файл не сжат (32 768 байт), поэтому правки делаются прямо по смещениям.
Две таблицы по 371 паре `u16`:

- `MarkerFont` — по смещению `0x277B` (счётчик), пары с `0x277F`;
- `SubtitleFont` — по смещению `0x4F4B` (счётчик), пары с `0x4F4F`.

В каждой паре второй `u16` заменяется на индекс кириллического глифа:

| Байт cp1251 | Глиф |
|---|---|
| `0xA8` | 283 (`Ё`) |
| `0xB8` | 348 (`ё`) |
| `0xC0..0xDF` | 284 + (b − 0xC0) (`А..Я`) |
| `0xE0..0xFF` | 316 + (b − 0xE0) (`а..я`) |

### 7.3. TransGame.xxx — шрифт загрузки и CDO аима

1. `MarkerFont` (шрифт загрузочного экрана): та же remap-таблица на 371
   запись, что и выше. Смещение таблицы вычисляется парсером UFont, затем
   пакет пересобирается.
2. CDO `Default__TnPlayerTargeting`:

   | Смещение | Было | Стало | Поле |
   |---|---|---|---|
   | `0x6F29DE` | `00 00 00 01` | `00 00 00 00` | `bEnableStrafeStickiness` |
   | `0x6F29FA` | `00 00 00 01` | `00 00 00 00` | `bEnablePanStickiness` |
   | `0x6F2A16` | `40 00 00 00` (2.0) | `3F 80 00 00` (1.0) | `JumpExpansionFactor` |

   Пересборка: логический диапазон `0x6F29A6..0x6F2A34`.

3. CDO `TnPanStickyAdjuster` и `TnTargetCirclePositionAdjuster`:

   | Смещение | Было | Стало | Поле |
   |---|---|---|---|
   | `0x69819F` | 0.9 | 1.0 | `MovingStickyFactor` |
   | `0x6981BB` | 0.9 | 1.0 | `BothMovingStickyFactor` |
   | `0x6981D7` | 1.5 | 1.0 | `JumpStickyFactor` |
   | `0x6EF3CD` | 0.1 | 0.0 | `JumpStrafeStickyFactor` |
   | `0x6EF449` | 0.99 | 0.0 | `MaxStrafeSticky` |
   | `0x6EF481` | 1.0 | 0.0 | `BothMovingStrafeStickyFactor` |
   | `0x6EF4B9` | 0.05 | 0.0 | `ZeroDistanceStrafePitchFactor` |
   | `0x6EF529` | 1.0 | 0.0 | `FullStrafeArea` |

   Пересборка: `0x698170..0x6EF540`.

### 7.4. UI_FrontEnd_m.xxx — меню и логотип

Три правки в логическом образе:

1. `SettingsMenu.gfx` заменён на русскую версию. Слот начинается по
   смещению `0x44FA27`; новый GFX короче или равен исходному и добит нулями
   до исходной длины, чтобы не двигать остальные данные.
2. В константном пуле `FrontEnd_GFX.gfx` (пул по смещению `0x17D74` внутри
   SWF) строка `mc_menuMain360` заменена на `mc_menuMainPC` — включается
   PC-ветка меню. Длина строки та же.
3. Литерал `NA` по смещению `0x4018A5` заменён на `ZZ` — чтобы у меню был
   логотип (та же причина, что в `Startup_RUS.xxx`).

Затронутые чанки пересобраны и проверены разжатием.

### 7.5. 93 пакета `*_LOC_int.xxx` — субтитры

Субтитры лежат в экспортах `SoundNodeWaveEx`: `ArrayProperty Subtitles` из
структур `SubtitleCue { FString Text; float Time; }`. При изменении длины
строки нужно обновить:

- длину `FString` и размер тега `StrProperty`;
- размер `ArrayProperty`;
- `SerialSize`/`SerialOffset` всех последующих экспортов;
- таблицу LZO-чанков.

Это делает `tools/ru/subsrewrite.py`:

```bat
py -3 tools\ru\subsrewrite.py L1_SAmerica_Base_m_LOC_int.xxx ^
    L1_SAmerica_Base_m_LOC_int.ru.xxx ru.tsv
```

TSV — UTF-8, одна пара на строку: `оригинал<TAB>перевод`. Перевод
кодируется в cp1251, применяются только точные совпадения. Скрипт сам
проверяет, что новый пакет разжимается в ожидаемый образ. Проверены все
101 пакет, в 93 нашлись строки для перевода, 8 остались идентичными
стоковым. Размеры изменённых файлов могут отличаться от стоковых, поэтому
в релиз кладётся готовый результат, а не бинарный патч.

### 7.6. Ограничение перепаковки

На этом тайтле безопасно пересжимались только чанк 33 и чанки 5–7; чанки
8–32 при полной перепаковке приводили к падению на старте. Поэтому нельзя
«перепаковать весь пакет на всякий случай»: пересобирайте только диапазон,
который реально правили, и проверяйте разжатие. Готовые файлы релиза уже
собраны с учётом этого ограничения.

## 8. Правки, без которых русский не работает

Подробные смещения — в [PATCHES.md](PATCHES.md). Для русского важны:

1. Строка платформы `WIN` (`0x3CD3F8`) — порт подставляет её в память.
   Патч swap (`0x50E0F4`) уже вкомпилирован в публичный порт.
2. SHA1 `Coalesced.ini` в `dotm_runtime.ini` — обязателен, потому что в ini
   стоит `Language=rus`.
3. SHA1 `Coalesced.int` в `dotm_runtime.ini` — файл меняется установщиком
   (добавляются PC-строки графики), поэтому дайджест тоже
   (`9ba84f862142dc6486151a9d2e22484df463705b`).
4. `Coalesced.RUS` в проверке SHA1 не участвует.

Установщик **не меняет** `default.xex`: в игре остаётся стоковый
зашифрованный файл (26 591 232 байта, MD5
`edb34f6447e533b8e9ce405e4907c625`). Игроку не нужны `xextool` или
патченный xex. Патченный расшифрованный образ нужен только сборщику порта
до codegen; см. [BUILD.md](BUILD.md).

## 9. Проверка

```bat
py -3 tools\check_ru.py --game-root "<папка игры>"
```

Скрипт проверяет наличие файлов, `user_language=12`, размер и сигнатуру
стокового `default.xex`, а также совпадение SHA1 в `dotm_runtime.ini` с
`Coalesced.ini`/`.int`. Дополнительно можно сверить хэши из таблицы выше.

## 10. Частые ошибки

| Симптом | Причина | Что делать |
|---|---|---|
| Dirty Disc через ~0.5 с | SHA1 в `dotm_runtime.ini` не совпадает с файлом | пересчитать `update_runtime_hashes.py` |
| Интерфейс английский | нет `Startup_RUS.xxx`, `Coalesced.RUS` или `user_language` не 12 | проверить все четыре условия |
| Текст есть, но квадраты | нет кириллических глифов | вернуть `Startup_int.xxx`, `TransGame.xxx`, `UI_TransEngineFonts_p.xxx` из релиза |
| Заглавная «Я» пропадает | upper-case cp1251 | записать `0xDF` в исходной строке (та же длина) |
| Игра падает после перепаковки `.xxx` | пересжаты «плохие» чанки | не перепаковывать 8–32; вернуть исходный пакет |
| Русский есть, но логотипа нет | не заменён `NA` на `ZZ` | проверить `Startup_RUS.xxx` и `UI_FrontEnd_m.xxx` |
| Меню без мыши | нет `[GFxUI.GamepadMouse]` | добавить блок в `Xe-TransInput.ini` |

## 11. Правовая оговорка

Локализация и изменённые `.xxx` — производные игровых данных. Они
распространяются только вместе с установщиком в разделе Releases и только
для владельцев легальной копии игры. Подробнее: [LEGAL.md](LEGAL.md).
