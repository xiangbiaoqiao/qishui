@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_env.bat"
title 手机投屏 - scrcpy
echo [设备] %ANDROID_SERIAL%
"%ADB%" connect %ANDROID_SERIAL% >nul 2>&1
echo 操作: 鼠标左键=点击  滚轮=滑动  键盘=输入  Ctrl+H=返回  Ctrl+B=主页
echo.
"%~dp0scrcpy-win64-v5.0.1\scrcpy.exe" --serial %ANDROID_SERIAL% --max-size 1000 --max-fps 30 --video-codec=h264 --window-title "Nova13" --always-on-top --stay-awake --no-audio