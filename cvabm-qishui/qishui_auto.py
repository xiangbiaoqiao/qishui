# -*- coding: utf-8 -*-
"""
汽水音乐自动看广告（纯 UI 自动化）

通道：
  主通道 —— adb exec-out screencap + RapidOCR（视频广告是持续渲染的 SurfaceView，
            uiautomator 等不到 idle，实测必然失败，所以 OCR 才是主通道）
  可选   —— adb shell uiautomator dump（部分设备/静态页可用，启动时自动探测，
            连续失败会自动关闭）
  附加   —— input keyevent 164 静音（退出恢复）

声明：只点击界面上真实存在的按钮，不修改 App、不伪造广告观看进度、不加速播放。
      广告该播多久还是多久，本脚本只负责替你点“领取奖励 / 继续观看 / 跳过”。
"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime

# Windows 控制台默认 GBK，强制 UTF-8 避免中文 print 报错
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ================== 配置区 ==================
# 领奖目标（按优先级，先点靠前的）
REWARD_TARGETS = ["领取奖励", "继续观看", "领时长"]
# 关闭类目标：广告结束页右上角的「领取成功 ×」胶囊，点它才会关掉广告、弹出奖励弹窗
CLOSE_TARGETS = ["领取成功", "退出不看了"]
# 「xx秒后 / xx s 后进入直播间 [取消]」：文字需同时含倒计时和「进入直播间」，
# 避免把普通横幅「点击进入直播间」也当成自动跳转

# 跳过目标（仅当广告本身允许跳过时才会出现）
SKIP_TARGETS = ["跳过广告", "跳过", "关闭广告"]
# 是否点「取消」拦掉「N秒后进入直播间」。
# 实测对照：点取消 → 广告被中断、奖励胶囊不出现，但仍会掉进直播间 → 卡死（两次复现）；
#          不点取消 → 广告正常结束，进直播间后右上角有「领取成功 ×」→ 正常领奖。
# 故默认关闭，让它自己走完。
CANCEL_LIVE_ENTER = False
ENABLE_SKIP = False         # 实测点了「跳过2」会把流程打乱导致卡住，默认关闭          # 提前点“跳过”有可能拿不到奖励，视情况关掉

USE_UIAUTOMATOR = False     # True / False / "auto"。默认关：它看不到弹窗等覆盖层，会抢占 OCR
OCR_SCORE = 0.5             # OCR 置信度下限
FUZZY = True                # 允许轻微识别误差
POLL_INTERVAL = 0.1         # 每轮间隔（截图+OCR 本身约 0.8~1.5s）
OCR_FALLBACK_INTERVAL = 2.5 # 保留：uiautomator 兜底时的最小间隔
CLICK_COOLDOWN = 0.4        # 点击后冷却；同坐标重复点击由 do_click 的 3s 去重兜底
MUTE_ON_START = False       # 默认不动音量；需要广告期间静音再改成 True
OCR_MAX_WIDTH = 720         # OCR 缩放宽度（太小会漏「取消」等小字，别低于 600）
SAVE_CLICK_DEBUG = True     # 命中时保存标注截图
DUMP_PATH = "/sdcard/qishui_dump.xml"
UIA_TIMEOUT = 4             # uiautomator 单次超时；失败会浪费这么久，所以探测后就别频繁试
UIA_MAX_FAIL = 3            # 连续失败几次后自动关闭 uiautomator

# 各目标允许点击的区域（相对屏幕宽高 0~1）
TARGET_ROI = {
    "领时长":   {"x": (0.60, 1.00), "y": (0.28, 0.58)},
    "领取奖励": {"x": (0.20, 0.80), "y": (0.30, 0.78)},
    "继续观看": {"x": (0.20, 0.80), "y": (0.30, 0.78)},
    "领取成功": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
    "退出不看了": {"x": (0.00, 1.00), "y": (0.80, 1.00)},
    "跳过广告": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
    "跳过":     {"x": (0.55, 1.00), "y": (0.00, 0.20)},
    "关闭广告": {"x": (0.55, 1.00), "y": (0.00, 0.20)},
}
CENTER_TARGETS = {"领取奖励", "继续观看"}

# ===== 本地增强：30 天上限 + 卡死自愈 =====
APP_PACKAGE = "com.luna.music"
MAX_FREE_DAYS = 30          # 免费听天数上限，达到即自动停止
FREE_DAYS_PATTERNS = [      # 福利中心「已解锁N天」「免费听时长 N天」/ 领奖弹窗「第N日免费听」
    re.compile(r"已解锁\s*(\d+)\s*天"),
    re.compile(r"第\s*(\d+)\s*日免费听"),
    re.compile(r"免费听(?:时长)?\s*(\d+)\s*天"),
    re.compile(r"第\s*(\d+)\s*天"),
]
AD_COUNTDOWN_RE = re.compile(r"\d+\s*[秒sS]\s*后")   # 广告倒计时，说明广告在正常走，不该脱困
LIVE_ROOM_HINTS = ("说点什么", "商品信息", "已开奖", "小时榜", "本场点赞")  # 真直播间特征（「点击进入直播间」是结束页，另判）
PLAYER_PAGE_HINTS = ("听抖音", "发现", "我的")   # 汽水播放页底部导航
RESCUE_IDLE = 20            # 连续多少轮无命中且无倒计时 → 开始分级脱困
WELFARE_TAB = (0.70, 0.93)  # 底部「福利」tab 的相对坐标，重启 App 后用它回去
WELFARE_TAB_INNER = (0.34, 0.067)  # 福利页内「福利中心」子 tab（默认可能停在「商城」）
WELFARE_HEADER_Y_MAX = 0.15        # 顶部子 tab 栏纵坐标上限（相对屏高）
WELFARE_CENTER_TAB_TEXT = "福利中心"
MALL_TAB_TEXT = "商城"
# ===========================================

RECONNECT_SERIAL = os.environ.get("ANDROID_SERIAL", "")   # 无线调试时用于自动重连，格式 <手机IP>:5555
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEBUG_DIR = os.path.join(SCRIPT_DIR, "debug_clicks")

click_seq = 0
ocr_engine = None
last_ocr_ts = 0.0
screen_cache = None
muted = False
saved_volume = None
uia_ok = None
uia_fails = 0
last_click = {"target": None, "x": -1, "y": -1, "ts": 0.0}


# ------------------------- adb 基础 -------------------------
def adb(args, binary=False, timeout=20):
    """执行 adb 命令，失败/超时返回 None"""
    try:
        r = subprocess.run(["adb"] + args, capture_output=True, timeout=timeout)
        if r.returncode != 0:
            return None
        return r.stdout if binary else r.stdout.decode("utf-8", "ignore")
    except Exception:
        return None


def screen_size():
    """返回逻辑分辨率 (宽, 高)。
    注意：wm size 可能同时有 Physical 和 Override，screencap / input tap 用的是
    Override（逻辑分辨率），所以取最后一个匹配值。"""
    global screen_cache
    if screen_cache:
        return screen_cache
    out = adb(["shell", "wm", "size"]) or ""
    ms = re.findall(r"(\d+)x(\d+)", out)
    # 读不到时不要缓存兜底值，否则连接恢复后仍按错误分辨率算坐标
    if ms:
        screen_cache = (int(ms[-1][0]), int(ms[-1][1]))
        return screen_cache
    return 1080, 2400


def set_screen_size(w, h):
    global screen_cache
    if w and h:
        screen_cache = (int(w), int(h))


# ------------------------- 文字匹配 -------------------------
def normalize_text(s):
    if not s:
        return ""
    s = s.strip().replace(" ", "").replace("\u3000", "")
    s = re.sub(r"[×xX✕✖·•\|丨\[\]【】()（）\d:：，,。.]+$", "", s)
    s = re.sub(r"^[×xX✕✖·•\|丨]+", "", s)
    s = s.replace("领収", "领取").replace("领职", "领取").replace("领敢", "领取")
    s = s.replace("奨", "奖").replace("奬", "奖").replace("勵", "励")
    return s


def text_match(recognized, target):
    a = normalize_text(recognized)
    b = normalize_text(target)
    if not a:
        return False
    if a == b or b in a:
        return True
    # 识别结果比目标短时，只允许 3 字以上的子串（避免“广告”误配“关闭广告”）
    if len(a) >= 3 and a in b:
        return True
    if not FUZZY:
        return False
    hit = sum(1 for ch in b if ch in a)
    return hit >= max(2, len(b) - 1)


def in_roi(cx, cy, sw, sh, target):
    roi = TARGET_ROI.get(target, {"x": (0.0, 1.0), "y": (0.0, 1.0)})
    (x0, x1), (y0, y1) = roi["x"], roi["y"]
    return x0 * sw <= cx <= x1 * sw and y0 * sh <= cy <= y1 * sh


# ------------------------- 通道一：OCR（主） -------------------------
def ocr_available():
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
        from rapidocr_onnxruntime import RapidOCR  # noqa: F401
        return True
    except Exception:
        return False


def get_ocr():
    global ocr_engine
    if ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        ocr_engine = RapidOCR()
    return ocr_engine


def screenshot():
    import cv2
    import numpy as np
    data = adb(["exec-out", "screencap", "-p"], binary=True, timeout=10)
    if not data:
        return None
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is not None:
        h, w = img.shape[:2]
        set_screen_size(w, h)  # 以真实截图为准，避免 wm size 分辨率不一致
    return img


def ocr_nodes(screen):
    """返回 [(label, cx, cy), ...]，坐标为原图像素"""
    import cv2
    import numpy as np
    h, w = screen.shape[:2]
    scale = 1.0
    img = screen
    if w > OCR_MAX_WIDTH:
        scale = OCR_MAX_WIDTH / float(w)
        img = cv2.resize(screen, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    result, _ = get_ocr()(img, use_cls=False)
    if not result:
        return []
    inv = 1.0 / scale
    items = []
    for row in result:
        if not row or len(row) < 3:
            continue
        box, text, score = row[0], row[1], float(row[2])
        if score < OCR_SCORE:
            continue
        pts = np.array(box, dtype=np.float32)
        cx = float(pts[:, 0].mean()) * inv
        cy = float(pts[:, 1].mean()) * inv
        x1 = int(round(float(pts[:, 0].min()) * inv))
        x2 = int(round(float(pts[:, 0].max()) * inv))
        y1 = int(round(float(pts[:, 1].min()) * inv))
        y2 = int(round(float(pts[:, 1].max()) * inv))
        items.append((str(text), int(round(cx)), int(round(cy)), x1, y1, x2, y2))
    return items


# ------------------------- 通道二：uiautomator（可选） -------------------------
def dump_nodes(timeout=20):
    """返回 [(label, cx, cy), ...]；失败返回 None"""
    adb(["shell", "rm", "-f", DUMP_PATH], timeout=timeout)
    adb(["shell", "uiautomator", "dump", "--compressed", DUMP_PATH], timeout=timeout)
    xml = adb(["shell", "cat", DUMP_PATH], timeout=timeout)
    if not xml or "<hierarchy" not in xml:
        return None
    xml = xml[xml.find("<hierarchy"):]
    end = xml.rfind(">")
    if end > 0:
        xml = xml[: end + 1]
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None

    nodes = []
    for n in root.iter("node"):
        label = (n.get("text") or "").strip() or (n.get("content-desc") or "").strip()
        if not label:
            continue
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds") or "")
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        nodes.append((label, (x1 + x2) // 2, (y1 + y2) // 2, x1, y1, x2, y2))
    return nodes


def uia_available():
    """启动探测一次；失败则本次会话关闭。"""
    global uia_ok
    if uia_ok is not None:
        return uia_ok
    if USE_UIAUTOMATOR is False:
        uia_ok = False
    elif USE_UIAUTOMATOR is True:
        uia_ok = True
    else:
        print("· 探测 uiautomator …")
        t = time.time()
        uia_ok = dump_nodes(timeout=UIA_TIMEOUT) is not None
        print(f"  {'✅ 可用' if uia_ok else '❌ 不可用（等不到 idle），改用 OCR'}"
              f"（{time.time() - t:.1f}s）")
    return uia_ok


# ------------------------- 点击 -------------------------
def save_debug(screen, x, y, target, label):
    if not SAVE_CLICK_DEBUG or screen is None:
        return
    try:
        import cv2
        os.makedirs(DEBUG_DIR, exist_ok=True)
        vis = screen.copy()
        cv2.drawMarker(vis, (x, y), (0, 0, 255), cv2.MARKER_CROSS, 60, 3)
        cv2.circle(vis, (x, y), 28, (0, 0, 255), 3)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = re.sub(r"[^\w\u4e00-\u9fff]+", "_", target)
        cv2.imwrite(os.path.join(DEBUG_DIR, f"{ts}_{click_seq:04d}_{safe}_{x}_{y}.png"), vis)
    except Exception:
        pass


def do_click(x, y, target, label, source, screen=None):
    """点击并抑制 3 秒内同一坐标的重复点击"""
    global click_seq
    now = time.time()
    if (target == last_click["target"]
            and abs(x - last_click["x"]) < 20
            and abs(y - last_click["y"]) < 20
            and now - last_click["ts"] < 3.0):
        return False

    click_seq += 1
    last_click.update(target=target, x=x, y=y, ts=now)
    print(f"  >>> 点击 #{click_seq} [{datetime.now():%H:%M:%S}] "
          f"{target} <- 「{label}」 @({x},{y}) via {source}")
    adb(["shell", "input", "tap", str(x), str(y)])
    save_debug(screen, x, y, target, label)
    return True


# 「xx秒后 / xx s 后进入直播间 [取消]」：数字 + 秒/s/S + 后，且同段含「进入直播间」
LIVE_ENTER_RE = re.compile(r"\d+\s*[秒sSｓＳ]\s*后")


def try_cancel_live_enter(nodes, source):
    """检测到「4s后进入直播间」这类倒计时时，点「取消」拦下来，避免被自动带进直播间。

    默认关闭（CANCEL_LIVE_ENTER=False）：实测点取消会中断广告，奖励胶囊不出现，
    广告仍然把你带进直播间，脚本随即卡死。让广告自己走完更稳。
    """
    if not CANCEL_LIVE_ENTER:
        return False
    if not nodes:
        return False

    def is_countdown(lbl):
        return bool(LIVE_ENTER_RE.search(lbl)) and ("进入直播间" in lbl)

    if not any(is_countdown(n[0]) for n in nodes):
        return False

    # 优先找独立的「取消」节点
    for n in nodes:
        if normalize_text(n[0]) == "取消":
            print(f"  >>> 拦截「进入直播间」，点取消 <- 「{n[0]}」 @({n[1]},{n[2]})")
            do_click(n[1], n[2], "取消", n[0], source)
            return True

    # 兜底：OCR 把「倒计时 + 取消」并成一段时，点该段右侧（取消在右边）
    for n in nodes:
        lbl = normalize_text(n[0])
        if "取消" in lbl and len(lbl) <= 12:
            x1, x2 = n[3], n[5]
            tx = int(x2 - (x2 - x1) * 0.12)
            print(f"  >>> 拦截「进入直播间」，点取消(合并段右侧) <- 「{n[0]}」 @({tx},{n[2]})")
            do_click(tx, n[2], "取消", n[0], source)
            return True

    return False


def match_and_click(nodes, source, screen=None):
    """在节点里找目标并点击。命中返回目标字符串，否则 None"""
    if not nodes:
        return None
    # 「xx秒后进入直播间 [取消]」优先拦下，别被带进直播间
    if try_cancel_live_enter(nodes, source):
        return "取消"
    sw, sh = screen_size()
    # 领奖优先，其次“领取成功 / 退出不看了”（关广告），最后才跳过
    targets = REWARD_TARGETS + CLOSE_TARGETS + (SKIP_TARGETS if ENABLE_SKIP else [])

    for target in targets:
        cands = []
        for node in nodes:
            label, cx, cy = node[0], node[1], node[2]
            if not text_match(label, target):
                continue
            if not in_roi(cx, cy, sw, sh, target):
                continue
            cands.append(node)
        if not cands:
            continue

        if target in CENTER_TARGETS:
            midx, midy = sw * 0.5, sh * 0.5
            cands.sort(key=lambda c: (c[1] - midx) ** 2 + (c[2] - midy) ** 2)
        else:
            cands.sort(key=lambda c: (-c[1], c[2]))  # 偏右上

        label, cx, cy = cands[0][0], cands[0][1], cands[0][2]
        # 「领取成功 ×」是同一个胶囊按钮，整个都能点，直接点中心最稳
        do_click(cx, cy, target, label, source, screen)
        return target

    return None


# ------------------------- 静音 -------------------------
def get_music_volume():
    """返回媒体音量索引；失败 None"""
    out = adb(["shell", "cmd", "media_session", "volume", "--stream", "3", "--get"]) or ""
    m = re.search(r"volume is (\d+)", out)
    return int(m.group(1)) if m else None


def toggle_mute():
    # KEYCODE_VOLUME_MUTE：在“原音量”和 0 之间切换
    adb(["shell", "input", "keyevent", "164"])


def mute_on_start():
    global muted, saved_volume
    if not MUTE_ON_START:
        return
    v = get_music_volume()
    if v is None:
        print("⚠️  读不到媒体音量，跳过自动静音（不影响点击）")
        return
    if v == 0:
        print("🔇 当前已是静音，跳过")
        return
    saved_volume = v
    toggle_mute()
    time.sleep(0.3)
    if get_music_volume() == 0:
        muted = True
        print(f"🔇 已静音（原音量 {v}，退出时恢复）")
    else:
        print("⚠️  静音未生效，继续运行")


def unmute():
    global muted
    if not muted:
        return
    # 只有当前确实是 0 才切回，避免把用户自己调过的音量又打开
    if get_music_volume() == 0:
        toggle_mute()
    muted = False
    print("🔊 已恢复音量")


# ------------------------- 主循环 -------------------------
def try_reconnect():
    """无线 adb 掉线时自动重连"""
    if not RECONNECT_SERIAL:
        return
    try:
        subprocess.run(["adb", "connect", RECONNECT_SERIAL], capture_output=True, timeout=15)
    except Exception:
        pass


def parse_free_days(nodes):
    """从 OCR 节点里解析当前免费听天数，解析不到返回 None"""
    if not nodes:
        return None
    for node in nodes:
        label = node[0]
        for pattern in FREE_DAYS_PATTERNS:
            matched = pattern.search(label)
            if matched:
                return int(matched.group(1))
    return None


def ad_playing(nodes):
    """屏幕上有「N秒后」倒计时，说明广告在正常播，此时不能脱困"""
    if not nodes:
        return False
    return any(AD_COUNTDOWN_RE.search(node[0]) for node in nodes)


def in_live_room(nodes):
    """判断是否停在广告主的直播间里（这类页面没有奖励胶囊，只会空等）

    注意：广告结束页也有「更多直播」「本场点赞」，但那页有「点击进入直播间」和奖励胶囊，
    必须排除，否则会把「领取成功 ×」点掉。
    """
    if not nodes:
        return False
    text = "".join(node[0] for node in nodes)
    if "点击进入直播间" in text:
        return False
    return any(hint in text for hint in LIVE_ROOM_HINTS)


def on_player_page(nodes):
    """判断是否停在汽水播放页（底部有 发现/听抖音/我的，但没有福利中心内容）"""
    if not nodes:
        return False
    has_tab = any(hint in node[0] for node in nodes for hint in PLAYER_PAGE_HINTS)
    has_target = any(text_match(node[0], t) for node in nodes for t in REWARD_TARGETS)
    return has_tab and not has_target


def try_enter_welfare_center(node_list, sh, screen):
    """停在福利页「商城」子 tab 时，通过 OCR 坐标点击顶部「福利中心」切回。"""
    if not node_list:
        return False
    max_y = sh * WELFARE_HEADER_Y_MAX
    header_node_list = [node for node in node_list if node[2] <= max_y]
    if not any(MALL_TAB_TEXT in node[0] for node in header_node_list):
        return False
    for node in header_node_list:
        if WELFARE_CENTER_TAB_TEXT in node[0]:
            return do_click(node[1], node[2], WELFARE_CENTER_TAB_TEXT, node[0], "ocr", screen)
    return False


def rescue(level, sw, sh):
    """分级脱困：返回x2 → 强杀重启并回福利中心 → 同上（更耐心）"""
    if level == 1:
        print("  [脱困 L1] 返回键 x2")
        adb(["shell", "input", "keyevent", "4"])
        time.sleep(1.0)
        adb(["shell", "input", "keyevent", "4"])
    else:
        print("  [脱困 L%d] 强杀重启 App 并回到福利中心" % level)
        adb(["shell", "am", "force-stop", APP_PACKAGE])
        time.sleep(2)
        adb(["shell", "monkey", "-p", APP_PACKAGE, "-c", "android.intent.category.LAUNCHER", "1"])
        time.sleep(12)   # 汽水冷启动较慢，等短了点福利 tab 会落在启动画面上
        adb(["shell", "input", "tap", str(int(sw * WELFARE_TAB[0])), str(int(sh * WELFARE_TAB[1]))])
        time.sleep(3)
        # 福利页默认可能停在「商城」子 tab，再点一下「福利中心」
        adb(["shell", "input", "tap", str(int(sw * WELFARE_TAB_INNER[0])), str(int(sh * WELFARE_TAB_INNER[1]))])
        time.sleep(3)


def main():
    global last_ocr_ts, uia_fails, screen_cache

    if RECONNECT_SERIAL:
        print(f"   设备: {RECONNECT_SERIAL}，检查连接…")
        try_reconnect()
        time.sleep(2)
        screen_cache = None

    use_ocr = ocr_available()
    use_uia = uia_available()
    sw, sh = screen_size()

    print("🚀 汽水音乐自动看广告脚本启动")
    print(f"   逻辑分辨率: {sw}x{sh}")
    print(f"   主通道: {'OCR' if use_ocr else '（OCR 不可用）'}   "
          f"uiautomator: {'开' if use_uia else '关'}")
    print(f"   领奖目标: {REWARD_TARGETS}")
    print(f"   跳过目标: {SKIP_TARGETS if ENABLE_SKIP else '已禁用'}")
    print("   停止请按 Ctrl + C")
    print("-" * 50)

    if not use_ocr and not use_uia:
        print("❌ 没有可用通道：请 pip install -r requirements.txt")
        return

    mute_on_start()
    idle = 0
    rescue_level = 0
    shot_fails = 0
    try:
        while True:
            clicked = False
            screen = None

            # 主通道：OCR。奖励弹窗等覆盖层 uiautomator 抓不到，必须靠 OCR
            nodes = []

            if use_ocr:
                screen = screenshot()
                if screen is None:
                    shot_fails += 1
                    if shot_fails % 5 == 0:
                        print(f"  [重连] 截图失败 {shot_fails} 次，重连 adb")
                        try_reconnect()
                        time.sleep(1.5)
                        screen_cache = None
                        sw, sh = screen_size()
                        print(f"  [重连] 当前分辨率 {sw}x{sh}")
                else:
                    shot_fails = 0
                    nodes = ocr_nodes(screen)
                    if match_and_click(nodes, "ocr", screen):
                        clicked = True

            # 兜底：OCR 没找到时才用 uiautomator
            if not clicked and use_uia:
                nodes = dump_nodes(timeout=UIA_TIMEOUT)
                if nodes is None:
                    uia_fails += 1
                    if uia_fails >= UIA_MAX_FAIL:
                        print(f"⚠️  uiautomator 连续失败 {uia_fails} 次，本次会话关闭")
                        use_uia = False
                else:
                    uia_fails = 0
                    if match_and_click(nodes, "uia"):
                        clicked = True

            if clicked:
                idle = 0
                rescue_level = 0
                time.sleep(CLICK_COOLDOWN)
                continue

            # 达到免费听上限 → 自动停止
            days = parse_free_days(nodes)
            if days is not None and days >= MAX_FREE_DAYS:
                print(f"\n[完成] 免费听已达 {days} 天（上限 {MAX_FREE_DAYS} 天），自动停止")
                return 99

            # 广告倒计时在走 → 正常播放，不脱困
            if ad_playing(nodes):
                idle = 0
                rescue_level = 0
                time.sleep(POLL_INTERVAL)
                continue

            # 停在福利页「商城」子 tab（未见领时长且未见免费听天数）→ 自动切到「福利中心」
            if days is None and try_enter_welfare_center(nodes, sh, screen):
                idle = 0
                rescue_level = 0
                time.sleep(2.0)
                continue

            idle += 1
            if idle % 10 == 0:
                print(f"· 等待中…（{idle} 轮，未发现可点按钮）")
            # 停在直播间里且没有奖励胶囊 → 不等阈值，直接退出
            # 识别到直播间就立刻退，不等：误按最多损失十几秒，卡住要白跑半小时
            if rescue_level == 0 and idle >= 4 and in_live_room(nodes):
                print("  [脱困] 直播间内无奖励胶囊，返回键 x2 退出")
                adb(["shell", "input", "keyevent", "4"])
                time.sleep(1.0)
                adb(["shell", "input", "keyevent", "4"])
                time.sleep(1.5)
                idle = 0
                rescue_level = 1
                continue
            # 停在播放页 → 点回福利中心
            if rescue_level <= 1 and idle >= 20 and on_player_page(nodes):
                print("  [脱困] 回到福利中心")
                adb(["shell", "input", "tap", str(int(sw * WELFARE_TAB[0])), str(int(sh * WELFARE_TAB[1]))])
                time.sleep(3)
                adb(["shell", "input", "tap", str(int(sw * WELFARE_TAB_INNER[0])), str(int(sh * WELFARE_TAB_INNER[1]))])
                time.sleep(3)
                idle = 0
                rescue_level = 2
                continue
            # 快速脱困后仍卡着 → 强杀重启，间隔逐次拉长，避免无限重启
            if rescue_level >= 1 and idle >= 12 * min(rescue_level, 4):
                rescue(2, sw, sh)
                rescue_level = min(rescue_level + 1, 8)
                idle = 0
                continue
            if idle >= RESCUE_IDLE and rescue_level < 4:
                rescue_level += 1
                rescue(rescue_level, sw, sh)
                idle = 0
                continue
            time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        unmute()


if __name__ == "__main__":
    sys.exit(main())
