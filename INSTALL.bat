@echo off
setlocal
cd /d "%~dp0"
title First Time Setup

echo ================================================================
echo FIRST TIME SETUP
echo ================================================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python launcher "py" not found.
    echo Install Python 3.10+ first.
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
py -m venv .venv
if errorlevel 1 goto :failed

echo [2/3] Updating pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :failed

echo [3/3] Installing packages...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed

echo.
echo Python setup complete.
echo.
echo FFmpeg is also required.
echo Put ffmpeg.exe and ffprobe.exe in:
echo   tools\ffmpeg\bin
echo.
echo Also install the font:
echo   Noto Sans SC SemiBold
echo.
echo Then run START.bat and select SYSTEM CHECK.
pause
exit /b 0

:failed
echo.
echo [ERROR] Setup failed.
pause
exit /b 1
