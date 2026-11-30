@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PATH=%~dp0platform-tools;%PATH%"
set "PYTHONUTF8=1"
title 手机环境检测

echo ============================================
echo   手机环境检测（鸿蒙版本 / adb / 分辨率）
echo ============================================
echo.

adb devices
echo.

set "ONLINE=0"
for /f "skip=1 tokens=1,2" %%A in ('adb devices') do if "%%B"=="device" set /a ONLINE+=1
if "%ONLINE%"=="0" (
    echo [错误] 未检测到已授权的设备。
    echo        1. 手机: 设置-关于手机-连点版本号 7 次 开开发者选项
    echo        2. 设置-系统和更新-开发人员选项-USB调试 打开
    echo        3. 数据线连电脑, 手机上弹窗点"允许"
    echo        4. 再跑本文件
    echo.
    pause
    exit /b 1
)

echo ---------------- 系统信息 ----------------
echo [HarmonyOS 版本]
adb shell getprop ro.build.version.harmonyos
adb shell getprop hw_sc.build.platform.version
echo [Android 兼容版本]
adb shell getprop ro.build.version.release
echo [机型]
adb shell getprop ro.product.model
echo [厂商]
adb shell getprop ro.product.brand
echo.
echo ---------------- 分辨率 ----------------
adb shell wm size
echo.
echo ---------------- 汽水音乐 ----------------
adb shell pm list packages com.luna.music
echo.
echo [判读] 上面 HarmonyOS 版本若为空或 4.x  ^-^> 走 scrcpy + 脚本方案
echo        若是 5.x / NEXT             ^-^> adb 受限, 改用模拟器方案
echo.
pause