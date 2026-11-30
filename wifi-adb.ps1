$ErrorActionPreference = "Continue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }
$adb = Join-Path $root "platform-tools\adb.exe"

function Say($msg, $color = "Gray") { Write-Host $msg -ForegroundColor $color }

if (-not (Test-Path $adb)) { Say "找不到 adb.exe: $adb" Red; exit 1 }

Say "============================================" Cyan
Say "  华为鸿蒙 4.2 - 无线调试一键连接" Cyan
Say "============================================" Cyan
Say ""

function Get-OnlineDevices {
    $out = & $adb devices 2>$null
    if (-not $out) { return @() }
    $out | Select-Object -Skip 1 | Where-Object { $_ -match "\sdevice$" } | ForEach-Object { ($_ -split "\s+")[0] }
}

$devs = @(Get-OnlineDevices)
$usbDev = $devs | Where-Object { $_ -notmatch ":" }
$netDev = $devs | Where-Object { $_ -match ":" }

if ($netDev) {
    Say "[已连接] 网络设备: $($netDev -join ', ')" Green
    & $adb devices
    Say ""
    Say "无需重复操作，直接双击 mirror-phone.bat 投屏。" Green
    Read-Host "`n按回车退出"
    exit 0
}

if (-not $usbDev) {
    Say "[需要一步] 当前没有检测到 USB 连接的手机。" Yellow
    Say ""
    Say "第一次必须用数据线连一次（之后就再也不用插线了）：" White
    Say "  1. 数据线连接电脑"
    Say "  2. 手机弹出'允许USB调试吗' -> 勾选'始终允许' -> 确定"
    Say "  3. 重新双击本文件"
    Say ""
    Say "如果手机不弹窗：开发人员选项 -> 撤销USB调试授权 -> 重新插线" Yellow
    Read-Host "`n按回车退出"
    exit 1
}

Say "[1/4] 检测到 USB 设备: $usbDev" Green
Say "[2/4] 切换到无线模式 (adb tcpip 5555)..."
& $adb tcpip 5555 2>&1 | ForEach-Object { Say "      $_" }
Start-Sleep -Seconds 2

Say "[3/4] 读取手机 WLAN IP..."
$ip = $null
$route = & $adb shell ip route 2>$null
if ($route) {
    $m = [regex]::Match(($route -join " "), "src\s+(\d{1,3}(?:\.\d{1,3}){3})")
    if ($m.Success) { $ip = $m.Groups[1].Value }
}
if (-not $ip) {
    $addr = & $adb shell ip addr show wlan0 2>$null
    if ($addr) {
        $m = [regex]::Match(($addr -join " "), "inet\s+(\d{1,3}(?:\.\d{1,3}){3})")
        if ($m.Success) { $ip = $m.Groups[1].Value }
    }
}
if (-not $ip) {
    Say "      自动读取失败，请手动输入（手机: 设置-WLAN-当前网络-IP）" Yellow
    $ip = Read-Host "      手机 IP"
}
Say "      手机 IP: $ip" Green

Say "[4/4] 建立无线连接..."
$target = "${ip}:5555"
& $adb connect $target 2>&1 | ForEach-Object { Say "      $_" }
Start-Sleep -Seconds 1

$after = @(Get-OnlineDevices)
if ($after -match [regex]::Escape($target)) {
    Say ""
    Say "[成功] 无线调试已建立: $target" Green
    Say ""
    Say "现在可以拔掉数据线了。之后每次开机只需：" White
    Say "  1. 手机和电脑连同一个 WiFi"
    Say "  2. 双击 reconnect.bat" 
    Say "  3. 双击 mirror-phone.bat 投屏 / run-cvabm.bat 挂机"
    Say ""
    Say "注意: 手机重启后无线连接会失效，需要重新插一次线跑本脚本。" Yellow
    & $adb devices
} else {
    Say ""
    Say "[失败] 连接没建立。排查：" Red
    Say "  1. 手机和电脑是否同一 WiFi（电脑: 192.168.3.119）"
    Say "  2. 手机防火墙/华为的'网络加速'是否拦截"
    Say "  3. 重新插线再跑一次本脚本"
    & $adb devices
}
Read-Host "`n按回车退出"