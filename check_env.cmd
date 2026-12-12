@echo off
setlocal

echo CMake:
where cmake
cmake --version | findstr /b "cmake version"
echo.
echo Ninja:
where ninja
echo.
echo Clang:
where clang
clang --version | findstr /b "clang version"
echo.
echo ReXGlue SDK:
if "%REXSDK_DIR%"=="" (
  echo   REXSDK_DIR is not set.
) else (
  echo   REXSDK_DIR=%REXSDK_DIR%
  if exist "%REXSDK_DIR%\lib\cmake\rexglue\rexglueConfig.cmake" (
    echo   rexglueConfig.cmake: found
  ) else (
    echo   rexglueConfig.cmake: NOT FOUND
  )
)
