$ErrorActionPreference = "SilentlyContinue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$root = $PSScriptRoot; if (-not $root) { $root = (Get-Location).Path }
$adb  = Join-Path $root "platform-tools\adb.exe"
$lastFile = Join-Path $root "last_ip.txt"

function Say($m, $c = "Gray") { Write-Host $m -ForegroundColor $c }
function Get-Online {
    $o = & $adb devices 2>$null
    if (-not $o) { return @() }
    $o | Select-Object -Skip 1 | Where-Object { $_ -match "\sdevice$" } | ForEach-Object { ($_ -split "\s+")[0] }
}

Say "============================================" Cyan
Say "  重连无线手机" Cyan
Say "============================================" Cyan

$before = @(Get-Online)
if ($before -match ":") { Say "[已在连接] $($before -join ', ')" Green; & $adb devices; Read-Host "`n回车退出"; exit 0 }

$candidates = @()
if (Test-Path $lastFile) {
    $saved = (Get-Content $lastFile -Raw).Trim()
    if ($saved) { $candidates += $saved }
}

# 本机所在的 /24 网段
$localIP = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like "192.168.*" -or $_.IPAddress -like "10.*" } | Select-Object -First 1).IPAddress
if (-not $localIP) {
    Say "无法确定本机 IP，请确认网络连接后再试" Red
    Read-Host "回车退出"
    exit 1
}
$prefix = ($localIP -split "\.")[0..2] -join "."

Say "[1/2] 尝试已知地址..."
foreach ($c in $candidates) {
    Say "      connect $c"
    & $adb connect $c 2>&1 | Out-Null
    if (@(Get-Online) -match [regex]::Escape($c)) { $ok = $c; break }
}

if (-not $ok) {
    Say "[2/2] 扫描 $prefix.0/24 的 5555 端口..."
    $targets = 1..254 | ForEach-Object { "$prefix.$_" }
    $found = @()
    $jobs = @()
    foreach ($t in $targets) {
        $client = New-Object System.Net.Sockets.TcpClient
        $jobs += [pscustomobject]@{ IP = $t; Client = $client; Task = $client.ConnectAsync($t, 5555) }
    }
    Start-Sleep -Milliseconds 900
    foreach ($j in $jobs) {
        if ($j.Client.Connected) { $found += $j.IP }
        $j.Client.Close()
    }
    foreach ($f in $found) {
        Say "      发现 $f"
        $addr = "${f}:5555"
        & $adb connect $addr 2>&1 | Out-Null
        if (@(Get-Online) -match [regex]::Escape($addr)) { $ok = $addr; break }
    }
}

if ($ok) {
    ($ok -split ":")[0] | Set-Content $lastFile -Encoding ascii
    Say ""
    Say "[成功] $ok" Green
    & $adb devices
} else {
    Say ""
    Say "[失败] 没找到手机。检查：手机和电脑同一 WiFi / 手机是否重启过（重启需重新插线跑 wifi-adb.bat）" Red
    & $adb devices
}
Read-Host "`n按回车退出"