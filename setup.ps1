$ErrorActionPreference = "Continue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }
Set-Location $root

function Say($msg, $color = "Gray") { Write-Host $msg -ForegroundColor $color }

Say "============================================" Cyan
Say "  环境安装：adb + scrcpy + Python 依赖" Cyan
Say "============================================" Cyan
Say ""

# ---------- 1. Python ----------
Say "[1/4] 检查 Python..." White
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) {
    Say "  未找到 Python。请安装 Python 3.10 ~ 3.12 并勾选 Add to PATH" Red
    Say "  https://www.python.org/downloads/" Yellow
    Read-Host "按回车退出"
    exit 1
}
$ver = (& python -V 2>&1) -replace "Python ", ""
Say "  已安装 Python $ver" Green
if ($ver -match "^3\.(1[3-9])") {
    Say "  警告：3.13+ 可能没有 onnxruntime 轮子，建议换 3.10~3.12" Yellow
}

# ---------- 2. platform-tools ----------
Say "[2/4] 检查 adb (platform-tools)..." White
if (Test-Path "$root\platform-tools\adb.exe") {
    Say "  已存在，跳过" Green
} else {
    $url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
    try {
        Say "  下载 $url" Gray
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -Uri $url -OutFile "$root\_pt.zip" -TimeoutSec 300 -UseBasicParsing
        Expand-Archive -Path "$root\_pt.zip" -DestinationPath $root -Force
        Remove-Item "$root\_pt.zip" -Force
        Say "  adb 就绪" Green
    } catch {
        Say "  下载失败：$($_.Exception.Message)" Red
        Say "  可手动下载后解压到本目录（文件夹名 platform-tools）" Yellow
        Say "  https://developer.android.com/studio/releases/platform-tools" Yellow
    }
}

# ---------- 3. scrcpy ----------
Say "[3/4] 检查 scrcpy..." White
$scrcpyDir = Get-ChildItem $root -Directory -Filter "scrcpy-win64-*" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($scrcpyDir) {
    Say "  已存在：$($scrcpyDir.Name)，跳过" Green
} else {
    $url = "https://github.com/Genymobile/scrcpy/releases/download/v5.0.1/scrcpy-win64-v5.0.1.zip"
    try {
        Say "  下载 scrcpy 5.0.1" Gray
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -Uri $url -OutFile "$root\_scrcpy.zip" -TimeoutSec 300 -UseBasicParsing
        Expand-Archive -Path "$root\_scrcpy.zip" -DestinationPath $root -Force
        Remove-Item "$root\_scrcpy.zip" -Force
        # 删掉自带的旧 adb，统一使用 platform-tools 里的版本，避免 server 版本冲突
        Remove-Item "$root\scrcpy-win64-v5.0.1\adb.exe" -Force -ErrorAction SilentlyContinue
        Remove-Item "$root\scrcpy-win64-v5.0.1\AdbWinApi.dll" -Force -ErrorAction SilentlyContinue
        Remove-Item "$root\scrcpy-win64-v5.0.1\AdbWinUsbApi.dll" -Force -ErrorAction SilentlyContinue
        Say "  scrcpy 就绪" Green
    } catch {
        Say "  下载失败：$($_.Exception.Message)" Red
        Say "  可手动下载：https://github.com/Genymobile/scrcpy/releases" Yellow
    }
}

# ---------- 4. Python 依赖 ----------
Say "[4/4] 安装 Python 依赖..." White
Say "  opencv-python / numpy / rapidocr-onnxruntime" Gray
# 注意：必须设 PYTHONUTF8，否则 pip 读 UTF-8 的中文注释 requirements.txt 会报 GBK 解码错误
$env:PYTHONUTF8 = "1"
& python -m pip install --upgrade pip --quiet 2>&1 | Out-Null
& python -m pip install opencv-python numpy rapidocr-onnxruntime --disable-pip-version-check
if ($LASTEXITCODE -eq 0) {
    Say "  依赖安装完成" Green
} else {
    Say "  依赖安装失败，请手动执行：" Red
    Say "  python -m pip install opencv-python numpy rapidocr-onnxruntime" Yellow
}

Say ""
Say "============================================" Cyan
Say "  安装结束" Cyan
Say "============================================" Cyan
Say "下一步：" White
Say "  1. 手机：设置 → 关于手机 → 连点版本号 7 次" 
Say "  2. 开发人员选项 → 打开 USB 调试"
Say "  3. 数据线连电脑，手机弹窗点「始终允许」"
Say "  4. 双击 wifi-adb.bat   （第一次用数据线，之后可拔线）"
Say "  5. 双击 start-all.bat  （全自动挂机）"
Say ""
Read-Host "按回车退出"
