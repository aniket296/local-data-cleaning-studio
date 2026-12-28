@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ================================================================
echo   Local CSV/Excel Data Cleaning ^& Validation Studio Launcher
echo ================================================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating local virtual environment ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create .venv. Ensure Python 3.11+ is installed and on PATH.
        pause
        exit /b 1
    )
    echo [2/3] Installing runtime dependencies...
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies from requirements.txt.
        pause
        exit /b 1
    )
)

if not exist "assets\app_icon.ico" (
    echo [2/3] Generating studio icon asset...
    .venv\Scripts\python.exe scripts\generate_icon.py
)

echo [3/3] Launching Local Data Cleaning Studio...
.venv\Scripts\python.exe -m src.main
if errorlevel 1 (
    echo ERROR: Application exited with code %errorlevel%.
    pause
    exit /b %errorlevel%
)

endlocal
