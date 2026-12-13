@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
  if errorlevel 1 goto error
)
set "P=.venv\Scripts\python.exe"
"%P%" -c "import PyQt5.QtWidgets" 2>nul
if errorlevel 1 (
  "%P%" -m pip install -r requirements.txt
  if errorlevel 1 goto error
)
"%P%" main.py
if not errorlevel 1 exit /b 0
:error
echo Check Python 3.11-3.13, the project folder and the internet connection.
pause
exit /b 1
