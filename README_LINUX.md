[English version](README_LINUX.en.md)

# Transformers: Dark of the Moon — Linux-порт (beta 0.1)

Неофициальный Linux-порт **Transformers: Dark of the Moon** (Xbox 360) на
ReXGlue 0.15.0. Это первый бета-выпуск: тот же порт, что и для Windows, но
собранный под Linux x86_64 и работающий через Vulkan.

Архив содержит только порт, установочные скрипты и компактные планы патчей.
Игровых данных внутри нет: установщик извлекает игру из вашего собственного
ISO (базовая версия TU0) и применяет патчи уже на вашем компьютере.
`default.xex` остаётся стоковым.

## Что нужно

- Linux x86_64 с glibc 2.38+ и libstdc++ с `GLIBCXX_3.4.29+`:
  подходят Ubuntu 24.04+, Debian 13+, Fedora 40+, Arch Linux и свежие
  SteamOS.
- Видеокарта с поддержкой Vulkan и установленный драйвер Vulkan (Mesa RADV
  для AMD, ANV для Intel, проприетарный NVIDIA). Нужна библиотека
  `libvulkan.so.1`.
- Библиотеки X11/Wayland: `libX11.so.6`, `libX11-xcb.so.1`, `libxcb.so.1`,
  `libwayland-client.so.0`. В обычном настольном дистрибутиве они уже есть.
- Python 3.11 или новее (нужен встроенный модуль `tomllib`). В Ubuntu:
  `sudo apt install python3`.
- 8 ГБ оперативной памяти, около 10 ГБ свободного места (игра занимает
  примерно 8 ГБ) плюс место под ISO.
- Собственный образ игры для Xbox 360 (ISO, базовая версия TU0). Образ в
  комплект не входит.

## Установка

1. Скачайте `DOTM_Linux_beta_0.1.tar.gz` из раздела **Releases** и
   распакуйте:

   ```sh
   tar -xzf DOTM_Linux_beta_0.1.tar.gz
   cd DOTM_Linux_beta_0.1
   ```

2. Проверьте контрольную сумму архива (SHA256 лежит в `SHA256SUMS.txt`
   рядом с архивом в Releases):

   ```sh
   sha256sum DOTM_Linux_beta_0.1.tar.gz
   ```

3. Запустите установщик, указав путь к ISO и пустую папку установки:

   ```sh
   ./Install.sh /путь/к/образу.iso "$HOME/Games/Transformers Dark of the Moon" ru
   ```

   Последний аргумент — режим: `ru` (русская локализация, по умолчанию) или
   `original` (оригинальные языковые файлы). Если папка установки не
   указана, установщик сообщит об ошибке.

   Если файл потерял бит исполнения при распаковке:

   ```sh
   chmod +x Install.sh
   ```

4. Дождитесь строки `RESULT: OK` в конце вывода. Установщик сам:
   - извлекает игру из ISO;
   - применяет патчи порта (`portplan`): ограничение 60 FPS, PC-настройки
     графики, PC-ветку меню и подписи клавиш HUD;
   - в режиме `ru` дополнительно применяет локализацию (`ruplan`):
     русские тексты, субтитры, шрифты;
   - ставит порт в `Binaries` и подставляет реальный путь в
     `Binaries/transformers_dotm.toml` с драйвером `vulkan`;
   - записывает SHA1 `Coalesced.ini`/`.int` в `dotm_runtime.ini`;
   - создаёт копии роликов `*_360.bik`;
   - создаёт в папке игры ярлык-лаунчер `Launch.sh`.

5. Запустите игру:

   ```sh
   "$HOME/Games/Transformers Dark of the Moon/Launch.sh"
   ```

   или напрямую `Binaries/transformers_dotm` из папки `Binaries`.

Лог установки пишется в `/tmp/DOTM_Builder.log` (последняя строка — `RESULT:
OK` или `RESULT: FAIL`).

Проверить установку можно вручную:

```sh
python3 tools/check_ru.py --game-root "$HOME/Games/Transformers Dark of the Moon"
```

## Настройки и управление

- Все параметры порта лежат в `Binaries/transformers_dotm.toml`; шаблон —
  в `examples/transformers_dotm.toml`. На Linux драйвер графики —
  `vulkan`; включать `d3d12` не нужно.
- Экран графики в меню игры (**Settings → Graphics**, в русской версии —
  «Настройки» → «Графика») работает так же, как в Windows: качество текстур,
  разрешение, полный экран/окно, VSync, лимит FPS, анизотропия.
- Рендер 1920×1080: база движка 960×540, `resolution_scale` ×2, FXAA,
  лимит 60 FPS, текстуры High, анизотропия 16×, увеличенный кэш текстур.
- Управление — клавиатура и мышь, бинды меняются в TOML.

## Отличия бета-версии от Windows

- Нет автоматического ярлыка на рабочем столе: вместо него создаётся
  `Launch.sh` в папке игры.
- Нет переключателя языка `SwitchLanguage`: язык выбирается при установке
  (`ru` или `original`). Для смены языка можно переустановить игру в другую
  папку или вручную поправить `user_language` в TOML и `Language=` в
  `Coalesced.ini` (см. `docs/LANGUAGE.md` в репозитории).
- Онлайн-режимы Xbox Live не работают: на PC нет инфраструктуры Xbox Live.
- Версия распространяется как **beta 0.1**: сообщения о проблемах
  приветствуются, приложите `/tmp/DOTM_Builder.log`, версию дистрибутива,
  версию драйвера GPU и лог порта.

## Если не запускается

| Симптом | Причина | Решение |
|---|---|---|
| `libvulkan.so.1: cannot open shared object file` | нет загрузчика Vulkan | установите пакет `libvulkan1` (Ubuntu/Debian) или `vulkan-icd-loader` (Fedora/Arch) и драйвер GPU |
| `GLIBC_2.38 not found` или `GLIBCXX_3.4.29 not found` | слишком старый дистрибутив | нужен дистрибутив с glibc 2.38+ и libstdc++ 13+ (Ubuntu 24.04+, Debian 13+, Fedora 40+) |
| `No module named tomllib` | Python старше 3.11 | установите Python 3.11+ |
| Ошибка при установке: `default.xex has unexpected size` | ISO от другой версии игры | нужен образ с базовой версией TU0 |
| Чёрный экран или проблема с окном в Wayland | особенность окружения | попробуйте X11-сессию: `WAYLAND_DISPLAY= SDL_VIDEODRIVER=x11 ./Launch.sh` |
