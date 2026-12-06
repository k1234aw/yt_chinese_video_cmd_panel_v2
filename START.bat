@echo off
setlocal
cd /d "%~dp0"
title YouTube to Chinese Video Maker

if not exist ".venv\Scripts\python.exe" (
    echo ================================================================
    echo FIRST TIME SETUP REQUIRED
    echo ================================================================
    echo.
    echo START.bat can create the Python environment and install:
    echo   - yt-dlp
    echo   - faster-whisper
    echo.
    choice /C YN /M "Run setup now"
    if errorlevel 2 goto :end
    call INSTALL.bat
    if errorlevel 1 goto :end
)

if not exist ".venv\Scripts\python.exe" (
    echo Setup is incomplete.
    pause
    goto :end
)

".venv\Scripts\python.exe" panel.py
if errorlevel 1 (
    echo.
    echo [ERROR] Panel failed. Try running INSTALL.bat again.
    pause
)

:end
endlocal
