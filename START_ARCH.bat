@echo off
rem Starts ARCH without a console window (falls back to python if pythonw isn't available).
cd /d "%~dp0"
where pythonw >nul 2>&1
if errorlevel 1 (
  start "" python "%~dp0arch.py"
) else (
  start "" pythonw "%~dp0arch.py"
)
