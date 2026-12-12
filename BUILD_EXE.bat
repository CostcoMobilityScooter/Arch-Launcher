@echo off
cd /d "%~dp0"
echo Installing dependencies...
python -m pip install -r requirements.txt pyinstaller || goto :fail
echo Combining ARCH's parts into one file for the build...
python arch.py --combine build\ARCH.py || goto :fail
echo Building ARCH.exe...
set EXTRA=
python -m pip install -q pywebview >nul 2>&1
python -c "import webview" >nul 2>&1 && set EXTRA=--collect-all webview
python -m PyInstaller --noconfirm --onefile --windowed --name ARCH --icon arch.ico --add-data "arch.ico;." %EXTRA% build\ARCH.py || goto :fail
echo.
echo Done: dist\ARCH.exe  (your arch_config.json goes next to the exe; plugins go in a plugins folder next to it)
pause
exit /b 0
:fail
echo Build failed. Scroll up for the error.
pause
exit /b 1
