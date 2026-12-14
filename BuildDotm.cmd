@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if exist "python\python.exe" (
  "python\python.exe" "tools\builder\builder_launch.py" %*
) else (
  py -3 "tools\builder\builder_launch.py" %*
)
set "RC=%ERRORLEVEL%"

if "%~1"=="" pause
exit /b %RC%
