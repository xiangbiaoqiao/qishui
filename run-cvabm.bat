@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_env.bat"
title Qishui Auto - CLI

echo [Device] %ANDROID_SERIAL%
"%ADB%" connect %ANDROID_SERIAL% >nul 2>&1
"%ADB%" devices
echo.
echo Press Ctrl+C to stop.
echo.

cd /d "%~dp0cvabm-qishui"
python qishui_auto.py %*

echo.
echo [Bot exited] code=%errorlevel%
pause