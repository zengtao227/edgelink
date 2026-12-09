#!/usr/bin/env python3
"""EdgeLink menu-bar app: starts/stops the bridge, shows its status and holds the settings."""

import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time

import rumps

HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "bridge.py")
LOG_DIR = os.path.join(HERE, "logs")
UI_CFG = os.path.expanduser("~/.edgelink-ui.json")
AGENT = os.path.expanduser("~/Library/LaunchAgents/com.zengtao.edgelink.plist")
APP_PATH = os.environ.get("EDGELINK_APP", os.path.expanduser("~/Applications/EdgeLink.app"))

DEFAULTS = {"side": "right", "keyboard": True, "clipboard": True, "drag": True, "cmd_ctrl": True,
            "pointer_color": "", "autostart_bridge": True, "scroll": 0.35,
            "span": [0.0, 1.0], "language": "auto"}
# Which part of the Mac edge the phone sits against (like arranging an iPad in Displays settings).
SPANS = [("span_whole", [0.0, 1.0]), ("span_top", [0.0, 0.5]), ("span_middle", [0.25, 0.75]),
         ("span_bottom", [0.5, 1.0]), ("span_bottom3", [0.67, 1.0])]

# User-visible text in English, Simplified Chinese and German. "auto" follows the macOS language.
TEXT = {
    "stopped": ("Stopped", "已停止", "Gestoppt"),
    "connecting": ("Connecting to the phone...", "正在连接手机…", "Verbinde mit dem Handy …"),
    "could_not_start": ("Could not start", "无法启动", "Start fehlgeschlagen"),
    "connected": ("Connected, starting...", "已连接，正在启动…", "Verbunden, starte …"),
    "ready": ("Ready: push the mouse past the edge (%s)", "就绪：把鼠标推过屏幕边缘（%s）",
              "Bereit: Maus über den Rand schieben (%s)"),
    "on_phone": ("Mouse and keyboard are on the phone", "鼠标和键盘正在控制手机", "Maus und Tastatur sind auf dem Handy"),
    "lost": ("Phone connection lost", "与手机的连接已断开", "Verbindung zum Handy unterbrochen"),
    "not_running": ("Not running", "未运行", "Läuft nicht"),
    "start": ("Start", "启动", "Starten"),
    "stop": ("Stop", "停止", "Stoppen"),
    "side_menu": ("Where is the phone?", "手机在 Mac 的哪一边？", "Wo liegt das Handy?"),
    "side_right": ("Right of the Mac", "Mac 右边", "Rechts vom Mac"),
    "side_left": ("Left of the Mac", "Mac 左边", "Links vom Mac"),
    "side_top": ("Above the Mac", "Mac 上方", "Über dem Mac"),
    "side_bottom": ("Below the Mac", "Mac 下方", "Unter dem Mac"),
    "span_menu": ("Phone position along the edge", "手机在边缘的位置", "Position des Handys am Rand"),
    "span_whole": ("Whole edge", "整条边", "Ganzer Rand"),
    "span_top": ("Top half", "上半段", "Obere Hälfte"),
    "span_middle": ("Middle", "中间", "Mitte"),
    "span_bottom": ("Bottom half", "下半段", "Untere Hälfte"),
    "span_bottom3": ("Bottom third", "最下面三分之一", "Unteres Drittel"),
    "opt_keyboard": ("Share the keyboard", "共享键盘", "Tastatur teilen"),
    "opt_clipboard": ("Share the clipboard (text)", "共享剪贴板（文字）", "Zwischenablage teilen (Text)"),
    "opt_drag": ("Drag files to the phone edge to send them", "把文件拖到手机所在的边缘即可发送",
                 "Dateien zum Handy-Rand ziehen, um sie zu senden"),
    "opt_cmd_ctrl": ("Command key works as Ctrl on the phone", "Command 键在手机上当作 Ctrl",
                     "Befehlstaste wirkt auf dem Handy als Ctrl"),
    "color_menu": ("Phone pointer colour (Android 15+, not Samsung)", "手机指针颜色（Android 15+，三星无效）",
                   "Farbe des Handyzeigers (Android 15+, nicht Samsung)"),
    "color_keep": ("Leave as it is", "保持不变", "Unverändert lassen"),
    "color_black": ("Black", "黑色", "Schwarz"),
    "color_green": ("Green", "绿色", "Grün"),
    "color_yellow": ("Yellow", "黄色", "Gelb"),
    "color_pink": ("Pink", "粉色", "Pink"),
    "color_blue": ("Blue", "蓝色", "Blau"),
    "scroll_menu": ("Phone scroll speed", "手机滚动速度", "Scrollgeschwindigkeit am Handy"),
    "scroll_very_slow": ("Very slow", "很慢", "Sehr langsam"),
    "scroll_slow": ("Slow", "慢", "Langsam"),
    "scroll_normal": ("Normal", "正常", "Normal"),
    "scroll_fast": ("Fast", "快", "Schnell"),
    "scroll_mac": ("Same as the Mac", "与 Mac 相同", "Wie am Mac"),
    "login": ("Start when I log in", "登录时自动启动", "Beim Anmelden starten"),
    "autoconnect": ("Connect automatically when the app opens", "打开程序时自动连接",
                    "Beim Öffnen automatisch verbinden"),
    "side_now": ("Phone is now: %s", "手机现在在：%s", "Handy jetzt: %s"),
    "side_moved": ("Your chosen edge is in use by the computer connected through Deskflow. "
                   "The phone goes back when that computer disconnects.",
                   "你选的那条边正被 Deskflow 连着的另一台电脑占用；那台电脑断开后，手机会自动回去。",
                   "Der gewählte Rand gehört gerade dem über Deskflow verbundenen Computer. "
                   "Das Handy kehrt zurück, sobald er getrennt ist."),
    "lang_menu": ("Language", "语言", "Sprache"),
    "lang_auto": ("Same as macOS", "跟随 macOS", "Wie macOS"),
    "logs": ("Open the logs folder", "打开日志文件夹", "Protokollordner öffnen"),
    "messages": ("Show last messages", "显示最近消息", "Letzte Meldungen anzeigen"),
    "quit": ("Quit EdgeLink", "退出 EdgeLink", "EdgeLink beenden"),
    "applied_title": ("Settings applied", "设置已应用", "Einstellungen übernommen"),
    "applied_body": ("Reconnecting to the phone...", "正在重新连接手机…", "Verbinde neu mit dem Handy …"),
    "update_title": ("EdgeLink needs an update", "EdgeLink 需要更新", "EdgeLink braucht ein Update"),
    "update_body": ("scrcpy %s did not create the EdgeLink mouse on the phone. EdgeLink was written for "
                    "scrcpy 5.0.1 and needs updating for this version.",
                    "scrcpy %s 没能在手机上创建 EdgeLink 鼠标。EdgeLink 是按 scrcpy 5.0.1 编写的，需要针对这个版本更新。",
                    "scrcpy %s hat die EdgeLink-Maus auf dem Handy nicht angelegt. EdgeLink wurde für scrcpy 5.0.1 "
                    "geschrieben und muss für diese Version angepasst werden."),
    "perm_title": ("EdgeLink needs permission", "EdgeLink 需要权限", "EdgeLink braucht eine Berechtigung"),
    "perm_body": ("Turn on EdgeLink in the Accessibility list that just opened, then choose Start.",
                  "请在刚打开的“辅助功能”列表里打开 EdgeLink，然后点“启动”。",
                  "EdgeLink in der eben geöffneten Liste „Bedienungshilfen“ einschalten, dann „Starten“ wählen."),
    "reach_title": ("Cannot reach the phone", "连接不上手机", "Handy nicht erreichbar"),
    "reach_body": ("Check: phone unlocked, USB cable in, or Wireless debugging on (home Wi-Fi). I keep trying.",
                   "请检查：手机已解锁，插着 USB 线，或在家里的 Wi-Fi 上打开了无线调试。我会继续重试。",
                   "Prüfen: Handy entsperrt, USB-Kabel steckt oder Wireless Debugging ist an (Heim-WLAN). "
                   "Ich versuche es weiter."),
    "login_fail": ("Could not set start at login", "无法设置登录时启动", "Autostart konnte nicht eingerichtet werden"),
    "last_messages": ("Last messages from the bridge", "连接程序的最近消息", "Letzte Meldungen der Verbindung"),
    "nothing_yet": ("Nothing yet.", "暂无。", "Noch nichts."),
}
LANGS = [("lang_auto", "auto"), ("English", "en"), ("简体中文", "zh"), ("Deutsch", "de")]
LANG = "en"


def system_language():
    try:
        from Foundation import NSLocale
        first = str(NSLocale.preferredLanguages()[0]).lower()
    except Exception:  # noqa: BLE001
        return "en"
    if first.startswith("zh"):
        return "zh"
    if first.startswith("de"):
        return "de"
    return "en"


def t(key):
    if key not in TEXT:
        return key   # language names are shown as is
    return TEXT[key][{"en": 0, "zh": 1, "de": 2}[LANG]]

# EdgeLink and Deskflow must never use the same Mac edge: both switch on it, and the pointer gets stuck
# between them (2026-12-09). While a Deskflow client is connected, the phone moves off any edge that
# Deskflow's layout gives to a client; when the client disconnects it goes back to the edge chosen in
# the menu. "Connected" = an ESTABLISHED client connection on the Deskflow server port.
DESKFLOW_PORT = 24800
DESKFLOW_CONF = os.path.expanduser("~/Library/Deskflow/deskflow-server.conf")
SIDE_CHECK_SECONDS = 5
SIDE_SETTLE_SECONDS = 10   # deskflow-core restarts now and then; don't move back on a brief drop
OPPOSITE = {"right": "left", "left": "right", "top": "bottom", "bottom": "top"}


def deskflow_edges():
    """Edges of this Mac that the Deskflow layout gives to another computer, e.g. {"right"}."""
    try:
        with open(DESKFLOW_CONF) as f:
            lines = f.read().splitlines()
    except OSError:
        return {"right"}   # layout unknown: keep the old assumption (client on the right)
    me = socket.gethostname().split(".")[0].lower()
    names = {"left": "left", "right": "right", "up": "top", "down": "bottom"}
    edges, in_links, mine = set(), False, False
    for raw in lines:
        line = raw.strip()
        if line.startswith("section:"):
            in_links = line.split(":", 1)[1].strip() == "links"
        elif line == "end":
            in_links = False
        elif in_links and line.endswith(":"):
            mine = line[:-1].strip().split(".")[0].lower() == me
        elif in_links and mine and "=" in line:
            edge = line.split("=", 1)[0].split("(", 1)[0].strip().lower()   # "right(0,50) = HP" -> right
            if edge in names:
                edges.add(names[edge])
    return edges


def deskflow_connected():
    """True/False when a Deskflow server runs on this Mac; None when there is none (feature stays idle)."""
    try:
        r = subprocess.run(["/usr/sbin/lsof", "-nP", "-iTCP:%d" % DESKFLOW_PORT],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [l for l in r.stdout.splitlines() if l.lower().startswith("deskflow")]
    if not any("(LISTEN)" in l for l in lines):
        return None
    return any("(ESTABLISHED)" in l for l in lines)
SIDES = [("side_right", "right"), ("side_left", "left"), ("side_top", "top"), ("side_bottom", "bottom")]
SCROLLS = [("scroll_very_slow", 0.15), ("scroll_slow", 0.25), ("scroll_normal", 0.35), ("scroll_fast", 0.6),
           ("scroll_mac", 1.0)]
COLORS = [("color_keep", ""), ("color_black", "black"), ("color_green", "green"), ("color_yellow", "yellow"),
          ("color_pink", "pink"), ("color_blue", "blue")]


def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        with open(UI_CFG) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_cfg(cfg):
    try:
        with open(UI_CFG, "w") as f:
            json.dump(cfg, f, indent=1)
    except OSError:
        pass


class Bridge:
    """Runs bridge.py as a child process and keeps track of what it says."""

    def __init__(self):
        self.proc = None
        self.status = "stopped"
        self.detail = ""
        self.lines = []
        self.on_phone = False
        self.lock = threading.Lock()

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def args(self, cfg, side):
        a = ["--side", side]
        if not cfg["keyboard"]:
            a.append("--no-keyboard")
        if not cfg["clipboard"]:
            a.append("--no-clipboard")
        if not cfg["drag"]:
            a.append("--no-drag")
        if not cfg["cmd_ctrl"]:
            a += ["--cmd-as", "meta"]
        a += ["--scroll-speed", str(cfg.get("scroll", 0.35))]
        span_from, span_to = cfg.get("span", [0.0, 1.0])
        a += ["--span-from", str(span_from), "--span-to", str(span_to)]
        if cfg["pointer_color"]:
            a += ["--pointer-color", cfg["pointer_color"]]
        return a

    def start(self, cfg, side):
        if self.running():
            return
        env = dict(os.environ)
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + env.get("PATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        with self.lock:
            self.status, self.detail, self.lines, self.on_phone = "connecting", "", [], False
        try:
            self.proc = subprocess.Popen([sys.executable, BRIDGE] + self.args(cfg, side), cwd=HERE, env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as e:
            with self.lock:
                self.status, self.detail = "could_not_start", str(e)
            return
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            with self.lock:
                self.lines = (self.lines + [line])[-12:]
                if "Connected to phone" in line:
                    self.status = "connected"
                elif line.startswith("Ready."):
                    self.status = "ready"
                elif line.startswith("-> phone"):
                    self.status, self.on_phone = "on_phone", True
                elif line.startswith("<- Mac"):
                    self.status, self.on_phone = "ready", False
                elif "connection lost" in line:
                    self.status = "lost"
        proc.wait()
        with self.lock:
            if self.status != "stopped":
                self.detail = self.lines[-1] if self.lines else ""
                self.status = "not_running"
            self.on_phone = False

    def stop(self):
        p = self.proc
        if p is None:
            return
        if p.poll() is None:
            try:
                p.send_signal(signal.SIGTERM)
                p.wait(timeout=6)
            except Exception:  # noqa: BLE001
                try:
                    p.kill()
                except Exception:  # noqa: BLE001
                    pass
        with self.lock:
            self.status, self.detail, self.on_phone = "stopped", "", False


class App(rumps.App):
    def __init__(self):
        super().__init__("EdgeLink", title="🖱", quit_button=None)
        self.cfg = load_cfg()
        global LANG
        LANG = self.cfg.get("language", "auto")
        if LANG not in ("en", "zh", "de"):
            LANG = system_language()
        self.bridge = Bridge()
        self.user_stopped = not self.cfg.get("autostart_bridge", True)
        self.fail_count = 0
        self.next_try = 0.0
        self.notified_fail = False
        self.side_checked_at = 0.0
        self.side_now = self.safe_side()   # edge the bridge runs on: the chosen one unless Deskflow uses it
        self.side_wanted = self.side_now
        self.side_wanted_since = 0.0

        self.status_item = rumps.MenuItem(t("stopped"))
        self.toggle_item = rumps.MenuItem(t("start"), callback=self.on_toggle)

        self.side_items = {}
        side_menu = rumps.MenuItem(t("side_menu"))
        for label, val in SIDES:
            it = rumps.MenuItem(t(label), callback=self.on_side)
            it._value = val
            self.side_items[val] = it
            side_menu.add(it)

        self.span_items = []
        span_menu = rumps.MenuItem(t("span_menu"))
        for label, val in SPANS:
            it = rumps.MenuItem(t(label), callback=self.on_span)
            it._value = val
            self.span_items.append(it)
            span_menu.add(it)

        self.opt_items = {}
        opts = ["keyboard", "clipboard", "drag", "cmd_ctrl"]
        self.opts_menu = []
        for key in opts:
            it = rumps.MenuItem(t("opt_" + key), callback=self.on_option)
            it._key = key
            self.opt_items[key] = it
            self.opts_menu.append(it)

        self.color_items = {}
        color_menu = rumps.MenuItem(t("color_menu"))
        for label, val in COLORS:
            it = rumps.MenuItem(t(label), callback=self.on_color)
            it._value = val
            self.color_items[val] = it
            color_menu.add(it)

        self.scroll_items = {}
        scroll_menu = rumps.MenuItem(t("scroll_menu"))
        for label, val in SCROLLS:
            it = rumps.MenuItem(t(label), callback=self.on_scroll)
            it._value = val
            self.scroll_items[val] = it
            scroll_menu.add(it)

        self.login_item = rumps.MenuItem(t("login"), callback=self.on_login)
        self.auto_item = rumps.MenuItem(t("autoconnect"), callback=self.on_autostart)

        self.lang_items = {}
        lang_menu = rumps.MenuItem(t("lang_menu"))
        for label, val in LANGS:
            it = rumps.MenuItem(t(label), callback=self.on_language)
            it._value = val
            self.lang_items[val] = it
            lang_menu.add(it)

        self.menu = [self.status_item, None, self.toggle_item, None, side_menu, span_menu] + self.opts_menu + \
            [scroll_menu, color_menu, None, self.auto_item, self.login_item, lang_menu, None,
             rumps.MenuItem(t("logs"), callback=self.on_logs),
             rumps.MenuItem(t("messages"), callback=self.on_messages),
             None, rumps.MenuItem(t("quit"), callback=self.on_quit)]
        self.refresh_checks()
        self.timer = rumps.Timer(self.tick, 1)
        self.timer.start()

    # ---- helpers
    def refresh_checks(self):
        for val, it in self.side_items.items():
            it.state = 1 if self.cfg["side"] == val else 0
        for key, it in self.opt_items.items():
            it.state = 1 if self.cfg[key] else 0
        for it in self.span_items:
            it.state = 1 if list(self.cfg.get("span", [0.0, 1.0])) == it._value else 0
        for val, it in self.color_items.items():
            it.state = 1 if self.cfg["pointer_color"] == val else 0
        for val, it in self.scroll_items.items():
            it.state = 1 if abs(self.cfg.get("scroll", 0.35) - val) < 0.001 else 0
        self.login_item.state = 1 if os.path.exists(AGENT) else 0
        self.auto_item.state = 1 if self.cfg.get("autostart_bridge", True) else 0
        for val, it in self.lang_items.items():
            it.state = 1 if self.cfg.get("language", "auto") == val else 0

    def apply_change(self, quiet=False):
        save_cfg(self.cfg)
        self.refresh_checks()
        if self.bridge.running():
            self.bridge.stop()
            self.bridge.start(self.cfg, self.side_now)
            if not quiet:
                rumps.notification("EdgeLink", t("applied_title"), t("applied_body"))

    def safe_side(self):
        """The chosen edge, or a free one while a connected Deskflow client owns the chosen edge."""
        side = self.cfg["side"]
        if not deskflow_connected():
            return side
        used = deskflow_edges()
        if side not in used:
            return side
        for other in (OPPOSITE[side], "left", "right", "bottom", "top"):
            if other not in used:
                return other
        return side

    def follow_deskflow(self):
        """Keep the phone off Deskflow's edge: move away at once, move back only after a steady drop."""
        now = time.time()
        if now - self.side_checked_at < SIDE_CHECK_SECONDS:
            return
        self.side_checked_at = now
        wanted = self.safe_side()
        if wanted != self.side_wanted:
            self.side_wanted, self.side_wanted_since = wanted, now
        if wanted == self.side_now:
            return
        moving_back = wanted == self.cfg["side"]
        if moving_back and now - self.side_wanted_since < SIDE_SETTLE_SECONDS:
            return
        with self.bridge.lock:
            on_phone = self.bridge.on_phone
        # Moving back can wait until the pointer is on the Mac; moving away cannot: while on the phone
        # the hidden cursor is pinned on the shared edge, where Deskflow would grab it. Restarting the
        # bridge brings the pointer back to the Mac first.
        if on_phone and moving_back:
            return
        self.side_now = wanted
        self.apply_change(quiet=True)
        rumps.notification("EdgeLink", t("side_now") % t("side_" + wanted), "" if moving_back else t("side_moved"))

    # ---- timer: keep status and auto-reconnect
    def tick(self, _):
        self.follow_deskflow()
        b = self.bridge
        running = b.running()
        with b.lock:
            status, detail, on_phone = b.status, b.detail, b.on_phone
        self.title = "🖱●" if (running and on_phone) else ("🖱" if running else "🖱✕")
        label = t(status) % t("side_" + self.side_now) if status == "ready" else t(status)
        text = label if not detail or running else "%s (%s)" % (label, detail[:60])
        self.status_item.title = text
        self.toggle_item.title = t("stop") if running else t("start")
        if not running:
            with b.lock:
                blocked = any("macOS blocked" in l or "is missing" in l or "was not found" in l for l in b.lines)
                incompatible = next((l for l in b.lines if l.startswith("INCOMPATIBLE")), None)
            if incompatible and not self.user_stopped:
                self.user_stopped = True
                m = re.search(r"scrcpy (\S+)", incompatible)
                rumps.notification(t("update_title"), "", t("update_body") % (m.group(1) if m else "?"))
            elif blocked and not self.user_stopped:
                self.user_stopped = True
                # Open the exact settings list, so the user only has to flip the switch.
                subprocess.run(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
                rumps.notification(t("perm_title"), "", t("perm_body"))
        if not running and not self.user_stopped and time.time() >= self.next_try:
            self.fail_count += 1
            if self.fail_count > 3 and not self.notified_fail:
                self.notified_fail = True
                rumps.notification("EdgeLink", t("reach_title"), t("reach_body"))
            self.next_try = time.time() + (6 if self.fail_count <= 3 else 20)
            b.start(self.cfg, self.side_now)
        if running and status == "ready":
            self.fail_count, self.notified_fail = 0, False

    # ---- menu callbacks
    def on_toggle(self, _):
        if self.bridge.running():
            self.user_stopped = True
            self.bridge.stop()
        else:
            self.user_stopped = False
            self.fail_count, self.notified_fail, self.next_try = 0, False, 0.0
            self.bridge.start(self.cfg, self.side_now)

    def on_side(self, item):
        self.cfg["side"] = item._value
        self.side_now = self.side_wanted = self.safe_side()   # a choice of Deskflow's edge never wins over it
        self.apply_change()
        if self.side_now != self.cfg["side"]:
            rumps.notification("EdgeLink", t("side_now") % t("side_" + self.side_now), t("side_moved"))

    def on_option(self, item):
        self.cfg[item._key] = not self.cfg[item._key]
        self.apply_change()

    def on_span(self, item):
        self.cfg["span"] = item._value
        self.apply_change()

    def on_color(self, item):
        self.cfg["pointer_color"] = item._value
        self.apply_change()

    def on_scroll(self, item):
        self.cfg["scroll"] = item._value
        self.apply_change()

    def on_autostart(self, _):
        self.cfg["autostart_bridge"] = not self.cfg.get("autostart_bridge", True)
        save_cfg(self.cfg)
        self.refresh_checks()

    def on_login(self, _):
        if os.path.exists(AGENT):
            try:
                os.remove(AGENT)
            except OSError:
                pass
        else:
            plist = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                     '<plist version="1.0"><dict><key>Label</key><string>com.zengtao.edgelink</string>'
                     '<key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-a</string>'
                     '<string>%s</string></array><key>RunAtLoad</key><true/></dict></plist>\n' % APP_PATH)
            try:
                os.makedirs(os.path.dirname(AGENT), exist_ok=True)
                with open(AGENT, "w") as f:
                    f.write(plist)
            except OSError as e:
                rumps.alert(t("login_fail"), str(e))
        self.refresh_checks()

    def on_logs(self, _):
        os.makedirs(LOG_DIR, exist_ok=True)
        subprocess.run(["open", LOG_DIR])

    def on_messages(self, _):
        with self.bridge.lock:
            text = "\n".join(self.bridge.lines[-12:]) or t("nothing_yet")
        rumps.alert(t("last_messages"), text)

    def on_language(self, item):
        """Save the choice and relaunch the app (like a normal start) so every menu title is rebuilt.
        An in-place os.execv kept the process but lost the menu-bar icon."""
        self.cfg["language"] = item._value
        save_cfg(self.cfg)
        self.user_stopped = True
        self.bridge.stop()
        subprocess.Popen(["/bin/sh", "-c", 'sleep 1; open "$0"', APP_PATH], start_new_session=True)
        rumps.quit_application()

    def on_quit(self, _):
        self.user_stopped = True
        self.bridge.stop()
        rumps.quit_application()


def single_instance():
    """Only one menu-bar app at a time (several copies fight over the phone and spam the logs)."""
    import fcntl
    f = open(os.path.expanduser("~/.edgelink.lock"), "w")
    for _ in range(10):   # a relaunch (language change) may start while the old copy is still exiting
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            time.sleep(0.5)
    sys.exit(0)


if __name__ == "__main__":
    _lock = single_instance()
    App().run()
