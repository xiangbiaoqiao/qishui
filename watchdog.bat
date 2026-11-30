@echo off
rem 无线守护: 每 45 秒确保连接在线
cd /d "%~dp0"
set "PATH=%~dp0platform-tools;%PATH%"
set /p QSIP=<"%~dp0last_ip.txt"
set "ANDROID_SERIAL=%QSIP%:5555"
:loop
"%PATH%adb.exe" connect %ANDROID_SERIAL% >nul 2>&1
timeout /t 45 >nul
goto loop