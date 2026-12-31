# -*- coding: utf-8 -*-
"""Abra Kontrol for Windows - MONSTER ABRA A5 V15.4 (ITE 8291, 048d:ce00).

Windows port of the CachyOS/Linux app (abra_control.py + ite_8291 zones
driver + abra-control-fan helper). Hardware logic is identical to the
previous version; only the interface was redesigned:

* Keyboard RGB: USB HID feature reports (8-byte packets, report length 9
  with the leading report-id byte 0) sent to the MI_01 vendor interface of
  VID_048D/PID_CE00 - same packets as ite_8291_zones_write_state/on/off.
* Fan: EC RAM access through the ACPI WMI AcpiTest_MULong.GetSetULong
  method, driven by fan_helper.ps1 -Serve (same EC mailbox protocol as
  \\_SB.AMW0.WMBC used on Linux). Fan mode register 0x751.
* Settings/autostart: %LOCALAPPDATA%\\AbraKontrol\\settings.json and the
  HKCU Run key instead of ~/.config + .desktop file. The last settings are
  always saved and re-applied on every start (including autostart).
* Taskbar / tray icon shows the live CPU temperature (updated every 2 s).
"""
import colorsys
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

try:
    import customtkinter as ctk
except ImportError:
    import tkinter.messagebox as _mb
    _mb.showerror("Abra Kontrol", "Arayüz için 'customtkinter' gerekli.\n"
                  "windows\\setup.ps1 dosyasını çalıştırın.")
    raise SystemExit(1)

from PIL import Image, ImageDraw, ImageFont, ImageTk

APP_DIR = Path(__file__).resolve().parent
FAN_HELPER = APP_DIR / "fan_helper.ps1"
SETTINGS_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AbraKontrol"
SETTINGS_PATH = SETTINGS_DIR / "settings.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "AbraKontrol"

FAN_MODES = {"auto": 0x00, "turbo": 0x10, "boost": 0x40}
MODE_NAMES = {0x00: "Otomatik", 0x10: "Turbo", 0x40: "Boost", 0xA0: "Özel mod",
              0x81: "Sabit L1", 0x82: "Sabit L2", 0x83: "Sabit L3"}
EFFECTS = ["Statik renk", "Gökkuşağı", "Nefes alma", "Dört bölge dalga"]
ZONE_LABELS = ["Tümü", "Bölge 1", "Bölge 2", "Bölge 3", "Bölge 4"]
LEVEL_LABELS = ["L1", "L2", "L3"]

# ---------------------------------------------------------------------------
# Design tokens (dark, "Liquid Glass" inspired 2026 look)
# ---------------------------------------------------------------------------
BG = "#0A0C12"
SIDEBAR_BG = "#0F121A"
CARD_BG = "#141823"
CARD_BG_HOVER = "#181D2A"
BORDER = "#242A38"
TILE_BG = "#0D1017"
SEG_BG = "#0B0E15"
TEXT = "#F5F7FB"
TEXT_2 = "#9AA3B5"
TEXT_3 = "#687085"
ACCENT = "#0A84FF"
ACCENT_HOVER = "#2E9BFF"
ACCENT_SOFT = "#16243D"
ACCENT_TEXT = "#66B2FF"
GREEN = "#30D158"
ORANGE = "#FF9F0A"
YELLOW = "#FFD60A"
RED = "#FF453A"
PURPLE = "#BF5AF2"
PINK = "#FF6B8B"

_FONT_CACHE = {}
_ICON_CTK_CACHE = {}
_ICON_PIL_CACHE = {}


def font(size, weight="normal"):
    key = (size, weight)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ctk.CTkFont(family="Segoe UI", size=size, weight=weight)
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# Vector-ish icons rendered with PIL (supersampled), cached
# ---------------------------------------------------------------------------
def _rgba(color, alpha=255):
    c = color.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _font_file(bold=True):
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    names = ("segoeuib.ttf", "seguisb.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    for n in names:
        p = win / n
        if p.exists():
            return str(p)
    return "arialbd.ttf" if bold else "arial.ttf"


def render_icon(name, color, out=72):
    key = (name, color, out)
    if key in _ICON_PIL_CACHE:
        return _ICON_PIL_CACHE[key]
    S = 4
    size = 72 * S
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = _rgba(color)
    k = size / 72.0

    def sc(*vals):
        return [v * k for v in vals]

    def stroke(points, width=2.8, fill=col):
        w = max(1, int(round(width * k)))
        pts = [(x * k, y * k) for x, y in points]
        d.line(pts, fill=fill, width=w, joint="curve")
        r = w / 2.0
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def circle(cx, cy, r, fill=None, outline=None, width=0):
        d.ellipse(sc(cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline,
                  width=max(1, int(width * k)) if outline else 0)

    def rrect(x0, y0, x1, y1, r, fill=None, outline=None, width=0):
        d.rounded_rectangle(sc(x0, y0, x1, y1), radius=r * k, fill=fill, outline=outline,
                            width=max(1, int(width * k)) if outline else 0)

    if name == "keyboard":
        rrect(6, 16, 66, 55, 10, outline=col, width=2.8)
        for y in (27, 36):
            for x in (16, 26, 36, 46, 56):
                circle(x, y, 2.1, fill=col)
        stroke([(23, 46), (49, 46)], 3.2)
    elif name == "grid":
        for x, y in ((8, 8), (39, 8), (8, 39), (39, 39)):
            rrect(x, y, x + 25, y + 25, 7, outline=col, width=2.8)
    elif name == "color":
        circle(27, 30, 13, outline=col, width=2.8)
        circle(45, 30, 13, outline=col, width=2.8)
        circle(36, 45, 13, outline=col, width=2.8)
    elif name == "sun":
        circle(36, 36, 7.5, fill=col)
        for i in range(8):
            ang = math.radians(i * 45)
            stroke([(36 + math.cos(ang) * 15, 36 + math.sin(ang) * 15),
                    (36 + math.cos(ang) * 23, 36 + math.sin(ang) * 23)], 3.2)
    elif name == "sparkles":
        def star(cx, cy, ro, ri):
            pts = []
            for i in range(8):
                ang = math.radians(i * 45 - 90)
                r = ro if i % 2 == 0 else ri
                pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
            d.polygon([(x * k, y * k) for x, y in pts], fill=col)

        star(31, 32, 21, 5.2)
        star(53, 52, 11, 2.8)
    elif name == "fan":
        blade_mask = Image.new("L", (size, size), 0)
        bd = ImageDraw.Draw(blade_mask)
        bd.ellipse(sc(28, 6, 44, 37), fill=255)
        for ang in (0, 120, 240):
            rot = blade_mask.rotate(ang, center=(size / 2, size / 2), resample=Image.BICUBIC)
            img.paste(Image.new("RGBA", (size, size), col), (0, 0), rot)
        d = ImageDraw.Draw(img)
        circle(36, 36, 5.2, fill=col)
    elif name == "power":
        d.arc(sc(15, 15, 57, 57), start=-55, end=235, fill=col, width=int(3.2 * k))
        stroke([(36, 9), (36, 35)], 3.4)
    elif name == "play":
        d.polygon([(24 * k, 15 * k), (57 * k, 36 * k), (24 * k, 57 * k)], fill=col)
    elif name == "stop":
        rrect(20, 20, 52, 52, 7, fill=col)
    elif name == "check":
        stroke([(13, 38), (29, 54), (59, 19)], 4.2)
    elif name == "leaf":
        layer = Image.new("L", (size, size), 0)
        ld = ImageDraw.Draw(layer)
        ld.ellipse(sc(23, 8, 49, 64), outline=255, width=int(2.8 * k))
        rot = layer.rotate(38, center=(size / 2, size / 2), resample=Image.BICUBIC)
        img.paste(Image.new("RGBA", (size, size), col), (0, 0), rot)
        d = ImageDraw.Draw(img)
        stroke([(19, 55), (48, 25)], 2.8)
    elif name == "gauge":
        d.arc(sc(11, 20, 61, 70), start=175, end=365, fill=col, width=int(3.2 * k))
        stroke([(36, 48), (49, 29)], 3.4)
        circle(36, 48, 4.4, fill=col)
    elif name == "bolt":
        d.polygon([(x * k, y * k) for x, y in
                   [(42, 5), (17, 40), (33, 40), (28, 67), (57, 30), (40, 30)]], fill=col)
    elif name == "sliders":
        for y, kx in ((20, 27), (36, 48), (52, 33)):
            stroke([(10, y), (62, y)], 2.6)
            circle(kx, y, 5.0, fill=col)
    elif name == "thermometer":
        rrect(30, 7, 42, 44, 6, outline=col, width=2.8)
        circle(36, 51, 11, outline=col, width=2.8)
        circle(36, 51, 5.5, fill=col)
        stroke([(36, 21), (36, 46)], 3.4)
    elif name == "sync":
        d.arc(sc(14, 14, 58, 58), start=40, end=330, fill=col, width=int(3.0 * k))
        d.polygon([(x * k, y * k) for x, y in [(55, 44), (43, 47), (53, 57)]], fill=col)

    img = img.resize((out, out), Image.LANCZOS)
    _ICON_PIL_CACHE[key] = img
    return img


def icon(name, color, size=18):
    key = ("ctk", name, color, size)
    if key not in _ICON_CTK_CACHE:
        img = render_icon(name, color, 72)
        _ICON_CTK_CACHE[key] = ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
    return _ICON_CTK_CACHE[key]


def _lerp(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


def _squircle_gradient(px, top, bottom, radius_ratio=0.27):
    grad = Image.new("RGB", (px, px))
    gd = ImageDraw.Draw(grad)
    for y in range(px):
        gd.line([(0, y), (px, y)], fill=_lerp(top, bottom, y / max(1, px - 1)))
    mask = Image.new("L", (px, px), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, px - 1, px - 1], radius=int(px * radius_ratio), fill=255)
    out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def make_logo_image(px=256):
    """App logo: blue/indigo gradient squircle with a white bold A."""
    img = _squircle_gradient(px, (10, 132, 255), (94, 92, 230))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(_font_file(True), int(px * 0.56))
    text = "A"
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    d.text(((px - (r - l)) / 2 - l, (px - (b - t)) / 2 - t - px * 0.01), text, font=f, fill=(255, 255, 255, 255))
    inset = int(px * 0.035)
    d.rounded_rectangle([inset, inset, px - 1 - inset, px - 1 - inset], radius=int(px * 0.25),
                        outline=(255, 255, 255, 55), width=max(2, int(px * 0.012)))
    return img.resize((128, 128), Image.LANCZOS)


_BAHNSCHRIFT = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "bahnschrift.ttf"


def _temp_font(size):
    """Tall condensed bold font for the temperature icon (Bahnschrift
    Bold Condensed, DIN-style); falls back to Segoe UI Bold."""
    try:
        if _BAHNSCHRIFT.exists():
            f = ImageFont.truetype(str(_BAHNSCHRIFT), size)
            f.set_variation_by_name("Bold Condensed")
            return f
    except Exception:
        pass
    return ImageFont.truetype(_font_file(True), size)


def build_temp_icon(temp, px=128):
    """Taskbar/tray icon: ONLY the CPU temperature as MAX-size bold text on
    a fully transparent background (no box, no squircle). Color-named: cool
    blue, warm amber, hot coral; a thin dark outline keeps it readable on
    both dark and light taskbars."""
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if temp is None:
        color = (196, 203, 216, 255)
    elif temp < 65:
        color = (112, 192, 255, 255)
    elif temp < 85:
        color = (255, 181, 68, 255)
    else:
        color = (255, 112, 100, 255)
    digits = "--" if temp is None else str(temp)
    deg = "°"
    stroke = max(1, int(round(px * 0.03)))
    avail_w = px - 2 * stroke - 2
    avail_h = px - 2 * stroke - 2
    gap = max(1, int(round(px * 0.012)))
    # find the largest font size where digits + superscript ° fit the canvas
    size = int(px * 1.4)
    f = fd = None
    l = t = r = b = dl = dt = dr = db = 0
    while size > 8:
        f = _temp_font(size)
        l, t, r, b = d.textbbox((0, 0), digits, font=f)
        deg_size = max(8, int(round(size * 0.42)))
        fd = _temp_font(deg_size)
        dl, dt, dr, db = d.textbbox((0, 0), deg, font=fd)
        if (r - l) + gap + (dr - dl) <= avail_w and (b - t) <= avail_h:
            break
        size -= 2
    dw, dh = r - l, b - t
    gw = dr - dl
    group_w = dw + gap + gw
    x0 = (px - group_w) / 2
    y0 = (px - dh) / 2
    xd, yd = x0 - l, y0 - t
    xg, yg = x0 + dw + gap - dl, y0 - dt
    dy = px * 0.018
    for yy, fill, sf in ((dy, (0, 0, 0, 115), (0, 0, 0, 90)),
                         (0, color, (16, 18, 24, 170))):
        d.text((xd, yd + yy), digits, font=f, fill=fill, stroke_width=stroke, stroke_fill=sf)
        d.text((xg, yg + yy), deg, font=fd, fill=fill, stroke_width=stroke, stroke_fill=sf)
    return img


# ---------------------------------------------------------------------------
# Hardware: keyboard HID (stdlib ctypes) + fan helper (PowerShell/WMI)
# ---------------------------------------------------------------------------
class KeyboardHid:
    """ITE 8291 zones-mode HID feature-report writer (VID 048D, PID CE00)."""

    def __init__(self):
        self._handle = None
        self._hid = ctypes.WinDLL("hid.dll")
        self._k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._open()

    # -- device enumeration ------------------------------------------------
    def _candidate_paths(self):
        setupapi = ctypes.WinDLL("setupapi", use_last_error=True)

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                        ("Data4", ctypes.c_ubyte * 8)]

        hid_guid = GUID(0x4D1E55B2, 0xF16F, 0x11CF,
                        (ctypes.c_ubyte * 8)(0x88, 0xCB, 0x00, 0x11, 0x11, 0x00, 0x00, 0x30))
        # DIGCF_PRESENT (0x02) | DIGCF_DEVICEINTERFACE (0x10)
        hdevs = setupapi.SetupDiGetClassDevsW(ctypes.byref(hid_guid), None, None, 0x12)
        if hdevs == -1 or not hdevs:
            return []
        paths = []
        try:
            class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
                _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID),
                            ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]

            class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
                _fields_ = [("cbSize", wt.DWORD), ("DevicePath", wt.WCHAR * 1)]

            idx = 0
            while True:
                data = SP_DEVICE_INTERFACE_DATA()
                data.cbSize = ctypes.sizeof(data)
                if not setupapi.SetupDiEnumDeviceInterfaces(hdevs, None, ctypes.byref(hid_guid), idx, ctypes.byref(data)):
                    break
                need = wt.DWORD(0)
                setupapi.SetupDiGetDeviceInterfaceDetailW(hdevs, ctypes.byref(data), None, 0, ctypes.byref(need), None)
                if need.value == 0:
                    break
                buf = ctypes.create_string_buffer(need.value)
                detail = ctypes.cast(buf, ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W)).contents
                detail.cbSize = 8
                if setupapi.SetupDiGetDeviceInterfaceDetailW(hdevs, ctypes.byref(data), ctypes.byref(buf), need.value, ctypes.byref(need), None):
                    paths.append(ctypes.wstring_at(ctypes.addressof(buf) + 4))
                idx += 1
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(hdevs)
        return paths

    def _open(self):
        cands = [p for p in self._candidate_paths()
                 if "VID_048D" in p.upper() and "PID_CE00" in p.upper()]
        # LED controller is interface MI_01 on this model; try it first.
        cands.sort(key=lambda p: (0 if "MI_01" in p.upper() else 1, p))
        for path in cands:
            h = self._k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x80, None)
            if h and h != -1:
                self._handle = ctypes.c_void_p(h)
                self.path = path
                return
        self.path = None

    @property
    def ready(self):
        return self._handle is not None

    def _send(self, packet8):
        """Send one 8-byte control packet as a 9-byte feature report."""
        if not self.ready:
            raise RuntimeError("Klavye denetleyicisi (048D:CE00) bulunamadı")
        buf = (ctypes.c_ubyte * 9)(0, *packet8)
        ok = self._hid.HidD_SetFeature(self._handle, buf, 9)
        if not ok:
            err = ctypes.get_last_error()
            raise RuntimeError(f"Klavye paketi gönderilemedi (hata {err})")

    def write_on(self):
        self._send([0x1A, 0x00, 0x01, 0x04, 0x00, 0x00, 0x00, 0x01])

    def write_zone(self, zone, color, brightness):
        """Zones write_state for one zone (hardware has one brightness byte:
        the brightness of the zone being written, like the Linux driver)."""
        r, g, b = (max(0, min(50, int(c))) for c in color)
        self._send([0x14, 0x00, zone + 1, r, g, b, 0x00, 0x00])
        self._send([0x08, 0x02, 0x01, 0x03, max(0, min(50, int(brightness))), 0x08, 0x00, 0x00])

    def write_off(self):
        for pkt in ([0x09, 0x02, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
                    [0x12, 0x00, 0x03, 0x00, 0x00, 0x00, 0x00, 0x00],
                    [0x08, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
                    [0x08, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
                    [0x1A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01]):
            self._send(pkt)

    def close(self):
        if self._handle:
            self._k32.CloseHandle(self._handle)
            self._handle = None


class _FanError(RuntimeError):
    pass


class FanHelper:
    """Bridge to fan_helper.ps1 (ACPI WMI EC access), same JSON protocol
    as the Linux abra-control-fan helper. Uses a single persistent
    `-Serve` helper process so readings are fast and no console window
    ever flashes."""

    _lock = threading.Lock()
    _proc = None
    _lines = None
    _reader = None

    @classmethod
    def _start(cls):
        if not FAN_HELPER.exists():
            raise RuntimeError("Fan bileşeni bulunamadı (fan_helper.ps1 yok)")
        ps = shutil.which("powershell") or r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        proc = subprocess.Popen(
            [ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-File", str(FAN_HELPER), "-Serve"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW)
        lines = queue.Queue()

        def reader(p=proc, q=lines):
            try:
                for line in p.stdout:
                    q.put(line)
            except Exception:
                pass
            q.put(None)

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        cls._proc, cls._lines, cls._reader = proc, lines, t

    @classmethod
    def _stop(cls):
        p = cls._proc
        cls._proc, cls._lines, cls._reader = None, None, None
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass

    @classmethod
    def close(cls):
        with cls._lock:
            cls._stop()

    @classmethod
    def request(cls, req: dict) -> dict:
        with cls._lock:
            last_err = None
            for attempt in (0, 1):
                try:
                    if cls._proc is None or cls._proc.poll() is not None:
                        cls._start()
                    cls._proc.stdin.write(json.dumps(req) + "\n")
                    cls._proc.stdin.flush()
                    deadline = time.monotonic() + 15
                    while True:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("Fan denetleyicisi yanıt vermedi")
                        try:
                            line = cls._lines.get(timeout=remaining)
                        except queue.Empty:
                            raise TimeoutError("Fan denetleyicisi yanıt vermedi")
                        if line is None:
                            raise RuntimeError("Fan denetleyicisi kapandı")
                        line = line.strip().lstrip("\ufeff")
                        if not line:
                            continue
                        if not line.startswith("{"):
                            continue
                        resp = json.loads(line)
                        if not resp.get("ok"):
                            raise _FanError(resp.get("error", "Fan işlemi başarısız oldu"))
                        return resp
                except _FanError:
                    raise
                except Exception as exc:
                    last_err = exc
                    cls._stop()
                    if attempt == 0:
                        continue
            raise RuntimeError(str(last_err) if last_err else "Fan denetleyicisi yanıt vermedi")

    def get_mode(self):
        return self.request({"op": "status"})["mode"]

    def set_mode(self, mode_int):
        names = {v: k for k, v in FAN_MODES.items()}
        if mode_int not in names:
            raise ValueError("Geçersiz fan modu")
        resp = self.request({"op": "mode", "mode": names[mode_int]})
        if resp["mode"] != mode_int:
            raise RuntimeError("EC fan modu değişikliğini doğrulamadı")

    def set_fixed_level(self, level):
        if not 1 <= level <= 3:
            raise ValueError("Sabit fan seviyesi L1–L3 arasında olmalı")
        resp = self.request({"op": "level", "level": int(level)})
        if resp.get("mode") != 0x80 + level:
            raise RuntimeError("EC sabit fan seviyesini doğrulamadı")

    @staticmethod
    def gpu_temperature():
        exe = shutil.which("nvidia-smi")
        if not exe:
            return None
        try:
            out = subprocess.run([exe, "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            return int(out.stdout.strip().splitlines()[0])
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Settings (same schema/defaults as the Linux app)
# ---------------------------------------------------------------------------
def load_settings():
    s = {
        "version": 1, "auto_start": False, "selected_zone": 0,
        "selected_rgb": [10, 38, 50],
        "zone_colors": [[50, 50, 50] for _ in range(4)],
        "zone_brightness": [50, 50, 50, 50],
        "effect": 0, "speed": 5, "animation_running": False,
        "fan_mode": 0x00, "fan_manual_level": 3,
        "restore_fan_on_exit": True, "active_page": "keyboard",
    }
    loaded = SETTINGS_PATH.exists()
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            s.update(saved)
    except (OSError, ValueError, TypeError):
        loaded = False

    def num(v, d, lo, hi):
        try:
            return max(lo, min(hi, int(v)))
        except (TypeError, ValueError):
            return d

    s["auto_start"] = bool(s.get("auto_start"))
    s["selected_zone"] = num(s.get("selected_zone"), 0, 0, 4)
    rgb = s.get("selected_rgb") if isinstance(s.get("selected_rgb"), list) else [10, 38, 50]
    s["selected_rgb"] = [num(v, 0, 0, 50) for v in rgb[:3]]
    if len(s["selected_rgb"]) != 3:
        s["selected_rgb"] = [10, 38, 50]
    colors = []
    if isinstance(s.get("zone_colors"), list):
        for c in s["zone_colors"][:4]:
            if isinstance(c, list) and len(c) == 3:
                colors.append([num(v, 0, 0, 50) for v in c])
    while len(colors) < 4:
        colors.append([50, 50, 50])
    s["zone_colors"] = colors[:4]
    br = s.get("zone_brightness") if isinstance(s.get("zone_brightness"), list) else []
    s["zone_brightness"] = [num(br[i], 50, 0, 50) if i < len(br) else 50 for i in range(4)]
    s["effect"] = num(s.get("effect"), 0, 0, 3)
    s["speed"] = num(s.get("speed"), 5, 1, 10)
    s["animation_running"] = bool(s.get("animation_running"))
    try:
        fm = int(s.get("fan_mode", 0))
    except (TypeError, ValueError):
        fm = 0
    s["fan_mode"] = fm if fm in (0x00, 0x10, 0x40, 0x81, 0x82, 0x83) else 0x00
    s["fan_manual_level"] = num(s.get("fan_manual_level"), 3, 1, 3)
    s["restore_fan_on_exit"] = bool(s.get("restore_fan_on_exit", True))
    s["active_page"] = s.get("active_page") if s.get("active_page") in ("keyboard", "fans") else "keyboard"
    s["version"] = 1
    return s, loaded


# ---------------------------------------------------------------------------
# GUI widgets
# ---------------------------------------------------------------------------
class ModeCard(ctk.CTkFrame):
    """Selectable Apple-style tile used for fan profiles."""

    def __init__(self, master, title, subtitle, icon_name, icon_color, icon_bg, command):
        super().__init__(master, corner_radius=20, fg_color=CARD_BG, border_width=1,
                         border_color=BORDER, height=128)
        self._command = command
        self.grid_propagate(False)
        self.grid_columnconfigure(1, weight=1)
        wrap = ctk.CTkFrame(self, width=42, height=42, corner_radius=13, fg_color=icon_bg)
        wrap.grid(row=0, column=0, sticky="w", padx=(16, 10), pady=(16, 2))
        wrap.grid_propagate(False)
        ctk.CTkLabel(wrap, text="", image=icon(icon_name, icon_color, 22)).place(relx=0.5, rely=0.5, anchor="center")
        self.check_label = ctk.CTkLabel(self, text="", image=icon("check", CARD_BG, 16), width=16, height=16)
        self.check_label.grid(row=0, column=2, sticky="ne", padx=(0, 14), pady=(18, 0))
        ctk.CTkLabel(self, text=title, font=font(15, "bold"), text_color=TEXT, anchor="w").grid(
            row=1, column=0, columnspan=3, sticky="sw", padx=16, pady=(2, 0))
        ctk.CTkLabel(self, text=subtitle, font=font(11), text_color=TEXT_2, anchor="w").grid(
            row=2, column=0, columnspan=3, sticky="sw", padx=16, pady=(0, 14))
        self._bind_tree(self)
        self.set_selected(False)

    def _bind_tree(self, w):
        w.bind("<Button-1>", self._clicked)
        for child in w.winfo_children():
            self._bind_tree(child)

    def _clicked(self, _e=None):
        self._command()

    def set_selected(self, selected):
        if selected:
            self.configure(fg_color="#15233B", border_color=ACCENT, border_width=2)
            self.check_label.configure(image=icon("check", ACCENT, 16))
        else:
            self.configure(fg_color=CARD_BG, border_color=BORDER, border_width=1)
            self.check_label.configure(image=icon("check", CARD_BG, 16))


def _set_app_user_model_id():
    """Windows 10/11: without an explicit AppUserModelID the taskbar button
    uses pythonw.exe's icon instead of the window icon (live CPU temp)."""
    try:
        shell32 = ctypes.windll.shell32
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [ctypes.c_wchar_p]
        shell32.SetCurrentProcessExplicitAppUserModelID("Monster.AbraKontrol")
    except Exception:
        pass


class AbraControlWin(ctk.CTk):
    def __init__(self):
        _set_app_user_model_id()
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=BG)
        # Stop CustomTkinter's delayed (200 ms) default "C" titlebar icon,
        # which would otherwise overwrite our live CPU-temperature icon.
        self._iconbitmap_method_called = True
        self.title("Abra Kontrol")
        win_w, win_h = 980, 690
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, (sw - win_w) // 2)
        y = max(0, (sh - win_h) // 2 - 12)
        self.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.resizable(False, False)

        self.kb = KeyboardHid()
        self.fan = FanHelper()
        self.settings, self._settings_loaded = load_settings()
        self._closing = False
        self._queue = queue.Queue()
        self._stop = threading.Event()
        self._anim_after = None
        self._anim_start = 0.0
        self._anim_last = 0.0
        self._bright_after = None
        self._fan_pending = None
        self._fan_pending_since = 0.0
        self._last_cpu_temp = None
        self._icon_temp = "__unset__"
        self._icon_photo = None
        self._icon_updates = 0
        self._fonts = {}
        self._active_page = self.settings["active_page"]
        self.saved_colors = [tuple(c) for c in self.settings["zone_colors"]]

        self.zone_var = tk.IntVar(value=int(self.settings["selected_zone"]))
        self.zone_seg_var = tk.StringVar(value=ZONE_LABELS[int(self.settings["selected_zone"])])
        self.rgb_vars = [tk.DoubleVar(value=float(self.settings["selected_rgb"][i])) for i in range(3)]
        self.brightness_var = tk.DoubleVar(value=float(self.settings["zone_brightness"][0]))
        self.speed_var = tk.DoubleVar(value=float(self.settings["speed"]))
        self.effect_var = tk.StringVar(value=EFFECTS[int(self.settings["effect"])])
        self.fan_mode_var = tk.IntVar(value=-1)
        self.fan_level_var = tk.IntVar(value=int(self.settings["fan_manual_level"]))
        self.fan_level_seg_var = tk.StringVar(value=f"L{int(self.settings['fan_manual_level'])}")
        self.autostart_var = tk.BooleanVar(value=bool(self.settings["auto_start"]))
        self.restore_var = tk.BooleanVar(value=bool(self.settings["restore_fan_on_exit"]))

        self._build_ui()
        self._apply_window_chrome()
        self._apply_temp_icon(None, force=True)
        self._update_badge()
        self._sync_zone_ui()
        self._sync_brightness_ui()
        self._draw_preview()
        self._sync_fan_cards()
        self._sync_level_seg()
        self._show_page(self._active_page, save=False)
        self._ensure_autostart_registry()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(150, self._poll_queue)
        self._fan_thread = threading.Thread(target=self._fan_poll_loop, daemon=True)
        self._fan_thread.start()
        self.after(400, self._initial_restore)
        self.after(1000, self._icon_tick)
        if "--start-minimized" in sys.argv[1:]:
            self.after(700, self._start_minimized)

    # ------------------------------------------------------------------ UI
    def _card(self, parent):
        return ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=22, border_width=1, border_color=BORDER)

    def _card_header(self, card, icon_name, icon_color, title):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(16, 10))
        ctk.CTkLabel(row, text="", image=icon(icon_name, icon_color, 18), width=20, height=20).pack(side="left")
        ctk.CTkLabel(row, text=title, font=font(14, "bold"), text_color=TEXT, anchor="w").pack(side="left", padx=(8, 0))
        return row

    def _build_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self._build_sidebar()

        self.main = ctk.CTkFrame(self, fg_color="transparent")
        self.main.grid(row=0, column=1, sticky="nsew", padx=(16, 18), pady=18)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

        # header ---------------------------------------------------------
        header = ctk.CTkFrame(self.main, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew")
        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", anchor="w")
        self.page_title = ctk.CTkLabel(left, text="Klavye", font=font(30, "bold"), text_color=TEXT, anchor="w")
        self.page_title.pack(anchor="w")
        self.page_subtitle = ctk.CTkLabel(left, text="", font=font(13), text_color=TEXT_2, anchor="w")
        self.page_subtitle.pack(anchor="w")

        self.temp_chip = ctk.CTkFrame(header, fg_color=CARD_BG, corner_radius=17, border_width=1, border_color=BORDER)
        self.temp_chip.pack(side="right", anchor="center")
        ctk.CTkLabel(self.temp_chip, text="", image=icon("thermometer", ORANGE, 16), width=18, height=18).pack(
            side="left", padx=(12, 6), pady=8)
        self.header_temp_label = ctk.CTkLabel(self.temp_chip, text="CPU —", font=font(12, "bold"), text_color=TEXT)
        self.header_temp_label.pack(side="left", padx=(0, 14), pady=8)

        # pages ----------------------------------------------------------
        self.content = ctk.CTkFrame(self.main, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew", pady=(14, 6))
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        self._build_keyboard_page()
        self._build_fan_page()

        # footer ---------------------------------------------------------
        footer = ctk.CTkFrame(self.main, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", pady=(2, 0))
        self.status_dot = ctk.CTkLabel(footer, text="●", font=font(10), text_color=ACCENT, width=14)
        self.status_dot.pack(side="left")
        self.status = ctk.CTkLabel(footer, text="Hazır", font=font(12), text_color=TEXT_2, anchor="w")
        self.status.pack(side="left")
        ctk.CTkLabel(footer, text="Abra Kontrol 2.0", font=font(11), text_color=TEXT_3).pack(side="right")

    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, width=196, corner_radius=26, fg_color=SIDEBAR_BG,
                          border_width=1, border_color=BORDER)
        sb.grid(row=0, column=0, sticky="nsw", padx=(18, 0), pady=18)
        sb.grid_propagate(False)
        sb.grid_columnconfigure(0, weight=1)
        sb.grid_rowconfigure(4, weight=1)

        brand = ctk.CTkFrame(sb, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=16, pady=(20, 4))
        logo_img = make_logo_image(256)
        self._logo = ctk.CTkImage(light_image=logo_img, dark_image=logo_img, size=(44, 44))
        ctk.CTkLabel(brand, text="", image=self._logo, width=44, height=44).pack(side="left")
        bt = ctk.CTkFrame(brand, fg_color="transparent")
        bt.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(bt, text="Abra", font=font(19, "bold"), text_color=TEXT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(bt, text="Kontrol", font=font(12), text_color=TEXT_2, anchor="w").pack(anchor="w")

        ctk.CTkLabel(sb, text="MENÜ", font=font(10, "bold"), text_color=TEXT_3, anchor="w").grid(
            row=1, column=0, sticky="ew", padx=24, pady=(22, 6))
        self.nav_kb = self._nav_button(sb, "keyboard", "Klavye", lambda: self._show_page("keyboard"))
        self.nav_kb.grid(row=2, column=0, sticky="ew", padx=12, pady=3)
        self.nav_fan = self._nav_button(sb, "fan", "Fanlar", lambda: self._show_page("fans"))
        self.nav_fan.grid(row=3, column=0, sticky="ew", padx=12, pady=3)

        dev = ctk.CTkFrame(sb, fg_color="#0B0E15", corner_radius=16, border_width=1, border_color="#1D2331")
        dev.grid(row=5, column=0, sticky="ew", padx=12, pady=(8, 6))
        self.badge_dot = ctk.CTkLabel(dev, text="●", font=font(11), text_color=GREEN, width=14)
        self.badge_dot.grid(row=0, column=0, padx=(12, 2), pady=(12, 0), sticky="w")
        self.badge = ctk.CTkLabel(dev, text="Donanım hazır", font=font(12, "bold"), text_color=TEXT, anchor="w")
        self.badge.grid(row=0, column=1, sticky="w", padx=(0, 8), pady=(12, 0))
        ctk.CTkLabel(dev, text="ITE 8291 · 048D:CE00", font=font(10), text_color=TEXT_3, anchor="w").grid(
            row=1, column=0, columnspan=2, sticky="w", padx=(12, 8), pady=(2, 12))

        self.quit_btn = ctk.CTkButton(sb, text="Uygulamadan çık", height=36, corner_radius=12, font=font(12),
                                      image=icon("power", TEXT_3, 16), compound="left",
                                      fg_color="transparent", hover_color="#1A2030",
                                      text_color=TEXT_3, command=self.exit_app)
        self.quit_btn.grid(row=6, column=0, sticky="ew", padx=12, pady=(2, 14))

    def _nav_button(self, parent, icon_name, label, command):
        return ctk.CTkButton(parent, text=label, height=42, corner_radius=13, anchor="w",
                             border_spacing=12, font=font(13, "bold"), image=icon(icon_name, TEXT_2, 18),
                             compound="left", fg_color="transparent", hover_color="#1A2030",
                             text_color=TEXT_2, command=command)

    def _build_keyboard_page(self):
        p = ctk.CTkFrame(self.content, fg_color="transparent")
        p.grid(row=0, column=0, sticky="nsew")
        self.kb_page = p
        p.grid_columnconfigure(0, weight=1)
        p.grid_columnconfigure(1, weight=0, minsize=262)
        p.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(p, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        left.grid_columnconfigure(0, weight=1)
        right = ctk.CTkFrame(p, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)

        # --- zone card
        c1 = self._card(left)
        c1.grid(row=0, column=0, sticky="ew")
        self._card_header(c1, "grid", ACCENT, "Uygulama alanı")
        self.zone_seg = ctk.CTkSegmentedButton(
            c1, values=ZONE_LABELS, variable=self.zone_seg_var, command=self._on_zone_seg,
            height=40, corner_radius=13, border_width=2, fg_color=SEG_BG,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=SEG_BG, unselected_hover_color="#161C28",
            text_color="#FFFFFF", font=font(12, "bold"))
        self.zone_seg.pack(fill="x", padx=18, pady=(0, 18))

        # --- color card
        c2 = self._card(left)
        c2.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        hdr = ctk.CTkFrame(c2, fg_color="transparent")
        hdr.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(hdr, text="", image=icon("color", ORANGE, 18), width=20, height=20).pack(side="left")
        ctk.CTkLabel(hdr, text="Renk", font=font(14, "bold"), text_color=TEXT).pack(side="left", padx=(8, 0))
        self.swatch = ctk.CTkFrame(hdr, width=44, height=44, corner_radius=14, fg_color="#FF9900",
                                   border_width=1, border_color="#3D465C")
        self.swatch.pack(side="right")
        self.swatch.pack_propagate(False)
        self.hex_label = ctk.CTkLabel(hdr, text="#FF9900", font=font(12, "bold"), text_color=TEXT_2)
        self.hex_label.pack(side="right", padx=(0, 10))

        chans = ctk.CTkFrame(c2, fg_color="transparent")
        chans.pack(fill="x", padx=18, pady=(2, 4))
        chans.grid_columnconfigure(1, weight=1)
        names = ["Kırmızı", "Yeşil", "Mavi"]
        colors = [RED, GREEN, ACCENT]
        self.channel_value_labels = []
        for i in range(3):
            ctk.CTkLabel(chans, text=names[i], font=font(13), text_color=TEXT_2, anchor="w", width=64).grid(
                row=i, column=0, sticky="w", pady=6)
            sl = ctk.CTkSlider(chans, from_=0, to=50, number_of_steps=50, variable=self.rgb_vars[i],
                               command=lambda v, i=i: self._on_rgb_slider(i, v),
                               height=18, corner_radius=9, button_corner_radius=10, button_length=20,
                               fg_color="#262D3D", progress_color=colors[i],
                               button_color="#FFFFFF", button_hover_color="#E6ECF7")
            sl.grid(row=i, column=1, sticky="ew", padx=(4, 10), pady=6)
            val = ctk.CTkLabel(chans, text="0", font=font(13, "bold"), text_color=TEXT, width=34, anchor="e")
            val.grid(row=i, column=2, sticky="e", pady=6)
            self.channel_value_labels.append(val)

        btns = ctk.CTkFrame(c2, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=(10, 18))
        btns.grid_columnconfigure(0, weight=1)
        btns.grid_columnconfigure(1, weight=1)
        self.apply_btn = ctk.CTkButton(btns, text="Rengi uygula", height=42, corner_radius=13,
                                       font=font(13, "bold"), image=icon("check", "#FFFFFF", 17),
                                       compound="left", fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                       text_color="#FFFFFF", command=self.apply_static_color)
        self.apply_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.off_btn = ctk.CTkButton(btns, text="Klavye kapat", height=42, corner_radius=13,
                                     font=font(13, "bold"), image=icon("power", TEXT, 16),
                                     compound="left", fg_color="#1C2230", hover_color="#263046",
                                     text_color=TEXT, command=self.turn_off_keyboard)
        self.off_btn.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.anim_button = ctk.CTkButton(btns, text="Animasyonu başlat", height=42, corner_radius=13,
                                         font=font(13, "bold"), image=icon("play", ACCENT_TEXT, 15),
                                         compound="left", fg_color="#15243D", hover_color="#1D3153",
                                         text_color=ACCENT_TEXT, command=self.toggle_animation)
        self.anim_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        left.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(left, text="Not: Bölge parlaklığı donanımda tek değerdir; yazılan bölgenin parlaklığı kullanılır.",
                     font=font(11), text_color=TEXT_3, anchor="w", justify="left", wraplength=430).grid(
            row=2, column=0, sticky="sw", pady=(8, 0))

        # --- brightness card (right)
        c3 = self._card(right)
        c3.grid(row=0, column=0, sticky="ew")
        hdr = self._card_header(c3, "sun", YELLOW, "Parlaklık")
        self.brightness_label = ctk.CTkLabel(hdr, text="50 / 50", font=font(14, "bold"), text_color=TEXT)
        self.brightness_label.pack(side="right")
        self.brightness_slider = ctk.CTkSlider(c3, from_=0, to=50, number_of_steps=50,
                                               variable=self.brightness_var,
                                               command=lambda v: self._on_brightness_slider(v),
                                               height=18, corner_radius=9, button_corner_radius=10,
                                               button_length=20, fg_color="#262D3D", progress_color=ACCENT,
                                               button_color="#FFFFFF", button_hover_color="#E6ECF7")
        self.brightness_slider.pack(fill="x", padx=18, pady=(0, 18))

        # --- effect card
        c4 = self._card(right)
        c4.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        self._card_header(c4, "sparkles", PURPLE, "Efekt")
        self.effect_menu = ctk.CTkOptionMenu(
            c4, values=EFFECTS, variable=self.effect_var, command=self._on_effect_selected,
            height=40, corner_radius=12, fg_color="#0C0F16", button_color="#1C2333",
            button_hover_color="#263049", text_color=TEXT, font=font(12),
            dropdown_fg_color="#151A24", dropdown_hover_color="#212A3D",
            dropdown_text_color=TEXT, dropdown_font=font(12), anchor="w")
        self.effect_menu.pack(fill="x", padx=18, pady=(0, 12))
        srow = ctk.CTkFrame(c4, fg_color="transparent")
        srow.pack(fill="x", padx=18, pady=(0, 2))
        ctk.CTkLabel(srow, text="Hız", font=font(12), text_color=TEXT_2).pack(side="left")
        self.speed_label = ctk.CTkLabel(srow, text=f"{int(round(self.speed_var.get()))} / 10",
                                        font=font(12, "bold"), text_color=TEXT)
        self.speed_label.pack(side="right")
        self.speed_slider = ctk.CTkSlider(c4, from_=1, to=10, number_of_steps=9, variable=self.speed_var,
                                          command=lambda v: self._on_speed_slider(v),
                                          height=18, corner_radius=9, button_corner_radius=10,
                                          button_length=20, fg_color="#262D3D", progress_color=PURPLE,
                                          button_color="#FFFFFF", button_hover_color="#E6ECF7")
        self.speed_slider.pack(fill="x", padx=18, pady=(0, 18))

        # --- options card
        c5 = self._card(right)
        c5.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        self._card_header(c5, "sliders", ACCENT, "Seçenekler")
        sw_kw = dict(font=font(12), text_color=TEXT, progress_color=ACCENT, fg_color="#2A3142",
                     button_color="#FFFFFF", button_hover_color="#EEF2FA",
                     switch_width=42, switch_height=24, width=226, height=26)
        self.autostart_switch = ctk.CTkSwitch(c5, text="Sistem ile başlat", variable=self.autostart_var,
                                              onvalue=True, offvalue=False,
                                              command=self._on_autostart_toggled, **sw_kw)
        self.autostart_switch.pack(fill="x", padx=18, pady=(0, 10))
        self.restore_switch = ctk.CTkSwitch(c5, text="Çıkışta fanı Otomatik yap", variable=self.restore_var,
                                            onvalue=True, offvalue=False,
                                            command=self._on_restore_toggled, **sw_kw)
        self.restore_switch.pack(fill="x", padx=18, pady=(0, 16))

    def _build_fan_page(self):
        p = ctk.CTkFrame(self.content, fg_color="transparent")
        p.grid(row=0, column=0, sticky="nsew")
        self.fan_page = p
        p.grid_columnconfigure(0, weight=1)

        modes = ctk.CTkFrame(p, fg_color="transparent")
        modes.grid(row=0, column=0, sticky="ew")
        for i in range(3):
            modes.grid_columnconfigure(i, weight=1, uniform="mode")
        specs = [
            (0x00, "Otomatik", "Sıcaklığa göre akıllı", "leaf", GREEN, "#12261C"),
            (0x10, "Turbo", "Dengeli yüksek soğutma", "gauge", ORANGE, "#2A2113"),
            (0x40, "Boost", "Maksimum fan gücü", "bolt", PINK, "#2B1620"),
        ]
        self.mode_cards = {}
        for i, (value, title, subtitle, ic, ic_color, ic_bg) in enumerate(specs):
            card = ModeCard(modes, title, subtitle, ic, ic_color, ic_bg,
                            lambda v=value: self._on_mode_card(v))
            card.grid(row=0, column=i, sticky="ew", padx=(0, 12) if i < 2 else 0)
            self.mode_cards[value] = card

        row1 = ctk.CTkFrame(p, fg_color="transparent")
        row1.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        p.grid_rowconfigure(1, weight=1)
        row1.grid_columnconfigure(0, weight=1, uniform="fancol")
        row1.grid_columnconfigure(1, weight=1, uniform="fancol")
        row1.grid_rowconfigure(0, weight=1)

        # --- fixed level card
        lc = self._card(row1)
        lc.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        hdr = self._card_header(lc, "gauge", ORANGE, "Sabit fan seviyesi")
        self.fan_level_label = ctk.CTkLabel(hdr, text="L1", font=font(20, "bold"), text_color=ORANGE)
        self.fan_level_label.pack(side="right")
        ctk.CTkLabel(lc, text="L1 – L3 arasında sabit hız", font=font(12), text_color=TEXT_2, anchor="w").pack(
            fill="x", padx=18, pady=(0, 8))
        self.fan_level_seg = ctk.CTkSegmentedButton(
            lc, values=LEVEL_LABELS, variable=self.fan_level_seg_var, command=self._on_level_seg,
            height=40, corner_radius=13, border_width=2, fg_color=SEG_BG,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
            unselected_color=SEG_BG, unselected_hover_color="#161C28",
            text_color="#FFFFFF", font=font(13, "bold"))
        self.fan_level_seg.pack(fill="x", padx=18, pady=(0, 12))
        self.fan_apply_btn = ctk.CTkButton(lc, text="Sabit seviyeyi uygula", height=42, corner_radius=13,
                                           font=font(13, "bold"), image=icon("gauge", TEXT, 16),
                                           compound="left", fg_color="#1C2230", hover_color="#263046",
                                           text_color=TEXT, command=self.apply_manual_fan_level)
        self.fan_apply_btn.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkLabel(lc, text="İpucu: Otomatik mod fan hızını sıcaklığa göre kendisi ayarlar.",
                     font=font(11), text_color=TEXT_3, anchor="w", wraplength=270, justify="left").pack(
            fill="x", padx=18, pady=(0, 14))

        # --- status card
        sc = self._card(row1)
        sc.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        hdr = self._card_header(sc, "thermometer", ORANGE, "Anlık durum")
        self.fan_mode_label = ctk.CTkLabel(hdr, text="EC: —", font=font(11, "bold"), text_color=ACCENT_TEXT,
                                           fg_color="#0C0F16", corner_radius=11, height=26, width=126)
        self.fan_mode_label.pack(side="right")

        tiles = ctk.CTkFrame(sc, fg_color="transparent")
        tiles.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        for i in range(2):
            tiles.grid_columnconfigure(i, weight=1, uniform="tile")
            tiles.grid_rowconfigure(i, weight=1, uniform="tilerow")

        def make_tile(r, c, caption, unit):
            t = ctk.CTkFrame(tiles, fg_color=TILE_BG, corner_radius=16)
            t.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(t, text=caption, font=font(10, "bold"), text_color=TEXT_3, anchor="w").pack(
                fill="x", padx=14, pady=(12, 0))
            vrow = ctk.CTkFrame(t, fg_color="transparent")
            vrow.pack(fill="x", padx=14, pady=(0, 10))
            value = ctk.CTkLabel(vrow, text="—", font=font(26, "bold"), text_color=TEXT, anchor="w")
            value.pack(side="left")
            ctk.CTkLabel(vrow, text=unit, font=font(12), text_color=TEXT_2).pack(side="left", padx=(3, 0), pady=(8, 0))
            return value

        self.cpu_temp_value = make_tile(0, 0, "CPU SICAKLIK", "°C")
        self.gpu_temp_value = make_tile(0, 1, "GPU SICAKLIK", "°C")
        self.cpu_fan_value = make_tile(1, 0, "CPU FANI", "%")
        self.gpu_fan_value = make_tile(1, 1, "GPU FANI", "%")

        ctk.CTkLabel(p, text="Fan ayarları EC'ye anında yazılır; son seçiminiz açılışta otomatik uygulanır.",
                     font=font(11), text_color=TEXT_3, anchor="w").grid(row=2, column=0, sticky="w", pady=(8, 0))

    # ------------------------------------------------------------ window
    def _apply_window_chrome(self):
        """Dark native title bar (Windows 10 2004+ / Windows 11)."""
        try:
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
        except Exception:
            pass

    def _update_badge(self):
        if self.kb.ready:
            self.badge.configure(text="Donanım hazır")
            self.badge_dot.configure(text_color=GREEN)
        else:
            self.badge.configure(text="Klavye yok")
            self.badge_dot.configure(text_color=RED)

    def set_status(self, msg):
        is_error = any(token in msg.lower() for token in ("olmadı", "hata", "erişilemiyor", "başarısız", "hayır"))
        try:
            self.status.configure(text=msg)
            self.status_dot.configure(text_color=RED if is_error else GREEN)
        except Exception:
            pass

    def _show_page(self, page, save=True):
        if page not in ("keyboard", "fans"):
            page = "keyboard"
        self._active_page = page
        if page == "fans":
            self.fan_page.lift()
            self.page_title.configure(text="Fanlar")
            self.page_subtitle.configure(text="Fan profilini seç, sıcaklıkları ve hızları canlı izle.")
        else:
            self.kb_page.lift()
            self.page_title.configure(text="Klavye")
            self.page_subtitle.configure(text="Renkleri, parlaklığı ve efektleri kişiselleştir.")
        # nav button states
        for btn, name, active in ((self.nav_kb, "keyboard", page == "keyboard"),
                                  (self.nav_fan, "fan", page == "fans")):
            if active:
                btn.configure(fg_color="#16233B", hover_color="#1C2C49", text_color="#FFFFFF",
                              image=icon(name, "#FFFFFF", 18))
            else:
                btn.configure(fg_color="transparent", hover_color="#1A2030", text_color=TEXT_2,
                              image=icon(name, TEXT_2, 18))
        if save:
            self.settings["active_page"] = page
            self._save_settings()

    # ---------------------------------------------------------- settings
    def current_zone_label(self):
        return ZONE_LABELS[max(0, min(4, int(self.zone_var.get())))]

    def selected_zones(self):
        z = int(self.zone_var.get())
        return list(range(4)) if z == 0 else [z - 1]

    def _save_settings(self):
        self.settings["selected_zone"] = int(self.zone_var.get())
        self.settings["selected_rgb"] = [int(round(v.get())) for v in self.rgb_vars]
        self.settings["effect"] = EFFECTS.index(self.effect_var.get()) if self.effect_var.get() in EFFECTS else 0
        self.settings["speed"] = int(round(self.speed_var.get()))
        self.settings["restore_fan_on_exit"] = bool(self.restore_var.get())
        self.settings["fan_manual_level"] = int(round(self.fan_level_var.get()))
        try:
            SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_PATH.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    # ---------------------------------------------------------- keyboard
    def _sync_zone_ui(self):
        label = self.current_zone_label()
        try:
            self.zone_seg.set(label)
        except Exception:
            pass

    def _sync_brightness_ui(self):
        zones = self.selected_zones()
        idx = 0 if int(self.zone_var.get()) == 0 else zones[0]
        val = float(self.settings["zone_brightness"][idx])
        self.brightness_var.set(val)
        try:
            self.brightness_label.configure(text=f"{int(round(val))} / 50")
        except Exception:
            pass

    def _draw_preview(self):
        r, g, b = (max(0.0, min(1.0, v.get() / 50.0)) for v in self.rgb_vars)
        color = "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))
        try:
            self.swatch.configure(fg_color=color)
            self.hex_label.configure(text=color)
            for lbl, var in zip(self.channel_value_labels, self.rgb_vars):
                lbl.configure(text=str(int(round(var.get()))))
        except Exception:
            pass

    def _on_zone_seg(self, value):
        try:
            idx = ZONE_LABELS.index(value)
        except ValueError:
            return
        self.zone_var.set(idx)
        self._on_zone_changed()

    def _on_zone_changed(self):
        self._sync_brightness_ui()
        rgb = self.settings["selected_rgb"]
        for i, v in enumerate(rgb):
            self.rgb_vars[i].set(float(v))
        self._draw_preview()
        self._save_settings()
        self.set_status("Tüm klavye seçildi." if int(self.zone_var.get()) == 0
                        else f"Bölge {int(self.zone_var.get())} seçildi.")

    def _on_rgb_slider(self, idx, value):
        self.rgb_vars[idx].set(round(value))
        self._on_rgb_changed(idx)

    def _on_rgb_changed(self, _idx):
        self.settings["selected_rgb"] = [int(round(v.get())) for v in self.rgb_vars]
        self._draw_preview()
        self._save_settings()

    def _on_brightness_slider(self, value):
        self.brightness_var.set(round(value))
        self._on_brightness_changed()

    def _on_brightness_changed(self):
        val = int(round(self.brightness_var.get()))
        try:
            self.brightness_label.configure(text=f"{val} / 50")
        except Exception:
            pass
        for z in self.selected_zones():
            self.settings["zone_brightness"][z] = val
        self._save_settings()
        if self._bright_after:
            self.after_cancel(self._bright_after)
        self._bright_after = self.after(250, self._apply_brightness_now)

    def _apply_brightness_now(self):
        self._bright_after = None
        if not self.kb.ready:
            return
        try:
            self.kb.write_on()
            for z in self.selected_zones():
                self.kb.write_zone(z, self.saved_colors[z], self.settings["zone_brightness"][z])
        except Exception as exc:
            self.set_status(f"Parlaklık değiştirilemedi: {exc}")

    def _on_effect_selected(self, choice):
        self.settings["effect"] = EFFECTS.index(choice) if choice in EFFECTS else 0
        self._save_settings()

    def _on_speed_slider(self, value):
        self.speed_var.set(round(value))
        self._on_speed_changed()

    def _on_speed_changed(self):
        try:
            self.speed_label.configure(text=f"{int(round(self.speed_var.get()))} / 10")
        except Exception:
            pass
        self._save_settings()

    def load_keyboard_state(self):
        if not self.kb.ready or not self._settings_loaded:
            return
        try:
            self.kb.write_on()
            for z in range(4):
                self.kb.write_zone(z, self.saved_colors[z], self.settings["zone_brightness"][z])
            self._sync_brightness_ui()
        except Exception as exc:
            self.set_status(f"Klavye durumu uygulanamadı: {exc}")

    def apply_static_color(self):
        self.stop_animation(persist=True)
        if not self.kb.ready:
            self.set_status("Klavye sürücüsü hazır değil (048D:CE00 bulunamadı).")
            return
        color = tuple(int(round(v.get())) for v in self.rgb_vars)
        try:
            self.kb.write_on()
            for z in self.selected_zones():
                self.kb.write_zone(z, color, self.settings["zone_brightness"][z])
                self.saved_colors[z] = color
                self.settings["zone_colors"][z] = list(color)
            self._save_settings()
            self.set_status("Klavye rengi uygulandı.")
        except Exception as exc:
            self.set_status(f"Klavye rengi uygulanamadı: {exc}")

    def turn_off_keyboard(self):
        self.stop_animation(persist=True)
        if not self.kb.ready:
            self.set_status("Klavye sürücüsü hazır değil.")
            return
        try:
            for z in self.selected_zones():
                self.kb.write_zone(z, (0, 0, 0), self.settings["zone_brightness"][z])
                self.saved_colors[z] = (0, 0, 0)
                self.settings["zone_colors"][z] = [0, 0, 0]
            self._save_settings()
            self.set_status("Seçili klavye bölgesi kapatıldı.")
        except Exception as exc:
            self.set_status(f"Klavye kapatılamadı: {exc}")

    # ---------------------------------------------------------- animation
    def _update_anim_button(self, running):
        try:
            self.anim_button.configure(text="Animasyonu durdur" if running else "Animasyonu başlat",
                                       image=icon("stop" if running else "play", ACCENT_TEXT, 15))
        except Exception:
            pass

    def toggle_animation(self):
        if self._anim_after is not None:
            self.stop_animation(persist=True)
            self.set_status("Animasyon durduruldu.")
        else:
            self.start_animation()

    def start_animation(self):
        if not self.kb.ready:
            self.set_status("Klavye sürücüsü hazır değil.")
            return
        self.settings["animation_running"] = True
        self._save_settings()
        self._anim_start = time.monotonic()
        self._anim_last = 0.0
        self._update_anim_button(True)
        self._anim_after = self.after(60, self._animation_tick)
        self.set_status("Animasyon çalışıyor.")

    def stop_animation(self, persist=True):
        if self._anim_after is not None:
            self.after_cancel(self._anim_after)
            self._anim_after = None
        if persist:
            self.settings["animation_running"] = False
            self._save_settings()
        self._update_anim_button(False)

    def _animation_tick(self):
        self._anim_after = None
        if self._closing:
            return
        speed = self.speed_var.get()
        interval = 1.05 - (speed - 1) * 0.095
        now = time.monotonic()
        if now - self._anim_last >= interval:
            self._anim_last = now
            effect = EFFECTS.index(self.effect_var.get()) if self.effect_var.get() in EFFECTS else 0
            zones = self.selected_zones()
            base = tuple(int(round(v.get())) for v in self.rgb_vars)
            phase = (now - self._anim_start) * (0.15 + speed * 0.09)
            try:
                self.kb.write_on()
                for index, z in enumerate(zones):
                    if effect == 0:
                        color = base
                    elif effect == 1:
                        color = tuple(round(c * 50) for c in colorsys.hsv_to_rgb((phase / 6 + index / max(1, len(zones))) % 1.0, 1.0, 1.0))
                    elif effect == 2:
                        factor = 0.08 + 0.92 * (0.5 + 0.5 * math.sin(phase * 2))
                        color = tuple(round(c * factor) for c in base)
                    else:
                        offset = (index - int(phase * 2)) % max(1, len(zones))
                        factor = 1.0 if offset == 0 else 0.14
                        color = tuple(round(c * factor) for c in base)
                    self.kb.write_zone(z, color, self.settings["zone_brightness"][z])
                    # animation colors are transient; keep saved colors intact
            except Exception as exc:
                self.stop_animation(persist=True)
                self.set_status(f"Animasyon durdu: {exc}")
                return
        self._anim_after = self.after(60, self._animation_tick)

    # --------------------------------------------------------------- fan
    def _fan_poll_loop(self):
        next_t = time.monotonic()
        while not self._stop.is_set():
            try:
                status = self.fan.request({"op": "status"})
                gpu = self.fan.gpu_temperature()
                self._queue.put(("fan_status", (status, gpu, None)))
            except Exception as exc:
                self._queue.put(("fan_status", (None, None, str(exc))))
            next_t += 2.0
            delay = next_t - time.monotonic()
            if delay < 0.05:
                next_t = time.monotonic()
                delay = 0.05
            self._stop.wait(delay)

    def refresh_fan_status_now(self):
        threading.Thread(target=self._fan_once, daemon=True).start()

    def _fan_once(self):
        try:
            status = self.fan.request({"op": "status"})
            gpu = self.fan.gpu_temperature()
            self._queue.put(("fan_status", (status, gpu, None)))
        except Exception as exc:
            self._queue.put(("fan_status", (None, None, str(exc))))

    def _on_mode_card(self, mode_int):
        self.fan_mode_var.set(mode_int)
        self._sync_fan_cards()
        self.set_fan_mode(mode_int)

    def _sync_fan_cards(self):
        cur = int(self.fan_mode_var.get())
        for value, card in getattr(self, "mode_cards", {}).items():
            card.set_selected(value == cur)

    def _on_level_seg(self, value):
        try:
            lvl = int(value[1:])
        except (ValueError, IndexError):
            return
        self.fan_level_var.set(lvl)
        self._sync_level_seg()

    def _sync_level_seg(self):
        lvl = max(1, min(3, int(round(self.fan_level_var.get()))))
        try:
            self.fan_level_seg.set(f"L{lvl}")
            self.fan_level_label.configure(text=f"L{lvl}")
        except Exception:
            pass

    def _on_fan_level_changed(self):
        self._sync_level_seg()

    def set_fan_mode(self, mode_int):
        self._fan_pending = mode_int
        self._fan_pending_since = time.monotonic()
        self.settings["fan_mode"] = mode_int
        self._save_settings()
        self.set_status(f"Fan modu uygulanıyor: {MODE_NAMES.get(mode_int, mode_int)}…")
        threading.Thread(target=self._fan_set_mode, args=(mode_int,), daemon=True).start()

    def _fan_set_mode(self, mode_int):
        try:
            self.fan.set_mode(mode_int)
            self._queue.put(("fan_done", (f"Fan modu: {MODE_NAMES.get(mode_int, mode_int)}.", None)))
        except Exception as exc:
            self._queue.put(("fan_done", (None, f"Fan modu değiştirilemedi: {exc}")))

    def apply_manual_fan_level(self):
        level = int(round(self.fan_level_var.get()))
        self._fan_pending = 0x80 + level
        self._fan_pending_since = time.monotonic()
        self.fan_mode_var.set(-1)
        self._sync_fan_cards()
        self.settings["fan_mode"] = 0x80 + level
        self.settings["fan_manual_level"] = level
        self._save_settings()
        self.set_status(f"Sabit fan seviyesi L{level} uygulanıyor…")
        threading.Thread(target=self._fan_set_level, args=(level,), daemon=True).start()

    def _fan_set_level(self, level):
        try:
            self.fan.set_fixed_level(level)
            self._queue.put(("fan_done", (f"Sabit fan seviyesi L{level} uygulandı.", None)))
        except Exception as exc:
            try:
                self.fan.set_mode(0x00)
            except Exception:
                pass
            self._queue.put(("fan_done", (None, f"Sabit fan seviyesi uygulanamadı: {exc}")))

    def restore_saved_fan_mode(self):
        if not self._settings_loaded:
            return
        mode = int(self.settings["fan_mode"])
        try:
            if mode in FAN_MODES.values():
                self.fan.set_mode(mode)
            elif mode in (0x81, 0x82, 0x83):
                self.fan.set_fixed_level(mode - 0x80)
            else:
                return
            self._queue.put(("fan_done", ("Son ayarlar uygulandı.", None)))
        except Exception as exc:
            self._queue.put(("fan_done", (None, f"Kayıtlı fan ayarı uygulanamadı: {exc}")))

    def _initial_restore(self):
        self.load_keyboard_state()
        if self.settings.get("animation_running"):
            self.start_animation()
        threading.Thread(target=self.restore_saved_fan_mode, daemon=True).start()
        self.refresh_fan_status_now()

    # --------------------------------------------------------- queue/icons
    def _poll_queue(self):
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "fan_status":
                    self._apply_fan_status(payload)
                elif kind == "fan_done":
                    ok_msg, err_msg = payload
                    if err_msg:
                        self._fan_pending = None
                    self.set_status(err_msg or ok_msg or "")
                    self.refresh_fan_status_now()
                elif kind == "tray_show":
                    self.deiconify()
                    self.lift()
                    self.focus_force()
                elif kind == "tray_quit":
                    self.exit_app()
        except queue.Empty:
            pass
        if not self._closing:
            self.after(120, self._poll_queue)

    def _apply_fan_status(self, payload):
        status, gpu, err = payload
        if err or not status:
            try:
                self.fan_mode_label.configure(text="EC: yanıt yok", text_color=RED)
            except Exception:
                pass
            return
        mode = status["mode"]
        mode_name = MODE_NAMES.get(mode, f"Bilinmeyen (0x{mode:02x})")
        pending_visual = False
        if (self._fan_pending is not None and mode != self._fan_pending
                and time.monotonic() - self._fan_pending_since <= 15):
            # Stale read while our write is still landing: keep showing
            # the chosen mode instead of flashing the old one back.
            mode_name = MODE_NAMES.get(self._fan_pending, f"0x{self._fan_pending:02x}") + " …"
            pending_visual = True
        try:
            self.fan_mode_label.configure(
                text=f"EC: {mode_name}",
                text_color=(GREEN if pending_visual else ACCENT_TEXT))
        except Exception:
            pass
        cpu = status.get("cpu_temp")
        self.cpu_temp_value.configure(text=f"{cpu}" if cpu is not None else "—")
        self.gpu_temp_value.configure(text=f"{gpu}" if gpu is not None else "—")
        for label, raw in ((self.cpu_fan_value, status.get("cpu_fan_raw")),
                           (self.gpu_fan_value, status.get("gpu_fan_raw"))):
            if raw is not None and 0 <= raw <= 200:
                label.configure(text=f"{round(raw / 2)}")
            else:
                label.configure(text="—")
        if cpu is not None:
            self._last_cpu_temp = cpu
            try:
                self.header_temp_label.configure(text=f"CPU {cpu}°C")
            except Exception:
                pass
        self._apply_temp_icon(self._last_cpu_temp)

        # While a write is unconfirmed, a stale poll result (read before
        # the write landed) must not flip the selection back to the old
        # mode or overwrite the saved choice. Temps above still update.
        if self._fan_pending is not None:
            if mode == self._fan_pending:
                self._fan_pending = None
            elif time.monotonic() - self._fan_pending_since > 15:
                self._fan_pending = None  # never confirmed; accept EC truth
        if self._fan_pending is None:
            if mode in (0x00, 0x10, 0x40):
                if int(self.fan_mode_var.get()) != mode:
                    self.fan_mode_var.set(mode)
                if self.settings["fan_mode"] != mode:
                    self.settings["fan_mode"] = mode
                    self._save_settings()
            elif mode in (0x81, 0x82, 0x83):
                if int(self.fan_mode_var.get()) != -1:
                    self.fan_mode_var.set(-1)
                lvl = mode - 0x80
                if int(self.fan_level_var.get()) != lvl:
                    self.fan_level_var.set(lvl)
                    self._sync_level_seg()
                if self.settings["fan_mode"] != mode or self.settings["fan_manual_level"] != lvl:
                    self.settings["fan_mode"] = mode
                    self.settings["fan_manual_level"] = lvl
                    self._save_settings()
        self._sync_fan_cards()

    # ------------------------------------------------ taskbar temp icon
    def _apply_temp_icon(self, temp, force=False):
        """Refresh taskbar/tray icon with the current CPU temperature."""
        if not force and temp == self._icon_temp:
            return
        self._icon_temp = temp
        try:
            img128 = build_temp_icon(temp, 128)
            img64 = img128.resize((64, 64), Image.LANCZOS)
            self._icon_photo = ImageTk.PhotoImage(img64)
            self.iconphoto(True, self._icon_photo)
            tray = getattr(self, "tray_icon", None)
            if tray is not None:
                try:
                    tray.icon = img64.copy()
                    tray.title = f"Abra Kontrol — CPU {temp}°C" if temp is not None else "Abra Kontrol"
                except Exception:
                    pass
        except Exception:
            pass
        self._icon_updates += 1

    def _icon_tick(self):
        if self._closing:
            return
        # every 2 seconds: re-apply the icon with the latest CPU temperature
        self._apply_temp_icon(self._last_cpu_temp)
        self.after(2000, self._icon_tick)

    # ------------------------------------------- autostart / tray / exit
    def _autostart_command(self):
        pyw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pyw if pyw.exists() else sys.executable)
        return f'"{exe}" "{Path(__file__).resolve()}" --start-minimized'

    def _write_autostart(self, enabled):
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
        try:
            if enabled:
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, self._autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_NAME)
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)

    def _ensure_autostart_registry(self):
        if not self.settings.get("auto_start"):
            return
        try:
            import winreg
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ)
                try:
                    current, _ = winreg.QueryValueEx(key, RUN_NAME)
                finally:
                    winreg.CloseKey(key)
            except FileNotFoundError:
                current = None
            if current != self._autostart_command():
                self._write_autostart(True)
        except Exception:
            pass

    def _on_autostart_toggled(self):
        enabled = bool(self.autostart_var.get())
        try:
            self._write_autostart(enabled)
            self.settings["auto_start"] = enabled
            self._save_settings()
            self.set_status("Sistem ile başlatma açıldı." if enabled else "Sistem ile başlatma kapatıldı.")
        except Exception as exc:
            self.autostart_var.set(not enabled)
            self.set_status(f"Sistem ile başlatma değiştirilemedi: {exc}")

    def _on_restore_toggled(self):
        self._save_settings()

    def _start_minimized(self):
        if getattr(self, "tray_icon", None) is not None:
            self.withdraw()
        else:
            self.iconify()

    def on_close(self):
        self._save_settings()
        if getattr(self, "tray_icon", None) is not None:
            self.withdraw()
        else:
            self.iconify()
            self.set_status("Sistem tepsisi hazır değil; uygulama simge durumunda açık kalıyor. "
                            "Tamamen kapatmak için 'Uygulamadan çık' düğmesini kullanın.")

    def exit_app(self):
        if self._closing:
            return
        self._closing = True
        self.stop_animation(persist=False)
        self._save_settings()
        # Ayar, animasyon açıksa yeniden açılışta devam etsin (Linux sürümündeki gibi)
        if self._anim_after is not None or self.settings.get("animation_running"):
            self.settings["animation_running"] = True
            try:
                SETTINGS_PATH.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                pass
        if self.restore_var.get():
            def _restore():
                try:
                    if self.fan.get_mode() in (0x10, 0x40, 0xA0, 0x81, 0x82, 0x83):
                        self.fan.set_mode(0x00)
                except Exception:
                    pass
            t = threading.Thread(target=_restore, daemon=True)
            t.start()
            t.join(timeout=8)
        self._stop.set()
        try:
            if getattr(self, "tray_icon", None) is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.fan.close()
        except Exception:
            pass
        try:
            self.kb.close()
        except Exception:
            pass
        self.destroy()


def start_tray(app):
    """Optional system tray via pystray (Linux version hides to tray on close)."""
    try:
        import pystray
    except Exception:
        return None
    img = build_temp_icon(app._last_cpu_temp, 64)
    menu = pystray.Menu(
        pystray.MenuItem("Abra Kontrol'ü aç", lambda *_: app._queue.put(("tray_show", None))),
        pystray.MenuItem("Kapat", lambda *_: app._queue.put(("tray_quit", None))),
    )
    title = (f"Abra Kontrol — CPU {app._last_cpu_temp}°C"
             if app._last_cpu_temp is not None else "Abra Kontrol")
    ic = pystray.Icon("AbraKontrol", img, title, menu)
    threading.Thread(target=ic.run, daemon=True).start()
    return ic


def main():
    app = AbraControlWin()
    app.tray_icon = start_tray(app)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
