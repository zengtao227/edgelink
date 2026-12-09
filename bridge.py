#!/usr/bin/env python3
"""
EdgeLink: use one Mac mouse and keyboard on an Android phone or Samsung DeX screen.

Push the Mac pointer past a screen edge and it carries on onto the phone as a real
(virtual) USB mouse, so Android / Samsung DeX shows and moves its normal cursor. Your
Mac keyboard and text clipboard follow the pointer. Push back the other way, or press
Ctrl+Opt+Cmd+B, to come back.

How: it starts scrcpy's tiny server on the phone over ADB (Wi-Fi), with video and audio
switched off, and sends mouse and keyboard input as UHID (virtual USB HID) devices.
Needs scrcpy (brew install scrcpy) and adb on the Mac. The server version must match
exactly, so the script uses the installed scrcpy version.
"""
import argparse
import atexit
import glob
import os
import random
import re
import shutil
import signal
import socket
import struct
import subprocess
import tempfile
import sys
import threading
import time

DEVICE_JAR = "/data/local/tmp/scrcpy-server.jar"
HID_ID = 1
KBD_ID = 2

# scrcpy control message types (scrcpy 5.0.1)
TYPE_GET_CLIPBOARD = 8
TYPE_SET_CLIPBOARD = 9
TYPE_UHID_CREATE = 12
TYPE_UHID_INPUT = 13
TYPE_UHID_DESTROY = 14

# Standard HID keyboard (boot protocol): report = modifiers, reserved, 6 key usages.
KBD_DESC = bytes([
    0x05, 0x01, 0x09, 0x06, 0xA1, 0x01, 0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7, 0x15, 0x00, 0x25, 0x01,
    0x75, 0x01, 0x95, 0x08, 0x81, 0x02, 0x95, 0x01, 0x75, 0x08, 0x81, 0x01, 0x95, 0x05, 0x75, 0x01,
    0x05, 0x08, 0x19, 0x01, 0x29, 0x05, 0x91, 0x02, 0x95, 0x01, 0x75, 0x03, 0x91, 0x01, 0x95, 0x06,
    0x75, 0x08, 0x15, 0x00, 0x25, 0x65, 0x05, 0x07, 0x19, 0x00, 0x29, 0x65, 0x81, 0x00, 0xC0])

# macOS virtual key code -> USB HID usage
_MAC_LETTERS = {0: 0x04, 11: 0x05, 8: 0x06, 2: 0x07, 14: 0x08, 3: 0x09, 5: 0x0A, 4: 0x0B, 34: 0x0C, 38: 0x0D,
                40: 0x0E, 37: 0x0F, 46: 0x10, 45: 0x11, 31: 0x12, 35: 0x13, 12: 0x14, 15: 0x15, 1: 0x16,
                17: 0x17, 32: 0x18, 9: 0x19, 13: 0x1A, 7: 0x1B, 16: 0x1C, 6: 0x1D}
MAC_TO_HID = dict(_MAC_LETTERS)
MAC_TO_HID.update({
    18: 0x1E, 19: 0x1F, 20: 0x20, 21: 0x21, 23: 0x22, 22: 0x23, 26: 0x24, 28: 0x25, 25: 0x26, 29: 0x27,
    36: 0x28, 53: 0x29, 51: 0x2A, 48: 0x2B, 49: 0x2C, 27: 0x2D, 24: 0x2E, 33: 0x2F, 30: 0x30, 42: 0x31,
    41: 0x33, 39: 0x34, 50: 0x35, 43: 0x36, 47: 0x37, 44: 0x38, 10: 0x64,
    122: 0x3A, 120: 0x3B, 99: 0x3C, 118: 0x3D, 96: 0x3E, 97: 0x3F, 98: 0x40, 100: 0x41, 101: 0x42,
    109: 0x43, 103: 0x44, 111: 0x45, 115: 0x4A, 116: 0x4B, 117: 0x4C, 119: 0x4D, 121: 0x4E,
    124: 0x4F, 123: 0x50, 125: 0x51, 126: 0x52})
# macOS modifier key code -> (device-dependent flag bit, HID modifier bit)
MAC_MODS = {59: (0x1, 0x01), 56: (0x2, 0x02), 58: (0x20, 0x04), 55: (0x8, 0x08),
            62: (0x2000, 0x10), 60: (0x4, 0x20), 61: (0x40, 0x40), 54: (0x10, 0x80)}

# Standard HID mouse: 5 buttons, relative X/Y, wheel, horizontal wheel (AC Pan).
# Input report = 5 bytes: buttons, dx, dy, wheel, hwheel (signed 8-bit).
MOUSE_DESC = bytes([
    0x05, 0x01,        # Usage Page (Generic Desktop)
    0x09, 0x02,        # Usage (Mouse)
    0xA1, 0x01,        # Collection (Application)
    0x09, 0x01,        #   Usage (Pointer)
    0xA1, 0x00,        #   Collection (Physical)
    0x05, 0x09,        #     Usage Page (Button)
    0x19, 0x01,        #     Usage Minimum (1)
    0x29, 0x05,        #     Usage Maximum (5)
    0x15, 0x00,        #     Logical Minimum (0)
    0x25, 0x01,        #     Logical Maximum (1)
    0x95, 0x05,        #     Report Count (5)
    0x75, 0x01,        #     Report Size (1)
    0x81, 0x02,        #     Input (Data, Variable, Absolute)
    0x95, 0x01,        #     Report Count (1)
    0x75, 0x03,        #     Report Size (3)
    0x81, 0x03,        #     Input (Constant) padding
    0x05, 0x01,        #     Usage Page (Generic Desktop)
    0x09, 0x30,        #     Usage (X)
    0x09, 0x31,        #     Usage (Y)
    0x09, 0x38,        #     Usage (Wheel)
    0x15, 0x81,        #     Logical Minimum (-127)
    0x25, 0x7F,        #     Logical Maximum (127)
    0x75, 0x08,        #     Report Size (8)
    0x95, 0x03,        #     Report Count (3)
    0x81, 0x06,        #     Input (Data, Variable, Relative)
    0x05, 0x0C,        #     Usage Page (Consumer)
    0x0A, 0x38, 0x02,  #     Usage (AC Pan)
    0x15, 0x81,        #     Logical Minimum (-127)
    0x25, 0x7F,        #     Logical Maximum (127)
    0x75, 0x08,        #     Report Size (8)
    0x95, 0x01,        #     Report Count (1)
    0x81, 0x06,        #     Input (Data, Variable, Relative)
    0xC0,              #   End Collection
    0xC0,              # End Collection
])


# ---------------------------------------------------------------- protocol --

def msg_uhid_create(hid_id, vendor, product, name, desc):
    nb = name.encode("utf-8")
    return (struct.pack(">BHHHB", TYPE_UHID_CREATE, hid_id, vendor, product, len(nb))
            + nb + struct.pack(">H", len(desc)) + desc)


def msg_uhid_input(hid_id, data):
    return struct.pack(">BHH", TYPE_UHID_INPUT, hid_id, len(data)) + data


def msg_uhid_destroy(hid_id):
    return struct.pack(">BH", TYPE_UHID_DESTROY, hid_id)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def mouse_report(buttons, dx, dy, wheel=0, hwheel=0):
    return struct.pack("<Bbbbb", buttons & 0x1F, clamp(dx, -127, 127),
                       clamp(dy, -127, 127), clamp(wheel, -127, 127),
                       clamp(hwheel, -127, 127))


def split_motion(dx, dy):
    """Split a big movement into steps that each fit in a signed byte."""
    steps = []
    while dx or dy:
        sx = clamp(dx, -127, 127)
        sy = clamp(dy, -127, 127)
        steps.append((sx, sy))
        dx -= sx
        dy -= sy
    return steps


class MouseLink:
    """Sends mouse reports to the phone over the scrcpy control socket."""

    def __init__(self, sock):
        self.sock = sock
        self.lock = threading.Lock()
        self.buttons = 0
        self.alive = True
        self.on_clipboard = None
        t = threading.Thread(target=self._drain, daemon=True)
        t.start()

    def _drain(self):
        # Read what the phone sends back. Only clipboard messages matter; the rest is skipped.
        buf = b""
        try:
            while self.alive:
                chunk = self.sock.recv(65536)
                if not chunk:
                    break
                buf += chunk
                while True:
                    if not buf:
                        break
                    t = buf[0]
                    if t == 0:       # CLIPBOARD: u32 length + utf-8 text
                        if len(buf) < 5:
                            break
                        n = struct.unpack(">I", buf[1:5])[0]
                        if len(buf) < 5 + n:
                            break
                        text = buf[5:5 + n].decode("utf-8", "replace")
                        buf = buf[5 + n:]
                        if self.on_clipboard:
                            try:
                                self.on_clipboard(text)
                            except Exception:  # noqa: BLE001
                                pass
                    elif t == 1:     # ACK_CLIPBOARD: u64
                        if len(buf) < 9:
                            break
                        buf = buf[9:]
                    elif t == 2:     # UHID_OUTPUT: u16 id, u16 size, data
                        if len(buf) < 5:
                            break
                        n = struct.unpack(">H", buf[3:5])[0]
                        if len(buf) < 5 + n:
                            break
                        buf = buf[5 + n:]
                    else:
                        buf = b""    # unknown message: drop it rather than get stuck
                        break
        except OSError:
            pass
        self.alive = False

    def set_clipboard(self, text):
        data = text.encode("utf-8")[:200000]
        self.clip_seq = getattr(self, "clip_seq", 0) + 1
        self._send(bytes([TYPE_SET_CLIPBOARD]) + struct.pack(">QBI", self.clip_seq, 0, len(data)) + data)

    def get_clipboard(self):
        self._send(bytes([TYPE_GET_CLIPBOARD, 0]))

    def _send(self, data):
        with self.lock:
            self.sock.sendall(data)

    def create(self):
        self._send(msg_uhid_create(HID_ID, 0, 0, "EdgeLink", MOUSE_DESC))

    def report(self, dx=0, dy=0, wheel=0, hwheel=0):
        self._send(msg_uhid_input(HID_ID, mouse_report(self.buttons, dx, dy, wheel, hwheel)))

    def create_keyboard(self):
        self._send(msg_uhid_create(KBD_ID, 0, 0, "EdgeLink Keyboard", KBD_DESC))
        self.kmods = 0
        self.kkeys = []

    def send_keys(self):
        keys = (self.kkeys + [0] * 6)[:6]
        self._send(msg_uhid_input(KBD_ID, bytes([self.kmods, 0] + keys)))

    def key(self, usage, down):
        if down and usage not in self.kkeys:
            self.kkeys.append(usage)
        elif not down and usage in self.kkeys:
            self.kkeys.remove(usage)
        else:
            return
        self.send_keys()

    def set_mods(self, mods):
        if mods != self.kmods:
            self.kmods = mods
            self.send_keys()

    def release_keys(self):
        if getattr(self, "kmods", 0) or getattr(self, "kkeys", []):
            self.kmods, self.kkeys = 0, []
            self.send_keys()

    def move(self, dx, dy):
        for sx, sy in split_motion(dx, dy):
            self.report(sx, sy)

    def set_button(self, bit, down):
        if bit < 0 or bit > 4:
            return
        if down:
            self.buttons |= (1 << bit)
        else:
            self.buttons &= ~(1 << bit)
        self.report()

    def release_all(self):
        if self.buttons:
            self.buttons = 0
            self.report()

    def close(self):
        self.alive = False
        try:
            self._send(msg_uhid_destroy(HID_ID))
            if hasattr(self, "kmods"):
                self._send(msg_uhid_destroy(KBD_ID))
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def read_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def connect_control(port, timeout=25.0):
    """Connect through the adb forward and read the dummy byte + 64-byte device name."""
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        s = None
        try:
            s = socket.create_connection(("127.0.0.1", port), timeout=3)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # send each small report at once
            s.settimeout(3)
            first = s.recv(1)
            if first == b"\x00":
                meta = read_exact(s, 64)
                s.settimeout(None)
                name = meta.split(b"\x00", 1)[0].decode("utf-8", "replace")
                return s, name
            last = "server not ready"
        except (OSError, ConnectionError) as e:
            last = str(e)
        if s is not None:
            try:
                s.close()
            except OSError:
                pass
        time.sleep(0.4)
    raise RuntimeError("Could not reach the phone's scrcpy server (%s)" % last)


# ------------------------------------------------------------- adb / phone --

def run(cmd, timeout=30):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def need(tool):
    path = shutil.which(tool)
    if not path:
        sys.exit("'%s' was not found. Install it with: brew install %s" %
                 (tool, "scrcpy" if tool == "scrcpy" else "--cask android-platform-tools"))
    return path


def scrcpy_version_and_server():
    scrcpy = need("scrcpy")
    out = run([scrcpy, "--version"]).stdout
    m = re.search(r"scrcpy (\d+(?:\.\d+)+)", out)
    if not m:
        sys.exit("Could not read the scrcpy version.")
    version = m.group(1)
    real = os.path.realpath(scrcpy)
    prefix = os.path.dirname(os.path.dirname(real))
    candidates = [os.environ.get("SCRCPY_SERVER_PATH", ""),
                  os.path.join(prefix, "share", "scrcpy", "scrcpy-server"),
                  "/opt/homebrew/share/scrcpy/scrcpy-server",
                  "/usr/local/share/scrcpy/scrcpy-server"]
    for c in candidates:
        if c and os.path.isfile(c):
            return version, c
    sys.exit("Could not find scrcpy-server next to scrcpy. Set SCRCPY_SERVER_PATH.")


def adb_devices():
    out = run(["adb", "devices"]).stdout.splitlines()[1:]
    res = []
    for line in out:
        parts = line.split()
        if len(parts) >= 2:
            res.append((parts[0], parts[1]))
    return res


def is_wireless(serial):
    # Paired (TLS) Wireless debugging shows up either as an mDNS name or as ip:port after `adb connect`.
    return "_adb-tls-connect" in serial or ":" in serial


def pick_device(args):
    """USB first (smoothest: no Wi-Fi latency), then paired Wireless debugging (TLS). Never opens legacy
    `adb tcpip` port 5555: it is unencrypted and stays open on every network until reboot. Android 17's
    Wireless debugging switches itself off on networks the owner has not allowed, so the phone is only
    reachable at home."""
    if args.serial:
        return args.serial
    usb = [s for s, st in adb_devices() if st == "device" and not is_wireless(s)]
    if usb:
        return usb[0]
    wireless = [s for s, st in adb_devices() if st == "device" and is_wireless(s)]
    if not wireless:
        out = run(["adb", "mdns", "services"]).stdout
        for line in out.splitlines():
            if "_adb-tls-connect" in line and line.split():
                run(["adb", "connect", line.split()[-1]], timeout=10)
        wireless = [s for s, st in adb_devices() if st == "device" and is_wireless(s)]
    if wireless:
        return wireless[0]
    sys.exit("No phone found. Turn on Wireless debugging on the phone (home Wi-Fi), or plug it in by USB.")


class Server:
    def __init__(self, serial):
        self.serial = serial
        self.proc = None
        self.port = None

    def start(self):
        version, server_file = scrcpy_version_and_server()
        scid = random.randint(1, 0x7FFFFFFF)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        s = self.serial
        r = run(["adb", "-s", s, "push", server_file, DEVICE_JAR], timeout=60)
        if r.returncode != 0:
            sys.exit("Could not push the server to the phone:\n" + (r.stderr or r.stdout))
        r = run(["adb", "-s", s, "forward", "tcp:%d" % self.port,
                 "localabstract:scrcpy_%08x" % scid])
        if r.returncode != 0:
            sys.exit("adb forward failed:\n" + (r.stderr or r.stdout))
        opts = ("scid=%x log_level=info tunnel_forward=true video=false audio=false "
                "control=true clipboard_autosync=false power_on=false cleanup=false "
                "send_dummy_byte=true send_device_meta=true" % scid)
        cmd = "CLASSPATH=%s app_process / com.genymobile.scrcpy.Server %s %s" % (
            DEVICE_JAR, version, opts)
        self.proc = subprocess.Popen(["adb", "-s", s, "shell", cmd],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        threading.Thread(target=self._log, daemon=True).start()
        sock, name = connect_control(self.port)
        print("Connected to phone: %s" % name)
        return sock

    def _log(self):
        try:
            for line in self.proc.stdout:
                low = line.lower()
                if "error" in low or "exception" in low or "fail" in low:
                    print("[phone] " + line.rstrip())
        except (OSError, ValueError):
            pass

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        if self.port:
            run(["adb", "-s", self.serial, "forward", "--remove", "tcp:%d" % self.port])


# ------------------------------------------------------------ logging/probes --

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


class Log:
    """Writes a timestamped session log into the 'logs' folder (and the screen with --debug)."""

    def __init__(self, echo=False):
        self.echo = echo
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.stamp = time.strftime("session-%Y%m%d-%H%M%S")
        self.snapshots_saved = 0
        os.makedirs(LOG_DIR, exist_ok=True)
        self.path = os.path.join(LOG_DIR, self.stamp + ".log")
        self.f = open(self.path, "a", buffering=1)
        self._prune()

    def _prune(self):
        try:
            files = sorted(glob.glob(os.path.join(LOG_DIR, "session-*")), key=os.path.getmtime)
            for old in files[:-60]:
                os.remove(old)
        except OSError:
            pass

    def __call__(self, msg, *a):
        try:
            text = (msg % a) if a else msg
        except (TypeError, ValueError):
            text = "%s %r" % (msg, a)
        line = "%8.3f %s" % (time.time() - self.t0, text)
        with self.lock:
            try:
                self.f.write(line + "\n")
            except (OSError, ValueError):
                pass
        if self.echo:
            print("log:", line)

    def save(self, name, text):
        path = os.path.join(LOG_DIR, "%s-%s.txt" % (self.stamp, name))
        try:
            with open(path, "w") as f:
                f.write(text)
        except OSError:
            return None
        return path


def adb_text(serial, *cmd, **kw):
    try:
        r = subprocess.run(["adb", "-s", serial, "shell"] + list(cmd), capture_output=True,
                           text=True, timeout=kw.get("timeout", 15))
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:  # noqa: BLE001 - diagnostics must never crash the bridge
        return "ERR %r" % (e,)


KEYWORDS = re.compile(r"pointer|cursor|mouse|position|viewport", re.I)


def phone_info(serial, log):
    """Ask the phone about its screens and pointer settings. Returns (dex_w, dex_h) or None."""
    log("phone wm size: %s", adb_text(serial, "wm", "size").strip().replace("\n", " | "))
    log("phone wm density: %s", adb_text(serial, "wm", "density").strip().replace("\n", " | "))
    log("phone pointer_speed: %s", adb_text(serial, "settings", "get", "system", "pointer_speed").strip())
    log("phone android: %s, model %s",
        adb_text(serial, "getprop", "ro.build.version.release").strip(),
        adb_text(serial, "getprop", "ro.product.model").strip())
    out = adb_text(serial, "dumpsys", "display", timeout=25)
    log.save("dumpsys-display", out)
    displays = {}
    for line in out.splitlines():
        did = re.search(r"displayId (\d+)", line)
        real = re.search(r"real (\d+) x (\d+)", line)
        if did and real and "DisplayInfo" in line:
            displays[int(did.group(1))] = (int(real.group(1)), int(real.group(2)))
    log("phone displays (id -> real size): %s", displays)
    external = [(w * h, w, h) for i, (w, h) in displays.items() if i != 0 and w > 0 and h > 0]
    if not external:
        # Phone screen only (no DeX): without this the tracker assumes a 1000x562 landscape area,
        # so the return edge and entry height are wrong on a portrait phone.
        if displays.get(0, (0, 0))[0] > 0:
            w, h = displays[0]
            log("no external display; using the phone's own screen %dx%d", w, h)
            return w, h
        log("no display size found")
        return None
    _, w, h = max(external)
    log("using external/DeX display size %dx%d", w, h)
    state_display_id["id"] = max((w_ * h_, i) for i, (w_, h_) in displays.items() if i != 0 and w_ > 0 and h_ > 0)[1]
    return w, h


def check_compatible(serial, log):
    """The UHID message numbers above follow scrcpy 5.0.1. After a scrcpy upgrade (Homebrew), confirm the
    phone really registered the virtual mouse; if not, stop with a clear message instead of failing silently."""
    version = run([need("scrcpy"), "--version"]).stdout.split()[1:2] or ["?"]
    for _ in range(6):
        if "EdgeLink" in adb_text(serial, "dumpsys", "input", timeout=25):
            log("compatibility check passed (scrcpy %s)", version[0])
            return
        time.sleep(0.5)
    log("virtual mouse not registered on the phone with scrcpy %s", version[0])
    print("INCOMPATIBLE: scrcpy %s did not create the EdgeLink mouse on the phone. EdgeLink was built for "
          "scrcpy 5.0.1; update EdgeLink's protocol numbers for this scrcpy version." % version[0])
    sys.exit(3)


def accel_state(serial):
    out = adb_text(serial, "dumpsys", "input", timeout=25)
    m = re.search(r"Mouse pointer acceleration enabled:\s*(\w+)", out)
    return m.group(1).lower() if m else None


def set_flat_pointer(serial, log):
    """Turn off Android's mouse acceleration so 1 count = a fixed number of pixels. Returns the old value or None."""
    old = adb_text(serial, "settings", "get", "system", "mouse_pointer_acceleration_enabled").strip()
    log("mouse_pointer_acceleration_enabled was %r; dumpsys says %s", old, accel_state(serial))
    adb_text(serial, "settings", "put", "system", "mouse_pointer_acceleration_enabled", "0")
    time.sleep(0.6)
    st = accel_state(serial)
    log("after turning acceleration off, dumpsys says %s", st)
    return (old if old not in ("", "null") else "1"), st == "false"


POINTER_COLORS = {"black": 0, "green": 1, "yellow": 2, "pink": 3, "purple": 3, "blue": 4}


def pointer_style(serial, log, color=None, outline=None):
    """Log the phone's pointer colour settings and, when asked, change them (they stay changed)."""
    for key in ("pointer_fill_style", "pointer_stroke_style", "pointer_scale"):
        log("phone %s = %s", key, adb_text(serial, "settings", "get", "system", key).strip())
    if color:
        adb_text(serial, "settings", "put", "system", "pointer_fill_style", str(POINTER_COLORS[color]))
        log("set pointer_fill_style to %s (%s); now reads %s", POINTER_COLORS[color], color,
            adb_text(serial, "settings", "get", "system", "pointer_fill_style").strip())
    if outline:
        adb_text(serial, "settings", "put", "system", "pointer_stroke_style", "1" if outline == "white" else "0")
        log("set pointer_stroke_style to %s; now reads %s", outline,
            adb_text(serial, "settings", "get", "system", "pointer_stroke_style").strip())


# ------------------------------------------------------------ file transfer --

PHONE_DROP = "/sdcard/Download/EdgeLink"
MAC_RECEIVE = os.path.expanduser("~/Downloads/FromPhone")


def notify(title, text):
    try:
        subprocess.run(["osascript", "-e", 'display notification "%s" with title "%s"' %
                        (text.replace('"', "'"), title.replace('"', "'"))], timeout=5)
    except Exception:  # noqa: BLE001
        pass


def finder_selection():
    script = ('tell application "Finder"\nset out to ""\nrepeat with f in (selection as alias list)\n'
              'set out to out & POSIX path of f & linefeed\nend repeat\nreturn out\nend tell')
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
    except Exception as e:  # noqa: BLE001
        return [], repr(e)
    return [p for p in r.stdout.splitlines() if p.strip()], r.stderr.strip()


def send_files(serial, log, files, err=""):
    if not files:
        log("send: no files %s", err)
        return
    adb_text(serial, "mkdir", "-p", PHONE_DROP)
    ok = 0
    for p in files:
        r = subprocess.run(["adb", "-s", serial, "push", p.rstrip("/"), PHONE_DROP + "/"],
                           capture_output=True, text=True)
        log("send %s -> %s", p, (r.stdout + r.stderr).strip().splitlines()[-1:] or r.returncode)
        ok += r.returncode == 0
    notify("EdgeLink", "Sent %d of %d to the phone: Downloads/EdgeLink" % (ok, len(files)))


def send_to_phone(serial, log):
    files, err = finder_selection()
    send_files(serial, log, files, err)


def dragged_files(log):
    """Files currently being dragged on the Mac (from the system drag pasteboard)."""
    try:
        from AppKit import NSPasteboard
        pb = NSPasteboard.pasteboardWithName_("Apple CFPasteboard drag")
        paths = pb.propertyListForType_("NSFilenamesPboardType")
        if paths:
            return [str(p) for p in paths]
        from Foundation import NSURL
        urls = pb.readObjectsForClasses_options_([NSURL], {"NSPasteboardURLReadingFileURLsOnlyKey": True})
        return [str(u.path()) for u in (urls or [])]
    except Exception as e:  # noqa: BLE001
        log("could not read the drag pasteboard: %r", e)
        return []


def get_from_phone(serial, log):
    out = adb_text(serial, "ls", "-t", "-p", "/sdcard/Download")
    names = [l for l in out.splitlines() if l and not l.endswith("/") and not l.startswith("ls:")]
    if not names:
        log("get: nothing found in the phone Downloads folder")
        notify("EdgeLink", "No files in the phone's Downloads folder")
        return
    os.makedirs(MAC_RECEIVE, exist_ok=True)
    r = subprocess.run(["adb", "-s", serial, "pull", "/sdcard/Download/" + names[0], MAC_RECEIVE + "/"],
                       capture_output=True, text=True)
    log("get %s -> %s", names[0], (r.stdout + r.stderr).strip().splitlines()[-1:])
    if r.returncode == 0:
        subprocess.run(["open", "-R", os.path.join(MAC_RECEIVE, names[0])])
        notify("EdgeLink", "Got %s from the phone" % names[0])


def mac_clipboard_image():
    """PNG bytes of an image on the Mac clipboard (e.g. a screenshot), or None. Text on the clipboard wins."""
    try:
        from AppKit import NSPasteboard, NSBitmapImageRep, NSPNGFileType
        pb = NSPasteboard.generalPasteboard()
        types = [str(t) for t in (pb.types() or [])]
        if any(t in ("public.utf8-plain-text", "NSStringPboardType") for t in types):
            return None
        data = pb.dataForType_("public.png")
        if data is None:
            tiff = pb.dataForType_("public.tiff")
            if tiff is None:
                return None
            rep = NSBitmapImageRep.imageRepWithData_(tiff)
            data = rep.representationUsingType_properties_(NSPNGFileType, None)
        return bytes(data) if data is not None else None
    except Exception:  # noqa: BLE001
        return None


def foreground_package(serial, log, display_id):
    """The app in front on the DeX screen (so the image can go straight to it), or None."""
    out = adb_text(serial, "dumpsys", "activity", "activities", timeout=25)
    blocks = re.split(r"(?m)^\s*Display #", out)
    for blk in blocks:
        if display_id is not None and not blk.startswith("%s " % display_id) and not blk.startswith("%s\n" % display_id) \
                and not re.match(r"%s\b" % display_id, blk):
            continue
        m = re.search(r"(?:topResumedActivity|ResumedActivity|mResumedActivity)[=:]\s*ActivityRecord\{\S+ u\d+ ([\w.]+)/", blk)
        if m:
            pkg = m.group(1)
            log("foreground app on the DeX screen: %s", pkg)
            if any(x in pkg for x in ("launcher", "systemui", "honeyspace", "android.settings")):
                return None
            return pkg
    log("could not tell which app is in front on the DeX screen")
    return None


def share_image_to_phone(serial, log, png):
    """Put the image on the phone and open Android's Share sheet for it on the DeX screen."""
    name = time.strftime("clip-%Y%m%d-%H%M%S.png")
    local = os.path.join(tempfile.gettempdir(), name)
    with open(local, "wb") as f:
        f.write(png)
    folder = "/sdcard/Pictures/EdgeLink"
    adb_text(serial, "mkdir", "-p", folder)
    r = subprocess.run(["adb", "-s", serial, "push", local, folder + "/" + name], capture_output=True, text=True)
    log("image push: %s", (r.stdout + r.stderr).strip().splitlines()[-1:])
    path = folder + "/" + name
    adb_text(serial, "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + path)
    uri = None
    for _ in range(8):
        out = adb_text(serial, "content", "query", "--uri", "content://media/external/images/media",
                       "--projection", "_id", "--where", "_data=\\'%s\\'" % path)
        m = re.search(r"_id=(\d+)", out)
        if m:
            uri = "content://media/external/images/media/" + m.group(1)
            break
        time.sleep(0.4)
    log("image uri: %s", uri)
    if not uri:
        uri = "file://" + path
    disp = state_display_id.get("id")
    pkg = foreground_package(serial, log, disp)
    cmd = ["am", "start"] + (["--display", str(disp)] if disp else []) + [
        "-a", "android.intent.action.SEND", "-t", "image/png", "--eu", "android.intent.extra.STREAM", uri,
        "--grant-read-uri-permission"]
    out = adb_text(serial, *(cmd + (["-p", pkg] if pkg else [])))
    log("share intent (app %s): %s", pkg, out.strip().replace("\n", " | ")[:300])
    if pkg and ("Error" in out or "unable to resolve" in out.lower()):
        log("that app cannot take the image directly; opening the Share sheet instead")
        out = adb_text(serial, *cmd)
        log("share sheet: %s", out.strip().replace("\n", " | ")[:300])
    try:
        os.remove(local)
    except OSError:
        pass


state_display_id = {}


def input_snapshot(serial, log, tag):
    """Record what the phone says about its pointer (position, display) at this moment."""
    out = adb_text(serial, "dumpsys", "input", timeout=25)
    lines = [l.strip()[:220] for l in out.splitlines() if KEYWORDS.search(l)]
    log("input[%s]: %d relevant lines", tag, len(lines))
    for l in lines[:50]:
        log("    %s", l)
    if log.snapshots_saved < 2:
        log.snapshots_saved += 1
        log.save("dumpsys-input-" + tag, out)


def snapshot_later(serial, log, tag, delay):
    t = threading.Timer(delay, input_snapshot, (serial, log, tag))
    t.daemon = True
    t.start()


# -------------------------------------------------------------- Mac bridge --

SIDES = {"right": ("x", 1), "left": ("x", -1), "bottom": ("y", 1), "top": ("y", -1)}


class Tracker:
    """Follows where the phone pointer is, so we know when to return and where to land."""

    def __init__(self, side, width, height, back):
        self.axis, self.t = SIDES[side]
        if self.axis == "x":
            self.max_main, self.max_sec = float(width), float(height)
        else:
            self.max_main, self.max_sec = float(height), float(width)
        self.back = back
        self.reset(0.0)

    def reset(self, sec_pos):
        self.pm = 0.0                      # distance from the edge we entered, towards the far side
        self.ps = clamp(float(sec_pos), 0.0, self.max_sec)   # position along the other axis
        self.push_out = 0.0

    def split(self, dx, dy):
        return (dx, dy) if self.axis == "x" else (dy, dx)

    def vec(self, main, sec):
        return (main, sec) if self.axis == "x" else (sec, main)

    def update(self, dx, dy):
        """Feed a movement; returns True when the user has pushed back out far enough."""
        dm, ds = self.split(dx, dy)
        inward = dm * self.t
        nv = self.pm + inward
        if nv < 0:
            self.push_out += -nv
            nv = 0.0
        elif inward > 0:
            self.push_out = 0.0
        self.pm = min(nv, self.max_main)
        self.ps = clamp(self.ps + ds, 0.0, self.max_sec)
        return self.push_out >= self.back

    def sec_fraction(self):
        return self.ps / self.max_sec if self.max_sec else 0.5


def run_test(link):
    # Slow and large so a person watching the phone can see it; no click, so nothing gets opened.
    print("Test: the phone pointer moves to the middle and slowly draws 3 big squares (about 12 s).")
    for _ in range(40):                      # top-left corner first, so the start point is known
        link.move(-127, -127)
    for _ in range(25):                      # then roughly to the middle of the screen
        link.move(16, 40)
        time.sleep(0.01)
    time.sleep(0.5)
    for _ in range(3):
        for dx, dy in ((400, 0), (0, 400), (-400, 0), (0, -400)):
            for _ in range(50):
                link.move(dx // 50, dy // 50)
                time.sleep(0.02)
    print("Done.")


def allow_cursor_hiding_in_background(log):
    """Let this process hide the Mac cursor even when Terminal is not the front app."""
    try:
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        cf.CFStringCreateWithCString.restype = ctypes.c_void_p
        cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        cg.CGSMainConnectionID.restype = ctypes.c_int
        cg.CGSSetConnectionProperty.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        cg.CGSSetConnectionProperty.restype = ctypes.c_int
        key = cf.CFStringCreateWithCString(None, b"SetsCursorInBackground", 0x08000100)
        true = ctypes.c_void_p.in_dll(cf, "kCFBooleanTrue").value
        cid = cg.CGSMainConnectionID()
        rc = cg.CGSSetConnectionProperty(cid, cid, key, true)
        log("cursor-in-background call returned %s", rc)
    except Exception as e:  # noqa: BLE001
        log("cursor-in-background failed: %r", e)


def run_mac(link, args, log, serial):
    try:
        import Quartz as Q
    except ImportError:
        sys.exit("Python package pyobjc-framework-Quartz is missing. "
                 "Run via 'Start EdgeLink (Terminal).command', or: pip3 install pyobjc-framework-Quartz")

    try:
        Q.CGSetLocalEventsSuppressionInterval(0.0)   # no pause after each warp
    except Exception:
        pass
    allow_cursor_hiding_in_background(log)

    axis, t = SIDES[args.side]          # axis the phone is along, and which way (+1 right/bottom)
    width = args.phone_width
    height = args.phone_height if args.phone_height else width * 9.0 / 16.0
    tr = Tracker(args.side, width, height, args.back)
    state = {"remote": False, "dead": False, "push_in": 0.0, "fx": 0.0, "fy": 0.0,
             "saved_x": 0.0, "saved_y": 0.0, "tap": None, "n": 0}
    cache = {"at": 0.0, "x": (0.0, 0.0), "y": (0.0, 0.0)}

    def union(ax):
        """Outer edges of all Mac screens along an axis (refreshed once a second)."""
        now = time.time()
        if now - cache["at"] > 1.0:
            _, ids, _ = Q.CGGetActiveDisplayList(16, None, None)
            xs0, xs1, ys0, ys1 = [], [], [], []
            for d in ids:
                b = Q.CGDisplayBounds(d)
                xs0.append(b.origin.x)
                xs1.append(b.origin.x + b.size.width)
                ys0.append(b.origin.y)
                ys1.append(b.origin.y + b.size.height)
            cache.update(at=now, x=(min(xs0), max(xs1)), y=(min(ys0), max(ys1)))
        return cache[ax]

    def display_at(x, y):
        try:
            _, ids, _ = Q.CGGetDisplaysWithPoint((x, y), 8, None, None)
            if ids:
                return Q.CGDisplayBounds(ids[0])
        except Exception:
            pass
        return Q.CGDisplayBounds(Q.CGMainDisplayID())

    def edge_fraction(x, y, b):
        """Where along the crossing edge (0 = top/left end, 1 = bottom/right end) the point lies."""
        if axis == "x":
            return (y - b.origin.y) / b.size.height if b.size.height else 0.5
        return (x - b.origin.x) / b.size.width if b.size.width else 0.5

    def in_span(x, y):
        f = edge_fraction(x, y, display_at(x, y))
        return args.span_from <= f <= args.span_to

    def hide():
        try:
            err = Q.CGDisplayHideCursor(Q.CGMainDisplayID())
            log("hide cursor returned %s; cursor visible afterwards: %s", err, Q.CGCursorIsVisible())
        except Exception as e:  # noqa: BLE001
            log("hide cursor failed: %r", e)

    def show():
        try:
            Q.CGDisplayShowCursor(Q.CGMainDisplayID())
        except Exception:
            pass

    clip = {"last": ""}
    clip_env = dict(os.environ, LC_ALL="en_US.UTF-8", LANG="en_US.UTF-8")

    def mac_clip_get():
        try:
            return subprocess.run(["pbpaste"], capture_output=True, timeout=3, env=clip_env).stdout.decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            return ""

    def mac_clip_set(text):
        try:
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), timeout=3, env=clip_env)
        except Exception:  # noqa: BLE001
            pass

    def phone_clip_arrived(text):
        if text and text != clip["last"]:
            clip["last"] = text
            mac_clip_set(text)
            log("clipboard phone -> Mac (%d chars)", len(text))

    if args.clipboard:
        link.on_clipboard = phone_clip_arrived

    def enter_remote(x, y):
        b = display_at(x, y)
        frac = clamp(edge_fraction(x, y, b), 0.0, 1.0)
        # Map the phone's part of the Mac edge onto the phone's full height (or width).
        frac = clamp((frac - args.span_from) / (args.span_to - args.span_from), 0.0, 1.0)
        log("ENTER mac=(%.0f,%.0f) mac_display=(%.0f,%.0f %.0fx%.0f) fraction=%.3f align=%s "
            "phone_model_size=%.0fx%.0f", x, y, b.origin.x, b.origin.y, b.size.width, b.size.height,
            frac, args.align, width, height)
        # While on the phone the hidden Mac cursor is parked in the middle of this screen, never on the
        # edge: parked on the edge, Deskflow (whose tap runs before ours) switches to its client computer
        # and injects huge jumps, and the pointer can no longer come back.
        pin_x, pin_y = b.origin.x + b.size.width / 2.0, b.origin.y + b.size.height / 2.0
        state.update(remote=True, fx=0.0, fy=0.0, saved_x=x, saved_y=y, pin_x=pin_x, pin_y=pin_y, push_in=0.0)
        tr.reset(frac * tr.max_sec if args.align else 0.0)
        Q.CGAssociateMouseAndMouseCursorPosition(False)
        hide()
        Q.CGWarpMouseCursorPosition((pin_x, pin_y))
        target = tr.ps
        known = state.get("phone_sec")
        state["entries"] = state.get("entries", 0) + 1
        if args.align and known is not None and state["entries"] % 8 != 0:
            # The phone pointer is still at the edge where we left it: just move it the short way
            # (no sweep across the screen).
            delta = int(round(target - known))
            log("  pointer is at %.0f; moving %d counts to %.0f (no slam)", known, delta, target)
            sign = 1 if delta >= 0 else -1
            remaining = abs(delta)
            while remaining > 0:
                step = min(remaining, args.slide_step)
                link.report(*tr.vec(0, sign * step))
                remaining -= step
                time.sleep(args.slide_delay)
        else:
            # Corner first so the position is known, then slide to the matching height.
            for _ in range(60):
                link.report(*tr.vec(-127 * t, -127))
            if args.align:
                remaining = int(round(target))
                log("  slam to corner, then slide %d counts along the edge", remaining)
                while remaining > 0:
                    step = min(remaining, args.slide_step)
                    link.report(*tr.vec(0, step))
                    remaining -= step
                    time.sleep(args.slide_delay)
        log("  entered; tracker main=%.0f other=%.0f", tr.pm, tr.ps)
        snapshot_later(serial, log, "after-enter", 0.4)
        if args.clipboard:
            text = mac_clip_get()
            if text and text != clip["last"]:
                clip["last"] = text
                try:
                    link.set_clipboard(text)
                    log("clipboard Mac -> phone (%d chars)", len(text))
                except OSError:
                    pass
        print("-> phone")

    def leave_remote():
        if not state["remote"]:
            return
        state["remote"] = False
        if args.clipboard:
            try:
                link.get_clipboard()
            except OSError:
                pass
        try:
            link.release_all()
            link.release_keys()
        except OSError:
            pass
        b = display_at(state["saved_x"], state["saved_y"])
        frac = args.span_from + tr.sec_fraction() * (args.span_to - args.span_from)
        state["phone_sec"] = tr.ps
        log("LEAVE tracker main=%.0f/%.0f other=%.0f/%.0f push_out=%.0f fraction=%.3f",
            tr.pm, tr.max_main, tr.ps, tr.max_sec, tr.push_out, frac)
        snapshot_later(serial, log, "at-leave", 0.3)
        if axis == "x":
            lo, hi = union("x")
            x = (hi - 40) if t == 1 else (lo + 40)
            y = (b.origin.y + frac * b.size.height) if args.align else state["saved_y"]
            y = clamp(y, b.origin.y + 1, b.origin.y + b.size.height - 2)
        else:
            lo, hi = union("y")
            y = (hi - 40) if t == 1 else (lo + 40)
            x = (b.origin.x + frac * b.size.width) if args.align else state["saved_x"]
            x = clamp(x, b.origin.x + 1, b.origin.x + b.size.width - 2)
        log("  mac cursor placed at (%.0f,%.0f)", x, y)
        Q.CGWarpMouseCursorPosition((x, y))
        Q.CGAssociateMouseAndMouseCursorPosition(True)
        show()
        state["push_in"] = 0.0
        print("<- Mac")

    def restore():
        try:
            Q.CGAssociateMouseAndMouseCursorPosition(True)
            show()
        except Exception:
            pass
    atexit.register(restore)

    buttons_map = {Q.kCGEventLeftMouseDown: (0, True), Q.kCGEventLeftMouseUp: (0, False),
                   Q.kCGEventRightMouseDown: (1, True), Q.kCGEventRightMouseUp: (1, False)}
    other = (Q.kCGEventOtherMouseDown, Q.kCGEventOtherMouseUp)
    motion = (Q.kCGEventMouseMoved, Q.kCGEventLeftMouseDragged,
              Q.kCGEventRightMouseDragged, Q.kCGEventOtherMouseDragged)
    hotkey_mask = Q.kCGEventFlagMaskControl | Q.kCGEventFlagMaskAlternate | Q.kCGEventFlagMaskCommand

    def callback(proxy, etype, event, refcon):
        try:
            if etype in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):
                Q.CGEventTapEnable(state["tap"], True)
                return event
            if state["dead"]:
                return event
            if not link.alive:
                state["dead"] = True
                leave_remote()
                log("phone connection lost")
                print("Phone connection lost. Run the launcher again to reconnect.")
                return event

            if etype in (Q.kCGEventKeyDown, Q.kCGEventKeyUp, Q.kCGEventFlagsChanged):
                key = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventKeycode)
                flags = Q.CGEventGetFlags(event)
                if etype == Q.kCGEventKeyDown and key == 11 and (flags & hotkey_mask) == hotkey_mask:
                    log("hotkey pressed (remote=%s)", state["remote"])
                    if state["remote"]:
                        leave_remote()
                    else:
                        loc0 = Q.CGEventGetLocation(event)
                        enter_remote(loc0.x, loc0.y)
                    return None
                if etype == Q.kCGEventKeyDown and (flags & hotkey_mask) == hotkey_mask and key in (1, 5):
                    fn = send_to_phone if key == 1 else get_from_phone
                    log("file hotkey: %s", fn.__name__)
                    threading.Thread(target=fn, args=(serial, log), daemon=True).start()
                    return None
                if not state["remote"]:
                    return event
                if not args.keyboard:
                    return None
                if (etype == Q.kCGEventKeyDown and key == 9 and (flags & Q.kCGEventFlagMaskCommand)
                        and args.clipboard):
                    png = mac_clipboard_image()
                    if png:
                        log("Cmd+V with an image on the clipboard (%d bytes): sharing it to the phone", len(png))
                        threading.Thread(target=share_image_to_phone, args=(serial, log, png), daemon=True).start()
                        return None
                if etype == Q.kCGEventFlagsChanged:
                    if key in MAC_MODS:
                        mods = 0
                        for k, (devbit, hidbit) in MAC_MODS.items():
                            if flags & devbit:
                                mods |= hidbit
                        if args.cmd_as == "ctrl":
                            if mods & 0x08:
                                mods = (mods & ~0x08) | 0x01
                            if mods & 0x80:
                                mods = (mods & ~0x80) | 0x10
                        link.set_mods(mods)
                    elif key == 57:  # Caps Lock: tap it on the phone
                        link.key(0x39, True)
                        link.key(0x39, False)
                    return None
                usage = MAC_TO_HID.get(key)
                if usage is None:
                    log("unmapped key code %s", key)
                    return None
                if etype == Q.kCGEventKeyDown:
                    if not Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventAutorepeat):
                        link.key(usage, True)
                else:
                    link.key(usage, False)
                return None

            dx = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventDeltaX)
            dy = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventDeltaY)

            if not state["remote"]:
                if etype == Q.kCGEventMouseMoved:
                    loc = Q.CGEventGetLocation(event)
                    lo, hi = union(axis)
                    c = loc.x if axis == "x" else loc.y
                    dm = dx if axis == "x" else dy
                    at_edge = (c >= hi - 2) if t == 1 else (c <= lo + 2)
                    if at_edge and dm * t > 0 and in_span(loc.x, loc.y):
                        state["push_in"] += dm * t
                        if state["push_in"] >= args.push:
                            enter_remote(loc.x, loc.y)
                    else:
                        state["push_in"] = 0.0
                elif etype == Q.kCGEventLeftMouseUp:
                    state["dragsent"] = False
                elif etype == Q.kCGEventLeftMouseDragged and args.drag and not state.get("dragsent"):
                    loc = Q.CGEventGetLocation(event)
                    lo, hi = union(axis)
                    c = loc.x if axis == "x" else loc.y
                    dm = dx if axis == "x" else dy
                    if ((c >= hi - 2) if t == 1 else (c <= lo + 2)) and dm * t > 0:
                        files = dragged_files(log)
                        if files:
                            state["dragsent"] = True
                            log("DRAG of %d file(s) reached the phone edge: %s", len(files), files)
                            threading.Thread(target=send_files, args=(serial, log, files), daemon=True).start()
                            # cancel the Mac-side drag so the files stay where they are
                            for down in (True, False):
                                ev = Q.CGEventCreateKeyboardEvent(None, 53, down)
                                Q.CGEventPost(Q.kCGHIDEventTap, ev)
                return event

            # ---- remote mode: swallow everything and forward it to the phone ----
            if etype in motion:
                fx = state["fx"] + dx * args.speed
                fy = state["fy"] + dy * args.speed
                mx, my = int(fx), int(fy)
                state["fx"], state["fy"] = fx - mx, fy - my
                done = tr.update(dx * args.speed, dy * args.speed)
                state["n"] += 1
                if state["n"] % 20 == 0:
                    log("MOVE dx=%d dy=%d main=%.0f other=%.0f push_out=%.0f", dx, dy, tr.pm, tr.ps, tr.push_out)
                if done:
                    leave_remote()
                    return None
                if mx or my:
                    link.move(mx, my)
                # Keep the hidden Mac cursor parked mid-screen (see enter_remote); the deltas above still arrive.
                now = time.time()
                if now - state.get("warp_t", 0.0) > 0.03:   # re-park it ~30 times a second
                    state["warp_t"] = now
                    Q.CGWarpMouseCursorPosition((state["pin_x"], state["pin_y"]))
            elif etype in buttons_map:
                bit, down = buttons_map[etype]
                t0 = time.time()
                link.set_button(bit, down)
                log("CLICK button=%d %s sent in %.1f ms", bit, "down" if down else "up", (time.time() - t0) * 1000)
            elif etype in other:
                bit = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventButtonNumber)
                link.set_button(bit, etype == Q.kCGEventOtherMouseDown)
            elif etype == Q.kCGEventScrollWheel:
                v = Q.CGEventGetIntegerValueField(event, Q.kCGScrollWheelEventDeltaAxis1)
                h = Q.CGEventGetIntegerValueField(event, Q.kCGScrollWheelEventDeltaAxis2)
                if args.invert_scroll:
                    v, h = -v, -h
                state["sv"] = state.get("sv", 0.0) + v * args.scroll_speed
                state["sh"] = state.get("sh", 0.0) + h * args.scroll_speed
                iv, ih = int(state["sv"]), int(state["sh"])
                state["sv"] -= iv
                state["sh"] -= ih
                if iv or ih:
                    link.report(0, 0, iv, ih)
            return None
        except OSError:
            state["dead"] = True
            leave_remote()
            log("phone connection lost (send failed)")
            print("Phone connection lost. Run the launcher again to reconnect.")
            return event

    types = list(motion) + list(buttons_map) + list(other) + [Q.kCGEventScrollWheel, Q.kCGEventKeyDown, Q.kCGEventKeyUp, Q.kCGEventFlagsChanged]
    mask = 0
    for ev in types:
        mask |= Q.CGEventMaskBit(ev)
    tap = Q.CGEventTapCreate(Q.kCGSessionEventTap, Q.kCGHeadInsertEventTap,
                             Q.kCGEventTapOptionDefault, mask, callback, None)
    if tap is None:
        sys.exit("macOS blocked the mouse watcher.\n"
                 "Open System Settings > Privacy & Security, and turn ON EdgeLink (or Terminal, if you\n"
                 "started it from there) under both 'Accessibility' and 'Input Monitoring'. Then start it again.")
    state["tap"] = tap
    src = Q.CFMachPortCreateRunLoopSource(None, tap, 0)
    Q.CFRunLoopAddSource(Q.CFRunLoopGetCurrent(), src, Q.kCFRunLoopCommonModes)
    Q.CGEventTapEnable(tap, True)

    running = {"on": True}

    def stop(*_):
        running["on"] = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    try:
        _, ids, _ = Q.CGGetActiveDisplayList(16, None, None)
        log("mac displays: %s", [(int(d), (Q.CGDisplayBounds(d).origin.x, Q.CGDisplayBounds(d).origin.y,
                                           Q.CGDisplayBounds(d).size.width, Q.CGDisplayBounds(d).size.height))
                                 for d in ids])
    except Exception as e:  # noqa: BLE001
        log("could not read mac displays: %r", e)
    log("settings: side=%s phone_width=%.0f phone_height=%.0f back=%s push=%s speed=%s align=%s",
        args.side, width, height, args.back, args.push, args.speed, args.align)
    print("Ready. The phone is on the %s of your Mac. Push the pointer past that screen edge to cross." % args.side)
    print("Come back by pushing the other way, or press Ctrl+Opt+Cmd+B. Ctrl+C quits.")
    # Exit when the phone link drops (e.g. Auto Blocker cut debugging) so the menu-bar app reconnects;
    # staying alive in a "dead" state looked running and never reconnected.
    while running["on"] and not state["dead"] and link.alive:
        Q.CFRunLoopRunInMode(Q.kCFRunLoopDefaultMode, 0.5, False)
    if not link.alive or state["dead"]:
        log("phone connection lost; exiting so the menu-bar app can reconnect")
        print("Phone connection lost; exiting so EdgeLink reconnects.")
    leave_remote()
    restore()


def main():
    p = argparse.ArgumentParser(description="Use the Mac mouse on an Android phone / Samsung DeX screen.")
    p.add_argument("--side", choices=["right", "left", "bottom", "top"], default="right",
                   help="where the phone screen sits relative to your Mac screen (default right)")
    p.add_argument("--speed", type=float, default=1.0, help="pointer speed on the phone (default 1.0)")
    p.add_argument("--push", type=float, default=12, help="pixels to push at the edge to cross (default 12)")
    p.add_argument("--back", type=float, default=25, help="pixels to push back to return (default 25)")
    p.add_argument("--invert-scroll", action="store_true", help="flip scroll direction on the phone")
    p.add_argument("--phone-width", type=float, default=None,
                   help="how far (Mac pixels) the pointer travels across the phone screen (default 600)")
    p.add_argument("--phone-height", type=float, default=None,
                   help="same as --phone-width but for the phone screen height (default: width x 9/16)")
    p.add_argument("--slide-step", type=int, default=20, help="counts per report when sliding to the entry height (smaller = slower, more exact)")
    p.add_argument("--slide-delay", type=float, default=0.002, help="seconds between slide reports")
    p.add_argument("--no-drag", dest="drag", action="store_false",
                   help="do not send files you drag to the phone edge")
    p.add_argument("--scroll-speed", type=float, default=0.35,
                   help="phone scroll speed relative to the Mac (1.0 = same, 0.35 = default, smaller = slower)")
    p.add_argument("--no-clipboard", dest="clipboard", action="store_false",
                   help="do not share the clipboard between the Mac and the phone")
    p.add_argument("--no-keyboard", dest="keyboard", action="store_false",
                   help="do not forward the Mac keyboard to the phone")
    p.add_argument("--cmd-as", choices=["ctrl", "meta"], default="ctrl",
                   help="what the Mac Command key does on the phone: ctrl (copy/paste work) or meta")
    p.add_argument("--pointer-color", choices=sorted(POINTER_COLORS), default=None,
                   help="change the phone pointer colour (needs Android 15 or newer)")
    p.add_argument("--pointer-outline", choices=["black", "white"], default=None,
                   help="change the phone pointer outline colour")
    p.add_argument("--span-from", type=float, default=0.0,
                   help="where the phone starts along the Mac edge, 0..1 from the top (or left) end")
    p.add_argument("--span-to", type=float, default=1.0,
                   help="where the phone ends along the Mac edge, 0..1 (must be larger than --span-from)")
    p.add_argument("--no-align", action="store_true",
                   help="do not match the pointer height/position when crossing")
    p.add_argument("--debug", action="store_true", help="print movement numbers while on the phone")
    p.add_argument("--serial", help="adb serial to use")
    p.add_argument("--test", action="store_true", help="only move the phone pointer in a square, then exit")
    args = p.parse_args()
    args.align = not args.no_align
    if not 0.0 <= args.span_from < args.span_to <= 1.0:
        sys.exit("--span-from must be smaller than --span-to, both between 0 and 1")

    log = Log(echo=args.debug)
    log("EdgeLink started; args=%s", vars(args))
    need("adb")
    serial = pick_device(args)
    log("phone serial %s", serial)
    server = Server(serial)
    atexit.register(server.stop)
    sock = server.start()
    link = MouseLink(sock)
    link.create()
    if args.keyboard:
        link.create_keyboard()
        log("keyboard device created (Command acts as %s)", args.cmd_as)
    time.sleep(0.5)
    check_compatible(serial, log)
    pointer_style(serial, log, args.pointer_color, args.pointer_outline)
    size = phone_info(serial, log)
    old_accel, flat = set_flat_pointer(serial, log)
    if flat and size and args.phone_width is None:
        args.phone_width, args.phone_height = float(size[0]), float(size[1])
        log("acceleration is off: 1 count = 1 pixel, using the real DeX size %dx%d", size[0], size[1])
    else:
        if args.phone_width is None:
            args.phone_width = 1000.0
        if size and args.phone_height is None:
            args.phone_height = args.phone_width * size[1] / float(size[0])
        log("acceleration could not be turned off; using estimated size %.0fx%.0f", args.phone_width, args.phone_height or 0)
    print("Log file: %s" % log.path)
    try:
        if args.test:
            run_test(link)
        else:
            run_mac(link, args, log, serial)
    finally:
        log("exit")
        adb_text(serial, "settings", "put", "system", "mouse_pointer_acceleration_enabled", old_accel)
        link.close()
        server.stop()


if __name__ == "__main__":
    main()
