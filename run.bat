@echo off
chcp 65001 >nul
setlocal
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
title SubKit
cd /d "%~dp0"

if "%MKV_EXTRACTOR_PORT%"=="" set "MKV_EXTRACTOR_PORT=5000"
set "SUBKIT_URL=http://127.0.0.1:%MKV_EXTRACTOR_PORT%"

set "PYTHON_CMD="
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
) else (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_CMD=py -3"
    )
)

if "%PYTHON_CMD%"=="" (
    echo.
    echo [ERROR] Python 3.10 or newer was not found on PATH.
    echo Please install Python from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Setting up SubKit environment ^(first run only^)...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -B -c "import flask, py_subtitle_extractor, rich" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages ^(first run only^)...
    ".venv\Scripts\python.exe" -B -m pip install --quiet --disable-pip-version-check -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install required packages.
        pause
        exit /b 1
    )
)

cls
".venv\Scripts\python.exe" -B -m utils.terminal_ui "%SUBKIT_URL%"

start "" /b cmd /c "ping -n 3 127.0.0.1 >nul & start "" "%SUBKIT_URL%""

".venv\Scripts\python.exe" -B app.py
if errorlevel 1 (
    echo.
    echo [ERROR] SubKit stopped with an error. Check logs\app.log for details.
    pause
    exit /b 1
)

endlocal
