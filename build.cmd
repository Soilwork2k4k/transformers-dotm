@echo off
setlocal EnableExtensions EnableDelayedExpansion

if "%REXSDK_DIR%"=="" (
  if exist "%~dp0..\rexglue-sdk-0.15.0\win-amd64" (
    set "REXSDK_DIR=%~dp0..\rexglue-sdk-0.15.0\win-amd64"
  )
)
if "%REXSDK_DIR%"=="" (
  echo [ERROR] REXSDK_DIR is not set.
  echo         Point it at the ReXGlue SDK win-amd64 folder, for example:
  echo         set REXSDK_DIR=C:\path\to\rexglue-sdk-0.15.0\win-amd64
  exit /b 1
)

rem The reference build uses the NuGet Windows SDK instead of the one bundled
rem with Visual Studio. Set WINSDK / WINSDKARCH, or keep the folders in
rem ..\winsdk\sdk and ..\winsdk\sdkx64 next to this repository.
if not defined WINSDK (
  if exist "%~dp0..\winsdk\sdk\c\Include" set "WINSDK=%~dp0..\winsdk\sdk"
)
if not defined WINSDKARCH (
  if exist "%~dp0..\winsdk\sdkx64\c\ucrt" set "WINSDKARCH=%~dp0..\winsdk\sdkx64"
)

rem Locate Visual Studio and add its CMake, Ninja and LLVM when they are not on PATH.
rem VS_PATH can also be set by hand, e.g. set VS_PATH=C:\path\to\Visual Studio
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not defined VS_PATH (
  if exist "%VSWHERE%" (
    for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS_PATH=%%i"
  )
)
if not defined VS_PATH (
  if exist "%VSWHERE%" (
    for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -property installationPath`) do set "VS_PATH=%%i"
  )
)
if not defined VS_PATH (
  for %%p in (
    "%ProgramFiles%\Microsoft Visual Studio\2022\Community"
    "%ProgramFiles%\Microsoft Visual Studio\2022\Professional"
    "%ProgramFiles%\Microsoft Visual Studio\2022\Enterprise"
  ) do if exist "%%~p\VC\Auxiliary\Build\vcvars64.bat" set "VS_PATH=%%~p"
)
if defined VS_PATH (
  if exist "%VS_PATH%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" set "PATH=%VS_PATH%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%PATH%"
  if exist "%VS_PATH%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe" set "PATH=%VS_PATH%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
  if exist "%VS_PATH%\VC\Tools\Llvm\x64\bin\clang.exe" set "PATH=%VS_PATH%\VC\Tools\Llvm\x64\bin;%PATH%"
)
if not defined VCINSTALLDIR (
  if defined VS_PATH call "%VS_PATH%\VC\Auxiliary\Build\vcvars64.bat"
)
rem Do not redirect the vcvars output: its internal for /f queries capture
rem stdout, and redirecting it leaves INCLUDE/LIB half-initialized.

if defined WINSDK (
  set "WINSDKVER="
  for /d %%v in ("%WINSDK%\c\Include\*") do set "WINSDKVER=%%~nxv"
  if not defined WINSDKARCH (
    echo [ERROR] WINSDK is set but WINSDKARCH is not.
    echo         Set WINSDKARCH to the Microsoft.Windows.SDK.CPP.x64 folder.
    exit /b 1
  )
  if not defined WINSDKVER (
    echo [ERROR] no version folder under %WINSDK%\c\Include
    exit /b 1
  )
  set "INCLUDE=%WINSDK%\c\Include\!WINSDKVER!\ucrt;%WINSDK%\c\Include\!WINSDKVER!\shared;%WINSDK%\c\Include\!WINSDKVER!\um;%WINSDK%\c\Include\!WINSDKVER!\winrt;%WINSDK%\c\Include\!WINSDKVER!\cppwinrt;!INCLUDE!"
  set "LIB=%WINSDKARCH%\c\ucrt\x64;%WINSDKARCH%\c\um\x64;!LIB!"
  echo Using NuGet Windows SDK !WINSDKVER!
)

where cmake >nul 2>nul
if errorlevel 1 (
  echo [ERROR] cmake was not found in PATH.
  echo         Install CMake or the Visual Studio CMake tools.
  exit /b 1
)
where clang >nul 2>nul
if errorlevel 1 (
  echo [ERROR] clang was not found in PATH.
  echo         Install the LLVM/Clang component in Visual Studio, or add
  echo         ...\VC\Tools\Llvm\x64\bin to PATH and run this again.
  exit /b 1
)

cd /d "%~dp0"
cmake --preset win-amd64 -DCMAKE_PREFIX_PATH="%REXSDK_DIR%" || exit /b 1
cmake --build --preset win-amd64-release --parallel || exit /b 1

echo.
echo Build finished: out\build\win-amd64\Release\transformers_dotm.exe
