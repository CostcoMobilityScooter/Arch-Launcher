@echo off
setlocal
cd /d "%~dp0"
set "ARCH_DIR=%~dp0"
title ARCH setup
echo.
echo   Setting up ARCH...
echo.

python --version >nul 2>&1
if errorlevel 1 (
  echo   Python isn't installed, or isn't on PATH.
  echo   Install it from python.org and tick "Add python.exe to PATH", then run this again.
  goto :fail
)

echo   [1/3] Clearing download blocks on these files...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath $env:ARCH_DIR -Recurse | Unblock-File" >nul 2>&1

echo   [2/3] Installing Python packages...
python -m pip install --upgrade --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto :fail
echo   Installing the built-in video player (optional)...
python -m pip install --upgrade --disable-pip-version-check -q pywebview >nul 2>&1
if errorlevel 1 echo   (skipped: videos will open in an Edge window instead)
echo   Installing now-playing support (optional)...
python -m pip install --upgrade --disable-pip-version-check -q winrt-runtime winrt-Windows.Media.Control winrt-Windows.Foundation >nul 2>&1
if errorlevel 1 echo   (skipped: play/pause/next still work, np won't show titles)
echo   Installing the tray icon (optional)...
python -m pip install --upgrade --disable-pip-version-check -q pystray pillow >nul 2>&1
if errorlevel 1 echo   (skipped: ARCH works fine without a tray icon)

echo   [3/3] Creating shortcuts...
python "%~dp0arch.py" --install-shortcuts
if errorlevel 1 (
  echo.
  echo   No shortcuts could be made, but ARCH is installed.
  echo   You can still start it by double-clicking START_ARCH.bat in this folder.
)

echo.
echo   Done. Open ARCH from the shortcut, by searching "ARCH" in Start, or with START_ARCH.bat.
echo.
set /p RUN="  Start ARCH now? [Y/n] "
if /i not "%RUN%"=="n" call "%~dp0START_ARCH.bat"
exit /b 0

:fail
echo.
echo   Setup didn't finish. Scroll up to see what went wrong.
pause
exit /b 1
