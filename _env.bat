@echo off
rem 公共环境: PATH + 无线设备序列号(从 last_ip.txt 读)
set "PATH=%~dp0platform-tools;%~dp0scrcpy-win64-v5.0.1;%PATH%"
set "PYTHONUTF8=1"
set "ADB=%~dp0platform-tools\adb.exe"
set "QSIP="
if exist "%~dp0last_ip.txt" for /f "usebackq delims=" %%I in ("%~dp0last_ip.txt") do set "QSIP=%%I"
if defined QSIP set "ANDROID_SERIAL=%QSIP%:5555"