@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

echo ================================================================
echo   Building Standalone LocalDataCleaningStudio.exe
echo ================================================================

if not exist ".venv\Scripts\activate.bat" (
    echo ERROR: .venv not found. Run run_local.bat or create .venv first.
    exit /b 1
)

call ".venv\Scripts\activate.bat"

echo [1/3] Running automated unit test suite ^(pytest^)...
pytest -q
if errorlevel 1 (
    echo ERROR: Unit tests failed. Aborting executable build.
    exit /b 1
)

echo [2/3] Generating studio icon asset...
python scripts\generate_icon.py
if errorlevel 1 (
    echo ERROR: Icon generation failed.
    exit /b 1
)

echo [3/3] Compiling standalone Windows executable via PyInstaller...
pyinstaller --clean --noconfirm build_windows.spec
if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    exit /b 1
)

if not exist "dist\LocalDataCleaningStudio.exe" (
    echo ERROR: Expected output dist\LocalDataCleaningStudio.exe was not found.
    exit /b 1
)

echo.
echo SUCCESS: Built dist\LocalDataCleaningStudio.exe
dir "dist\LocalDataCleaningStudio.exe"
endlocal
exit /b 0
