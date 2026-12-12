@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title Building the ARCH installer
echo.
echo   Builds dist\ARCH-Setup-^<version^>.exe, a release zip and SHA256SUMS.txt.
echo   Needs: Python 3.10+ (the one you use for ARCH) and Inno Setup 6 (free: jrsoftware.org).
echo.

set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do (
  if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  echo   Inno Setup 6 isn't installed. Get it free from https://jrsoftware.org/isdl.php then run this again.
  goto :fail
)
python --version >nul 2>&1 || (echo   Python isn't on PATH. & goto :fail)
for /f "delims=" %%V in ('python tools\version.py') do set "VER=%%V"
for /f "delims=" %%B in ('python -c "import sys;print(sys.base_prefix)"') do set "PYHOME=%%B"
echo   ARCH !VER! · using Python from !PYHOME!

echo   [1/5] Copying a private Python into the installer...
if exist build rmdir /s /q build
mkdir build\app
robocopy "!PYHOME!" build\app\python /E /NFL /NDL /NJH /NJS /NP /XD Doc Tools include libs test tests __pycache__ site-packages idlelib turtledemo /XF *.pdb *.chm >nul
if errorlevel 8 goto :fail
mkdir build\app\python\Lib\site-packages
build\app\python\python.exe -m ensurepip --default-pip >nul || goto :fail

echo   [2/5] Installing ARCH's packages into it...
build\app\python\python.exe -m pip install --no-warn-script-location -q -r requirements.txt || goto :fail
build\app\python\python.exe -m pip install --no-warn-script-location -q pywebview pystray pillow >nul 2>&1
build\app\python\python.exe -m pip install --no-warn-script-location -q winrt-runtime winrt-Windows.Media.Control winrt-Windows.Foundation >nul 2>&1
build\app\python\python.exe -c "import tkinter, psutil" || (echo   The private Python is missing tkinter. & goto :fail)

echo   [3/5] Adding ARCH...
for %%F in (arch.py arch.ico arch_discord.png README.txt LICENSE.txt requirements.txt) do copy /y %%F build\app\ >nul
robocopy archlib build\app\archlib /E /NFL /NDL /NJH /NJS /NP /XD __pycache__ >nul
robocopy plugins build\app\plugins /E /NFL /NDL /NJH /NJS /NP >nul
robocopy discord_assets build\app\discord_assets /E /NFL /NDL /NJH /NJS /NP >nul

echo   [4/5] Building the installer...
if not exist dist mkdir dist
"!ISCC!" /Qp /DAppVersion=!VER! installer\ARCH.iss || goto :fail

if defined ARCH_SIGN_CERT (
  echo   Signing it with your certificate...
  signtool sign /f "%ARCH_SIGN_CERT%" /p "%ARCH_SIGN_PASS%" /fd sha256 /tr http://timestamp.digicert.com /td sha256 dist\ARCH-Setup-!VER!.exe || goto :fail
)

echo   [5/5] Making the release zip and fingerprints...
if exist "dist\ARCH-!VER!.zip" del "dist\ARCH-!VER!.zip"
powershell -NoProfile -Command "$f = Get-ChildItem -Force | Where-Object { $_.Name -notin @('build','dist','update_backups','browser_data','.git') -and $_.Name -notlike 'arch_config*' -and $_.Name -notlike 'arch_errors*' }; New-Item -ItemType Directory -Force -Path build\zip\ARCH-!VER! | Out-Null; $f | Copy-Item -Destination build\zip\ARCH-!VER! -Recurse -Force; Get-ChildItem build\zip -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force; Compress-Archive -Path build\zip\ARCH-!VER! -DestinationPath dist\ARCH-!VER!.zip" || goto :fail
powershell -NoProfile -Command "Get-ChildItem dist\ARCH-Setup-!VER!.exe, dist\ARCH-!VER!.zip | ForEach-Object { (Get-FileHash $_ -Algorithm SHA256).Hash.ToLower() + '  ' + $_.Name } | Set-Content dist\SHA256SUMS.txt" || goto :fail

echo.
echo   Done. In the dist folder:
echo     ARCH-Setup-!VER!.exe   give this to people (or upload it to a GitHub release)
echo     ARCH-!VER!.zip         for people who run ARCH from a folder
echo     SHA256SUMS.txt          upload it with them so updates can check the files
echo.
pause
exit /b 0
:fail
echo.
echo   The build stopped. Scroll up to see why.
pause
exit /b 1
