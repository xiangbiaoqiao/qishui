@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
set "PATH=%~dp0platform-tools;%PATH%"
set "PYTHONUTF8=1"
set "ADB=%~dp0platform-tools\adb.exe"
set "APP=com.luna.music"

title Qishui Auto - Emulator Mode

echo ============================================
echo   汽水音乐自动看广告 - 模拟器一键挂机
echo ============================================
echo.

echo [1/4] 重置 adb 服务...
"%ADB%" kill-server >nul 2>&1
"%ADB%" start-server >nul 2>&1
echo       OK

echo [2/4] 尝试连接常见模拟器端口...
for %%P in (5555 5557 16384 16416 7555 5565 62001 21503) do "%ADB%" connect 127.0.0.1:%%P >nul 2>&1

echo [3/4] 检查设备...
"%ADB%" devices
set "ONLINE=0"
for /f "skip=1 tokens=1,2" %%A in ('"%ADB%" devices') do if "%%B"=="device" set /a ONLINE+=1
if "!ONLINE!"=="0" goto nodevice
echo       在线设备: !ONLINE! 台
goto run

:nodevice
echo.
echo [错误] 没检测到在线设备, 请依次检查:
echo        1. 模拟器已启动并进入桌面
echo        2. 模拟器设置里已开启 ADB 调试
echo           MuMu: 设置 - 其他 - ADB调试
echo           雷电: 设置 - 其他设置 - ADB调试
echo        3. 重新双击本文件
echo.
pause
exit /b 1

:run
echo [4/4] 拉起汽水音乐并开始挂机...
"%ADB%" shell monkey -p %APP% -c android.intent.category.LAUNCHER 1 >nul 2>&1
echo.
echo [提示] 首次使用请在模拟器里手动进入: 我的 - 福利中心 - 看广告领时长
echo [提示] 之后脚本自动循环, 按 Ctrl + C 彻底停止
echo.
timeout /t 3 >nul

:loop
cd /d "%~dp0cvabm-qishui"
python qishui_auto.py
echo.
echo [脚本退出] 5 秒后自动重启, 按 Ctrl + C 彻底停止
timeout /t 5 >nul
goto loop