@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

echo ================================================================
echo   Building Windows Installer ^(LocalDataCleaningStudio_Setup.exe^)
echo ================================================================

call "scripts\build_exe.bat"
if errorlevel 1 (
    echo ERROR: Standalone executable build failed. Aborting installer build.
    exit /b 1
)

set "ISCC_EXE="

if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
) else if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
    set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
) else if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
) else (
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do (
        if not defined ISCC_EXE set "ISCC_EXE=%%I"
    )
)

if not defined ISCC_EXE (
    echo.
    echo ----------------------------------------------------------------
    echo NOTICE: Inno Setup 6 ^(ISCC.exe^) was not found on this machine.
    echo Your standalone executable is ready at:
    echo   dist\LocalDataCleaningStudio.exe
    echo.
    echo To build the Windows Setup installer, install Inno Setup 6 from:
    echo   https://jrsoftware.org/isdl.php
    echo and re-run scripts\build_installer.bat.
    echo ----------------------------------------------------------------
    endlocal
    exit /b 0
)

echo.
echo [4/4] Compiling Inno Setup installer via: "%ISCC_EXE%"
"%ISCC_EXE%" "installer\setup.iss"
if errorlevel 1 (
    echo ERROR: Inno Setup compilation failed.
    exit /b 1
)

echo.
echo SUCCESS: Built installer at dist_installer\LocalDataCleaningStudio_Setup.exe
dir "dist_installer\LocalDataCleaningStudio_Setup.exe"
endlocal
exit /b 0
