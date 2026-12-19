[English version](RELEASE.en.md)

# Как выложить проект и релиз на GitHub

Этот файл — инструкция для владельца репозитория. Ничего не заливается
автоматически: все команды выполняются вручную и осознанно.

## 1. Что идёт в git, а что в Release

| Куда | Что |
|---|---|
| git-репозиторий | `src/`, `tools/` (кроме `tools/builder/pack`), `docs/`, `examples/`, `assets/` (без иконок), `CMakeLists.txt`, `CMakePresets.json`, `build.cmd`, `check_env.cmd`, `LICENSE`, `README.md`, `README.ru.md`, `README_INSTALLER*.md`, `RELEASE.md`, `tools/installer/DotmSetup.cs`, `build_launcher.py`, `make_setup.py`, `sfx_prefix.bin`, `tools/make_installer.py`, `tools/builder/make_ruplan.py` |
| | `tools/switch_language.ps1` и `docs/LANGUAGE.md` — смена языка |
| GitHub Release (asset) | `DOTM_Installer.zip` — внутри `DOTM_Installer.exe`, а в нём `payload` с портом, планами `portplan` и `ruplan`, Python и скриптами |
| Никуда | ISO, `default.xex`, `*.xxx`, `Coalesced.*`, `payload/`, `payload_builder/`, `ruplan/`, `tools/builder/pack/`, `dist/`, `dist_installer/`, `dist_builder/`, собранные exe/DLL |

В git-репозитории **нет игровых данных**. `DotmSetup.exe` в
`tools/installer` — только лаунчер без игровых файлов. Всё производное от
игры лежит в Release-ассете. Правовая сторона описана в
[docs/LEGAL.md](docs/LEGAL.md).

`.gitignore` уже исключает игровые файлы, `payload/`, `payload_builder/`,
`ruplan/`, `tools/builder/pack/`, `dist/`, `dist_installer/`, `dist_builder/`,
`out/`, `generated/` и собранные exe. Перед коммитом проверьте:

```bat
git status
git check-ignore -v payload payload_builder dist dist_installer dist_builder out generated tools\builder\pack
```

## 2. Проверка перед публикацией

1. Соберите порт по [docs/BUILD.md](docs/BUILD.md).
2. Соберите установщик по [docs/PAYLOAD.md](docs/PAYLOAD.md):

   ```bat
   py -3 tools\make_installer.py --port-dir "out\build\win-amd64\Release"
   ```

3. Проверьте оба артефакта и хэши:

   ```bat
   certutil -hashfile dist_installer\DOTM_Installer.zip SHA256
   7z t dist_installer\DOTM_Installer.zip
   7z l dist_installer\DOTM_Installer.zip
   7z x dist_installer\DOTM_Installer.zip -ocheck
   certutil -hashfile check\DOTM_Installer.exe SHA256
   7z t check\DOTM_Installer.exe
   7z l check\DOTM_Installer.exe
   ```

   В ZIP должен быть один `DOTM_Installer.exe`. Внутри него не должно быть
   `payload/xex/default.xex`, полных `*.xxx` или `Coalesced.*`. Только порт,
   `portplan` и `ruplan`, Python, лицензии и скрипты. Размеры и SHA256 сверьте с
   `dist_installer\SHA256SUMS.txt`.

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
git commit -m "Transformers: Dark of the Moon PC port (ReXGlue 0.15.0)"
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
4. Прикрепите `DOTM_Installer.zip` как asset (не коммитьте его в git).
5. Вставьте описание (можно взять шаблон ниже) и опубликуйте.

GitHub сам добавит к релизу `Source code (zip)` и `Source code (tar.gz)` —
это архивы репозитория на момент тега, собирать их вручную не нужно. Flatpak
не нужен: порт работает только на Windows.

Шаблон описания релиза:

```markdown
Неофициальный PC-порт Transformers: Dark of the Moon (Xbox 360) на ReXGlue 0.15.0.
Полностью русский интерфейс, субтитры и шрифты.

## Требования
Windows 10 (1909+)/11 x64, CPU с AVX, GPU с Direct3D 12, 8 ГБ ОЗУ,
около 10 ГБ свободного места. Python, 7-Zip и Visual C++ не нужны.

## Установка
1. Скачайте DOTM_Installer.zip и распакуйте.
2. Проверьте SHA256 архива:
   `185481df72b90b1fd4e76568b9ca4bec2102175c9c3d2e6ed25d66f5662ff33d`.
   SHA256 установщика внутри:
   `75220534a073fe461079d730626460ba037ca6c0d2bd5fa6b163523521cfe62e`.
3. Запустите DOTM_Installer.exe, выберите язык окна, укажите свой ISO
   Xbox 360 и пустую папку установки, затем выберите русскую локализацию
   или оригинальные файлы.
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

- Release-ассет содержит перекомпилированный код игры, план локализации
  `ruplan` и производные игровых файлов. Это производные игровых данных;
  правообладатель может отправить DMCA-жалобу, а GitHub — скрыть релиз или
  заблокировать аккаунт.
- Безопаснее публиковать только исходники и инструменты, а спорные файлы
  не выкладывать. Решение принимает владелец репозитория.
- Не добавляйте в git ISO, `default.xex`, `payload`, `payload_builder`,
  `ruplan`, `tools/builder/pack`, `dist` и `dist_installer` — даже в истории
  коммитов. Если они уже попали в историю, перепишите её до публикации.
- Ссылки на сторонние образы игры не публикуйте.

## 6. Обновление релиза

При изменении порта или локализации:

1. пересоберите установщик (скрипт создаст exe, ZIP и `SHA256SUMS.txt`);
2. обновите SHA256 в описании релиза и `docs/PAYLOAD.md`;
3. замените asset в существующем релизе или выпустите новый тег;
4. не меняйте уже опубликованный тег без необходимости.
