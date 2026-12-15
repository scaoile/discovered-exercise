@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CMD="
py -3 --version >nul 2>nul
if not errorlevel 1 set "PYTHON_CMD=py -3"

if not defined PYTHON_CMD (
  python --version >nul 2>nul
  if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
  echo Error: Python 3.9 or newer was not found. Install Python 3.9+ and try again.
  pause
  exit /b 1
)

%PYTHON_CMD% -m stuck_report.web %*
if errorlevel 1 pause
endlocal
