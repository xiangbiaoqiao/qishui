# 交接文档 · 汽水音乐自动看广告

> 最后更新：2026-12-02
> 用途：新开会话时把这份文档丢给 AI，可直接接上上下文。

---

## 一、一句话现状

**已上线可用。** 电脑通过 adb 控制手机，自动完成汽水音乐「看广告领免费听时长」的完整循环，实测一天从 13 天刷到 30 天上限，全程零手动。已封装成一键启动并推送 GitHub。

---

## 二、位置

| 项 | 值 |
|---|---|
| 本地目录 | `E:\gitHub_project_local\qishui` |
| GitHub | https://github.com/xiangbiaoqiao/qishui （Public，2 个 commit） |
| 原 D 盘路径 | 已移走，**不要再找** |
| 主入口 | `start-all.bat` |

---

## 三、环境事实（新会话必读）

### 手机
- 型号：华为 **nova13**（`BLK-AL80`）
- 系统：**HarmonyOS 4.2.0**（基于 AOSP 12，adb 完整可用）
- 分辨率：**1084 x 2412**，density 480
- 汽水音乐 App：`com.luna.music`（已装，测试时版本 21.8.0）

> ⚠️ 如果手机升级到 **HarmonyOS NEXT 5.x**，adb 会被移除（只剩 hdc），本方案全部失效，只能转模拟器。

### 电脑
- Windows 11 家庭版，Ryzen 7 6800H
- Python 3.12.9（`C:\Users\27188\AppData\Local\Programs\Python\Python312`）
- Hyper-V 已启用，WSL 在跑

### 连接
- 无线 adb：手机 IP 存在 `last_ip.txt`，端口 5555
- 电脑 WLAN：`192.168.3.x` 网段（本机 IP 用 `ipconfig` 查）
- 切换方法：`adb tcpip 5555` → `adb connect <手机IP>:5555`
- 多设备时必须设 `ANDROID_SERIAL` 环境变量，否则裸 `adb` 会报 "more than one device"

---

## 四、文件清单

```
E:\gitHub_project_local\qishui\
├─ start-all.bat          ★ 主入口：连接+常亮+拉起App+进福利中心+投屏+脱困脚本
├─ wifi-adb.bat/.ps1      首次配置：USB → 无线（adb tcpip + 自动读手机IP）
├─ reconnect.bat/.ps1     断线重连（记忆IP + 扫局域网 5555 端口兜底）
├─ mirror-phone.bat       只投屏（scrcpy），不跑脚本
├─ check-phone.bat        环境体检：系统版本/分辨率/是否装了汽水
├─ watchdog.bat           后台守护，每 45 秒 adb connect 一次
├─ run-cvabm.bat          只跑 CLI 脚本
├─ run-emulator.bat       模拟器方案（未验证，见第九节）
├─ setup.bat/.ps1         一键装 adb + scrcpy + Python 依赖
├─ _env.bat               公共环境变量（PATH / ANDROID_SERIAL，从 last_ip.txt 读）
├─ locate.py              OCR 调试工具：对截图输出文字+坐标
├─ cvabm-qishui\
│   └─ qishui_auto.py     ★ 核心逻辑 509 行（改过的版本）
├─ guyue-pc\              另一个增强版参考（网页控制台，未使用）
├─ platform-tools\        adb 37.0.3（不入 git，setup 下载）
└─ scrcpy-win64-v5.0.1\   投屏（不入 git，setup 下载）
```

---

## 五、业务流程图

```
福利中心
  ↓ 点「领时长」(915, 958)
广告播放 17 秒（顶部「N秒后可领取奖励」）
  ↓ 倒计时结束
右上角出现「领取成功 ×」(869, 158)
  ↓ 点击
弹出「再看1个视频提前得 / 第N日免费听」+「领取奖励」(542, 1330)
  ↓ 点击
回到广告 → 循环

异常分支：
  广告跳进直播间（无奖励胶囊）
    → 按返回键 ×2 → 回到广告结束页 → 领取成功 ×
    → 还不行 → 强杀重启 App → 点福利tab → 点福利中心子tab
```

**单条广告约 36 秒。** 遇到的广告里约 1/3 是直播类，会跳直播间，要多花 6~8 秒退出。

---

## 六、核心改动（相对原版 cvabm/qishui）

原版 450 行，现 509 行。所有改动都在 `cvabm-qishui/qishui_auto.py`：

| # | 改动 | 原因 |
|---|---|---|
| 1 | `REWARD_TARGETS` 加 `"领时长"` | 原版不认识福利中心入口按钮，每条都要手动点 |
| 2 | `ENABLE_SKIP = False` | 原版会点广告里的「跳过2」，打乱流程导致卡死 |
| 3 | `CANCEL_LIVE_ENTER = False` | **关键**：原版点「取消」拦截进直播间，但实测点取消会中断广告、奖励胶囊不渲染，且仍会掉进直播间 → 卡死 |
| 4 | 直播间脱困 | 识别到直播间且无奖励胶囊 → 按返回 ×2 |
| 5 | 30 天上限 | 解析天数，到顶 `exit(99)`，启动器不再重启 |
| 6 | 断线自愈 | 截图失败 2 次自动 `adb connect` + 刷新分辨率 |
| 7 | `screen_size()` 不缓存兜底值 | 原版连接断一次就永久记住 1080x2400，之后坐标全错 |
| 8 | `try_reconnect()` | 从 `ANDROID_SERIAL` 环境变量读地址主动重连 |

### 关键判据设计（不要改坏）

**「点击进入直播间」只在广告结束页出现**，真直播间没有这个词。用它区分「该退」和「该等」：

```python
def in_live_room(nodes):
    text = "".join(node[0] for node in nodes)
    if "点击进入直播间" in text:
        return False   # 结束页，有奖励胶囊，绝不能退
    return any(hint in text for hint in LIVE_ROOM_HINTS)
```

`LIVE_ROOM_HINTS = ("说点什么", "商品信息", "已开奖", "小时榜", "本场点赞")`

> 注意：**「更多直播」不能用**，广告结束页也有，会误判导致把「领取成功 ×」点掉。

### 脱困阈值的取舍

曾经设过 12/38 轮，太慢（脱困后干等 116 秒）。现在：

- 直播间：**4 轮（约 6 秒）** 就按返回 ×2
- 还没恢复：**12 轮 × 递增** 强杀重启
- 其他未知卡住：**20 轮（30 秒）**

原则：**误按最多损失十几秒，卡住要白跑半小时。**

---

## 七、硬编码坐标（换设备必改）

分辨率 1084x2412 下验证过的坐标：

| 目标 | 坐标 | 用途 |
|---|---|---|
| 底部「福利」tab | (760, 2244) | 从播放页回福利 |
| 「福利中心」子 tab | (369, 162) | 福利页默认停在「商城」，要点这个 |
| 「领时长」 | (915, 958) | 入口按钮，已加入 REWARD_TARGETS |
| 「领取成功 ×」 | (869, 158) | 右上角奖励胶囊 |
| 「领取奖励」 | (542, 1330) | 领奖弹窗按钮 |

启动器 `start-all.bat` 里也硬编码了 `input tap 760 2244`。
`qishui_auto.py` 里用相对比例 `WELFARE_TAB = (0.70, 0.93)` 和 `WELFARE_TAB_INNER = (0.34, 0.067)`，这个是按比例的，换分辨率不用改。

---

## 八、踩过的坑（都修了，别重犯）

| 现象 | 根因 | 修法 |
|---|---|---|
| 点「跳过2」后卡住 | ENABLE_SKIP 开着 | 关掉 |
| 点「取消」后卡死 | 广告被中断，奖励胶囊不渲染 | 关掉 CANCEL_LIVE_ENTER |
| 进直播间退不出来 | 右上角 × 横坐标在 0.73~0.93 浮动，固定坐标点不准 | 改用返回键 |
| 按返回退不干净 | 返回一次只退一层（直播间→广告页），4 次就退过头 | 只按 1~2 次 |
| 脱困后干等 116 秒 | 阈值 12/38 太保守 | 降到 4/12 |
| 连接断了静默空转 | `screen_size()` 缓存了兜底值 1080x2400 | 不缓存，失败就返回 |
| 到顶了还在刷 | 正则不认「免费听**时长** 30天」 | 加 `(?:时长)?` |
| 启动器报 `'，停止。' 不是内部命令` | cmd 解析 UTF-8 中文标点出错 | bat 提示改英文 |
| pip 装依赖报 GBK 解码错 | `requirements.txt` 有中文注释 | 设 `PYTHONUTF8=1` 或直接装包名 |
| 强杀重启后回不到福利中心 | 只等 8 秒，汽水冷启动慢 | 改等 12 秒 |

---

## 九、确认过的结论

### PC 客户端没有这功能
- 你电脑上装的是 `D:\汽水\Soda Music\2.7.0\SodaMusic.exe`（比官网 2.1.0 新）
- 左侧导航只有 `推荐/听歌模式/我喜欢的音乐/抖音收藏/历史播放`，**没有「福利」**
- 顶部只有「6元续费会员」（直接买）
- 网页版 `qishui.douyin.com` 只是官网下载页，无播放功能

**结论：看广告领时长是移动端独占，绕不开。**

### 模拟器方案（未验证）
- `run-emulator.bat` 已写好，自动扫 MuMu(16384)/雷电(5555)/BlueStacks 等端口
- 未实测，**卡点在广告填充**：字节广告 SDK 可能检测模拟器导致不填充
- 试法：MuMu 12 装汽水安卓版 → 进福利中心 → 点一次「领时长」→ 能播到倒计时就算通
- 对策：机型设置改真机型号，不要开 root

---

## 十、日常用法（每天补 1 天）

30 天是上限，过一天掉一天。每天挂 2~3 分钟补回来：

1. 手机连 WiFi，双击 `start-all.bat`
2. 脚本刷到 30 天，打印 `[完成] 免费听已达 30 天` 并 `exit(99)`
3. 启动器收到 99 就停，不空转

**不需要长时间挂。**

---

## 十一、常用命令

```powershell
# 检查连接
cd E:\gitHub_project_local\qishui
$env:PATH="$pwd\platform-tools;$env:PATH"
adb devices -l

# 重连（IP 变了用这个）
adb connect $(Get-Content last_ip.txt):5555

# 只跑脚本看日志
cd cvabm-qishui
$env:ANDROID_SERIAL="<手机IP>:5555"
$env:PYTHONUTF8="1"
python -u qishui_auto.py

# OCR 调试（看截图上有什么字、在哪）
python locate.py <截图.png>

# 语法检查
python -m py_compile cvabm-qishui\qishui_auto.py
```

---

## 十二、排错速查

| 现象 | 先查 |
|---|---|
| 一直「等待中」 | `adb devices` 在线吗？手机锁屏了吗？在福利中心页吗？ |
| 点到空白处 | 分辨率变了吗？`adb shell wm size` 对得上吗？ |
| 不点「领时长」 | App 是不是升级改文案了？看 `debug_clicks\` 里的标注截图 |
| 无限重启 App | 是不是停在「商城」子 tab 了？需要点 (369,162) |
| 到顶不退出 | 天数文字变了？改 `FREE_DAYS_PATTERNS` |
| 无线频繁断 | 华为 WiFi 省电，`adb shell settings put global wifi_sleep_policy 2`；或改插 USB 线 |

---

## 十三、Git 状态

```
8a54300  chore: 移除内网 IP 与设备信息
a7d4e5f  feat: 汽水音乐自动看广告（ADB + OCR 全自动领奖）
```

工作区干净，已和 `origin/main` 同步。

**`platform-tools` 和 `scrcpy` 被 .gitignore 排除**（34MB 二进制），别人 clone 后跑 `setup.bat` 自动下载。

---

## 十四、新会话怎么接

把这份文档 + 这句话丢给 AI：

> 这是汽水音乐自动看广告项目的交接文档，请先读 `E:\gitHub_project_local\qishui\HANDOVER.md`，然后按我说的继续。

常见续接任务：
- 「帮我看看今天能不能补天数」→ 跑 start-all.bat
- 「脚本又卡住了」→ 看日志里的脱困记录，对照第六节
- 「想改成模拟器」→ 第九节
- 「手机换型号了」→ 第七节坐标全要重测
