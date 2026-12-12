#requires -Version 5.1
<#
.SYNOPSIS
    Переключает язык установленной Transformers: Dark of the Moon.

.DESCRIPTION
    Меняет user_language в Binaries\transformers_dotm.toml, Language= в двух
    блоках Coalesced.ini, пересчитывает dotm_runtime.ini и при необходимости
    возвращает языковые файлы из резервных копий установщика.

    Запуск без параметров открывает меню. Примеры:
        SwitchLanguage.cmd
        SwitchLanguage.cmd deu
        powershell -ExecutionPolicy Bypass -File SwitchLanguage.ps1 -Language en

.NOTES
    Перед изменением создаются копии transformers_dotm.toml.bak и
    Coalesced.ini.bak. Игру нужно перезапустить.

    Если игра установлена в режиме оригинальных языков (без русских файлов),
    доступны только стоковые языки; русский потребует переустановки.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Language,

    [string]$GameRoot
)

$ErrorActionPreference = 'Stop'

$KeyText = 'as;dwepo2345098]qw]{}p2039458pseasdfzcvvp;aseiurwefsdcfszdcvn'
$Latin1 = [System.Text.Encoding]::GetEncoding(28591)
$Ascii = [System.Text.Encoding]::ASCII
$FontName = 'UI_TransEngineFonts_p.xxx'

$Languages = [ordered]@{
    'rus' = @{ Code = 12; Label = 'Русский';  Coalesced = 'RUS'; Startup = 'RUS'; Set = 'rus' }
    'int' = @{ Code = 1;  Label = 'English';  Coalesced = 'int'; Startup = 'int'; Set = 'int' }
    'deu' = @{ Code = 3;  Label = 'Deutsch';  Coalesced = 'DEU'; Startup = 'DEU'; Set = 'stock' }
    'fra' = @{ Code = 4;  Label = 'Français'; Coalesced = 'FRA'; Startup = 'FRA'; Set = 'stock' }
    'esn' = @{ Code = 5;  Label = 'Español';  Coalesced = 'ESN'; Startup = 'ESN'; Set = 'stock' }
    'ita' = @{ Code = 6;  Label = 'Italiano'; Coalesced = 'ITA'; Startup = 'ITA'; Set = 'stock' }
}

$Aliases = @{
    'ru' = 'rus'; 'rus' = 'rus'; 'russian' = 'rus'; 'рус' = 'rus'; 'русский' = 'rus'
    'en' = 'int'; 'eng' = 'int'; 'int' = 'int'; 'english' = 'int'; 'английский' = 'int'
    'de' = 'deu'; 'deu' = 'deu'; 'german' = 'deu'; 'немецкий' = 'deu'
    'fr' = 'fra'; 'fra' = 'fra'; 'fre' = 'fra'; 'french' = 'fra'; 'французский' = 'fra'
    'es' = 'esn'; 'esn' = 'esn'; 'spa' = 'esn'; 'spanish' = 'esn'; 'испанский' = 'esn'
    'it' = 'ita'; 'ita' = 'ita'; 'italian' = 'ita'; 'итальянский' = 'ita'
}

function Resolve-LanguageKey {
    param([string]$Value)

    if ([string]::IsNullOrWhiteSpace($Value)) {
        return $null
    }
    $key = $Value.Trim().ToLowerInvariant()
    if ($Languages.Contains($key)) {
        return $key
    }
    if ($Aliases.ContainsKey($key)) {
        return $Aliases[$key]
    }
    $number = 0
    if ([int]::TryParse($key, [ref]$number)) {
        foreach ($candidate in $Languages.Keys) {
            if ($Languages[$candidate].Code -eq $number) {
                return $candidate
            }
        }
    }
    return $null
}

function Read-BigEndian32 {
    param([byte[]]$Data, [int]$Offset)

    return ([int]$Data[$Offset] -shl 24) -bor
           ([int]$Data[$Offset + 1] -shl 16) -bor
           ([int]$Data[$Offset + 2] -shl 8) -bor
           [int]$Data[$Offset + 3]
}

function Add-BigEndian32 {
    param([System.Collections.Generic.List[byte]]$List, [int]$Value)

    $List.Add([byte](($Value -shr 24) -band 0xFF))
    $List.Add([byte](($Value -shr 16) -band 0xFF))
    $List.Add([byte](($Value -shr 8) -band 0xFF))
    $List.Add([byte]($Value -band 0xFF))
}

function Decrypt-Coalesced {
    param([byte[]]$Raw)

    if ($Raw.Length -lt 8) {
        throw 'Coalesced.ini слишком мал.'
    }
    $count = Read-BigEndian32 $Raw 0
    if ($count -le 0) {
        throw 'Некорректное число блоков Coalesced.ini.'
    }
    $key = $Ascii.GetBytes($KeyText)
    $output = New-Object 'System.Collections.Generic.List[byte]'
    foreach ($value in $Ascii.GetBytes('..BE')) {
        $output.Add($value)
    }
    $offset = 4
    $total = 0
    for ($index = 0; $index -lt $count; $index++) {
        if ($offset + 4 -gt $Raw.Length) {
            throw 'Обрезанный заголовок блока Coalesced.ini.'
        }
        $size = Read-BigEndian32 $Raw $offset
        $offset += 4
        if ($index -gt 0) {
            foreach ($value in $Ascii.GetBytes('ENDBLOCK')) {
                $output.Add($value)
            }
        }
        if ($size -eq 0) {
            foreach ($value in $Ascii.GetBytes('EMPTYBLOCK')) {
                $output.Add($value)
            }
            continue
        }
        if ($size -lt 1 -or $offset + $size -gt $Raw.Length) {
            throw 'Обрезанный блок Coalesced.ini.'
        }
        $body = $size - 1
        for ($position = 0; $position -lt $body; $position++) {
            $output.Add([byte]($Raw[$offset + $position] -bxor $key[$total % $key.Length]))
            $total++
        }
        if ($Raw[$offset + $body] -ne 0) {
            throw 'В блоке Coalesced.ini нет завершающего NUL.'
        }
        $offset += $size
    }
    if ($offset -ne $Raw.Length) {
        throw 'После последнего блока Coalesced.ini остались лишние данные.'
    }
    return $Latin1.GetString($output.ToArray())
}

function Encrypt-Coalesced {
    param([string]$Text)

    if (-not $Text.StartsWith('..BE')) {
        throw 'Логический текст Coalesced.ini должен начинаться с ..BE.'
    }
    $separator = [string[]]@('ENDBLOCK')
    $blocks = $Text.Substring(4).Split($separator, [System.StringSplitOptions]::None)
    if ($blocks.Length -eq 0 -or $blocks[$blocks.Length - 1] -eq '') {
        throw 'Пустой последний блок Coalesced.ini.'
    }
    $key = $Ascii.GetBytes($KeyText)
    $output = New-Object 'System.Collections.Generic.List[byte]'
    Add-BigEndian32 $output $blocks.Length
    $total = 0
    foreach ($block in $blocks) {
        if ($block -ceq 'EMPTYBLOCK') {
            Add-BigEndian32 $output 0
            continue
        }
        $bytes = $Latin1.GetBytes($block)
        Add-BigEndian32 $output ($bytes.Length + 1)
        foreach ($value in $bytes) {
            $output.Add([byte]($value -bxor $key[$total % $key.Length]))
            $total++
        }
        $output.Add(0)
    }
    return $output.ToArray()
}

function Copy-Fresh {
    param([string]$Source, [string]$Destination)

    if (Test-Path -LiteralPath $Destination) {
        Remove-Item -LiteralPath $Destination -Force
    }
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
}

function Restore-LanguageAssets {
    param([string]$SetKey, [string]$StockDir, [string]$RusDir, [string]$CookedDir)

    if ($SetKey -eq 'rus') {
        $sourceDir = $RusDir
    } else {
        $sourceDir = $StockDir
    }
    if (-not (Test-Path -LiteralPath $sourceDir -PathType Container)) {
        throw "Не найдена папка резервных копий $sourceDir. Переустановите игру."
    }
    $fontSource = Join-Path $sourceDir $FontName
    if (-not (Test-Path -LiteralPath $fontSource -PathType Leaf)) {
        throw "Не найден $FontName в $sourceDir. Переустановите игру."
    }
    Copy-Fresh $fontSource (Join-Path $CookedDir $FontName)
    $restored = 1

    $startupSource = Join-Path $sourceDir 'Startup_int.xxx'
    if (Test-Path -LiteralPath $startupSource -PathType Leaf) {
        Copy-Fresh $startupSource (Join-Path $CookedDir 'Startup_int.xxx')
        $restored++
    } elseif ($SetKey -ne 'stock') {
        Write-Warning "В $sourceDir нет Startup_int.xxx. Переустановите игру, иначе часть текста загрузки останется на старом языке."
    }
    if ($SetKey -eq 'rus') {
        $rusStartup = Join-Path $sourceDir 'Startup_RUS.xxx'
        if (-not (Test-Path -LiteralPath $rusStartup -PathType Leaf)) {
            throw "В $sourceDir нет Startup_RUS.xxx. Переустановите игру."
        }
        Copy-Fresh $rusStartup (Join-Path $CookedDir 'Startup_RUS.xxx')
        $restored++
    }

    if ($SetKey -eq 'rus' -or $SetKey -eq 'int') {
        $files = @(Get-ChildItem -LiteralPath $sourceDir -Filter '*_LOC_int.xxx' -File)
        if ($files.Count -lt 90) {
            throw "В $sourceDir только $($files.Count) файлов *_LOC_int.xxx. Переустановите игру."
        }
        foreach ($file in $files) {
            Copy-Fresh $file.FullName (Join-Path $CookedDir $file.Name)
            $restored++
        }
    }
    Write-Host ("Файлы языка восстановлены: {0}" -f $restored)
}

if ([string]::IsNullOrWhiteSpace($GameRoot)) {
    $GameRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
}
if (-not (Test-Path -LiteralPath $GameRoot -PathType Container)) {
    throw "Папка игры не найдена: $GameRoot"
}
$GameRoot = (Resolve-Path -LiteralPath $GameRoot).Path
$tomlPath = Join-Path $GameRoot 'Binaries\transformers_dotm.toml'
$iniPath = Join-Path $GameRoot 'TransGame\Config\Xenon\Cooked\Coalesced.ini'
$intPath = Join-Path $GameRoot 'TransGame\Localization\Cooked\Xenon\Coalesced.int'
$cookedDir = Join-Path $GameRoot 'TransGame\CookedXenon'
$runtimePath = Join-Path $GameRoot 'dotm_runtime.ini'

foreach ($required in @($tomlPath, $iniPath, $intPath)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Не найден файл установленной игры: $required"
    }
}
if (-not (Test-Path -LiteralPath $cookedDir -PathType Container)) {
    throw "Не найдена папка $cookedDir. Переустановите игру."
}

$stockDir = Join-Path $cookedDir '_lang_stock'
$rusDir = Join-Path $cookedDir '_lang_rus'
$hasRusPack = Test-Path -LiteralPath $rusDir -PathType Container
if ($hasRusPack) {
    Write-Host 'Режим: русская локализация.'
} else {
    Write-Host 'Режим: оригинальные языки (русская локализация не установлена).'
}

if ([string]::IsNullOrWhiteSpace($Language)) {
    Write-Host ''
    Write-Host 'Transformers: Dark of the Moon — смена языка'
    Write-Host ''
    $keys = @($Languages.Keys | Where-Object { $_ -ne 'rus' -or $hasRusPack })
    for ($index = 0; $index -lt $keys.Count; $index++) {
        $item = $Languages[$keys[$index]]
        Write-Host ("  {0}. {1} ({2})" -f ($index + 1), $item.Label, $keys[$index])
    }
    Write-Host ''
    $choice = Read-Host 'Номер языка (Enter — отмена)'
    if ([string]::IsNullOrWhiteSpace($choice)) {
        Write-Host 'Отменено.'
        exit 0
    }
    $number = 0
    if (-not [int]::TryParse($choice.Trim(), [ref]$number) -or
            $number -lt 1 -or $number -gt $keys.Count) {
        Write-Host 'Неверный номер.' -ForegroundColor Red
        exit 1
    }
    $Language = $keys[$number - 1]
}

$key = Resolve-LanguageKey $Language
if ($null -eq $key) {
    Write-Host "Неизвестный язык: $Language" -ForegroundColor Red
    Write-Host 'Доступны: rus (ru), int (en), deu (de), fra (fr), esn (es), ita (it).'
    exit 1
}
if ($key -eq 'rus' -and -not $hasRusPack) {
    Write-Host 'Русская локализация не установлена: игра установлена в режиме оригинальных языков.' -ForegroundColor Red
    Write-Host 'Переустановите игру с русской локализацией, чтобы включить русский.' -ForegroundColor Red
    exit 1
}
$target = $Languages[$key]

$toml = [System.IO.File]::ReadAllText($tomlPath)
$languageMatch = [regex]::Match($toml, '(?m)^\s*user_language\s*=\s*(\d+)')
$currentCode = 12
if ($languageMatch.Success) {
    $currentCode = [int]$languageMatch.Groups[1].Value
}
$currentKey = $null
foreach ($candidate in $Languages.Keys) {
    if ($Languages[$candidate].Code -eq $currentCode) {
        $currentKey = $candidate
    }
}
$currentSet = 'unknown'
if ($null -ne $currentKey) {
    $currentSet = $Languages[$currentKey].Set
}

$coalescedPath = Join-Path $GameRoot ('TransGame\Localization\Cooked\Xenon\Coalesced.' + $target.Coalesced)
$startupPath = Join-Path $cookedDir ('Startup_' + $target.Startup + '.xxx')
if (-not (Test-Path -LiteralPath $coalescedPath -PathType Leaf)) {
    throw "Для языка $($target.Label) не найден $coalescedPath. Переустановите игру."
}
if (-not (Test-Path -LiteralPath $startupPath -PathType Leaf)) {
    throw "Для языка $($target.Label) не найден $startupPath. Переустановите игру."
}

$needFont = ($currentSet -eq 'unknown') -or (($currentSet -eq 'rus') -ne ($target.Set -eq 'rus'))
$needInt = (($target.Set -eq 'int') -and ($currentSet -ne 'int')) -or
           (($target.Set -eq 'rus') -and ($currentSet -ne 'rus'))

Write-Host ''
Write-Host ("Текущий язык: {0}" -f $currentCode)
Write-Host ("Новый язык:    {0} ({1})" -f $target.Label, $target.Code)

try {
    if (($needFont -or $needInt) -and $hasRusPack) {
        if ($target.Set -eq 'rus') {
            Restore-LanguageAssets 'rus' $stockDir $rusDir $cookedDir
        } elseif ($target.Set -eq 'int') {
            Restore-LanguageAssets 'int' $stockDir $rusDir $cookedDir
        } else {
            Restore-LanguageAssets 'stock' $stockDir $rusDir $cookedDir
        }
    }

    $iniBackup = $iniPath + '.bak'
    $tomlBackup = $tomlPath + '.bak'
    Copy-Item -LiteralPath $iniPath -Destination $iniBackup -Force
    Copy-Item -LiteralPath $tomlPath -Destination $tomlBackup -Force

    try {
        $raw = [System.IO.File]::ReadAllBytes($iniPath)
        $text = Decrypt-Coalesced $raw
        $languagePattern = '(?m)^Language=[A-Za-z]+'
        $found = [regex]::Matches($text, $languagePattern)
        if ($found.Count -ne 2) {
            throw "В Coalesced.ini ожидалось 2 строки Language=, найдено $($found.Count)."
        }
        foreach ($match in $found) {
            $value = $match.Value.Substring(9)
            if ($value -notin @('int', 'deu', 'esn', 'fra', 'ita', 'rus')) {
                throw "Неизвестное значение $($match.Value) в Coalesced.ini."
            }
        }
        $newText = [regex]::Replace($text, $languagePattern, ('Language=' + $key))
        $newBytes = Encrypt-Coalesced $newText
        [System.IO.File]::WriteAllBytes($iniPath, $newBytes)

        $newToml = [regex]::Replace($toml, '(?m)^(\s*user_language\s*=\s*)\d+',
            ('${1}' + $target.Code))
        $utf8 = New-Object System.Text.UTF8Encoding -ArgumentList $false
        [System.IO.File]::WriteAllText($tomlPath, $newToml, $utf8)

        $iniHash = (Get-FileHash -LiteralPath $iniPath -Algorithm SHA1).Hash.ToLowerInvariant()
        $intHash = (Get-FileHash -LiteralPath $intPath -Algorithm SHA1).Hash.ToLowerInvariant()
        $runtime = "ini_sha1=$iniHash`nint_sha1=$intHash`n"
        [System.IO.File]::WriteAllText($runtimePath, $runtime, [System.Text.Encoding]::ASCII)
    } catch {
        if (Test-Path -LiteralPath $iniBackup) {
            Copy-Item -LiteralPath $iniBackup -Destination $iniPath -Force
        }
        if (Test-Path -LiteralPath $tomlBackup) {
            Copy-Item -LiteralPath $tomlBackup -Destination $tomlPath -Force
        }
        throw
    }
} catch [System.UnauthorizedAccessException] {
    Write-Host 'Нет доступа к папке игры. Запустите SwitchLanguage.cmd от имени администратора.' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host ("Готово: {0} ({1})." -f $target.Label, $target.Code) -ForegroundColor Green
Write-Host "Запустите игру заново."
if ($hasRusPack -and $target.Set -ne 'rus') {
    Write-Host 'Примечание: экран настроек остаётся русским — он переделан под PC-мышь.'
}
if ($hasRusPack -and $key -eq 'int') {
    Write-Host 'English: текст и субтитры английские, но экран настроек русский.'
}
if (-not $hasRusPack) {
    Write-Host 'Экран настроек стоковый; доступны English, Deutsch, Français, Español, Italiano.'
}
exit 0
