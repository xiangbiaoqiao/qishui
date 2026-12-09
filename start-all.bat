@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_env.bat"
title Qishui Auto - Full Auto

echo ============================================
echo   Qishui Auto - Full Auto
echo ============================================
echo.
echo [Device] %ANDROID_SERIAL%

echo [1/5] Connecting...
"%ADB%" connect %ANDROID_SERIAL% >nul 2>&1
"%ADB%" devices -l

echo [2/5] Keep screen on...
"%ADB%" shell settings put system screen_off_timeout 2147483647 >nul 2>&1
"%ADB%" shell input keyevent 224 >nul 2>&1

echo [3/5] Launch Qishui...
"%ADB%" shell monkey -p com.luna.music -c android.intent.category.LAUNCHER 1 >nul 2>&1
timeout /t 6 >nul

echo [4/5] Open welfare page...
"%ADB%" shell input tap 760 2244 >nul 2>&1
timeout /t 4 >nul
"%ADB%" shell input tap 369 162 >nul 2>&1
timeout /t 2 >nul

echo [5/5] Start watchdog + bot...
start "watchdog" /min cmd /c "%~dp0watchdog.bat"
start "" "%~dp0scrcpy-win64-v5.0.1\scrcpy.exe" --serial %ANDROID_SERIAL% --max-size 1000 --max-fps 30 --video-codec=h264 --window-title "Nova13" --always-on-top --stay-awake --no-audio
echo.
echo Running. Reward cap: 30 days.
echo Press Ctrl+C to stop manually.
echo.

cd /d "%~dp0cvabm-qishui"
:loop
python qishui_auto.py
if errorlevel 99 goto finish
echo.
echo [Bot exited] restart in 5s
timeout /t 5 >nul
goto loop

:finish
echo [Done] Free listening days reached the cap. Stopped.
taskkill /FI "WINDOWTITLE eq watchdog*" /F >nul 2>&1
pause