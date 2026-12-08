#!/usr/bin/env python3
"""EdgeLink menu-bar app: starts/stops the bridge, shows its status and holds the settings."""

import json
import os
import signal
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
            "pointer_color": "", "autostart_bridge": True, "scroll": 0.35, "follow_deskflow": True,
            "span": [0.0, 1.0]}
# Which part of the Mac edge the phone sits against (like arranging an iPad in Displays settings).
SPANS = [("Whole edge", [0.0, 1.0]), ("Top half", [0.0, 0.5]), ("Middle", [0.25, 0.75]),
         ("Bottom half", [0.5, 1.0]), ("Bottom third", [0.67, 1.0])]

# For a desk where a Deskflow client computer sits on the right of the Mac: while that client is
# connected the phone is moved to the left, while it is off the phone sits on the right.
# "Connected" = an ESTABLISHED client connection on the Deskflow server port.
DESKFLOW_PORT = 24800
SIDE_CHECK_SECONDS = 5
SIDE_SETTLE_SECONDS = 10   # deskflow-core restarts now and then; don't flip on a brief drop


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
SIDES = [("Right of the Mac", "right"), ("Left of the Mac", "left"), ("Above the Mac", "top"), ("Below the Mac", "bottom")]
SCROLLS = [("Very slow", 0.15), ("Slow", 0.25), ("Normal", 0.35), ("Fast", 0.6), ("Same as the Mac", 1.0)]
COLORS = [("Leave as it is", ""), ("Black", "black"), ("Green", "green"), ("Yellow", "yellow"),
          ("Pink", "pink"), ("Blue", "blue")]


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
        self.status = "Stopped"
        self.detail = ""
        self.lines = []
        self.on_phone = False
        self.lock = threading.Lock()

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def args(self, cfg):
        a = ["--side", cfg["side"]]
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

    def start(self, cfg):
        if self.running():
            return
        env = dict(os.environ)
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + env.get("PATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        with self.lock:
            self.status, self.detail, self.lines, self.on_phone = "Connecting to the phone...", "", [], False
        try:
            self.proc = subprocess.Popen([sys.executable, BRIDGE] + self.args(cfg), cwd=HERE, env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as e:
            with self.lock:
                self.status, self.detail = "Could not start", str(e)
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
                    self.status = "Connected, starting..."
                elif line.startswith("Ready."):
                    self.status = "Ready: push the mouse past the edge"
                elif line.startswith("-> phone"):
                    self.status, self.on_phone = "Mouse and keyboard are on the phone", True
                elif line.startswith("<- Mac"):
                    self.status, self.on_phone = "Ready: push the mouse past the edge", False
                elif "connection lost" in line:
                    self.status = "Phone connection lost"
        proc.wait()
        with self.lock:
            if self.status != "Stopped":
                self.detail = self.lines[-1] if self.lines else ""
                self.status = "Not running"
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
            self.status, self.detail, self.on_phone = "Stopped", "", False


class App(rumps.App):
    def __init__(self):
        super().__init__("EdgeLink", title="🖱", quit_button=None)
        self.cfg = load_cfg()
        self.bridge = Bridge()
        self.user_stopped = not self.cfg.get("autostart_bridge", True)
        self.fail_count = 0
        self.next_try = 0.0
        self.notified_fail = False
        self.side_checked_at = 0.0
        self.side_wanted = None
        self.side_wanted_since = 0.0

        self.status_item = rumps.MenuItem("Stopped")
        self.toggle_item = rumps.MenuItem("Start", callback=self.on_toggle)

        self.side_items = {}
        side_menu = rumps.MenuItem("Where is the phone screen?")
        for label, val in SIDES:
            it = rumps.MenuItem(label, callback=self.on_side)
            it._value = val
            self.side_items[val] = it
            side_menu.add(it)

        self.span_items = []
        span_menu = rumps.MenuItem("Phone position along the edge")
        for label, val in SPANS:
            it = rumps.MenuItem(label, callback=self.on_span)
            it._value = val
            self.span_items.append(it)
            span_menu.add(it)

        self.opt_items = {}
        opts = [("keyboard", "Share the keyboard"), ("clipboard", "Share the clipboard (text)"),
                ("drag", "Drag files to the phone edge"), ("cmd_ctrl", "Command key works as Ctrl on the phone")]
        self.opts_menu = []
        for key, label in opts:
            it = rumps.MenuItem(label, callback=self.on_option)
            it._key = key
            self.opt_items[key] = it
            self.opts_menu.append(it)

        self.color_items = {}
        color_menu = rumps.MenuItem("Phone pointer colour")
        for label, val in COLORS:
            it = rumps.MenuItem(label, callback=self.on_color)
            it._value = val
            self.color_items[val] = it
            color_menu.add(it)

        self.scroll_items = {}
        scroll_menu = rumps.MenuItem("Phone scroll speed")
        for label, val in SCROLLS:
            it = rumps.MenuItem(label, callback=self.on_scroll)
            it._value = val
            self.scroll_items[val] = it
            scroll_menu.add(it)

        self.login_item = rumps.MenuItem("Start when I log in", callback=self.on_login)
        self.auto_item = rumps.MenuItem("Connect automatically when the app opens", callback=self.on_autostart)
        self.follow_item = rumps.MenuItem("Phone side follows Deskflow (client on: left, off: right)", callback=self.on_follow)

        self.menu = [self.status_item, None, self.toggle_item, None, self.follow_item, side_menu, span_menu] + self.opts_menu + \
            [scroll_menu, color_menu, None, self.auto_item, self.login_item, None,
             rumps.MenuItem("Open the logs folder", callback=self.on_logs),
             rumps.MenuItem("Show last messages", callback=self.on_messages),
             None, rumps.MenuItem("Quit EdgeLink", callback=self.on_quit)]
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
        self.follow_item.state = 1 if self.cfg.get("follow_deskflow", True) else 0

    def apply_change(self, quiet=False):
        save_cfg(self.cfg)
        self.refresh_checks()
        if self.bridge.running():
            self.bridge.stop()
            self.bridge.start(self.cfg)
            if not quiet:
                rumps.notification("EdgeLink", "Settings applied", "Reconnecting to the phone...")

    def follow_deskflow(self):
        """Move the phone edge to the left while a Deskflow client is connected, right otherwise."""
        now = time.time()
        if not self.cfg.get("follow_deskflow", True) or now - self.side_checked_at < SIDE_CHECK_SECONDS:
            return
        self.side_checked_at = now
        connected = deskflow_connected()
        if connected is None:
            return
        wanted = "left" if connected else "right"
        if wanted != self.side_wanted:
            self.side_wanted, self.side_wanted_since = wanted, now
            return
        if wanted == self.cfg["side"] or now - self.side_wanted_since < SIDE_SETTLE_SECONDS:
            return
        with self.bridge.lock:
            on_phone = self.bridge.on_phone
        if on_phone:
            return
        self.cfg["side"] = wanted
        self.apply_change(quiet=True)

    # ---- timer: keep status and auto-reconnect
    def tick(self, _):
        self.follow_deskflow()
        b = self.bridge
        running = b.running()
        with b.lock:
            status, detail, on_phone = b.status, b.detail, b.on_phone
        self.title = "🖱●" if (running and on_phone) else ("🖱" if running else "🖱✕")
        text = status if not detail or running else "%s (%s)" % (status, detail[:60])
        self.status_item.title = text
        self.toggle_item.title = "Stop" if running else "Start"
        if not running:
            with b.lock:
                blocked = any("macOS blocked" in l or "is missing" in l or "was not found" in l for l in b.lines)
                incompatible = next((l for l in b.lines if l.startswith("INCOMPATIBLE")), None)
            if incompatible and not self.user_stopped:
                self.user_stopped = True
                rumps.notification("EdgeLink needs an update", "", incompatible.split(":", 1)[-1].strip())
            elif blocked and not self.user_stopped:
                self.user_stopped = True
                rumps.notification("EdgeLink needs permission", "",
                                   "Turn on EdgeLink under Privacy & Security > Accessibility and Input Monitoring, "
                                   "then choose Start. (Click the menu bar icon > Show last messages for details.)")
        if not running and not self.user_stopped and time.time() >= self.next_try:
            self.fail_count += 1
            if self.fail_count > 3 and not self.notified_fail:
                self.notified_fail = True
                rumps.notification("EdgeLink", "Cannot reach the phone",
                                   "Check that the phone is on Wi-Fi, unlocked and DeX is on. I will keep trying.")
            self.next_try = time.time() + (6 if self.fail_count <= 3 else 20)
            b.start(self.cfg)
        if running and "Ready" in status:
            self.fail_count, self.notified_fail = 0, False

    # ---- menu callbacks
    def on_toggle(self, _):
        if self.bridge.running():
            self.user_stopped = True
            self.bridge.stop()
        else:
            self.user_stopped = False
            self.fail_count, self.notified_fail, self.next_try = 0, False, 0.0
            self.bridge.start(self.cfg)

    def on_side(self, item):
        self.cfg["side"] = item._value
        self.cfg["follow_deskflow"] = False   # a manual choice wins until "follows Deskflow" is ticked again
        self.apply_change()

    def on_follow(self, _):
        self.cfg["follow_deskflow"] = not self.cfg.get("follow_deskflow", True)
        self.side_wanted = None
        save_cfg(self.cfg)
        self.refresh_checks()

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
                rumps.alert("Could not set start at login", str(e))
        self.refresh_checks()

    def on_logs(self, _):
        os.makedirs(LOG_DIR, exist_ok=True)
        subprocess.run(["open", LOG_DIR])

    def on_messages(self, _):
        with self.bridge.lock:
            text = "\n".join(self.bridge.lines[-12:]) or "Nothing yet."
        rumps.alert("Last messages from the bridge", text)

    def on_quit(self, _):
        self.user_stopped = True
        self.bridge.stop()
        rumps.quit_application()


def single_instance():
    """Only one menu-bar app at a time (several copies fight over the phone and spam the logs)."""
    import fcntl
    f = open(os.path.expanduser("~/.edgelink.lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)
    return f


if __name__ == "__main__":
    _lock = single_instance()
    App().run()
