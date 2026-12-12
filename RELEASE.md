[English version](RELEASE.en.md)

# Как выложить проект и релиз на GitHub

Этот файл — инструкция для владельца репозитория. Ничего не заливается
автоматически: все команды выполняются вручную и осознанно.

## 1. Что идёт в git, а что в Release

| Куда | Что |
|---|---|
| git-репозиторий | `src/`, `tools/` (кроме `tools/builder/pack`), `docs/`, `examples/`, `assets/` (без иконок), `CMakeLists.txt`, `CMakePresets.json`, `build.cmd`, `check_env.cmd`, `LICENSE`, `README.md`, `README.ru.md`, `RELEASE.md`, `tools/installer/DotmSetup.cs`, `build_launcher.py`, `sfx_prefix.bin` |
| | `tools/switch_language.ps1` и `docs/LANGUAGE.md` — смена языка |
| GitHub Release (asset) | `DOTM_Setup.zip` — внутри `DOTM_Setup.exe`, а в нём `payload` с портом, delta-пакком и русской локализацией |
| Никуда | ISO, `default.xex`, `*.xxx`, `Coalesced.*`, `payload/`, `tools/builder/pack/`, `dist/`, собранные exe/DLL |

В git-репозитории **нет игровых данных**. `DotmSetup.exe` в
`tools/installer` — только лаунчер без игровых файлов. Всё производное от
игры лежит в Release-ассете. Правовая сторона описана в
[docs/LEGAL.md](docs/LEGAL.md).

`.gitignore` уже исключает игровые файлы, `payload/`, `tools/builder/pack/`,
`dist/`, `out/`, `generated/` и собранные exe. Перед коммитом проверьте:

```bat
git status
git check-ignore -v payload dist out generated tools\builder\pack
```

## 2. Проверка перед публикацией

1. Соберите порт по [docs/BUILD.md](docs/BUILD.md).
2. Соберите payload по [docs/PAYLOAD.md](docs/PAYLOAD.md):

   ```bat
   py -3 tools\make_payload.py --port-dir "out\build\win-amd64\Release" --out payload
   py -3 tools\installer\build_launcher.py
   py -3 tools\installer\make_setup.py --payload payload --out dist\DOTM_Setup.exe
   ```

3. Проверьте оба артефакта и хэши:

   ```bat
   certutil -hashfile dist\DOTM_Setup.zip SHA256
   7z t dist\DOTM_Setup.zip
   7z l dist\DOTM_Setup.zip
   7z x dist\DOTM_Setup.zip -ocheck
   certutil -hashfile check\DOTM_Setup.exe SHA256
   7z t check\DOTM_Setup.exe
   7z l check\DOTM_Setup.exe
   ```

   В ZIP должен быть один `DOTM_Setup.exe`. Внутри него не должно быть
   `payload/xex/default.xex`, полных `*.xxx` или `Coalesced.*`. Только порт,
   delta-патчи, Python и скрипты.

4. Установите игру из собранного setup в чистую папку и прогоните:

   ```bat
   py -3 tools\check_ru.py --game-root "<папка установки>"
   ```

   Проверка должна подтвердить язык, стоковый `default.xex` и совпадение
   SHA1 в `dotm_runtime.ini`.

5. При необходимости запустите игру и убедитесь, что в логе порта есть
   строки `title image: Scaleform platform set to WIN` и
   `title image: Coalesced.ini and Coalesced.int digests updated`.

## 3. Публикация исходников

Репозиторий уже инициализирован локально. Если публикуете в новый
репозиторий GitHub:

```bat
git add .
git status
git commit -m "Transformers: Dark of the Moon PC port (ReXGlue 0.12.0)"
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```

Все команды выполняйте **из папки проекта**. Не запускайте `git add .`
из корня диска: там может оказаться посторонний пустой `.git`, и в
коммит попадёт весь диск.

Перед `git add .` ещё раз просмотрите `git status`: в списке не должно быть
`*.xex`, `*.xxx`, `Coalesced.*`, `payload/`, `tools/builder/pack/`, `dist/`
и крупных бинарников, кроме `tools/installer/DotmSetup.exe` и
`sfx_prefix.bin`.

## 4. Публикация релиза

1. Откройте **Releases → Draft a new release**.
2. Tag: например `v1.0`.
3. Title: `Transformers: Dark of the Moon — PC-порт (RU)`.
4. Прикрепите `DOTM_Setup.zip` как asset (не коммитьте его в git).
5. Вставьте описание (можно взять шаблон ниже) и опубликуйте.

GitHub сам добавит к релизу `Source code (zip)` и `Source code (tar.gz)` —
это архивы репозитория на момент тега, собирать их вручную не нужно. Flatpak
не нужен: порт работает только на Windows.

Шаблон описания релиза:

```markdown
Неофициальный PC-порт Transformers: Dark of the Moon (Xbox 360) на ReXGlue 0.12.0.
Полностью русский интерфейс, субтитры и шрифты.

## Требования
Windows 10 (1909+)/11 x64, CPU с AVX, GPU с Direct3D 12, 8 ГБ ОЗУ,
около 10 ГБ свободного места. Python, 7-Zip и Visual C++ не нужны.

## Установка
1. Скачайте DOTM_Setup.zip и распакуйте.
2. Проверьте SHA256 архива:
   `50a277e204ea05c749662758311ea2269567d790224bc1871e976f227eda03b9`.
   SHA256 установщика внутри:
   `9e256cf49e51545d31d90a3ffe5cb75954c726ea2d78aebe4f5393f5b21a2900`.
3. Запустите DOTM_Setup.exe, укажите свой ISO Xbox 360 и пустую папку
   установки.
4. Запустите ярлык на рабочем столе.

Нужна собственная легальная копия игры. ISO в релиз не входит.
Установщик не подписан, SmartScreen может предупредить.

После установки язык можно сменить без переустановки:
`SwitchLanguage.cmd` в папке игры (русский, английский, немецкий,
французский, испанский, итальянский).

`default.xex` не изменяется: порт применяет нужные правки в памяти.
Состав и хэши: docs/PAYLOAD.md. Языки: docs/LANGUAGE.md.
Графика и TOML: docs/GRAPHICS.md. Патчи: docs/PATCHES.md.
```

## 5. Риски

- Release-ассет содержит перекомпилированный код игры, delta-патчи
  игровых файлов и локализацию. Это производные игровых данных;
  правообладатель может отправить DMCA-жалобу, а GitHub — скрыть релиз или
  заблокировать аккаунт.
- Безопаснее публиковать только исходники и инструменты, а спорные файлы
  не выкладывать. Решение принимает владелец репозитория.
- Не добавляйте в git ISO, `default.xex`, `payload`, `tools/builder/pack` и
  `dist` — даже в истории коммитов. Если они уже попали в историю,
  перепишите её до публикации.
- Ссылки на сторонние образы игры не публикуйте.

## 6. Обновление релиза

При изменении порта или локализации:

1. пересоберите payload и setup (скрипт создаст и ZIP);
2. обновите SHA256 архива и вложенного exe в описании релиза и
   `docs/PAYLOAD.md`;
3. замените asset в существующем релизе или выпустите новый тег;
4. не меняйте уже опубликованный тег без необходимости.
