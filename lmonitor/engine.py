"""Lmonitor engine: everything that reads the PC and keeps state.

No window code lives here. The Qt window (lmonitor/qt) uses these classes.
Dependency rule: the engine never imports a UI module.
"""
import atexit
import ctypes
import functools
import json
import os
import re
import sqlite3
import struct
import subprocess
import sys
import textwrap
import heapq
import threading
import time
import traceback
import zlib
from collections import deque, namedtuple
from copy import deepcopy
from ctypes import wintypes

import psutil

try:
    import pynvml
except Exception:
    pynvml = None




# =============================================================== Paths
class Paths:
    # The DLLs, PresentMon and the icon live in the project folder (next to
    # build_qt.bat), one level above this package; in a built EXE, in _MEIPASS.
    HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    APPDATA = os.environ.get("APPDATA", HERE)
    CFG_DIR = os.path.join(APPDATA, "Lmonitor")
    OLD_CFG_DIR = os.path.join(APPDATA, "SystemMonitor")  # before the rename
    CFG_FILE = os.path.join(CFG_DIR, "settings.json")
    CFG_BACKUP = os.path.join(CFG_DIR, "settings.bak.json")
    LOG_FILE = os.path.join(CFG_DIR, "error.log")
    LHM_DLL = os.path.join(HERE, "LibreHardwareMonitorLib.dll")
    PRESENTMON = os.path.join(HERE, "PresentMon.exe")
    ICON = "Lmonitor.ico"

    @classmethod
    def migrate(cls):
        """Copy the settings of the old "SystemMonitor" folder once."""
        old = os.path.join(cls.OLD_CFG_DIR, "settings.json")
        if os.path.exists(old) and not os.path.exists(cls.CFG_FILE):
            try:
                os.makedirs(cls.CFG_DIR, exist_ok=True)
                with open(old, "rb") as a, open(cls.CFG_FILE, "wb") as b:
                    b.write(a.read())
            except Exception:
                pass


# =============================================================== Theme
class Theme:
    # ---- overlay
    BG = "#101010"
    WHITE = "#ffffff"
    YELLOW = "#ffd400"
    RED = "#ff3b30"
    DARKRED = "#b00020"
    GRAY = "#b0b0b0"
    NVIDIA_GREEN = "#76b900"
    AMD_ORANGE = "#f26a21"
    INTEL_BLUE = "#2a9df4"
    GRAPH_POINTS = 300      # frames shown in the frametime graph

    # ---- overlay backgrounds: (key, menu name, color); None = from the accent
    OVERLAY_BGS = (("black", "Black", "#101010"),
                   ("graphite", "Graphite", "#1b1d23"),
                   ("slate", "Slate", "#232a35"),
                   ("midnight", "Midnight", "#0e1526"),
                   ("ocean", "Ocean", "#0b2230"),
                   ("forest", "Forest", "#0f1f17"),
                   ("wine", "Wine", "#24101a"),
                   ("violet", "Violet", "#1c1233"),
                   ("ember", "Ember", "#2a160c"),
                   ("accent", "Accent", None))

    # ---- overlay label colors: (key, menu name, {group: color}); None = auto
    VALUE_COLORS = (("white", "White", "#ffffff"), ("soft", "Soft", "#d9d9e0"),
                    ("cyan", "Cyan", "#7fe3ff"), ("lime", "Lime", "#b6ff6a"),
                    ("amber", "Amber", "#ffd166"), ("accent", "Accent", None))
    OVERLAY_PALETTES = (
        ("auto", "Auto", None),
        ("mono", "Mono", {"FPS": "#ffffff", "GPU": "#e4e4e4", "CPU": "#c8c8c8",
                          "RAM": "#acacac", "NET": "#909090"}),
        ("neon", "Neon", {"FPS": "#ffffff", "GPU": "#39ff88", "CPU": "#35d6ff",
                          "RAM": "#ff5ce1", "NET": "#ffe14d"}),
        ("sunset", "Sunset", {"FPS": "#fff1e0", "GPU": "#ff7a45",
                              "CPU": "#ffb454", "RAM": "#ff5f8f",
                              "NET": "#c792ea"}),
        ("ocean", "Ocean", {"FPS": "#e8f7ff", "GPU": "#4cc9f0",
                            "CPU": "#6ea8ff", "RAM": "#7ae7c7",
                            "NET": "#b8c0ff"}),
        ("candy", "Candy", {"FPS": "#ffffff", "GPU": "#ffadad",
                            "CPU": "#ffd6a5", "RAM": "#caffbf",
                            "NET": "#9bf6ff"}))
    NET_COLOR = "#5ac8fa"
    FAN_COLOR = "#3fd0c2"

    # ---- main window (colors that do not depend on the GPU vendor)
    C_BG, C_SIDE = "#17171b", "#111114"
    C_CARD, C_TRACK = "#212126", "#34343c"
    SUB, TXT, DIM = "#9a9aa8", "#f2f2f5", "#7c7c88"
    C_OK = "#3ddc84"                    # "everything fine" dot

    # ---- accent colors by GPU vendor (applied once at start-up)
    NVIDIA = {"accent": "#76b900", "hi": "#8fd400", "on": "#0d1200"}
    AMD = {"accent": "#ed1c24", "hi": "#ff4048", "on": "#ffffff"}
    NEUTRAL = {"accent": "#6f8cff", "hi": "#8ea5ff", "on": "#0a0d1c"}
    ACCENT, ACCENT_HI, C_ON = NVIDIA["accent"], NVIDIA["hi"], NVIDIA["on"]
    VENDOR = NVIDIA

    # ---- the window: one design ("Slate") in two modes; see lmonitor/qt/qml/Lmonitor/Tokens.qml
    UI_MODES = ("dark", "light", "auto")                 # auto = the same as Windows (apps mode)
    # 1.40.0 design: a still, soft wallpaper behind the window (bg0) and translucent "glass"
    # panels over it (bg1 = sidebar, card = cards, raised = buttons / chosen segment). Colors with
    # an alpha are #AARRGGBB (QML's order).
    UI_SURFACES = {
        "dark": {"bg0": "#0E1014", "bg1": "#8022242A", "card": "#7A2E3037", "cardHi": "#8542444C",
                 "raised": "#9C42444C", "line": "#14FFFFFF", "lineStrong": "#24FFFFFF",
                 "text": "#F2F2F5", "sub": "#A7A7AE", "dim": "#7D7D84",
                 "warn": "#F5C451", "danger": "#FF6B6B", "info": "#5AB8FF", "light": False},
        "light": {"bg0": "#E7EBF1", "bg1": "#80FFFFFF", "card": "#94FFFFFF", "cardHi": "#C7FFFFFF",
                  "raised": "#D9FFFFFF", "line": "#13141E32", "lineStrong": "#21141E32",
                  "text": "#1D1D1F", "sub": "#5F5F66", "dim": "#8A8A91",
                  "warn": "#B07A00", "danger": "#D93A3F", "info": "#0A7CFF", "light": True}}
    # Reduce transparency: the panels drawn opaque
    UI_SOLID = {"dark": {"bg1": "#1C1D21", "card": "#25262A", "cardHi": "#2F3035", "raised": "#34353A"},
                "light": {"bg1": "#EEF0F3", "card": "#FFFFFF", "cardHi": "#F6F6F8", "raised": "#FFFFFF"}}
    # key, name, color in dark mode, color in light mode (the keys of older versions are kept)
    UI_ACCENTS = (("blue", "Cobalt", "#5B8DEF", "#2C5FDB"), ("violet", "Lavender", "#A594F0", "#7B68CF"),
                  ("pink", "Blush", "#F0879C", "#D65A75"), ("orange", "Terracotta", "#E8946B", "#C7663F"),
                  ("mint", "Mint", "#4FD1B0", "#17A084"), ("slate", "Petrol", "#5FAFC0", "#256F82"))
    UI_SCALES = (90, 95, 100, 105, 110, 115, 120, 125, 130)                     # % size of the whole window
    # settings of 1.18 and older -> the new ones
    OLD_LIGHT_THEMES = ("day", "paper")
    OLD_ACCENTS = {"auto": "mint", "green": "mint", "teal": "mint", "mint": "mint", "lime": "mint",
                   "blue": "blue", "cyan": "blue", "indigo": "blue", "violet": "violet",
                   "orange": "orange", "gold": "orange", "yellow": "orange", "red": "pink",
                   "rose": "pink", "pink": "pink", "silver": "slate", "custom": "blue"}

    @classmethod
    def apply_vendor(cls, vendor):
        """vendor: "nvidia" -> green, "amd" -> red, anything else -> neutral."""
        p = {"nvidia": cls.NVIDIA, "amd": cls.AMD}.get(vendor, cls.NEUTRAL)
        cls.VENDOR = p
        cls.ACCENT, cls.ACCENT_HI, cls.C_ON = p["accent"], p["hi"], p["on"]
        return p

    @staticmethod
    def _on_color(accent):
        # white, or near black when white would not read on it (WCAG contrast), 1.40.0
        def lum(h):
            f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
            r, g, b = (f(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
            return 0.2126 * r + 0.7152 * g + 0.0722 * b
        a = lum(accent)
        # white like the approved design; the soft accents of the dark mode get dark text
        return "#FFFFFF" if 1.05 / (a + 0.05) >= 2.8 else "#0B1015"

    @staticmethod
    def windows_light():
        """Windows' own choice for apps (Settings > Personalization > Colors): True = light."""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return bool(winreg.QueryValueEx(k, "AppsUseLightTheme")[0])
        except Exception:
            return True

    @classmethod
    def ui_colors(cls, mode="dark", accent="blue", solid=False):
        """Every color of the window for a mode + accent (plain data). mode "auto" follows Windows;
        solid = opaque panels (Reduce transparency)."""
        if mode == "auto":
            mode = "light" if cls.windows_light() else "dark"
        d = dict(cls.UI_SURFACES.get(mode, cls.UI_SURFACES["dark"]))
        if solid:
            d.update(cls.UI_SOLID.get(mode, cls.UI_SOLID["dark"]))
        pair = next((a for a in cls.UI_ACCENTS if a[0] == accent), cls.UI_ACCENTS[0])
        base = pair[3] if d["light"] else pair[2]
        d["accent"] = base
        d["accentHover"] = cls.mix(base, "#000000" if d["light"] else "#FFFFFF", 0.14)
        d["accentText"] = cls._on_color(base)
        return d

    @classmethod
    def palette(cls, key):
        """{group: color} of an overlay label palette (None = automatic)."""
        for k, _, cols in cls.OVERLAY_PALETTES:
            if k == key:
                return cols
        return None

    @classmethod
    def overlay_bg(cls, key):
        """#rrggbb of an overlay background name."""
        for k, _, color in cls.OVERLAY_BGS:
            if k == key:
                return color or cls.mix("#101010", cls.ACCENT, 0.30)
        return cls.BG

    @staticmethod
    def mix(c1, c2, t):
        """Blend two #rrggbb colors (t = 0 -> c1, t = 1 -> c2)."""
        a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t)
                                       for i in range(3))


# =============================================================== Metrics
class Metrics:
    # group name, [(key, menu label, column width in the vertical layout)]
    GROUPS = [
        ("FPS", [("fps", "FPS", 5), ("avg", "Average", 8),
                 ("low", "1% Low", 9), ("ft", "Frametime", 8),
                 ("graph", "Graph", 0)]),
        ("GPU", [("g_use", "Usage", 5), ("g_temp", "Temp", 6), ("g_hot", "Hot spot", 6),
                 ("g_pow", "Power", 5), ("g_clk", "Clock", 8),
                 ("g_mem", "VRAM", 11)]),
        ("CPU", [("c_use", "Usage", 5), ("c_temp", "Temp", 6),
                 ("c_pow", "Power", 5), ("c_clk", "Clock", 8)]),
        ("RAM", [("r_use", "Usage", 5), ("r_amt", "Used", 12),
                 ("r_swap", "Swap", 16)]),
        ("NET", [("n_down", "Download", 11), ("n_up", "Upload", 11)]),
        # 1.28.2: every fan the PC reports, each with its own name and speed
        ("FAN", [("fans", "Fan speeds", 22)]),
    ]
    KEYS = [k for _, items in GROUPS for k, _, _ in items]

    @classmethod
    def items(cls, group):
        return dict(cls.GROUPS)[group]

    @classmethod
    def default_order(cls):
        return {"groups": [n for n, _ in cls.GROUPS],
                "items": {n: [k for k, _, _ in its] for n, its in cls.GROUPS}}

    @classmethod
    def clean_order(cls, raw):
        """Make any saved order valid: known names only, none missing."""
        out = cls.default_order()
        if not isinstance(raw, dict):
            return out

        def merge(saved, default, near=False):
            keep = []
            for k in saved if isinstance(saved, list) else []:
                if k in default and k not in keep:
                    keep.append(k)
            if not near:
                return keep + [k for k in default if k not in keep]
            # an item the saved order lacks (new in this version: the hot spot) goes right after the
            # one before it in the default order - not at the end (1.30.0: "hot" showed after VRAM)
            for i, k in enumerate(default):
                if k not in keep:
                    prev = default[i - 1] if i else None
                    keep.insert(keep.index(prev) + 1 if prev in keep else len(keep), k)
            return keep

        out["groups"] = merge(raw.get("groups"), out["groups"])
        saved_items = raw.get("items")
        saved_items = saved_items if isinstance(saved_items, dict) else {}
        for n in out["items"]:
            out["items"][n] = merge(saved_items.get(n), out["items"][n], near=True)
        return out

    @classmethod
    def ordered(cls, order=None):
        """GROUPS in the user's order: [(group, [(key, label, width)])]."""
        order = cls.clean_order(order)
        table = dict(cls.GROUPS)
        result = []
        for n in order["groups"]:
            by_key = {it[0]: it for it in table[n]}
            result.append((n, [by_key[k] for k in order["items"][n]]))
        return result


class Hud:
    """The graph overlay ("HUD"): small live line charts drawn over the game.
    ITEMS: key -> (title, unit, fixed top of the scale or None = from the data)."""
    ITEMS = {"fps": ("FPS", "", None), "ft": ("Frame time", "ms", None),
             "g_temp": ("GPU temp", "°C", 100), "c_temp": ("CPU temp", "°C", 100),
             "g_use": ("GPU usage", "%", 100), "c_use": ("CPU usage", "%", 100),
             "r_use": ("RAM usage", "%", 100), "g_pow": ("GPU power", "W", None),
             "c_pow": ("CPU power", "W", None), "fans": ("Fans", "rpm", None)}
    ORDER = ["fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "fans"]
    MAX_ITEMS = 6
    POS = ("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br", "custom")
    SIZES = ("s", "m", "l")
    LAYOUTS = ("v", "h", "grid")
    STYLES = ("hud", "clean")
    WINDOWS = (0, 60)                       # time span of a chart: 0 = real time, or 1 minute
    REALTIME_SECONDS = 10                   # real time: the last 10 s, read 4 times a second
    REALTIME_PERIOD = 0.25
    FPS_PERIOD = 0.125                      # 1.40.0: while a chart shows a game's FPS / frame time
    REALTIME_SLOT = 0.125                   # s each point of a real-time chart stands for
    MOTIONS = ("smooth", "saver")           # smooth scrolling / one step a second
    # key, name, accent, line colors (one per chart, in order)
    THEMES = (("neon", "Neon", "#35d6ff", ["#35d6ff", "#ff4fd8", "#39ff88", "#ffe14d", "#9b7bff", "#ff8a3d"]),
              ("toxic", "Toxic", "#7dff3a", ["#7dff3a", "#d4ff3a", "#3affb0", "#3ad7ff", "#fffb3a", "#a3ff8a"]),
              ("crimson", "Crimson", "#ff3a4f", ["#ff3a4f", "#ff8a3d", "#ffd23a", "#ff5ca8", "#ff6f6f", "#ffb38a"]),
              ("violet", "Violet", "#b06bff", ["#b06bff", "#ff6bd5", "#6b8cff", "#6bf0ff", "#e0a3ff", "#8a6bff"]),
              ("ice", "Ice", "#8fd8ff", ["#8fd8ff", "#c8ecff", "#7fffe0", "#a8b8ff", "#e6f6ff", "#6fc0ff"]),
              ("gold", "Gold", "#ffc83a", ["#ffc83a", "#ff9a3a", "#fff07a", "#ffdf9a", "#ffb35c", "#e8d27a"]),
              ("mono", "Mono", "#ffffff", ["#ffffff", "#d0d0d8", "#a8a8b4", "#ffffff", "#d0d0d8", "#a8a8b4"]))

    @classmethod
    def theme(cls, key):
        for k, name, accent, colors in cls.THEMES:
            if k == key:
                return accent, colors
        return cls.THEMES[0][2], cls.THEMES[0][3]

    @classmethod
    def clean_items(cls, raw):
        """Known keys only, no repeats, at most MAX_ITEMS, never empty."""
        out = []
        for k in raw if isinstance(raw, list) else []:
            if k in cls.ITEMS and k not in out:
                out.append(k)
        return out[:cls.MAX_ITEMS] or ["fps", "g_temp"]


# =============================================================== Thresholds
class Thresholds:
    """(limit, color): the first limit the value reaches wins, else white.

    Temperatures (1.30.0) per kind of part, from where that hardware really works and slows down;
    white = normal, yellow = warm, red = hot, dark red = at its limit (it slows itself down).
    Before, one rule for everything turned a normal 41 °C yellow and 60 °C red.
      cpu   Intel slows down at 100 °C, Ryzen 7000 runs up to 95 °C by design
      gpu   NVIDIA / AMD cards start to hold their clocks down at about 83 - 87 °C
      hot   the GPU's hot spot, normally 10 - 20 °C above the core; AMD's limit is 110 °C
      drive NVMe / SSDs slow down at about 70 - 80 °C
      board motherboard / VRM / other sensors"""
    TEMPS = {"cpu": ((95, Theme.DARKRED), (88, Theme.RED), (75, Theme.YELLOW)),
             "gpu": ((87, Theme.DARKRED), (81, Theme.RED), (72, Theme.YELLOW)),
             "hot": ((105, Theme.DARKRED), (95, Theme.RED), (85, Theme.YELLOW)),
             "drive": ((75, Theme.DARKRED), (65, Theme.RED), (55, Theme.YELLOW)),
             "board": ((95, Theme.DARKRED), (85, Theme.RED), (70, Theme.YELLOW))}
    TEMP = TEMPS["cpu"]
    USE = ((70, Theme.DARKRED), (50, Theme.RED), (30, Theme.YELLOW))

    @staticmethod
    def _pick(v, table):
        if v is None:
            return Theme.WHITE
        for limit, color in table:
            if v >= limit:
                return color
        return Theme.WHITE

    @classmethod
    def temp(cls, v, kind="cpu"):
        return cls._pick(v, cls.TEMPS.get(kind, cls.TEMPS["board"]))

    @classmethod
    def use(cls, v):
        return cls._pick(v, cls.USE)


# =============================================================== Logger
class Logger:
    _seen = set()
    MAX = 200000                # bytes; then the log starts again (the old one is kept once)

    @classmethod
    def _write(cls, path, text):
        os.makedirs(Paths.CFG_DIR, exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > cls.MAX:
            old = path[:-4] + ".old.log"
            try:
                os.replace(path, old)       # before: logging simply stopped at 200 KB
            except OSError:
                return
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)

    @classmethod
    def note(cls, where, text):
        """One line about starting / stopping (startup.log): helps when "it did not start"."""
        try:
            cls._write(os.path.join(Paths.CFG_DIR, "startup.log"),
                       f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {where}: {text}\n")
        except Exception:
            pass

    @classmethod
    def error(cls, where="", text=None):
        """Write an error once to error.log."""
        try:
            tb = text or traceback.format_exc()
            if tb in cls._seen:
                return
            if len(cls._seen) >= 500:           # texts with changing numbers in them: never grows on and on
                cls._seen.clear()
            cls._seen.add(tb)
            cls._write(Paths.LOG_FILE, f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {where}\n{tb}\n")
        except Exception:
            pass


def write_file(path, text):
    """Write a small text file so that it is either the old one or the whole new one, also when the
    PC loses power: into a file next to it, really onto the disk, then swapped."""
    tmp = "%s.%d.tmp" % (path, threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for i in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:             # a virus scanner holds the old one for a moment
                if i == 4:
                    raise
                time.sleep(0.1)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def sys32(name):
    """The full path of a program of Windows itself. A bare name is looked for in the program's own
    folder first - with administrator rights a file put there by somebody else would be started."""
    root = os.environ.get("SystemRoot", r"C:\Windows")
    if name == "powershell.exe":
        return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", name)
    return os.path.join(root, "System32", name)


# PowerShell answers in UTF-8: in the console's old code page a drive or board name with a letter like
# "ü" or "®" came out wrong, or could not be read at all (and nothing was detected)
PS_UTF8 = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"


def powershell(script, timeout=12, env=None):
    """Run a fixed script without a window. -> its text output."""
    r = subprocess.run([sys32("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", PS_UTF8 + script],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    return r.stdout.decode("utf-8", "replace").strip()


OEM = "oem" if os.name == "nt" else "utf-8"        # the code page Windows' own console programs answer in


def db_open(path, schema):
    """Open one of Lmonitor's small SQLite files. A damaged file (power cut, disk error) is moved aside
    (*.damaged) and a new one is started: before, every later read and write failed for good."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for again in (False, True):
        con = sqlite3.connect(path, timeout=5)
        try:
            con.execute(schema)
            con.execute("SELECT count(*) FROM sqlite_master").fetchone()
            return con
        except sqlite3.DatabaseError as e:
            con.close()
            t = str(e).lower()
            if again or not ("not a database" in t or "malformed" in t):
                raise
            Logger.note("database", "%s was damaged - a new one is started" % os.path.basename(path))
            os.replace(path, path + ".damaged")


# =============================================================== Settings
class Settings:
    POS = ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br", "custom"]    # the first three: the top edge
    LOOKS = ["dark", "glass"]
    DESIGNS = ("bar", "card")      # 1.31.0: the overlay's design (see OverlayCard.qml)
    REFRESH = (1, 2, 5)    # seconds: how often the window's live data updates
    DEFAULTS = {"pos": "left", "x": None, "y": None, "monitor": "primary",
                "refresh": 1, "layout": "h",
                # 1.31.0: the overlay's design: "bar" (the classic bar) or "card" (tiles with rings)
                "ov_design": "bar",
                # 1.31.3: the card's size (% of its small base size) and its background (% opacity)
                "card_size": 100, "card_alpha": 70,
                "text": 11, "graph": 100, "alpha": 80, "on": True,
                "driver_asked": False, "look": "dark", "bg": "black",
                "palette": "auto", "net_unit": "bytes",
                "ui_mode": "light", "ui_accent": "blue", "sessions_on": True,
                "show_mode": "always", "hotkey_secs": 5, "language": "en",
                "font": "Consolas", "weight": "bold", "label_weight": "bold",
                "value_color": "white",
                # graph overlay (HUD) - see class Hud
                "hud_on": False, "hud_items": ["fps", "ft", "g_temp", "c_temp"],
                "hud_pos": "tr", "hud_x": None, "hud_y": None, "hud_monitor": "primary",
                "hud_size": "m", "hud_layout": "v", "hud_style": "hud",
                "hud_theme": "neon", "hud_alpha": 65, "hud_window": 0,
                "hud_mode": "always", "hud_motion": "smooth",
                # anti-cheat safe mode: auto / always / off (see class SafeMode)
                "safe_mode": "auto",
                # window look
                "ui_scale": 100,
                # the newest version whose "What's new" box was shown (see class WhatsNew)
                "seen_version": "",
                # warnings next to the clock (see class Alerts); every game keeps its own
                # overlay settings (see Settings.begin_game)
                "alerts_on": True, "profiles_on": True, "game_profiles": {},
                # 1.40.0: kinds of warnings switched off (Alerts.GROUPS) and the "very hot" temperatures
                "alerts_off": [], "alert_cpu": 96, "alert_gpu": 88,
                # "Start with Windows" as the user chose it (None = not known yet). Windows'
                # task can get lost (an uninstall removes it); Lmonitor makes it again.
                "autostart_on": None,
                # your own names for programs in Sessions / Home: {"fortniteclient-win64-shipping.exe": "Fortnite"}
                "game_names": {},
                # Home page: "yourpc" (the drawing of this PC) or "classic" (the 1.22 cards);
                # motion: "auto" follows Windows' "Animation effects", or "full" / "reduced"
                "home_style": "yourpc", "motion": "auto",
                # Graphs page (1.40.0): the lines on the combined chart (keys of graph_series;
                # "fan:<name>" for a fan), the ones hidden for now, and the time range in seconds
                "graph_lines": ["c_temp", "g_temp"], "graph_off": [], "graph_secs": 0,
                # Settings > Reduce transparency: every panel opaque (easier to read)
                "ui_solid": False,
                # launch intro: "full" every time, "short" (the full one once after an update or
                # the first start, then about one second), "off"; the version that played it in full
                "intro": "short", "intro_version": "",
                # a mandatory update that was verified (its signed manifest, lmonitor/updater.py) and
                # how often its install was started - kept so it still applies offline
                "mandatory_manifest": None, "mandatory_tries": None,
                "order": Metrics.default_order(),
                "show": {k: True for k in Metrics.KEYS}}

    # the second graph overlay: the same settings under "hud2_"
    HUD_PREFIXES = ("hud_", "hud2_")
    for _k in [k for k in DEFAULTS if k.startswith("hud_")]:
        DEFAULTS["hud2_" + _k[4:]] = deepcopy(DEFAULTS[_k])
    DEFAULTS.update(hud2_pos="tl", hud2_items=["g_use", "c_use", "r_use"], hud2_theme="toxic")
    del _k
    EXTRA_KEYS = ("safe_mode", "ui_scale", "ui_mode", "seen_version", "alerts_on", "profiles_on",
                  "game_profiles", "autostart_on", "game_names", "home_style", "motion", "intro", "intro_version",
                  "mandatory_manifest", "mandatory_tries", "graph_lines", "graph_off", "graph_secs", "ui_solid",
                  "alerts_off", "alert_cpu", "alert_gpu")
    # what a game's own settings may hold: how the overlays look and what they show
    PROFILE_KEYS = ("on", "pos", "x", "y", "monitor", "layout", "ov_design", "card_size", "card_alpha", "text", "graph", "alpha", "show",
                    "order", "show_mode", "hotkey_secs")
    MAX_PROFILES = 50
    _save_lock = threading.Lock()
    game = ""               # the game whose own settings are in use (see begin_game)
    base = {}               # the normal settings, kept aside while a game's are in use

    def __init__(self):
        Paths.migrate()
        self.existed = os.path.exists(Paths.CFG_FILE)    # False on a new install
        self.data = self._load()
        self.game = ""          # the game whose own settings are in use right now
        self.base = {}          # the normal settings, kept while a game's are in use

    # ---- every game keeps its own overlay settings
    @classmethod
    def profile_keys(cls):
        return cls.PROFILE_KEYS + tuple(k for k in cls.DEFAULTS if k.startswith(cls.HUD_PREFIXES))

    def begin_game(self, name):
        """A game started: keep the normal settings aside and use the game's own, if it has
        any. Changes made while it runs are remembered for this game only (note_change)."""
        name = (name or "").lower()
        if not name or name == self.game:
            return False
        self.end_game()
        self.base = {k: deepcopy(self.data[k]) for k in self.profile_keys()}
        self.game = name
        own = self.data["game_profiles"].get(name)
        if own:
            cfg = deepcopy(self.data)
            cfg.update(deepcopy(own))
            self.data.update(self._clean(cfg))
        return True

    def end_game(self):
        """The game closed: back to the normal settings."""
        if not self.game:
            return False
        self.data.update(deepcopy(self.base))
        self.game, self.base = "", {}
        return True

    def note_change(self, keys):
        """Settings were changed while a game runs: they belong to that game."""
        if not self.game:
            return
        pk = self.profile_keys()
        keys = [k for k in keys if k in pk]
        if not keys:
            return
        own = self.data["game_profiles"].setdefault(self.game, {})
        if "x" in keys or "y" in keys or "pos" in keys:
            keys = list(set(keys) | {"pos", "x", "y", "monitor"})
        for k in keys:
            own[k] = deepcopy(self.data[k])
        profs = self.data["game_profiles"]
        while len(profs) > self.MAX_PROFILES:                # keep the newest
            del profs[next(iter(profs))]

    def forget_game(self, name):
        """Remove a game's own settings; if it runs now, the normal ones are used again."""
        name = (name or "").lower()
        self.data["game_profiles"].pop(name, None)
        if name and name == self.game:
            self.data.update(deepcopy(self.base))

    def __getitem__(self, key):
        return self.data[key]

    def get(self, key, default=None):
        return self.data.get(key, default)

    def __setitem__(self, key, value):
        self.data[key] = value

    @property
    def show(self):
        """{metric key: visible?}  Always read it through this property."""
        return self.data["show"]

    @staticmethod
    def _num(v, lo, hi, default, step=1):
        try:
            v = max(lo, min(hi, int(v)))
        except (TypeError, ValueError, OverflowError):
            return default
        return lo + round((v - lo) / step) * step

    @staticmethod
    def _read_file():
        """The saved settings as a dict ({} on a new install). A file that cannot be read (the PC lost
        power while it was written, a disk error) is kept aside as settings.bad.json and the copy of
        the last good start (settings.bak.json) is used - the user's settings are not simply gone."""
        last = None
        for path in (Paths.CFG_FILE, Paths.CFG_BACKUP):
            for _ in range(3):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    if not isinstance(raw, dict):
                        raise ValueError("not a settings file")
                    if path == Paths.CFG_BACKUP and last is not None:
                        Logger.note("settings", "the settings file was damaged - the last good copy is used")
                    return raw
                except FileNotFoundError:
                    break
                except PermissionError:             # a virus scanner / backup holds it for a moment
                    last = "locked"
                    time.sleep(0.15)
                except (OSError, ValueError, RecursionError) as e:
                    last = repr(e)[:120]
                    if path == Paths.CFG_FILE:
                        try:
                            os.replace(path, os.path.join(Paths.CFG_DIR, "settings.bad.json"))
                        except OSError:
                            pass
                    break
        return {}

    def _backup(self, raw):
        """Keep a copy of settings that were read well (once per start, only when they changed)."""
        try:
            new = json.dumps(raw)
            try:
                with open(Paths.CFG_BACKUP, "r", encoding="utf-8") as f:
                    if f.read() == new:
                        return
            except OSError:
                pass
            write_file(Paths.CFG_BACKUP, new)
        except Exception:
            Logger.error("settings backup")

    def _load(self):
        raw = self._read_file()
        try:
            cfg = self._from_raw(raw)
        except Exception:                           # values of a kind nobody expected: start from the defaults
            Logger.error("settings read")
            return self._clean(deepcopy(self.DEFAULTS))
        if raw:
            self._backup(raw)
        return cfg

    def _from_raw(self, raw):
        cfg = deepcopy(self.DEFAULTS)
        try:
            for k in ("pos", "x", "y", "layout", "ov_design", "card_size", "card_alpha", "text", "graph", "alpha", "on",
                      "driver_asked", "look", "bg", "monitor", "refresh",
                      "palette", "net_unit",
                      "sessions_on", "show_mode", "hotkey_secs", "font", "weight",
                      "label_weight", "value_color", "language", "hud_on", "hud_items",
                      "hud_pos", "hud_x", "hud_y", "hud_monitor", "hud_size", "hud_layout",
                      "hud_style", "hud_theme", "hud_alpha", "hud_window", "hud_mode",
                      "hud_motion"):
                if k in raw:
                    cfg[k] = raw[k]
            for k in self.DEFAULTS:
                if (k.startswith("hud2_") or k in self.EXTRA_KEYS) and k in raw:
                    cfg[k] = raw[k]
            # 1.18 and older: 10 themes / 17 accents / 4 sizes -> light or dark, 6 accents, 3 sizes
            if "ui_mode" not in raw and "ui_theme" in raw:
                cfg["ui_mode"] = "light" if raw["ui_theme"] in Theme.OLD_LIGHT_THEMES else "dark"
            if "ui_accent" in raw:
                cfg["ui_accent"] = Theme.OLD_ACCENTS.get(raw["ui_accent"], raw["ui_accent"])
            if "ui_mode" not in raw and raw.get("ui_scale") in (90, 120):      # 1.18 only: both are real sizes again (1.40.0)
                cfg["ui_scale"] = {90: 100, 120: 125}[raw["ui_scale"]]
            shows = raw.get("show")
            shows = shows if isinstance(shows, dict) else {}
            for k in Metrics.KEYS:
                if k in shows:
                    cfg["show"][k] = bool(shows[k])
            if raw.get("show_graph") is False and "graph" not in shows:
                cfg["show"]["graph"] = False  # very old settings file
            cfg["order"] = Metrics.clean_order(raw.get("order"))
        except Exception:
            pass
        return self._clean(cfg)

    @classmethod
    def _clean(cls, cfg):
        """Make any settings dict valid (also used for profiles)."""
        if cfg["pos"] not in cls.POS:
            cfg["pos"] = "left"
        if cfg["layout"] not in ("h", "v"):
            cfg["layout"] = "h"
        if cfg.get("ov_design") not in cls.DESIGNS:
            cfg["ov_design"] = "bar"
        if not isinstance(cfg["monitor"], str) or not cfg["monitor"] \
                or len(cfg["monitor"]) > 64:
            cfg["monitor"] = "primary"
        if cfg["refresh"] not in cls.REFRESH:
            cfg["refresh"] = 1
        if cfg["look"] not in cls.LOOKS:
            cfg["look"] = "dark"
        if cfg["bg"] not in [k for k, _, _ in Theme.OVERLAY_BGS]:
            cfg["bg"] = "black"
        if cfg["palette"] not in [k for k, _, _ in Theme.OVERLAY_PALETTES]:
            cfg["palette"] = "auto"
        if cfg["language"] not in ("en", "fa"):
            cfg["language"] = "en"
        if cfg["net_unit"] not in ("bytes", "bits"):
            cfg["net_unit"] = "bytes"
        if cfg["ui_mode"] not in Theme.UI_MODES:
            cfg["ui_mode"] = "dark"
        if cfg["ui_accent"] not in [a[0] for a in Theme.UI_ACCENTS]:
            cfg["ui_accent"] = "blue"
        if not isinstance(cfg["font"], str) or not cfg["font"].strip() \
                or len(cfg["font"]) > 64 or any(ord(c) < 32 for c in cfg["font"]):
            cfg["font"] = "Consolas"
        for k in ("weight", "label_weight"):
            if cfg[k] not in ("normal", "bold"):
                cfg[k] = "bold"
        if cfg["value_color"] not in [k for k, _, _ in Theme.VALUE_COLORS]:
            cfg["value_color"] = "white"
        if not isinstance(cfg["show"], dict):
            cfg["show"] = {k: True for k in Metrics.KEYS}
        cfg["show"] = {k: bool(cfg["show"].get(k, True)) for k in Metrics.KEYS}
        cfg["order"] = Metrics.clean_order(cfg["order"])
        for k in ("x", "y"):  # saved position: whole numbers or nothing
            if not isinstance(cfg[k], int) or isinstance(cfg[k], bool):
                cfg["x"] = cfg["y"] = None
        if cfg["pos"] == "custom" and cfg["x"] is None:
            cfg["pos"] = "left"
        cfg["text"] = cls._num(cfg["text"], 8, 18, 11)
        cfg["graph"] = cls._num(cfg["graph"], 50, 200, 100, 10)
        cfg["alpha"] = cls._num(cfg["alpha"], 40, 100, 80, 5)
        cfg["card_size"] = cls._num(cfg["card_size"], 80, 160, 100, 5)
        cfg["card_alpha"] = cls._num(cfg["card_alpha"], 0, 100, 70, 5)
        cfg["on"] = bool(cfg["on"])
        cfg["driver_asked"] = bool(cfg["driver_asked"])
        cfg["sessions_on"] = bool(cfg["sessions_on"])
        if cfg["show_mode"] not in ("always", "hotkey"):
            cfg["show_mode"] = "always"
        if cfg["hotkey_secs"] not in (3, 5, 10):
            cfg["hotkey_secs"] = 5
        if cfg.get("home_style") not in ("yourpc", "classic"):
            cfg["home_style"] = "yourpc"
        for k, most in (("graph_lines", 8), ("graph_off", 8)):
            v = cfg.get(k)
            v = [x for x in v if isinstance(x, str) and 0 < len(x) <= 80] if isinstance(v, list) else []
            cfg[k] = list(dict.fromkeys(v))[:most]
        if not cfg["graph_lines"]:
            cfg["graph_lines"] = ["c_temp", "g_temp"]
        # 1.40.0: real time and one minute only; a saved 5 / 10 minutes becomes the minute
        if cfg.get("graph_secs") not in (0, 60):
            cfg["graph_secs"] = 60 if cfg.get("graph_secs") in (300, 600) else 0
        ao = cfg.get("alerts_off")
        cfg["alerts_off"] = sorted({g for g in ao if g in Alerts.GROUPS}) if isinstance(ao, list) else []
        for k, lo, hi, dv in (("alert_cpu", 80, 100, 96), ("alert_gpu", 75, 95, 88)):
            v = cfg.get(k)
            cfg[k] = int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else dv
        cfg["ui_solid"] = cfg.get("ui_solid") is True
        if cfg.get("motion") not in ("auto", "full", "reduced"):
            cfg["motion"] = "auto"
        cfg.pop("view3d", None)              # the 3D view was removed in 1.28.0
        if not isinstance(cfg.get("mandatory_manifest"), dict):
            cfg["mandatory_manifest"] = None
        if not isinstance(cfg.get("mandatory_tries"), dict):
            cfg["mandatory_tries"] = None
        if cfg.get("intro") not in ("full", "short", "off"):
            cfg["intro"] = "short"
        if not isinstance(cfg.get("intro_version"), str):
            cfg["intro_version"] = ""
        # ---- graph overlays (1 and 2)
        for P in cls.HUD_PREFIXES:
            cfg[P + "on"] = bool(cfg[P + "on"])
            cfg[P + "items"] = Hud.clean_items(cfg[P + "items"])
            for key, allowed, default in ((P + "pos", Hud.POS, "tr"), (P + "size", Hud.SIZES, "m"),
                                          (P + "layout", Hud.LAYOUTS, "v"),
                                          (P + "style", Hud.STYLES, "hud"),
                                          (P + "theme", [t[0] for t in Hud.THEMES], "neon"),
                                          (P + "window", Hud.WINDOWS, 0),
                                          (P + "mode", ("always", "hotkey"), "always"),
                                          (P + "motion", Hud.MOTIONS, "smooth")):
                if cfg[key] not in allowed or isinstance(cfg[key], bool):
                    cfg[key] = default
            cfg[P + "alpha"] = cls._num(cfg[P + "alpha"], 0, 100, 65, 5)
            if not isinstance(cfg[P + "monitor"], str) or not cfg[P + "monitor"] \
                    or len(cfg[P + "monitor"]) > 64:
                cfg[P + "monitor"] = "primary"
            for k in (P + "x", P + "y"):
                if not isinstance(cfg[k], int) or isinstance(cfg[k], bool):
                    cfg[P + "x"] = cfg[P + "y"] = None
            if cfg[P + "pos"] == "custom" and cfg[P + "x"] is None:
                cfg[P + "pos"] = "tr"
        # ---- safe mode / window look
        if cfg["safe_mode"] not in ("auto", "always", "off"):
            cfg["safe_mode"] = "auto"
        if cfg["ui_scale"] not in Theme.UI_SCALES or isinstance(cfg["ui_scale"], bool):
            cfg["ui_scale"] = 100
        # the overlay bar has one look since 1.19 (dark, see-through; only the opacity is set)
        cfg["look"], cfg["bg"], cfg["value_color"] = "dark", "black", "white"
        cfg["weight"] = cfg["label_weight"] = "bold"
        if not isinstance(cfg["seen_version"], str) or len(cfg["seen_version"]) > 20:
            cfg["seen_version"] = ""
        names = cfg["game_names"] if isinstance(cfg["game_names"], dict) else {}
        cfg["game_names"] = {str(k)[:120].lower(): " ".join(str(v).split())[:60]
                             for k, v in list(names.items())[-300:] if str(v).strip()}
        if cfg["autostart_on"] not in (None, True, False):
            cfg["autostart_on"] = None
        cfg["alerts_on"] = bool(cfg["alerts_on"])
        cfg["profiles_on"] = bool(cfg["profiles_on"])
        profs, pk = cfg["game_profiles"], cls.profile_keys()
        if not isinstance(profs, dict):
            profs = {}
        cfg["game_profiles"] = {str(g)[:80].lower(): {k: v for k, v in p.items() if k in pk}
                                for g, p in list(profs.items())[-cls.MAX_PROFILES:]
                                if isinstance(p, dict)}
        return cfg

    def save(self):
        try:
            os.makedirs(Paths.CFG_DIR, exist_ok=True)
            out = self.data
            if self.game:               # a game's own settings are in use: save the normal ones
                out = dict(self.data)
                out.update(self.base)
            with self._save_lock:
                write_file(Paths.CFG_FILE, json.dumps(out))
        except Exception:
            Logger.error("settings save")

    def reset(self):
        seen = self.data.get("seen_version", "")
        self.game, self.base = "", {}
        self.data.clear()
        self.data.update(deepcopy(self.DEFAULTS))
        self.data["seen_version"] = seen          # "Reset" must not show What's new again


# =============================================================== Profiles
class Profiles:
    """Density presets: which metrics the bar shows (real switches)."""
    DENSITY = (("compact", "Compact", ("fps", "g_use", "c_use", "r_use")),
               ("balanced", "Balanced", ("fps", "low", "g_use", "g_temp",
                                         "c_use", "c_temp", "r_use")),
               ("detailed", "Detailed", None))        # None = everything

    @classmethod
    def density_show(cls, key):
        for k, _, keys in cls.DENSITY:
            if k == key:
                return {m: (keys is None or m in keys) for m in Metrics.KEYS}
        return None

    @classmethod
    def density_of(cls, show):
        for k, _, _ in cls.DENSITY:
            if cls.density_show(k) == {m: bool(show.get(m)) for m in Metrics.KEYS}:
                return k
        return ""                       # custom


# =============================================================== WinApi
class WinApi:
    admin = False
    _mutex = None
    user32 = shell32 = kernel32 = None

    @classmethod
    def setup(cls):
        """Declare the Windows functions we call (needed for 64-bit)."""
        cls.user32 = ctypes.windll.user32
        cls.shell32 = ctypes.windll.shell32
        cls.kernel32 = ctypes.windll.kernel32
        u = cls.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetParent.restype = wintypes.HWND
        u.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        u.SetWindowPos.argtypes = [
            wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.IsZoomed.argtypes = [wintypes.HWND]
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        cls.shell32.ShellExecuteW.restype = ctypes.c_void_p
        # From source the process is python.exe: give it its own taskbar identity. The built
        # Lmonitor.exe keeps Windows' default identity (its exe), so the taskbar shows the
        # exe's icon and a pinned Lmonitor keeps its icon and start command.
        if not getattr(sys, "frozen", False):
            try:
                cls.shell32.SetCurrentProcessExplicitAppUserModelID("Lmonitor.App")
            except Exception:
                pass

    # ---- access level
    @classmethod
    def is_admin(cls):
        try:
            return bool(cls.shell32.IsUserAnAdmin())
        except Exception:
            return False

    @classmethod
    def relaunch_as_admin(cls):
        """Ask Windows (UAC prompt) to start this program again as admin."""
        if getattr(sys, "frozen", False):
            exe, args = sys.executable, sys.argv[1:]
        else:
            exe = sys.executable
            args = [os.path.abspath(sys.argv[0])] + sys.argv[1:]
        params = " ".join(f'"{a}"' for a in args + ["--elevated"])
        rc = cls.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        return (rc or 0) > 32  # <= 32: the user said no / it failed

    @classmethod
    def ensure_admin(cls):
        cls.admin = cls.is_admin()
        if (not cls.admin and "--elevated" not in sys.argv
                and cls.relaunch_as_admin()):
            sys.exit(0)  # the elevated copy takes over

    @classmethod
    def single_instance(cls):
        """Exit if this program is already running."""
        tries = 10 if "--elevated" in sys.argv else 1  # old copy may be closing
        for _ in range(tries):
            cls._mutex = cls.kernel32.CreateMutexW(None, False,
                                                   "LmonitorOverlay")
            if cls.kernel32.GetLastError() != 183:  # 183 = already running
                return
            time.sleep(0.5)
        sys.exit(0)


    # ---- windows

    OPEN_OK = re.compile(r"ms-settings:[a-z-]+|[a-z]+\.msc|"
                         r"SystemPropertiesPerformance\.exe|control [a-z]+\.cpl")

    @classmethod
    def open_target(cls, target):
        """Open a Windows settings page / console (only a fixed kind of target)."""
        if not cls.OPEN_OK.fullmatch(target or ""):
            return False
        try:
            if target.startswith("control "):
                subprocess.Popen([sys32("control.exe"), target.split()[1]],
                                 creationflags=0x08000000)
            else:
                os.startfile(target)
            return True
        except Exception:
            Logger.error("open target")
            return False

    @classmethod
    def key_down(cls, vk):
        """Is this key held down right now (works while a game has focus)?"""
        try:
            r = cls.user32.GetAsyncKeyState(vk)
            return isinstance(r, int) and bool(r & 0x8000)
        except Exception:
            return False

    @classmethod
    def foreground_pid(cls):
        pid = wintypes.DWORD(0)
        cls.user32.GetWindowThreadProcessId(cls.user32.GetForegroundWindow(),
                                            ctypes.byref(pid))
        return pid.value

    SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

    @classmethod
    def fullscreen_app(cls, games_only=False):
        """Is another program's window in front and covering its whole screen (a game,
        a full-screen video)? Cheap: a few window-manager calls.
        games_only: a maximized normal window (browser, editor) does not count."""
        try:
            u = cls.user32
            h = u.GetForegroundWindow()
            if not h or cls.foreground_pid() == os.getpid():
                return False
            name = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(h, name, 64)
            if name.value in cls.SHELL_CLASSES:          # the desktop / taskbar
                return False
            if games_only and u.IsZoomed(h):
                return False
            r = wintypes.RECT()
            if not u.GetWindowRect(h, ctypes.byref(r)):
                return False

            class MonitorInfo(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("rc", wintypes.RECT),
                            ("work", wintypes.RECT), ("flags", wintypes.DWORD)]
            u.MonitorFromWindow.restype = wintypes.HANDLE
            u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            mon = u.MonitorFromWindow(h, 2)               # MONITOR_DEFAULTTONEAREST
            mi = MonitorInfo()
            mi.cb = ctypes.sizeof(mi)
            if not mon or not u.GetMonitorInfoW(mon, ctypes.byref(mi)):
                return False
            m = mi.rc
            return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
        except Exception:
            return False


    # --- by window handle (HWND): used by any UI (Tk, Qt)

    @classmethod
    def above_normal(cls):
        """Run Lmonitor at "above normal" priority. It uses about 1 % of the CPU, so this
        takes nothing away from a game; but when a benchmark or game keeps every core busy
        (FurMark's CPU burner), a normal-priority Lmonitor got almost no CPU time and its
        overlays froze for seconds."""
        try:
            k = cls.kernel32
            k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            return bool(k.SetPriorityClass(wintypes.HANDLE(-1), 0x8000))   # ABOVE_NORMAL
        except Exception:
            return False

    @classmethod
    def power_saver(cls):
        """Is Windows' battery saver on right now? (one cheap call)"""
        try:
            st = (ctypes.c_ubyte * 12)()            # SYSTEM_POWER_STATUS; byte 3 = SystemStatusFlag
            return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st))) and st[3] == 1
        except Exception:
            return False

    @classmethod
    def memory_mb(cls):
        """Lmonitor's working set in MB (cheap to read; Task Manager shows a bit less)."""
        try:
            return psutil.Process().memory_info().rss / 2 ** 20
        except Exception:
            return None

    @classmethod
    def trim_memory(cls):
        """Give RAM that is not used right now back to Windows (window closed to the tray).
        After the main window was drawn once the graphics driver, Qt and the sensor library
        keep ~250 MB in RAM that nothing touches while only the tray / overlays run. Windows
        moves it out and brings back only the pages that are used again (overlays need about
        20-30 MB). Nothing is lost; opening the window loads the rest again."""
        try:
            import gc
            gc.collect()
            ps = ctypes.WinDLL("psapi")
            ps.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
            ps.EmptyWorkingSet.restype = wintypes.BOOL
            return bool(ps.EmptyWorkingSet(wintypes.HANDLE(-1)))
        except Exception:
            return False

    @classmethod
    def click_through_hwnd(cls, h, on):
        """Mouse clicks pass through this window (on) or reach it (off)."""
        u = cls.user32
        ex = u.GetWindowLongW(h, -20)                 # GWL_EXSTYLE
        new = (ex | 0x20) if on else (ex & ~0x20)     # WS_EX_TRANSPARENT
        if new != ex:
            u.SetWindowLongW(h, -20, new)

    @classmethod
    def keep_on_top_hwnd(cls, h):
        cls.user32.SetWindowPos(h, -1, 0, 0, 0, 0, 0x13)

    @classmethod
    def covered(cls, h):
        """Is a visible window of another program above this one and over it? Then (and only
        then) the overlay is put on top again - changing the order of windows every 5 s
        while a game runs made Windows re-arrange the screen for nothing."""
        try:
            u = cls.user32
            u.GetWindow.restype = wintypes.HWND
            u.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
            mine = wintypes.RECT()
            if not u.GetWindowRect(h, ctypes.byref(mine)):
                return True
            me = os.getpid()
            w, n = u.GetWindow(h, 3), 0                       # GW_HWNDPREV: the window above
            while w and n < 400:
                n += 1
                if u.IsWindowVisible(w):
                    pid = wintypes.DWORD()
                    u.GetWindowThreadProcessId(w, ctypes.byref(pid))
                    r = wintypes.RECT()
                    if pid.value != me and u.GetWindowRect(w, ctypes.byref(r)) and \
                            r.left < mine.right and r.right > mine.left and r.top < mine.bottom and r.bottom > mine.top:
                        return True
                w = u.GetWindow(w, 3)
            return False
        except Exception:
            return True




# =============================================================== LibreHardwareMonitor
HW_LOCK = threading.RLock()   # one thread at a time talks to the sensor library


def hw_locked(fn):
    """Sensor reads run on a worker thread too: never two at once."""
    @functools.wraps(fn)
    def run(*a, **k):
        with HW_LOCK:
            return fn(*a, **k)
    return run


class LibreHardwareHost:
    """Loads the DLL once and finds the CPU / GPU sensors we need."""

    def __init__(self):
        self.computer = None  # keep a reference so it is not garbage collected
        self.cpu_hw = None
        self.cpu_name = ""
        self.cpu_name_raw = ""
        self.extra_hw = []   # motherboard, drives, battery... (loaded on demand)
        self.board_name = ""
        self._extras_on = False
        self.cpu_temp = self.cpu_power = None
        self.cpu_clocks = []
        self.gpu_hw = None   # AMD / Intel GPU, or NVIDIA when NVML has gaps
        self.gpu_type = ""
        self.gpu = {}        # role -> sensor
        # 1.29.0: opened on its own thread. Opening it (.NET, the driver, every CPU / GPU sensor)
        # took ~0.55 s on the window's thread before the window could appear; until it is open
        # every reader sees "not loaded yet" - the same state as anti-cheat safe mode.
        self.loading = True
        if getattr(LibreHardwareHost, "SYNC", False):
            self._open_now()
        else:
            threading.Thread(target=self._open_now, name="sensor library open", daemon=True).start()

    SYNC = False            # tests: open on the calling thread

    def _open_now(self):
        try:
            with HW_LOCK:
                if not self.suspended:
                    self._open()
        except Exception:
            Logger.error("init LibreHardwareMonitor")
        finally:
            self.loading = False

    # ---- small helpers
    @staticmethod
    def find_sensor(hw, kind, prefer=(), avoid=()):
        """First sensor of a type; preferred names win, avoided names lose."""
        ok = [x for x in hw.Sensors if x.SensorType.ToString() == kind]
        good = [x for x in ok if not any(a in x.Name for a in avoid)]
        for x in good:
            if any(w in x.Name for w in prefer):
                return x
        return (good or ok or [None])[0]

    @staticmethod
    def named(hw, names):
        for n in names:
            for x in hw.Sensors:
                if x.Name == n:
                    return x
        return None

    @staticmethod
    def value(sensor):
        """Sensor value as float, or None."""
        if sensor is None:
            return None
        try:
            v = sensor.Value
        except Exception:
            return None
        return None if v is None else float(v)

    @staticmethod
    def positive(v):
        return v if v is not None and v > 0 else None  # 0 = not readable

    # ---- start-up
    def _open(self):
        import clr          # .NET (~0.2 s to load): only here, on the sensor library's own thread
        clr.AddReference(Paths.LHM_DLL)
        from LibreHardwareMonitor.Hardware import Computer
        self.computer = Computer()
        self.computer.IsCpuEnabled = True
        self.computer.IsGpuEnabled = True
        self.computer.Open()
        for hw in self.computer.Hardware:
            kind = hw.HardwareType.ToString()
            if kind == "Cpu" and self.cpu_hw is None:
                self._map_cpu(hw)
            elif kind.startswith("Gpu"):  # prefer a discrete GPU over Intel iGPU
                if self.gpu_hw is None or (self.gpu_type.endswith("Intel")
                                           and not kind.endswith("Intel")):
                    self.gpu_hw, self.gpu_type = hw, kind
        if self.gpu_hw is not None:
            self._map_gpu(self.gpu_hw)

    def _map_cpu(self, hw):
        self.cpu_hw = hw
        self.cpu_name_raw = str(hw.Name)
        self.cpu_name = self.cpu_name_raw.lower()
        hw.Update()
        pkg = other = None
        core_clocks, any_clocks = [], []
        for x in hw.Sensors:
            st, nm = x.SensorType.ToString(), x.Name
            if st == "Temperature":
                if "Package" in nm or "Tctl" in nm:
                    if pkg is None:
                        pkg = x
                elif other is None:
                    other = x
            elif st == "Power" and "Package" in nm:
                if self.cpu_power is None:
                    self.cpu_power = x
            elif st == "Clock" and "Core" in nm:
                any_clocks.append(x)
                if not any(w in nm for w in ("Effective", "Average", "Max")):
                    core_clocks.append(x)
        self.cpu_temp = pkg if pkg is not None else other
        self.cpu_clocks = core_clocks or any_clocks

    def _map_gpu(self, hw):
        hw.Update()
        f = self.find_sensor
        self.gpu["use"] = f(hw, "Load", ("GPU Core", "Core"),
                            ("Memory", "Video", "Bus"))
        self.gpu["temp"] = f(hw, "Temperature", ("GPU Core", "Core"),
                             ("Hot Spot", "Memory", "VR", "Junction"))
        # 1.30.0: the hot spot (the hottest point of the chip), when the card reports one
        self.gpu["hot"] = self.named(hw, ("GPU Hot Spot", "Hot Spot", "GPU Hotspot"))
        self.gpu["pw"] = f(hw, "Power", ("Package", "Core"))
        self.gpu["clk"] = f(hw, "Clock", ("Core",), ("Memory",))
        self.gpu["mem_used"] = self.named(
            hw, ("GPU Memory Used", "D3D Dedicated Memory Used"))
        self.gpu["mem_total"] = self.named(
            hw, ("GPU Memory Total", "D3D Dedicated Memory Total"))
        self.gpu["mem_free"] = self.named(hw, ("GPU Memory Free",))

    suspended = False

    @hw_locked
    def suspend(self):
        """Close the sensor library (and with it the PawnIO driver handle). CPU temperature,
        power and clock then read as "not available" until resume()."""
        if self.suspended:
            return
        self.suspended = True
        c, self.computer = self.computer, None
        self.cpu_hw = self.cpu_temp = self.cpu_power = self.gpu_hw = None
        self.cpu_clocks, self.gpu, self.extra_hw, self._extras_on = [], {}, [], False
        try:
            if c is not None:
                c.Close()
        except Exception:
            Logger.error("sensor library close")

    @hw_locked
    def resume(self):
        if not self.suspended:
            return
        self.suspended = False
        try:
            self._open()
        except Exception:
            Logger.error("sensor library reopen")

    def enable_extras(self):
        """Load motherboard / drive / battery sensors (first time only).

        Done on demand, so start-up stays as fast as before and nothing
        extra runs unless the Hardware page asks for it. The Hardware page calls this on
        the window's thread every second: after the first time it returns at once, without
        waiting for the sensor lock (a CPU sensor update holds it ~0.5 s under full load).
        """
        if self._extras_on or self.computer is None or self.suspended:
            return
        with HW_LOCK:
            self._enable_extras()

    def _enable_extras(self):
        if self._extras_on or self.computer is None or self.suspended:
            return
        self._extras_on = True
        c = self.computer
        # IsPsuEnabled: power supplies that report themselves over USB (Corsair HXi / RMi / AXi,
        # MSI MEG Ai): their model and readings. Others cannot be read by any program.
        for flag in ("IsMotherboardEnabled", "IsStorageEnabled",
                     "IsControllerEnabled", "IsBatteryEnabled", "IsPsuEnabled"):
            try:
                setattr(c, flag, True)
            except Exception:
                pass  # this LibreHardwareMonitor build does not know it
        try:
            flat = []

            def walk(hw):
                flat.append(hw)
                for sub in hw.SubHardware:
                    walk(sub)
            for hw in c.Hardware:
                kind = hw.HardwareType.ToString()
                if kind != "Cpu" and not kind.startswith("Gpu"):
                    walk(hw)
            self.extra_hw = flat
            for hw in flat:
                if hw.HardwareType.ToString() == "Motherboard":
                    self.board_name = str(hw.Name)
                    break
        except Exception:
            Logger.error("enable extra sensors")

    @hw_locked
    def dump(self):
        """Every sensor as text lines (for the troubleshooting report)."""
        lines = []
        if self.computer is None:
            return lines
        try:
            for hw in self.computer.Hardware:
                hw.Update()
                lines.append(f"[{hw.HardwareType.ToString()}] {hw.Name}")
                for x in hw.Sensors:
                    lines.append(
                        f"  {x.SensorType.ToString():12} {x.Name:34} {x.Value}")
                lines.append("")
        except Exception:
            lines.append(traceback.format_exc())
        return lines


# =============================================================== Slow readings
class BackgroundReader:
    """Runs a slow reading on its own thread and lets everyone else use the last result.

    Why: some readings take a few milliseconds on an idle PC but up to a second when
    every CPU core is busy (a game starting, a benchmark) - measured on the author's
    laptop: network adapter state 6 -> 700 ms, CPU sensors 2 -> 450 ms, network counters
    5 -> 145 ms. Done inline they held up the overlay and every chart ("everything
    freezes"). Now the thread that feeds the overlay never waits for them: it asks
    (poke) and takes the newest values there are.

    The thread runs only while somebody keeps asking; IDLE seconds after the last poke
    it ends. SYNC = True (tests) reads inline instead, at most once per period."""
    IDLE = 30.0                 # seconds without a poke before the thread ends
    SYNC = False
    stopped = False             # set once at exit: no reader starts or runs again

    def __init__(self, fn, period=1.0, name="reader"):
        self.fn, self.period, self.name = fn, float(period), name
        self.runs = 0
        self._asked = self._last = self._fast_until = 0.0
        self.ok_at = 0.0            # last run that did not fail
        self._started = 0.0         # when the thread (re)started
        self._fast = None
        self._thread = None
        self._lock = threading.Lock()

    def _run_once(self):
        if BackgroundReader.stopped:
            return
        try:
            self.fn()
            self.ok_at = time.monotonic()
        except Exception:
            if not BackgroundReader.stopped:     # the sensor library is being closed: expected
                Logger.error(self.name)
        self.runs += 1
        self._last = time.monotonic()

    STALE = 10.0                # s without a good reading while it should have run

    def stale(self, now=None):
        """The reading stopped working: the thread runs (or was asked) but nothing good
        came for STALE seconds. The values it left behind must not be shown as live."""
        if self.SYNC or not self.runs:
            return False
        now = time.monotonic() if now is None else now
        limit = max(self.STALE, self.period * 4)
        return now - self.ok_at > limit and now - self._started > limit

    def _period(self, now):
        return self._fast if (self._fast and now < self._fast_until) else self.period

    def poke(self, fast=None):
        """Somebody needs this reading. fast: wanted this often (seconds) for a moment."""
        now = time.monotonic()
        self._asked = now
        if fast:
            self._fast, self._fast_until = float(fast), now + 2.0
        if self.SYNC or self.runs == 0:              # the very first values: right away
            with self._lock:
                if self.runs == 0 or (self.SYNC and now - self._last >= self._period(now) * 0.8):
                    self._run_once()
            if self.SYNC:
                return
        t = self._thread
        if BackgroundReader.stopped:
            return
        if t is None or not t.is_alive():
            with self._lock:
                t = self._thread
                if t is None or not t.is_alive():
                    self._started = time.monotonic()
                    self._thread = threading.Thread(target=self._loop, name=self.name, daemon=True)
                    self._thread.start()

    def _loop(self):
        while not BackgroundReader.stopped:
            now = time.monotonic()
            if now - self._asked > self.IDLE:
                with self._lock:                     # nobody asks any more: end (poke starts it again)
                    if time.monotonic() - self._asked > self.IDLE:
                        self._thread = None
                        return
            wait = self._period(now) - (now - self._last)
            if wait > 0:
                time.sleep(min(wait, 0.25))
                continue
            self._run_once()


# =============================================================== CPU
class CpuReader:
    GAME_PERIOD = 2.0               # seconds between updates while a game runs (see Backend.sample)
    stale = False                   # the sensor thread stopped answering (see BackgroundReader)

    def __init__(self, host):
        self.host = host
        self.seen = False  # True once a CPU temperature/power was read
        self._load = None
        # the sensor library visits every CPU core in turn, which gets very slow when
        # all cores are busy: done on its own thread
        self._bg = BackgroundReader(self._update, 1.0, "cpu sensors")

    @property
    def name(self):
        return self.host.cpu_name

    @property
    def available(self):
        return self.host.cpu_hw is not None

    def usage(self):
        """CPU usage in % since the last call (its own counters)."""
        if self._load is None:
            self._load = CpuLoad()
        return self._load.read()

    def brand_color(self):
        n = self.name
        if "intel" in n:
            return Theme.INTEL_BLUE
        if "amd" in n or "ryzen" in n:
            return Theme.AMD_ORANGE
        return Theme.WHITE

    def _update(self):
        with HW_LOCK:
            hw = self.host.cpu_hw
            if hw is not None:
                hw.Update()

    def read(self, want_t, want_p, want_c):
        """-> (temp C, power W, clock MHz, clock_is_approximate). Never waits for the
        sensor library: the values are the ones of its last update (about 1 s old)."""
        h = self.host
        t = p = c = None
        approx = False
        self.stale = False
        if h.cpu_hw is not None:
            self._bg.poke()
            self.stale = self._bg.stale()
        if h.cpu_hw is not None and not self.stale:
            try:
                if want_t:
                    t = h.positive(h.value(h.cpu_temp))
                if want_p:
                    p = h.positive(h.value(h.cpu_power))
                if want_c:
                    vals = [v for v in map(h.value, list(h.cpu_clocks)) if v]
                    c = sum(vals) / len(vals) if vals else None
            except Exception:                        # the library was just closed (safe mode)
                t = p = c = None
        if t is not None or p is not None:
            self.seen = True
        if want_c and c is None:  # no sensor: use what Windows reports
            try:
                f = psutil.cpu_freq()
                if f and f.current:
                    c, approx = float(f.current), True
            except Exception:
                pass
        return t, p, c, approx


# =============================================================== GPU
class GpuReader:
    def __init__(self, host):
        self.host = host
        self.handle = None
        self.available = False  # NVIDIA + NVML working
        self.name = ""
        self.errors = {}        # NVML function -> last error (for the report)
        if pynvml is not None:
            try:
                pynvml.nvmlInit()
                self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                n = pynvml.nvmlDeviceGetName(self.handle)
                self.name = (n.decode() if isinstance(n, bytes) else str(n)).lower()
                self.available = True
                atexit.register(lambda: pynvml.nvmlShutdown())
            except Exception:
                Logger.error("init NVML")

    def _q(self, fn, *args):
        try:
            return fn(self.handle, *args)
        except Exception as e:
            self.errors[fn.__name__] = repr(e)[:90]
            return None

    hot_c = None            # NVIDIA: the hot spot read with the NVML reading (nvhot)

    def hot(self):
        """GPU hot spot temperature in °C, or None (the card / driver does not report it). NVIDIA:
        from the driver (NVAPI); AMD and others: the sensor library's "GPU Hot Spot"."""
        if self.available:
            self._reader().poke()
            return None if self._bg.stale() else self.hot_c
        h = self.host
        try:
            return h.positive(h.value(h.gpu.get("hot"))) if h.gpu_hw is not None else None
        except Exception:
            return None

    def fan(self):
        """GPU fan speed in % (NVIDIA only), else None. From the last background reading."""
        if not self.available:
            return None
        self._reader().poke()
        return None if self._bg.stale() else self._cache[5]

    def vendor(self):
        """"nvidia", "amd" or "other" (drives the window's accent color)."""
        if self.available:
            return "nvidia"
        t = self.host.gpu_type
        if t.endswith("Nvidia"):
            return "nvidia"
        if t.endswith("Amd"):
            return "amd"
        return "other"

    def display_name(self):
        if self.name:
            return self.name
        hw = self.host.gpu_hw
        try:
            return str(hw.Name).lower() if hw is not None else ""
        except Exception:
            return ""

    def brand_color(self):
        if self.available:
            return Theme.NVIDIA_GREEN
        t = self.host.gpu_type
        if t.endswith("Intel"):
            return Theme.INTEL_BLUE
        if t.endswith("Amd"):
            return Theme.AMD_ORANGE
        return Theme.NVIDIA_GREEN

    # ---- readings: taken on a background thread (see BackgroundReader); read() and
    # fan() return the newest ones without waiting for the driver
    _bg = None
    _cache = (None, None, None, None, None, None)     # use, temp, power, clock, mem, fan
    stale = False                                     # see BackgroundReader.stale
    thermal = None          # NVIDIA: the clock is held down because of heat (None = unknown)
    THERMAL_BITS = 0x20 | 0x40                        # SW / HW thermal slowdown (NVML)
    power_limit = None      # NVIDIA: the clock is held down by the power limit (None = unknown)
    POWER_BITS = 0x04 | 0x80                          # SW power cap / HW power brake (NVML)
    _lhm = False                                      # the sensor library is needed too
    fan_rpms = ()                                     # NVIDIA: each fan's RPM (NVML), () = none reported

    def _nvml_fan_rpms(self):
        """Each fan's speed in RPM straight from the driver (one cheap call per fan), or ()."""
        nv = pynvml
        fn = getattr(nv, "nvmlDeviceGetNumFans", None)
        n = self._q(fn) if fn is not None else None
        if not n:
            return ()
        out = []
        try:
            get = nv._nvmlGetFunctionPointer("nvmlDeviceGetFanSpeedRPM")
            for i in range(int(n)):
                info = nv.c_nvmlFanSpeedInfo_t()
                info.version, info.fan = nv.nvmlFanSpeedInfo_v1, i
                if get(self.handle, ctypes.byref(info)) == 0:
                    out.append(int(info.speed))
        except Exception as e:
            self.errors["fan rpm"] = repr(e)[:90]
        return tuple(out)

    def _reader(self):
        if self._bg is None:
            self._bg = BackgroundReader(self._poll, 1.0, "gpu sensors")
        return self._bg

    REINIT_AFTER, REINIT_EVERY = 5, 30.0        # readings in a row with nothing; s between two tries
    _empty, _reinit_t = 0, -1e9

    def _recover(self):
        """Not one value came several times in a row: the graphics driver was updated or restarted, and
        the old connection never works again. Connect anew (before: N/A until Lmonitor was restarted)."""
        now = time.monotonic()
        if self._empty < self.REINIT_AFTER or now - self._reinit_t < self.REINIT_EVERY:
            return
        self._reinit_t = now
        try:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
            pynvml.nvmlInit()
            self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            from lmonitor import nvhot
            getattr(nvhot, "reset", lambda: None)()
            Logger.note("gpu", "connected to the graphics driver again")
        except Exception as e:
            self.errors["reconnect"] = repr(e)[:90]

    def _poll(self):
        use = temp = pw = clk = mem = fan = None
        if self.available:  # NVIDIA: NVML
            nv = pynvml
            u = self._q(nv.nvmlDeviceGetUtilizationRates)
            use = u.gpu if u is not None else None
            temp = self._q(nv.nvmlDeviceGetTemperature, nv.NVML_TEMPERATURE_GPU)
            w = self._q(nv.nvmlDeviceGetPowerUsage)
            pw = w / 1000 if w is not None else None
            clk = self._q(nv.nvmlDeviceGetClockInfo, nv.NVML_CLOCK_GRAPHICS)
            # v2 leaves out the memory the driver reserves for itself (about 240 MB
            # on an 8 GB card), which is what nvidia-smi and Task Manager report
            v2 = getattr(nv, "nvmlMemory_v2", None)
            m = self._q(nv.nvmlDeviceGetMemoryInfo, v2) if v2 is not None else None
            if m is None:
                m = self._q(nv.nvmlDeviceGetMemoryInfo)
            if m is not None and m.total:
                mem = (m.used / 1024**3, m.total / 1024**3)
            fn = getattr(nv, "nvmlDeviceGetFanSpeed", None)
            fan = self._q(fn) if fn is not None else None
            self.fan_rpms = self._nvml_fan_rpms()
            # 1.30.0: the hot spot - NVML has none; NVAPI gives it in one cheap call (~0.3 ms)
            try:
                from lmonitor import nvhot
                self.hot_c = nvhot.hot_spot()
            except Exception:
                self.hot_c = None
            # the driver's own answer to "is the clock held down because of heat?"
            # (software or hardware thermal slowdown); None when the driver does not say
            fn = (getattr(nv, "nvmlDeviceGetCurrentClocksEventReasons", None)
                  or getattr(nv, "nvmlDeviceGetCurrentClocksThrottleReasons", None))
            r = self._q(fn) if fn is not None else None
            self.thermal = None if r is None else bool(int(r) & self.THERMAL_BITS)
            self.power_limit = None if r is None else bool(int(r) & self.POWER_BITS)
            self._empty = self._empty + 1 if use is None and temp is None and mem is None else 0
            if self._empty:
                self._recover()
        self._cache = (use, temp, pw, clk, mem, fan)
        if self._lhm:       # AMD / Intel, or what NVML could not read: the sensor library
            with HW_LOCK:
                hw = self.host.gpu_hw
                if hw is not None:
                    hw.Update()

    def read(self, want, nvml_only=False):
        """(usage %, temp C, power W, clock MHz, (used GB, total GB)).

        `want` is the {key: visible} dict; None means unknown. nvml_only: never use the
        (slower) sensor library, and read 4 times a second for a moment (real-time charts).
        The values are at most one reading old; this call never waits for the driver."""
        use = temp = pw = clk = mem = None
        self._reader().poke(Hud.REALTIME_PERIOD if nvml_only else None)
        # the driver stopped answering: what is left in the cache is old - not shown as live
        self.stale = self._bg.stale()
        if self.available and not self.stale:
            u, t, p, c, m, _fan = self._cache
            use = u if want["g_use"] else None
            temp = t if want["g_temp"] else None
            pw = p if want["g_pow"] else None
            clk = c if want["g_clk"] else None
            mem = m if want["g_mem"] else None
        h = self.host
        if h.gpu_hw is not None and not (nvml_only and self.available):
            gaps = ((want["g_use"] and use is None)
                    or (want["g_temp"] and temp is None)
                    or (want["g_pow"] and pw is None)
                    or (want["g_clk"] and clk is None)
                    or (want["g_mem"] and mem is None))
            if gaps:
                if not self._lhm:                 # first time: the library is read from now on
                    self._lhm = True
                    try:
                        with HW_LOCK:
                            h.gpu_hw.Update()
                    except Exception:
                        Logger.error("gpu sensor library")
                try:
                    g, val, pos = h.gpu, h.value, h.positive
                    if want["g_use"] and use is None:
                        use = val(g.get("use"))
                    if want["g_temp"] and temp is None:
                        temp = pos(val(g.get("temp")))
                    if want["g_pow"] and pw is None:
                        pw = pos(val(g.get("pw")))
                    if want["g_clk"] and clk is None:
                        clk = pos(val(g.get("clk")))
                    if want["g_mem"] and mem is None:
                        used, total = val(g.get("mem_used")), val(g.get("mem_total"))
                        free = val(g.get("mem_free"))
                        if total is None and used is not None and free is not None:
                            total = used + free
                        if used is not None and total:
                            k = 1 / 1024 if total < 1e5 else 1 / 1024**3  # MB / bytes
                            mem = (used * k, total * k)
                except Exception:                 # the library was just closed (safe mode)
                    pass
        return use, temp, pw, clk, mem


# =============================================================== Memory
class MemoryReader:
    @staticmethod
    def ram():
        return psutil.virtual_memory()

    @staticmethod
    def swap():
        return psutil.swap_memory()


# =============================================================== RivaTuner (MSI Afterburner)
class RivaTuner:
    """MSI Afterburner's in-game overlay is drawn by RivaTuner Statistics Server (RTSS).
    RTSS hooks every program that draws with DirectX - Lmonitor's own windows too (the
    window and its overlays are drawn with Direct3D 11). Then RTSS tries to put its
    overlay into Lmonitor's windows as well, and Afterburner's overlay in the game
    misbehaves while Lmonitor is open.

    RTSS itself ships "do not hook this program" profiles for other monitoring tools
    (HWiNFO, FPS Monitor, Discord, Afterburner): a file Profiles/<program>.cfg with
    [Hooking] EnableHooking = 0. This writes the same one-line profile for Lmonitor.exe.
    Nothing else in RTSS is changed; the uninstaller removes the file again."""
    KEYS = (r"SOFTWARE\WOW6432Node\Unwinder\RTSS", r"SOFTWARE\Unwinder\RTSS")
    PROFILE = "[Hooking]\nEnableHooking\t\t= 0\n"

    @classmethod
    def folder(cls):
        """RTSS's install folder, or "" when it is not installed."""
        try:
            import winreg
        except ImportError:
            return ""
        for key in cls.KEYS:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                    d = winreg.QueryValueEx(k, "InstallDir")[0]
                    if d and os.path.isdir(d):
                        return d
            except OSError:
                continue
        return ""

    @classmethod
    def exclude(cls, exe="Lmonitor.exe", folder=None):
        """Make sure RTSS leaves this program alone. -> "excluded" / "already" /
        "no rtss" / an error text."""
        d = cls.folder() if folder is None else folder
        if not d:
            return "no rtss"
        path = os.path.join(d, "Profiles", exe + ".cfg")
        try:
            if os.path.exists(path):
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                if re.search(r"EnableHooking\s*=\s*0", text):
                    return "already"
                # a profile the user made: keep it, only switch hooking off
                if re.search(r"EnableHooking\s*=\s*\d", text):
                    text = re.sub(r"EnableHooking\s*=\s*\d", "EnableHooking\t\t= 0", text)
                elif "[Hooking]" in text:
                    text = text.replace("[Hooking]", "[Hooking]\nEnableHooking\t\t= 0", 1)
                else:
                    text = text.rstrip() + "\n" + cls.PROFILE
            else:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                text = cls.PROFILE
            with open(path, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(text)
            return "excluded"
        except OSError as e:
            return str(e)[:120] or type(e).__name__


# =============================================================== Start with Windows
class Autostart:
    """Start Lmonitor when the user signs in to Windows.

    Lmonitor needs administrator rights, and Windows does not start such programs from
    the usual "Run" list. So this makes a task in Windows' own Task Scheduler ("at log
    on", highest rights, also on battery). Nothing else is changed; switching the option
    off deletes the task. Lmonitor then starts hidden in the tray (--startup)."""
    TASK = "Lmonitor"

    @staticmethod
    def command():
        """(program, arguments) that starts this Lmonitor."""
        if getattr(sys, "frozen", False):
            return sys.executable, "--startup"
        return sys.executable, '-m lmonitor.qt --startup'

    @classmethod
    def xml(cls, user=None, exe=None, args=None, cwd=None):
        from xml.sax.saxutils import escape
        e, a = cls.command()
        exe, args = exe or e, a if args is None else args
        cwd = cwd or (os.path.dirname(exe) if getattr(sys, "frozen", False) else Paths.HERE)
        user = user or (os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")).strip("\\")
        return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Starts Lmonitor when you sign in (made by Lmonitor's "Start with Windows" option).</Description></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>{escape(user)}</UserId><Delay>PT8S</Delay></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{escape(user)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec><Command>{escape(exe)}</Command><Arguments>{escape(args)}</Arguments><WorkingDirectory>{escape(cwd)}</WorkingDirectory></Exec></Actions>
</Task>
"""

    @staticmethod
    def _schtasks(*args):
        r = subprocess.run([sys32("schtasks.exe")] + list(args), capture_output=True, text=True,
                           encoding=OEM, errors="replace", creationflags=0x08000000, timeout=20)
        return r.returncode, (r.stdout + r.stderr).strip()

    @classmethod
    def is_on(cls):
        try:
            return cls._schtasks("/Query", "/TN", cls.TASK)[0] == 0
        except Exception:
            return False

    @classmethod
    def points_here(cls):
        """Does the task start THIS Lmonitor.exe? (False if it is missing or points elsewhere,
        e.g. after the program was installed in another folder.)"""
        try:
            code, out = cls._schtasks("/Query", "/TN", cls.TASK, "/XML")
        except Exception:
            return False
        if code != 0:
            return False
        exe = cls.command()[0]
        return os.path.normcase(exe) in os.path.normcase(out) or exe.lower() in out.lower()

    @classmethod
    def repair(cls, wanted):
        """At every start of the installed program: the user wants Start with Windows but
        the task is gone or points to another program -> make it again (needs admin, which
        the installed Lmonitor has). Never from a source copy (it would take the task away
        from the installed one). -> (on, error)"""
        on = cls.is_on()
        if not wanted or not getattr(sys, "frozen", False) or not WinApi.is_admin():
            return on, ""
        if on and cls.points_here():
            return True, ""
        Logger.note("autostart", "the Windows task was %s - made again" % ("pointing elsewhere" if on else "missing"))
        err = cls.set(True)
        return cls.is_on(), err

    @classmethod
    def set(cls, on):
        """-> "" when done, else a short reason."""
        try:
            if not on:
                if not cls.is_on():
                    return ""
                code, out = cls._schtasks("/Delete", "/TN", cls.TASK, "/F")
                return "" if code == 0 else (out or "Windows refused")[-200:]
            import tempfile
            path = os.path.join(tempfile.gettempdir(), "lmonitor_task.xml")
            with open(path, "w", encoding="utf-16") as f:
                f.write(cls.xml())
            try:
                code, out = cls._schtasks("/Create", "/TN", cls.TASK, "/XML", path, "/F")
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
            if code == 0:
                return ""
            if not WinApi.is_admin():
                return "Needs administrator rights (start Lmonitor normally, then try again)"
            return (out or "Windows refused")[-200:]
        except Exception as e:
            Logger.error("autostart")
            return str(e)[:200] or type(e).__name__


# =============================================================== Program list
class _ProcEntry(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("prio", ctypes.c_long), ("flags", wintypes.DWORD),
                ("exe", ctypes.c_wchar * 260)]


def process_names():
    """Names of the running programs (Toolhelp snapshot through ctypes: other threads
    keep running while Windows answers, unlike psutil.process_iter)."""
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k.CreateToolhelp32Snapshot(0x2, 0)            # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    names = []
    try:
        e = _ProcEntry()
        e.size = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            names.append(e.exe)
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return names


def process_usage():
    """Every running program in ONE Windows call (NtQuerySystemInformation): {pid: (name,
    CPU time in 100 ns, working set bytes)}. A few milliseconds - asking each program on its
    own (psutil) took ~700 ms of CPU for 270 programs, every 10 s during a game, and held up
    Lmonitor's other threads (a felt stutter). Empty dict when Windows says no."""
    nt = ctypes.WinDLL("ntdll")
    nt.NtQuerySystemInformation.argtypes = [wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
                                            ctypes.POINTER(wintypes.ULONG)]
    nt.NtQuerySystemInformation.restype = ctypes.c_long
    size = 1 << 19
    for _ in range(6):
        buf = ctypes.create_string_buffer(size)
        need = wintypes.ULONG(0)
        st = nt.NtQuerySystemInformation(5, buf, size, ctypes.byref(need))     # SystemProcessInformation
        if st == 0:
            break
        if (st & 0xFFFFFFFF) != 0xC0000004:                                    # not "buffer too small"
            return {}
        size = max(size * 2, need.value + 65536)
    else:
        return {}
    base = ctypes.addressof(buf)
    out, off = {}, 0
    u64 = lambda o: ctypes.c_uint64.from_buffer(buf, o).value
    while True:
        nxt = ctypes.c_uint32.from_buffer(buf, off).value
        user, kern = u64(off + 40), u64(off + 48)
        ln = ctypes.c_uint16.from_buffer(buf, off + 56).value
        ptr = u64(off + 64)
        pid = u64(off + 80)
        ws = u64(off + 144)
        io = u64(off + 232) + u64(off + 240)              # bytes read + written (all devices)
        name = ""
        if ptr and ln and base <= ptr < base + size:
            name = ctypes.wstring_at(ptr, ln // 2)
        out[pid] = (name, user + kern, ws, io)
        if not nxt:
            break
        off += nxt
        if off >= size:
            break
    return out


# =============================================================== Anti-cheat safe mode
class SafeMode:
    """Games with kernel anti-cheat (Call of Duty / Warzone, Valorant, Fortnite...) look at
    what else runs on the PC. Lmonitor never touches a game (no injection, no reading of
    game memory), but its CPU sensors go through a kernel driver (PawnIO), and anti-cheat
    systems are known to dislike hardware-access drivers. While such a game runs, safe mode
    closes the sensor library - so the driver is not used at all - and stops looking at
    other programs. Nothing is hidden or disguised: Lmonitor just does less."""
    GAMES = {"cod.exe", "codhq.exe", "modernwarfare.exe", "blackopscoldwar.exe", "vanguard.exe",
             "valorant.exe", "valorant-win64-shipping.exe", "fortniteclient-win64-shipping.exe",
             "r5apex.exe", "r5apex_dx12.exe", "tslgame.exe", "rainbowsix.exe",
             "rainbowsix_vulkan.exe", "escapefromtarkov.exe", "destiny2.exe", "bf2042.exe",
             "bf6.exe", "thefinals.exe", "discovery.exe", "rustclient.exe", "dayz_x64.exe",
             "deltaforceclient-win64-shipping.exe", "marvel-win64-shipping.exe", "cs2.exe"}
    HELPERS = {"easyanticheat.exe", "easyanticheat_eos.exe", "beservice.exe", "beservice_x64.exe",
               "faceit.exe", "esportalclient.exe"}

    @classmethod
    def is_protected(cls, name):
        n = (name or "").lower()
        return n in cls.GAMES or n in cls.HELPERS or n.endswith("-cod.exe")

    @classmethod
    def running(cls):
        """Name of a protected game / anti-cheat program that runs now, or ""."""
        try:
            for name in process_names():
                if cls.is_protected(name):
                    return name
        except Exception:
            Logger.error("safe mode scan")
        return ""


# =============================================================== FPS (PresentMon)
class ChildJob:
    """A Windows job object: the helper programs put in it are closed by Windows when Lmonitor ends,
    however it ends (a crash, "End task"). The handle is kept for the whole run on purpose."""
    _job = None

    @classmethod
    def add(cls, proc):
        try:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateJobObjectW.restype = wintypes.HANDLE
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            if cls._job is None:
                job = k.CreateJobObjectW(None, None)
                info = ctypes.create_string_buffer(144)         # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (64-bit)
                ctypes.c_uint32.from_buffer(info, 16).value = 0x2000        # KILL_ON_JOB_CLOSE
                if not job or not k.SetInformationJobObject(job, 9, info, 144):
                    return False
                cls._job = job
            return bool(k.AssignProcessToJobObject(cls._job, int(proc._handle)))
        except Exception:
            return False                        # not possible here: as before


class PresentQueue:
    """Every program's presents straight from the graphics kernel: DxgKrnl event 469 (a present is put in
    the GPU's queue, once per frame) through a trace session of its own, read in this process.
    on_present(program id, context, QPC seconds). Needs administrator rights, as PresentMon does."""
    NAME = "LmonitorPresents"
    DXGKRNL = "802ec45a-1e99-4b83-9920-87c98277ba9d"
    ID = (469).to_bytes(2, "little")
    _CB = ctypes.WINFUNCTYPE(None, ctypes.c_void_p) if hasattr(ctypes, "WINFUNCTYPE") else None

    def __init__(self, on_present):
        self.on_present = on_present
        self.events = 0
        self._session = self._trace = None
        self._freq = 1e7

    @classmethod
    def _props(cls):
        buf = ctypes.create_string_buffer(120 + 2048)           # EVENT_TRACE_PROPERTIES + the names
        struct.pack_into("<I", buf, 0, len(buf))
        struct.pack_into("<II", buf, 40, 1, 0x20000)            # clock: QPC; WNODE_FLAG_TRACED_GUID
        struct.pack_into("<III", buf, 48, 64, 16, 64)           # 64 KB buffers, 16 to 64 of them
        struct.pack_into("<II", buf, 64, 0x100, 1)              # real time; flushed at least once a second
        struct.pack_into("<II", buf, 112, 0, 120)
        return buf

    def start(self):
        """-> False when Windows does not allow it."""
        try:
            import uuid
            a = self._adv = ctypes.WinDLL("advapi32", use_last_error=True)
            U64, U32, P = ctypes.c_uint64, ctypes.c_uint32, ctypes.c_void_p
            a.StartTraceW.argtypes = [P, ctypes.c_wchar_p, P]
            a.EnableTraceEx2.argtypes = [U64, P, U32, ctypes.c_ubyte, U64, U64, U32, P]
            a.ControlTraceW.argtypes = [U64, ctypes.c_wchar_p, P, U32]
            a.OpenTraceW.argtypes, a.OpenTraceW.restype = [P], U64
            a.ProcessTrace.argtypes = [P, U32, P, P]
            a.CloseTrace.argtypes = [U64]
            a.ControlTraceW(0, self.NAME, self._props(), 1)     # one that a crash left behind
            h = U64(0)
            if a.StartTraceW(ctypes.byref(h), self.NAME, self._props()) != 0:
                return False
            self._session = h.value
            guid = ctypes.create_string_buffer(uuid.UUID(self.DXGKRNL).bytes_le, 16)
            if a.EnableTraceEx2(h, guid, 1, 4, 0x8000000, 0, 0, None) != 0:      # keyword "Present"
                self.stop()
                return False
            f = ctypes.c_int64(0)
            ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(f))
            self._freq = float(f.value or 1e7)
            self._cb = self._CB(self._event)
            self._name = ctypes.create_unicode_buffer(self.NAME)
            log = self._log = ctypes.create_string_buffer(448)  # EVENT_TRACE_LOGFILEW
            struct.pack_into("<Q", log, 8, ctypes.addressof(self._name))
            struct.pack_into("<I", log, 28, 0x100 | 0x1000 | 0x10000000)     # real time, raw clock, event records
            struct.pack_into("<Q", log, 424, ctypes.cast(self._cb, ctypes.c_void_p).value)
            t = a.OpenTraceW(log)
            if t == 2 ** 64 - 1:
                self.stop()
                return False
            self._trace = t
            threading.Thread(target=self._read, args=(t,), name="present queue", daemon=True).start()
            return True
        except Exception:
            Logger.error("present queue")
            self.stop()
            return False

    def _read(self, t):
        self._adv.ProcessTrace(ctypes.byref(ctypes.c_uint64(t)), 1, None, None)      # returns when it is stopped

    def _event(self, rec, _at=ctypes.string_at, _un=struct.unpack_from):
        # called for every event of the session (a few thousand a second): the wrong ones leave at once
        if _at(rec + 40, 2) != self.ID:
            return
        try:
            h = _at(rec, 104)                                   # EVENT_RECORD
            self.events += 1
            data = _un("<Q", h, 96)[0]
            chain = _un("<Q", _at(data, 8))[0] if data and _un("<H", h, 86)[0] >= 8 else 0
            self.on_present(_un("<I", h, 12)[0], chain, _un("<q", h, 16)[0] / self._freq)
        except Exception:
            Logger.error("present queue event")

    def stop(self):
        s, self._session = self._session, None
        t, self._trace = self._trace, None
        try:
            if s is not None:
                self._adv.ControlTraceW(s, None, self._props(), 1)
            if t is not None:
                self._adv.CloseTrace(t)
        except Exception:
            pass


class FpsMonitor:
    IGNORE = {"dwm.exe", "explorer.exe", "lmonitor.exe", "systemmonitor.exe", "python.exe",
              "pythonw.exe", "presentmon.exe"}
    # drawn often but never a game (also ignored by game sessions)
    NOT_GAMES = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
                 "msedgewebview2.exe", "searchhost.exe", "startmenuexperiencehost.exe",
                 "shellexperiencehost.exe", "textinputhost.exe", "applicationframehost.exe"}

    class ProcData:
        __slots__ = ("recent", "graph", "total_ms", "count", "last", "low",
                     "low_time", "name", "hist", "clock", "held", "held_hud", "modes",
                     "chain", "chain_n", "chain_t", "seen", "fresh")

        def __init__(self):
            self.recent = deque()  # (frame time, ms) of the last 60 seconds
            self.clock = 0.0       # time of this program's newest frame (see _reader)
            self.graph = deque(maxlen=Theme.GRAPH_POINTS)
            self.total_ms = 0.0
            self.count = 0
            self.last = 0.0
            self.low = None
            self.low_time = 0.0
            self.name = ""
            self.hist = [0] * 4001   # frame times in 0.25 ms steps (sessions)
            self.held = None         # (time, fps, last frame ms): the bar's last good reading
            self.held_hud = None     # (time, fps, worst ms or None): the graph overlay's
            self.modes = {}          # how Windows showed the frames (PresentMode) -> frames
            self.chain = None        # 1.30.0: the swap chain the numbers follow (the game's main one)
            self.chain_n = {}        # swap chain -> frames in the current second
            self.chain_t = 0.0       # start of that second
            self.seen = False        # its first frame came
            self.fresh = 0.0         # when it came to the front

    LAG_KEEP = 2.0          # s of arrival delays looked at by lag() (1.40.0: was 4; one late batch kept the
                            # frame-time line up to a second behind for 4 s)
    LAG_MAX = 4.5           # s; frames can arrive this late when the PC is very busy
    ALIVE = 5.0             # s without new frames before a program counts as "not drawing"
    HOLD = 1.0              # s the last good number stays when a batch of frames is late (1.40.0: was 5)
    # 1.28.2: the FPS number is measured over the NEWEST frames (the last FPS_WINDOW s of them).
    # Before, it was the second ending at now - lag(), and lag() is the WORST delay of the last
    # 4 s (up to 4.5 s): one late batch kept the number seconds behind the game, so a sudden drop
    # showed up 2-5 s later; a game that stopped drawing kept its last number for HOLD (5 s).
    FPS_WINDOW = 0.25       # s of the newest frames the FPS number is measured over (1.30.0: was 0.5,
                            # set for frames that came once a second; now they come every ~0.1 s)
    STALL_SLACK = 0.25      # s past the usual delivery delay before "no new frame" counts as a stall
    # 1.30.0, the real cause of the late numbers: PresentMon's Windows trace session (ETW) has no
    # flush timer and 64 KB buffers, so Windows handed the frames over only when a buffer was full
    # or once a second - the overlay was always ~1 s (a whole batch) behind the game. While an
    # overlay shows a game's frames, Lmonitor now asks Windows to hand over the session's buffers
    # every FLUSH_PERIOD (one cheap system call); PresentMon itself writes out what it got every
    # 100 ms. Frames then arrive ~0.1 - 0.2 s after they were drawn instead of up to ~1 s.
    # 1.30.1: Avg and 1% low follow the game too: both are measured over the newest STATS_WINDOW s
    # of frames, on every reading. Before, Avg was the average of EVERY frame since PresentMon
    # first saw the program (menus, loading screens, alt-tab - it hardly moved after a few
    # minutes), and 1% low was worked out only every 2 s over the last 60 s.
    STATS_WINDOW = 3.0      # s (1.40.0: was 10, Avg was seconds behind every change; now the same as 1% low)
    # 1.40.0: 1% low = the FPS that 99 % of the newest frames reach (the 99th percentile frame time, as
    # graphics driver overlays show it), over the newest LOW_WINDOW s. Before, it was the average of the
    # slowest 1 %: with ~600 frames that is 6 frames, so a single hitch of half a second held the number
    # at "12" for 10 s while the game ran at a steady 60.
    LOW_WINDOW = 3.0        # s
    LOW_FRAMES = 30         # fewer frames than this in it: no 1% low (it would be a guess)
    BUSY, BUSY_S = 5, 2.0   # a program in front is followed once it drew BUSY frames in BUSY_S s: an app that
                            # is only repainted now and then (a chat, an editor) is not a game at "1 FPS"
    # a trace session of Lmonitor's own: another program that starts PresentMon with its usual session
    # name (several FPS tools do) ended Lmonitor's frames, or the other way round
    SESSION = "LmonitorFrames"
    FLUSH_PERIOD = 0.02     # s (a fraction of a millisecond a call). Measured in a 100 FPS game: frames
                            # arrive 111 ms after they were drawn (40 ms: 137, 100 ms: 233)
    # Windows can get into a state in which the very events PresentMon lives on (DXGI Present and a few of
    # the graphics kernel) are not sent to anybody, while all others are: PresentMon runs, gives nothing
    # and does not say so (measured 2026-12-12 with a raw trace). Then the frames are read directly from
    # the graphics kernel's present queue (PresentQueue); PresentMon gets a new try now and then.
    DRY_DIRECT = 1.5                        # s without a line while FPS is wanted: read directly
    DRY_AGAIN = 0.4                         # ... when PresentMon gave none before: at once
    DRY_FIRST, DRY_MOST = 60.0, 900.0       # ... before PresentMon is started again (doubles)
    OLD_SESSION = "PresentMon"              # the name Lmonitor used up to 1.31; killed with it, it stayed
    _dry = 0
    _lines = 0
    FLUSH_WANTED = 1.5      # s after the last overlay reading the flushing stops (nothing shows FPS)

    def __init__(self):
        self.lock = threading.Lock()
        self.procs = {}
        self.proc = None
        self.status = ""
        self._lags = deque()   # (arrival time, how late the frame arrived)
        self._target = None    # the game the overlays follow (see target())
        self._before = self._front = None      # the one before it; the program in front
        self._direct_last, self._names = {}, {}        # (program, chain) -> its last present; names
        self._want_t = 0.0     # last time an overlay asked for the numbers (flushing, see _flusher)
        self.flushes = 0       # successful flushes (tests, diagnostics)
        atexit.register(self.stop)

    def target(self, now=None):
        """The program whose frames the overlays show: the one in front when it draws frames;
        when something else is in front for a moment (alt-tab, a launcher, the overlay itself)
        the game it showed before, while that game keeps drawing. Call with the lock held.
        Before, every moment without the game in front - or a batch of frames that came 2 s
        late on a busy PC - showed "N/A"."""
        now = time.time() if now is None else now
        fg = WinApi.foreground_pid()
        p = self.procs.get(fg)
        if fg != self._front:
            self._front = fg
            if p is not None:       # it came to the front: Avg and 1% low start again (in the background
                p.fresh = now       # games are slowed down, those frames held both numbers down for seconds)
        if p is not None and now - p.last <= self.ALIVE and p.name.lower() not in self.NOT_GAMES:
            busy = self._busy(p, now)
            if fg != self._target and busy:
                self._before, self._target = self._target, fg
            if fg == self._target:
                b = self.procs.get(self._before)
                if busy or b is None or b is p or not self._busy(b, now):
                    return fg, p
                self._before, self._target = None, self._before     # idle: back to the game that still draws
        t = self._target
        p = self.procs.get(t) if t is not None else None
        if p is not None and now - p.last <= self.ALIVE:
            return t, p
        return None, None

    def _busy(self, p, now):
        """Does it draw steadily - and long enough that its line has two points to show?"""
        end = now - self._lag_kept
        n = old = 0
        for t, _ms in reversed(p.recent):
            if t < end - self.BUSY_S:
                break
            n, old = n + 1, old + (t <= end)
            if n >= self.BUSY and old >= 2:
                return True
        return False

    def _trail_back(self, p, end):
        """(time, ms) of the frames the line shows, newest first: those of the program followed now, and
        before the moment it was switched to those of the one followed then. (The line was wiped and
        filled up again at every switch between a game and another window.) Call with the lock held."""
        tr = self._trail
        if tr is None:
            tr = self._trail = []               # [program, followed from], oldest first
        if not tr or tr[-1][0] is not p:
            last = tr[-1][0].recent[-1][0] if tr and tr[-1][0].recent else 0.0
            tr.append((p, min(end, last) if end - last < 5.0 else 0.0))
            while len(tr) > 1 and (len(tr) > 8 or tr[1][1] < end - 5.0):
                del tr[0]
        upto = end
        for q, start in reversed(tr):
            for f in reversed(q.recent):
                if f[0] <= start:
                    break
                if f[0] <= upto:
                    yield f
            if start <= 0.0:
                return
            upto = start

    # ---- process control
    @property
    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        if self.alive:
            return
        if not os.path.exists(Paths.PRESENTMON):
            self.status = "PresentMon.exe not found"
            return
        self._free_old_session()
        try:
            # Only frame times are read: GPU-work and input tracking are switched off
            # (fewer Windows trace events while a game runs), and programs that are
            # never games are left out (fewer lines for Lmonitor to read).
            skip = []
            for name in sorted(self.IGNORE | self.NOT_GAMES):
                skip += ["--exclude", name]
            self.proc = subprocess.Popen(
                [Paths.PRESENTMON, "--output_stdout", "--no_console_stats", "--qpc_time_ms",
                 "--session_name", self.SESSION, "--stop_existing_session", "--no_track_gpu", "--no_track_input"] + skip,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", bufsize=1,
                creationflags=0x08000000 | 0x4000)  # no window, below normal
            ChildJob.add(self.proc)             # it never outlives Lmonitor, also after a crash
        except Exception as e:
            self.proc = None
            self.status = f"PresentMon error: {e}"[:60]
            return
        self.status = "PresentMon: waiting for data"
        self._lines, self._started, self._line_t = 0, time.time(), 0.0
        threading.Thread(target=self._reader, args=(self.proc,),
                         daemon=True).start()
        threading.Thread(target=self._flusher, args=(self.proc,), daemon=True).start()

    @classmethod
    def flush_session(cls, name=None):
        """Ask Windows to hand over the trace session's buffers now (ControlTraceW, FLUSH).
        -> the Windows error code (0 = done). Needs the same rights PresentMon has (admin)."""
        import ctypes
        size = 120 + 2 * 1024                       # EVENT_TRACE_PROPERTIES + room for the names
        buf = ctypes.create_string_buffer(size)
        ctypes.c_uint32.from_buffer(buf, 0).value = size       # Wnode.BufferSize
        ctypes.c_uint32.from_buffer(buf, 116).value = 120      # LoggerNameOffset
        ctypes.c_uint32.from_buffer(buf, 112).value = 120 + 1024   # LogFileNameOffset
        fn = ctypes.windll.advapi32.ControlTraceW
        fn.argtypes = [ctypes.c_uint64, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        return fn(0, name or cls.SESSION, buf, 3)              # 3 = EVENT_TRACE_CONTROL_FLUSH

    def _free_old_session(self):
        """An older Lmonitor that was killed (by its update) left its trace session running: it takes one
        of Windows' few places until a restart. Ended when no program that could own it runs."""
        try:
            names = [n.lower() for n in process_names()]
            if not any(n.startswith(("presentmon", "capframex", "frameview")) and n != "presentmonservice.exe" for n in names):
                self.stop_session(self.OLD_SESSION)
        except Exception:
            pass

    def _restart_if_dead(self, proc, now):
        """-> True when PresentMon was ended so that ensure_fps starts it again: its session is gone, or
        it never got a line although FPS is wanted (see DRY_FIRST)."""
        gone = self.flush_session() == 4201                     # ERROR_WMI_INSTANCE_NOT_FOUND
        wanted = now - self._want_t <= self.FLUSH_WANTED
        silent = now - max(self._started, self._line_t) if wanted else 0.0
        # (30 s from its start on: a loading screen draws nothing - it was ended and started every 2 s)
        if self.direct is not None and now - self._direct_t > 30 and not any(
                now - p.last < 30 for p in list(self.procs.values())):
            d, self.direct = self.direct, None      # nothing draws any more (the desktop): stop listening
            d.stop()
        if (silent > (self.DRY_AGAIN if self._was_dry and self._lines <= 1 else self.DRY_DIRECT) and self.direct is None and not (gone and now - self._started > 5)
                and self._program_in_front()):
            d = PresentQueue(self._direct_frame)
            if d.start():
                first = not self._was_dry
                self.direct, self._was_dry, self._direct_t = d, True, now
                self.status = "reading frames directly (PresentMon gives none)"
                if first:
                    Logger.note("fps", "PresentMon gives no frames - read directly from Windows' present queue")
        wait = min(self.DRY_MOST, self.DRY_FIRST * 2 ** self._dry)
        # while the frames are read directly nothing is missing: PresentMon is not started again then (the
        # numbers stood still and came late for seconds each time, 1, 3, 7 and 15 minutes into a game)
        dry = not self._lines and now - self._started > wait and wanted and self.direct is None
        if not (gone and now - self._started > 5) and not dry:
            return False
        self._dry += 1
        Logger.note("fps", "PresentMon is started again: " + ("its trace session was ended by another program" if gone
                    else "it gave no frames"))
        self._end(proc)
        return True

    def _end(self, p):
        """PresentMon first, its trace session after it: never both at once on the same session."""
        try:
            p.terminate()
            p.wait(1.0)
        except Exception:
            pass
        try:
            self.stop_session()
        except Exception:
            pass

    # ---- frames without PresentMon
    direct = None
    _direct_t = 0.0         # when reading directly began
    _was_dry = False        # PresentMon gave nothing before (since Lmonitor started)
    _line_t = 0.0           # when PresentMon last gave a line

    def _program_in_front(self):
        """Is a program in front that could be a game (not the desktop, a browser or Lmonitor)?"""
        try:
            n = psutil.Process(WinApi.foreground_pid()).name().lower()
            return n not in self.IGNORE and n not in self.NOT_GAMES
        except Exception:
            return False

    def _direct_frame(self, pid, chain, qpc):
        """One present of a program (PresentQueue): the frame time is the time since its last one."""
        last = self._direct_last.get((pid, chain))
        self._direct_last[(pid, chain)] = qpc
        if last is None or qpc <= last:
            return
        name = self._names.get(pid)
        if name is None:
            if len(self._names) > 300:
                self._names.clear()
                self._direct_last.clear()
            try:
                name = psutil.Process(pid).name()
            except Exception:
                name = "?"
            self._names[pid] = name
        if name == "?" or name.lower() in self.IGNORE or name.lower() in self.NOT_GAMES:
            return
        now = time.time()
        self._frame(pid, name, (qpc - last) * 1000.0, now, min(now, qpc + now - time.perf_counter()), chain, None)

    @classmethod
    def stop_session(cls, name=None):
        """End the Windows trace session (ControlTraceW, STOP). PresentMon ends by itself then. Killing
        it alone left the session running inside Windows after Lmonitor was closed."""
        import ctypes
        size = 120 + 2 * 1024
        buf = ctypes.create_string_buffer(size)
        ctypes.c_uint32.from_buffer(buf, 0).value = size
        ctypes.c_uint32.from_buffer(buf, 116).value = 120
        ctypes.c_uint32.from_buffer(buf, 112).value = 120 + 1024
        fn = ctypes.windll.advapi32.ControlTraceW
        fn.argtypes = [ctypes.c_uint64, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        return fn(0, name or cls.SESSION, buf, 1)              # 1 = EVENT_TRACE_CONTROL_STOP

    FORGET = 60.0           # s without a frame before a program's frames are let go

    def forget_old(self, now=None):
        """Programs that stopped drawing: their kept frames are freed (before, only while an overlay
        showed FPS; with just the game sessions on, every program ever seen stayed in memory)."""
        now = time.time() if now is None else now
        with self.lock:
            for k in [k for k, v in self.procs.items() if now - v.last > self.FORGET]:
                del self.procs[k]

    def _flusher(self, proc):
        """While an overlay shows a game's frames: flush the trace session every FLUSH_PERIOD.
        Nothing on screen asks for FPS, or no program draws frames: it only checks twice a second."""
        fails, swept, checked = 0, time.time(), time.time()
        while proc is self.proc and proc.poll() is None:
            now = time.time()
            if not 0 <= now - swept < 30:
                swept = now
                self.forget_old(now)
            if now - checked >= (2 if self.direct is not None or now - self._want_t > self.FLUSH_WANTED
                                 or now - self._line_t < 1 else 0.4):
                checked = now
                try:
                    if self._restart_if_dead(proc, now):
                        return
                except Exception:
                    Logger.error("fps watch")
            busy = now - self._want_t <= self.FLUSH_WANTED and any(
                now - p.last <= self.ALIVE for p in list(self.procs.values()))
            if busy and fails < 20:
                try:
                    rc = self.flush_session()
                    if self.direct is not None:
                        rc = self.flush_session(self.direct.NAME)
                except Exception:
                    rc = -1
                if rc == 0:
                    self.flushes += 1
                    fails = 0
                else:
                    fails += 1                      # no rights / no session: stop trying after a while
                time.sleep(self.FLUSH_PERIOD)
            else:
                time.sleep(0.5)

    def stop(self):
        p, self.proc = self.proc, None
        if p is not None:
            self._end(p)
        d, self.direct = self.direct, None
        if d is not None:
            d.stop()
        with self.lock:
            self.procs.clear()
        self.status = ""

    # ---- reading the CSV that PresentMon prints
    def _reader(self, proc):
        i_app = i_pid = i_ft = i_mode = i_qpc = i_sc = None
        for line in proc.stdout:
            if proc is not self.proc:
                return
            parts = line.strip().split(",")
            if i_ft is None:  # waiting for the CSV header
                low = [p.strip().lower() for p in parts]
                if "application" in low and "processid" in low:
                    i_app, i_pid = low.index("application"), low.index("processid")
                    i_mode = low.index("presentmode") if "presentmode" in low else None
                    # --qpc_time_ms: when the frame really started (QPC in ms, the clock of
                    # time.perf_counter) - the exact time of each frame, however late it arrives
                    i_qpc = next((low.index(c) for c in ("cpustartqpctime", "cpustartqpctimeinms") if c in low), None)
                    i_sc = low.index("swapchainaddress") if "swapchainaddress" in low else None
                    for name in ("msbetweenpresents", "frametime"):
                        if name in low:
                            i_ft = low.index(name)
                            break
                    self.status = ("PresentMon: running" if i_ft is not None
                                   else "PresentMon: frametime column missing")
                    self._lines, self._dry = 1, 0
                    if i_ft is None:
                        return
                elif line.strip():
                    self.status = "PresentMon: " + line.strip()[:48]
                continue
            try:
                if parts[i_app].strip().lower() in self.IGNORE:
                    continue
                pid = int(parts[i_pid])
                ms = float(parts[i_ft])
            except (ValueError, IndexError):
                continue
            if ms <= 0:
                continue
            now = time.time()
            self._line_t = now
            d = self.direct
            if d is not None:                   # PresentMon gives frames again
                self.direct = None
                d.stop()
                self.status = "PresentMon: running"
            t = None
            if i_qpc is not None:
                try:
                    # its end (= the next frame's start), moved from the QPC clock to time.time()
                    t = (float(parts[i_qpc]) + ms) / 1000.0 + (now - time.perf_counter())
                except (ValueError, IndexError):
                    t = None
            self._frame(pid, parts[i_app].strip(), ms, now, t,
                        parts[i_sc].strip() if i_sc is not None and i_sc < len(parts) else None,
                        parts[i_mode].strip()[:40] if i_mode is not None and i_mode < len(parts) else None)
        if proc is self.proc:
            self.status = "PresentMon: stopped"

    def _frame(self, pid, name, ms, now, t, chain, mode):
        """One frame of a program: ms its frame time, t when it ended (time.time(), None = not known)."""
        with self.lock:
            p = self.procs.get(pid)
            if p is None:
                p = self.procs[pid] = self.ProcData()
            p.name = name
            p.last = now
            first, p.seen = not p.seen, True
            if first and ms > 250:              # it runs from before the program was looked at (loading,
                return                          # minutes of pause): not a frame time
            # 1.30.0: a program can draw to more than one swap chain (a second window, a launcher, a
            # video layer). Each has its own frame times; mixed together they gave a wrong FPS (two
            # chains at 60 = "120") and a jumpy frame time. The numbers follow the chain with the most
            # frames in the last second; the others are left out.
            if chain is not None and not self._main_chain(p, chain, now):
                return
            p.hist[min(4000, int(ms * 4))] += 1
            if mode is not None:
                p.modes[mode] = p.modes.get(mode, 0) + 1
            # Frames come from Windows' event tracing in batches; the time one arrives is not the time
            # of the frame. Its own time is exact (QPC), else the previous frame's time + its frame
            # time, never later than its arrival. (With arrival times a quarter second could have "no
            # frames": the graph overlay showed "--" and holes at a steady 143 FPS.)
            if t is not None:
                t = min(t, now) if now - 8.0 <= t <= now + 0.05 else None          # else: not that clock
            if t is None:
                t = p.clock + ms / 1000.0 if p.clock else now
                if t > now or t < now - 8.0:          # first frame / after a pause: start again
                    t = now
            p.clock = t
            self._lags.append((now, now - t))
            while self._lags and self._lags[0][0] < now - self.LAG_KEEP:
                self._lags.popleft()
            if ms > self.ALIVE * 1000.0:
                # it did not draw for seconds (minimized, loading): a pause, not a frame time. It made Avg
                # and 1% low wrong until it was out of their window; they start again after it
                p.recent.clear()
            else:
                p.recent.append((t, ms))
            p.graph.append(ms)
            p.total_ms += ms
            p.count += 1
            cut = now - 60
            while p.recent and p.recent[0][0] < cut:
                p.recent.popleft()

    @staticmethod
    def _main_chain(p, sc, now):
        """Count this frame for its swap chain; -> True if it belongs to the main one."""
        if now - p.chain_t >= 1.0:                  # a new second: the busiest chain leads
            if p.chain_n:
                best = max(p.chain_n, key=p.chain_n.get)
                if p.chain is None or p.chain_n[best] > p.chain_n.get(p.chain, 0):
                    p.chain = best
            p.chain_n = {}
            p.chain_t = now
        p.chain_n[sc] = p.chain_n.get(sc, 0) + 1
        if p.chain is None:
            p.chain = sc
        return sc == p.chain

    # ---- for game sessions
    def current(self):
        """-> (pid, program name) of the program in front if it draws frames."""
        pid = WinApi.foreground_pid()
        with self.lock:
            p = self.procs.get(pid)
            if p is None or time.time() - p.last > self.ALIVE or not p.name:
                return None
            return pid, p.name

    def recent(self, pid, within):
        """Did this program draw a frame in the last `within` seconds?"""
        with self.lock:
            p = self.procs.get(pid)
            return p is not None and time.time() - p.last <= within

    def lag(self):
        """How late frames arrive from PresentMon now (s): what 95 of 100 frames of the last LAG_KEEP
        seconds stayed under. Numbers are measured up to `now - lag()`, where the frames are in."""
        lags = getattr(self, "_lags", None)
        if not lags:
            return 0.0
        with self.lock:
            cut = time.time() - self.LAG_KEEP
            ds = sorted(d for a, d in lags if a >= cut)
        if len(ds) < 10 and self._lag_kept:
            return self._lag_kept       # too few frames to tell (1 FPS): it jumped with every frame
        worst = ds[min(len(ds) - 1, int(len(ds) * 0.95))] if ds else 0.0
        self._lag_kept = min(self.LAG_MAX, worst + 0.05) if worst > 0 else 0.0
        return self._lag_kept

    _lag_kept = 0.0
    _before = _front = _target = _trail = None

    def _newest(self, p, now, lag):
        """(frames, their total ms, newest frame ms) of the newest FPS_WINDOW s of frames, ending
        at the newest frame there is. When no new frame came for longer than frames usually take
        to arrive (lag) plus a little, the game is stuck on a frame: that time counts as the frame
        it is still drawing, so the number falls at once instead of keeping the old one.
        Call with the lock held."""
        if not p.recent:
            return 0, 0.0, 0.0
        newest = p.recent[-1][0]
        cnt, total, last = 0, 0.0, p.recent[-1][1]
        for t, ms in reversed(p.recent):
            if newest - t >= self.FPS_WINDOW and cnt:
                break
            cnt += 1
            total += ms
        if now - newest - lag > self.STALL_SLACK:
            total += (now - newest - lag) * 1000.0
        return cnt, total, last

    def recent_stats(self, since, fps_window=1.0):
        """Program in front: (FPS of the newest frames, worst frame time in ms of the frames since
        `since`), or None when it draws no frames. Cheap: reads the kept frame list. `since` is
        moved back by the newest frame's age, onto the frames' own clock (see _reader)."""
        now = time.time()
        self._want_t = now
        lag = self.lag()
        with self.lock:
            pid, p = self.target(now)
            if p is None:
                return None
            cnt, total, _last = self._newest(p, now, lag)
            worst = None
            if p.recent:
                since = since - (now - p.recent[-1][0])
                for t, ms in reversed(p.recent):
                    if t < since:
                        break
                    if worst is None or ms > worst:
                        worst = ms
            if cnt:
                p.held_hud = (now, 1000.0 * cnt / total, worst)
                return 1000.0 * cnt / total, worst
            if p.held_hud and now - p.held_hud[0] <= self.HOLD:
                return p.held_hud[1], None       # frames are late: keep the last good number
        return None

    @classmethod
    def low_now(cls, times):
        """1% low of frame times (ms, newest first): see LOW_WINDOW. None with fewer than LOW_FRAMES."""
        if len(times) < cls.LOW_FRAMES:
            return None
        n, span = 0, 0.0
        for ms in times:
            n, span = n + 1, span + ms
            if span >= cls.LOW_WINDOW * 1000.0:
                break
        k = n // 100
        at = heapq.nlargest(k + 1, times[:n])[-1]       # the slowest 1 % are above it
        return 1000.0 / at if at > 0 else None

    def counters(self, pid):
        """-> (frames, total ms, histogram copy, present modes copy) since PresentMon first saw it."""
        with self.lock:
            p = self.procs.get(pid)
            return None if p is None else (p.count, p.total_ms, list(p.hist), dict(p.modes))

    @staticmethod
    def lows(hist, n):
        """1% / 0.1% low FPS from a frame-time histogram of n frames."""
        out = {"low1": None, "low01": None}
        for key, frac in (("low1", 0.01), ("low01", 0.001)):
            k = max(1, int(n * frac))
            taken, tot = 0, 0.0
            for b in range(len(hist) - 1, -1, -1):
                c = hist[b]
                if c:
                    use = min(c, k - taken)
                    tot += use * (b + 0.5) / 4.0
                    taken += use
                    if taken >= k:
                        break
            if taken and tot > 0:
                out[key] = 1000.0 * taken / tot
        return out

    # ---- numbers for the program in front (the game)
    GRAPH_MAX = 4000        # frames at most in a time-window graph (graph_secs)
    graph_ms = 0.0          # 1.40.0: the moment (ms) the graph's right edge is placed at on the screen's clock
    _graph_lag = None
    graph_gap = 0.0         # 1.31.5: s from the newest graphed frame to the graph's right edge

    def snapshot(self, want_graph, graph_secs=None):
        """-> (fps, average, 1% low, last frametime, graph list) or None.
        graph_secs (1.31.5, the Card): the graph holds every frame of the newest graph_secs seconds
        (on the frames' own clock, up to GRAPH_MAX) instead of the newest GRAPH_POINTS frames, and
        graph_gap is set to how long ago (s) the newest of them ended - so a graph with a fixed time
        scale can place them exactly. Without it nothing changes."""
        now = time.time()
        self._want_t = now                   # FPS is shown: keep the frames coming quickly
        lag = self.lag()
        end = now - lag                      # the graph scrolls on the frames' own clock (see _reader)
        times = None
        with self.lock:
            for k in [k for k, v in self.procs.items() if now - v.last > 10]:
                del self.procs[k]
            pid, p = self.target(now)
            if p is None:
                return None
            cnt, total, last = self._newest(p, now, lag)
            if cnt:
                fps = 1000.0 * cnt / total
                # 1.30.0: the frame time of the same newest frames (it was the single last frame:
                # a number that jumped every reading and did not match the FPS next to it)
                last = total / cnt
                p.held = (now, fps, last)
            elif p.held and now - p.held[0] <= self.HOLD:
                _, fps, last = p.held           # frames are late: keep the last good number
            else:
                return None
            # Avg and 1% low of the newest STATS_WINDOW s of frames (on the frames' own clock)
            newest = p.recent[-1][0] if p.recent else now
            times = []
            for t, ms in reversed(p.recent):
                if newest - t > self.STATS_WINDOW:
                    break
                if t < p.fresh and len(times) >= self.LOW_FRAMES:
                    break
                times.append(ms)
            tot = sum(times)
            avg = 1000.0 * len(times) / tot if tot > 0 else fps
            # the graph moves on the frames' own clock too, so it scrolls evenly instead
            # of jumping a whole second at a time when a batch of frames arrives
            graph = None
            if want_graph:
                graph = []
                if graph_secs:
                    newest_t = None
                    for t, ms in self._trail_back(p, end):
                        if newest_t is None:
                            newest_t = t
                        graph.append(ms)
                        if end - t > graph_secs or len(graph) >= self.GRAPH_MAX:
                            break           # (one frame older than the span: the line reaches the left edge)
                    self.graph_gap = max(0.0, end - newest_t) if newest_t is not None else 0.0
                    # how late frames arrive changes a little all the time; followed slowly (10 ms a
                    # reading), so the same frame stays at the same place when the next picture comes
                    g = self._graph_lag
                    g = lag if g is None or abs(lag - g) > 0.5 else g + max(-0.01, min(0.01, lag - g))
                    self._graph_lag = g
                    self.graph_ms = (end + g - 0.06) * 1000.0      # never ahead of the screen's clock
                else:
                    for t, ms in reversed(p.recent):
                        if t <= end:
                            graph.append(ms)
                            if len(graph) >= Theme.GRAPH_POINTS:
                                break
                graph.reverse()
        low = self.low_now(times)               # outside the lock
        with self.lock:
            p.low = low
        return fps, avg, low, last, graph


# =============================================================== What's new
class WhatsNew:
    """What a version added, shown once after installing it: a box in the middle of the
    window with a short animation per item (lmonitor/qt/qml/components/WhatsNew.qml).

    For a new feature release add an entry at the top: version, the version it is compared
    with, and one slide per change. "art" picks the animation (netusage, hours, meter,
    frametime, smooth - or "generic"); "kind" is "new" or "fix". A version without an entry
    shows nothing. Texts are English; Persian ones are in fa.js."""
    ENTRIES = (
        {"version": "1.40.2", "since": "1.40.1", "slides": (
            {"art": "pipes", "kind": "new", "title": "Each laptop drawn from its own inside",
             "text": "26 laptop families now have their own drawing, made from photos of their real inside: fans, fins, heat pipes, memory, drives and battery where they really are. Asus, Lenovo, HP, Dell and Acer, from older best-sellers to gaming laptops. A model that is not in the list shows its parts only, with no made-up cooler."},
            {"art": "yourpc", "kind": "fix", "title": "The update check works on older Windows",
             "text": "On some older Windows PCs the update check failed with a certificate error. Lmonitor now carries its own list of trusted roots, so the check and the download work there too. A hard disk is now drawn as a disk."},
        )},
        {"version": "1.40.1", "since": "1.40.0", "slides": (
            {"art": "yourpc", "kind": "fix", "title": "Older laptops are drawn as laptops",
             "text": "On slow or busy PCs Windows sometimes answered too late, and older laptops were drawn as a desktop PC. Lmonitor now asks Windows and the firmware directly: the case, the lid and the battery. A battery that showed 255 % now shows --."},
            {"art": "yourpc", "kind": "new", "title": "Home opens at once",
             "text": "Lmonitor keeps the last reading of your parts, so the drawing is there as soon as the window opens. Changed or added a part? Settings > Read my PC again."},
        )},
        {"version": "1.40.0", "since": "1.31.5", "slides": (
            {"art": "glass", "kind": "new", "title": "A new look for the whole window",
             "text": "Lmonitor was drawn again: soft glass panels, a calmer sidebar with grouped pages, a Back button and Ctrl+K to find any page. Light, Dark or Like Windows, six accent colors, and Reduce transparency if you prefer solid panels."},
            {"art": "lines", "kind": "new", "title": "Build your own chart",
             "text": "On Graphs, add the lines you want - temperatures, usage, power, FPS, network or fan speed - hide one for a moment or take it away. Lines with the same unit share a scale; different units get their own band. Lmonitor remembers your chart."},
            {"art": "pipes", "kind": "new", "title": "Hardware and your PC, closer to the real thing",
             "text": "Hardware now lists every part with its live readings - click one to see it on the drawing. Laptops whose model Lmonitor knows are drawn from their real layout; others are marked as estimated. Personalize is now called Settings."},),
         },
        {"version": "1.31.5", "since": "1.31.4", "slides": (
            {"art": "frametime", "kind": "fix", "title": "A smooth, true frame-time line",
             "text": "The Card's frame-time line now shows the last two seconds of real frames on a fixed time scale. It glides along smoothly instead of jumping several times a second, and its height scale stays steady. The rings move smoothly to each new reading."},),
         },
        {"version": "1.31.4", "since": "1.31.3", "slides": (
            {"art": "card", "kind": "new", "title": "The Card, redrawn",
             "text": "The Card overlay was drawn again as a small, quiet widget: the FPS number and its frame-time line on top, CPU, GPU and RAM side by side with small rings below, and the temperatures next to their names. It is smaller and quieter, and its size and background are still yours to set."},
            {"art": "meter", "kind": "fix", "title": "The update window fits",
             "text": "In Persian the title of the required-update window ran out of its box. It fits now."},),
         },
        {"version": "1.31.3", "since": "1.31.2", "slides": (
            {"art": "card", "kind": "new", "title": "A smaller Card, your size",
             "text": "The Card overlay is much smaller and simpler now. Overlay > Card look sets its size and how see-through its background is - down to no background at all."},),
         },
        {"version": "1.31.2", "since": "1.31.1", "slides": (
            {"art": "card", "kind": "new", "title": "The Card, as it was meant to look",
             "text": "The Card overlay is now one fixed vertical card: FPS with its frame time and frame-time line, CPU and GPU temperature and load, and the RAM in use - each with a small ring. It has no options of its own for now."},
            {"art": "meter", "kind": "fix", "title": "A clearer update",
             "text": "The update bar now shows the real download: percent, megabytes, speed and the time left. The required-update window says plainly what happens and that your settings and game history are kept."},),
         },
        {"version": "1.31.1", "since": "1.31.0", "slides": (
            {"art": "card", "kind": "fix", "title": "The card, redesigned",
             "text": "The Card overlay now has one calm look: one typeface, white numbers, the same small name in every tile, blue rings for load and mint rings for temperature - amber or red only when a part is really warm or hot. The overlay is always in English, so no letters break over your game."},),
         },
        {"version": "1.31.0", "since": "1.30.1", "slides": (
            {"art": "card", "kind": "new", "title": "A new overlay design: Card",
             "text": "Overlay > Design > Card: a tile per group - a big FPS number with its frame time and frame-time line, rings for CPU and GPU load and temperature, RAM with its ring. It shows the same live numbers and warning colors as the bar; the bar stays the default."},
            {"art": "frametime", "kind": "fix", "title": "Steadier, more honest numbers",
             "text": "While you play, the CPU temperature, power and clock in the overlay are read every second instead of every two. Network speeds no longer freeze when Windows sets the clock back, and they show -- instead of old speeds when the network can't be read. \"Later\" on the update bar works again, and opening a game in Sessions picks its newest session without an error."},),
         },
        {"version": "1.30.1", "since": "1.30.0", "slides": (
            {"art": "frametime", "kind": "fix", "title": "Every number keeps up",
             "text": "Avg and 1% low now follow the game: both are measured over the last 10 seconds and updated with every reading - Avg used to include every frame since the game started, menus and loading screens too. While you play, the bar reads the graphics card and the network every half second."},),
         },
        {"version": "1.30.0", "since": "1.29.0", "slides": (
            {"art": "frametime", "kind": "fix", "title": "FPS in real time",
             "text": "The overlay's FPS and frame time now follow the game within about 0.2 s. Windows used to hand the frames over once a second; Lmonitor now asks for them every tenth of a second while an overlay shows them. A program that draws to two windows no longer shows double the FPS."},
            {"art": "meter", "kind": "new", "title": "GPU hot spot",
             "text": "Next to the GPU temperature you now see the hot spot - the hottest point of the graphics chip - in the overlay, the graph overlay, the Graphs page, Your PC and the dashboard, when the card reports it."},
            {"art": "design", "kind": "new", "title": "A cleaner overlay",
             "text": "The overlay bar is redrawn: the numbers are big and bold, units and labels are small and quiet, and thin lines replace the separators. FPS stands out, and it reads at a glance."},
            {"art": "simple", "kind": "fix", "title": "Sensible temperature colors",
             "text": "Temperatures are colored by what each part can really take: white is normal, yellow warm, red hot and dark red at the part's limit. A processor, a graphics card, its hot spot and a drive each have their own limits - 60 °C is no longer red."},),
         },
        {"version": "1.29.0", "since": "1.28.2", "slides": (
            {"art": "simple", "kind": "new", "title": "Why is my PC slow?",
             "text": "PC check can now tell you what slows your PC down right now: the programs that keep the processor, memory or drives busy, Windows' own background work, heat limits and the power state - each in plain words with what you can do. It is also in the tray menu."},
            {"art": "smooth", "kind": "fix", "title": "Lighter and quicker to start",
             "text": "The window opens about half a second sooner, and Lmonitor uses 40 - 50 % less processor time in the background: an NVIDIA graphics card is no longer read twice."},
            {"art": "simple", "kind": "fix", "title": "Clearer pages",
             "text": "PC check counts only what needs your attention and lists the rest as good to know. The Hardware page shows your real network card instead of every virtual layer, and every fan Lmonitor can read. The tray menu speaks your language."},),
         },
        {"version": "1.28.2", "since": "1.28.1", "slides": (
            {"art": "frametime", "kind": "fix", "title": "FPS that keeps up",
             "text": "The FPS number now follows the newest frames, so a sudden drop shows up about as fast as Windows hands the frames over - not seconds later. A game that freezes shows it at once instead of keeping its last number."},
            {"art": "meter", "kind": "new", "title": "Fan speeds in both overlays",
             "text": "The overlay bar and the graph overlay can show every fan your PC reports, each with its name and speed. A fan whose sensor gives nothing shows \"--\", never a guess."},
            {"art": "smooth", "kind": "fix", "title": "Smoother, lighter charts",
             "text": "Charts no longer break up when they open or step in place: every value goes in once, at the time it was read, and CPU usage is really read four times a second in real time. Charts redraw only as often as their line moves, which halves the work of the 1-minute view."},),
         },
        {"version": "1.28.1", "since": "1.28.0", "slides": (
            {"art": "simple", "kind": "new", "title": "A new look",
             "text": "Lmonitor has a new logo: a chip with a live pulse running through it. You see it on the taskbar, the desktop shortcut, the installer and the start animation."},
            {"art": "yourpc", "kind": "fix", "title": "Your real fans",
             "text": "On desktop PCs the map draws the fans your motherboard actually reports turning - not a fixed number. A header that never turned is shown with a question mark, and the same fan read through two chips counts once. Every part, fans included, is now clicked exactly where it is drawn."},
            {"art": "netusage", "kind": "fix", "title": "Network history that shows up",
             "text": "The network usage page reads Windows' records even when Windows is writing to them at that moment. If they still cannot be read, it shows what Lmonitor measured itself instead of an empty page."},
            {"art": "simple", "kind": "new", "title": "Signed updates",
             "text": "Every update is now checked against a digital signature before it runs. When an update is important enough to be required, Lmonitor tells you why and installs it in one click."},),
         },
        {"version": "1.28.0", "since": "1.27.0", "slides": (
            {"art": "yourpc", "kind": "new", "title": "A clearer desktop map",
             "text": "The desktop PC on Home is built around the motherboard now: the processor, memory, M.2 drives and graphics card sit on it, the fans at the front, the power supply and drives in the bottom. Each part shows its own numbers; click one for everything about it."},
            {"art": "yourpc", "kind": "new", "title": "Your laptop's own cooling",
             "text": "The laptop drawing follows your model: one fan or two or three, where the fins and vents are, how the heat pipes run. Under the drawing it says how sure that is - your model's family, the fans your laptop reports, or a guess."},
            {"art": "netusage", "kind": "new", "title": "Network details from Home",
             "text": "Click Network on Home: both speeds live with the last minute, your connection (adapter, link speed, address), what was used today and since start-up, and the usage history per day, hour and program."},
            {"art": "simple", "kind": "fix", "title": "The power supply, told straight",
             "text": "The power supply is a part of its own now. Lmonitor shows its model only when the power supply or the PC's firmware really reports it, and otherwise says that it cannot be read - never the processor's and graphics card's power in its place."},
            {"art": "intro", "kind": "fix", "title": "2D only: lighter and smoother",
             "text": "The 3D view is gone, and with it about 20 MB of the program. The start animation of desktop PCs is 2D now, Home moves at 30 steps a second instead of 50, and on weak PCs the charts step 30 times a second: less work for old processors."},),
         },
        {"version": "1.27.0", "since": "1.26.0", "slides": (
            {"art": "intro", "kind": "new", "gone": True, "title": "A 3D start",
             "text": "Lmonitor now starts with your laptop in 3D: it flies in, opens, the keys lift away and the inside powers on - heat pipes glow, fans spin up - then it lands on Home. Esc or a click skips it; switch it off under Start animation in Personalize."},
            {"art": "exploded", "kind": "new", "gone": True, "title": "Your laptop, live, on Home",
             "text": "Home now shows the laptop itself in 3D with its real numbers next to each part: the chips glow with their temperature and the fans turn with their real speed. Drag to turn it, double-click to reset."},
            {"art": "intro", "kind": "new", "gone": True, "title": "Desktop PCs in 3D too",
             "text": "With 3D view on, a desktop PC gets its own 3D start: the case lands, powers on with its RGB, the glass door swings open, the parts come apart and it lands on Home with its live numbers. Click the processor, graphics card, RAM, NVMe drive, fans or power supply to open it."},),
         },
        {"version": "1.26.0", "since": "1.25.0", "slides": (
            {"art": "exploded", "kind": "new", "gone": True, "title": "A real 3D view",
             "text": "3D view is now true 3D, lit like a product photo: heat pipes, blower fans, fin stacks, the board with its parts, RAM, drives and the battery, shaped from your laptop's model or your PC's motherboard. Fans turn at their real speed and the copper warms with the chips."},
            {"art": "yourpc", "kind": "new", "gone": True, "title": "Parts open in 3D",
             "text": "Click a part: the camera flies to it and it opens right there - the cooler lifts off the chips, RAM sticks pop up, the SSD tilts and its label peels off, the battery shows its cells, the graphics card turns to show its fans."},
            {"art": "meter", "kind": "fix", "title": "SSD temperature without admin",
             "text": "Your SSD's temperature now comes from Windows itself, so it shows even without administrator rights. The 3D view switch in Personalize works again."},),
         },
        {"version": "1.25.0", "since": "1.24.0", "slides": (
            {"art": "intro", "kind": "new", "title": "A launch intro for your PC",
             "text": "When Lmonitor opens, your laptop or PC flies in, opens up and powers on, then lands right on the Home drawing. It is short after the first time; pick Full, Short or Off under Launch animation in Personalize. Any click or key skips it."},),
         },
        {"version": "1.24.0", "since": "1.23.2", "slides": (
            {"art": "exploded", "kind": "new", "gone": True, "title": "Your PC in 3D",
             "text": "Turn on 3D view in Personalize: your laptop or PC in real 3D, laid out like your model. The cover lifts off, fans turn at their real speed, drag to turn it, and Take apart lifts the layers."},
            {"art": "yourpc", "kind": "new", "title": "Shaped like your model",
             "text": "Lmonitor reads your laptop's model (or your motherboard's size) and draws the inside the way that family is usually built: where the fans, vents and battery are."},
            {"art": "dashboard", "kind": "new", "title": "Cleaner live cards",
             "text": "CPU and GPU now show their load, temperature, clock and power with one clear line of the last minute. Storage took the place of video memory, and inside the laptop picture you can jump between CPU and GPU."},),
         },
        {"version": "1.23.2", "since": "1.23.1", "slides": (
            {"art": "dashboard", "kind": "new", "title": "Live cards in your brand's colors",
             "text": "CPU and GPU now show their load with a live chart of the last minute, in NVIDIA, AMD Radeon, Intel or Ryzen colors. The chart of an opened part moves live too."},
            {"art": "exploded", "kind": "new", "title": "Heatsink temperature",
             "text": "Open the CPU or the graphics card to see about how warm the heatsink is - estimated from the chips' temperature and power, and always marked as an estimate."},
            {"art": "yourpc", "kind": "fix", "title": "A bigger, more real picture",
             "text": "The drawing is larger in a normal-size window, the fans have real swept blades, and a click anywhere goes back from an opened part."},),
         },
        {"version": "1.23.1", "since": "1.23.0", "slides": (
            {"art": "dashboard", "kind": "new", "title": "Live usage next to your PC",
             "text": "Beside the drawing: CPU and GPU load, memory, video memory, network with a live 60-second chart and today's total, the system drive, and your last game session. The Overlay, Graph overlay and Start with Windows switches are back on Home."},
            {"art": "yourpc", "kind": "new", "title": "Real fan speeds on ASUS laptops",
             "text": "Lmonitor now reads the fans the way Armoury Crate does: the drawing turns them at their real speed, and they stand still when the laptop is cool enough to stop them."},
            {"art": "report", "kind": "new", "title": "Ask an AI about your game",
             "text": "Export for AI analysis saves one file with everything about a session - your hardware, the numbers, what Lmonitor noticed and every reading - plus a ready question. Give it to any AI chat for a full analysis. No user or PC name is in it."},),
         },
        {"version": "1.23.0", "since": "1.22.2", "slides": (
            {"art": "yourpc", "kind": "new", "title": "Meet your PC",
             "text": "Home now shows a live drawing of this computer, made from the parts Windows reports. Fans turn with their real speed, air and heat move, and every part shows its own reading."},
            {"art": "exploded", "kind": "new", "title": "Look inside any part",
             "text": "Click a part and the view flies in: the graphics card opens layer by layer, the processor shows every core, and memory, drives and the battery open up too. Back or Esc returns."},
            {"art": "simple", "kind": "new", "title": "Your choice",
             "text": "Prefer the cards? Personalize > Home page switches back to Classic. Motion follows Windows' animation setting, or pick Full or Reduced."},
            {"art": "smooth", "kind": "fix", "title": "Lighter on your PC",
             "text": "Moving pictures and charts are now drawn at most 50-60 times a second, also on 144 Hz screens: the same smooth look for about half the work."},
            {"art": "report", "kind": "fix", "title": "Save as picture works again",
             "text": "Saving a session report as a picture failed in the installed program. It works now, and it says where the picture went."},),
         },
        {"version": "1.22.0", "since": "1.21.4", "slides": (
            {"art": "dashboard", "kind": "new", "title": "A smarter Home",
             "text": "Home now opens with the state of your PC in four lines and Smart insights: the few things that matter, each with its reason. Start with Windows sits next to the overlay switches."},
            {"art": "report", "kind": "new", "title": "One row per game",
             "text": "Sessions groups every game into one row with how many times you played it. Open it with the arrow, and use Select to delete several at once. Alt-tabbing no longer splits a game into two sessions."},
            {"art": "frametime", "kind": "new", "title": "What would likely help",
             "text": "Each report tells you what a change would probably do - lower settings, more RAM, a faster processor - from what your game measured. Directions, never made-up numbers."},
            {"art": "simple", "kind": "fix", "title": "A tidier overlay",
             "text": "The overlay's background now always fits its numbers, and left / right placement sits right against the edge of the screen."},),
         },
        {"version": "1.21.0", "since": "1.20.2", "slides": (
            {"art": "simple", "kind": "fix", "title": "Starts with Windows - reliably",
             "text": "If the Windows task for \"Start with Windows\" got lost, Lmonitor makes it again. And when the taskbar is not ready at sign-in, Lmonitor waits for it instead of running without an icon."},
            {"art": "report", "kind": "new", "title": "Benchmark in one click",
             "text": "Press Run a benchmark in Sessions and go back to your game: one minute is recorded the same way every time, so two runs are easy to compare."},
            {"art": "frametime", "kind": "new", "title": "What limited your FPS",
             "text": "Each report now says whether the graphics card, its power settings or something else set the frame rate - only as sure as the measurements allow."},
            {"art": "design", "kind": "new", "title": "Your PC, your data",
             "text": "The PC check report now lists your hardware, drivers and which sensors work. In About you can delete your history with one click."},),
         },
        {"version": "1.20.0", "since": "1.19.1", "slides": (
            {"art": "report", "kind": "new", "title": "A report after every game",
             "text": "Sessions now shows the main numbers first - FPS, 1% and 0.1% lows, temperatures, power - and what slowed the game down, in plain words. Compare two sessions to see if a change helped."},
            {"art": "alerts", "kind": "new", "title": "Warnings that matter",
             "text": "Lmonitor tells you when your PC gets too hot, slows down because of heat, runs out of memory or the frame rate drops a lot - once, not again and again. Turn it off on the Hardware page."},
            {"art": "profiles", "kind": "new", "title": "Settings for each game",
             "text": "Change the overlays while a game runs and that game keeps them. Next time it starts, they come back by themselves."},
            {"art": "simple", "kind": "new", "title": "Honest numbers",
             "text": "A sensor that stops answering shows as not available - never an old value. About now explains what Lmonitor keeps on your PC, and an update shows what it changes before you install it."},),
         },
        {"version": "1.19.0", "since": "1.18.6", "slides": (
            {"art": "design", "kind": "new", "title": "A new look",
             "text": "A calmer, cleaner design: flat cards, icons in the menu and clear colors, made for Windows."},
            {"art": "lightdark", "kind": "new", "title": "Light and dark",
             "text": "Pick Light or Dark in Personalize, with one of six accent colors. Both modes are designed with the same care."},
            {"art": "dashboard", "kind": "new", "title": "A new Home",
             "text": "Four clear cards with the temperature in the middle of each gauge, the network, and This PC: up time, battery, power plan and your PC check score."},
            {"art": "simple", "kind": "new", "title": "Fewer, better settings",
             "text": "Personalize and the overlay's look were simplified: no more themes, fonts, corner styles, glass or color pickers."},),
         },
        {"version": "1.18.5", "since": "1.18.0", "slides": (
            {"art": "netusage", "kind": "new", "title": "Network usage",
             "text": "Click the Network card on Home: how much you downloaded and uploaded in the "
                     "last 1, 15 or 30 days - every day, every hour and every program."},
            {"art": "hours", "kind": "new", "title": "Hour by hour, easy to read",
             "text": "Pick a day and every hour gets one line: the time, the amount and a bar. "
                     "Click an hour to see which programs used it."},
            {"art": "meter", "kind": "new", "title": "Today, without waiting",
             "text": "Windows writes its records late. Lmonitor now counts the newest hours itself, "
                     "so today's usage shows right away."},
            {"art": "frametime", "kind": "fix", "title": "Steady frame time",
             "text": "The graph overlay no longer jumps to -- or shows holes in Frame time while "
                     "the game runs at a steady frame rate."},
            {"art": "smooth", "kind": "fix", "title": "Charts in one piece",
             "text": "Real-time charts stay one line when you switch between pages."}),
         },
    )

    @staticmethod
    def parse(v):
        try:
            return tuple(int(x) for x in str(v).split("."))
        except ValueError:
            return ()

    @classmethod
    def pending(cls, seen, current):
        """What to show: {version, since, slides} for every entry newer than `seen` up to
        `current` (newest first, slides joined), or None."""
        s, c = cls.parse(seen or "0"), cls.parse(current)
        got = [e for e in cls.ENTRIES if s < cls.parse(e["version"]) <= c]
        if not got:
            return None
        slides = [dict(x) for e in got for x in e["slides"] if not x.get("gone")]   # "gone": a feature removed later
        return {"version": got[0]["version"], "since": got[-1]["since"], "slides": slides} if slides else None


# =============================================================== App info
class AppInfo:
    """Name / version shown in the Hardware > System tab."""
    NAME = "Lmonitor"
    VERSION = "1.40.2"
    PUBLISHER = ""      # put your name or company here (empty = "Not set")
    URL = "https://github.com/unrealhamed/Lmonitor"


# =============================================================== formatting
def fmt_value(v, spec=".0f", unit="", na="n/a"):
    """A number as text, or "n/a" when the sensor gave nothing."""
    return na if v is None else format(v, spec) + unit


def fmt_size(n):
    """Bytes -> '476.9 GB'."""
    for unit, div in (("TB", 1024 ** 4), ("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if n >= div:
            return f"{n / div:.1f} {unit}"
    return f"{n / 1024:.0f} KB"


def fmt_rate(bps):
    """Bytes per second -> '1.2 MB/s'."""
    if bps is None:
        return "n/a"
    for unit, div in (("MB/s", 1024 ** 2), ("KB/s", 1024)):
        if bps >= div:
            return f"{bps / div:.1f} {unit}"
    return f"{bps:.0f} B/s"


def fmt_net(bps, unit="bytes"):
    """Short speed for the overlay: '1.2MB/s' or '9.6Mbps' ('--' = no data)."""
    if bps is None:
        return "--"
    if unit == "bits":
        bits = bps * 8
        if bits >= 1e6:
            return f"{bits / 1e6:.1f}Mbps"
        return f"{bits / 1e3:.0f}Kbps"
    if bps >= 1024 ** 2:
        return f"{bps / 1024 ** 2:.1f}MB/s"
    return f"{bps / 1024:.0f}KB/s"


# =============================================================== SystemInfo
class SystemInfo:
    """Facts that do not change while the app runs.

    Collected once in a background thread (PowerShell can take a second or
    two), so the window never waits for it.
    """

    def __init__(self, host, gpu):
        self.host, self.gpu = host, gpu
        self.ready = False
        self.windows = ""           # "Windows 11 Pro 23H2 (build 22631.3007)"
        self.cpu_registry = ""      # CPU name from the registry
        self.gpu_drivers = []       # [(name, driver version)]
        self.gpu_adapters = []      # [{name, pnp}] every display adapter (hw_ident.pick_gpu)
        self.battery_wmi = None     # (design mWh, full-charge mWh)
        self.nvidia_driver = ""
        self.disks = []             # physical drives (Windows storage API)
        self.letter_disk = {}       # "C" -> disk number
        self.started = False

    def start(self):
        """Begin collecting (once, in the background)."""
        if not self.started:
            self.started = True
            threading.Thread(target=self._collect, daemon=True).start()

    @staticmethod
    def _powershell(script, timeout=12):
        return powershell(script, timeout)

    @classmethod
    def _json_t(cls, script, timeout):
        out = cls._powershell(script, timeout)
        if not out:
            return []
        data = json.loads(out)
        return data if isinstance(data, list) else [data]

    @classmethod
    def _json(cls, script):
        out = cls._powershell(script)
        if not out:
            return []
        data = json.loads(out)
        return data if isinstance(data, list) else [data]

    @staticmethod
    def disk_kind(d):
        """'NVMe SSD' / 'SSD' / 'HDD' / 'eMMC' / 'USB' / '' (empty = Windows does not say)."""
        from lmonitor.hw_ident import drive_kind
        k = drive_kind(d.get("bus"), d.get("media"), d.get("name", ""), d.get("pnp", ""), d.get("spindle"))
        return {"nvme": "NVMe SSD", "sata_ssd": "SSD", "hdd": "HDD", "emmc": "eMMC", "usb": "USB"}.get(k, "")

    def disk_for(self, mount):
        """The physical drive behind a mount point such as 'C:\\' (or None)."""
        num = self.letter_disk.get(mount[:1].upper())
        for d in self.disks:
            if num is not None and d["id"] == num:
                return d
        return None

    def _collect(self):
        try:
            self._windows()
        except Exception:
            Logger.error("system info: windows")
        try:
            if pynvml is not None and self.gpu.available:
                v = pynvml.nvmlSystemGetDriverVersion()
                self.nvidia_driver = v.decode() if isinstance(v, bytes) else str(v)
        except Exception:
            pass
        try:
            for d in self._json("Get-CimInstance Win32_VideoController | "
                                "Select-Object Name,DriverVersion,PNPDeviceID | "
                                "ConvertTo-Json -Compress"):
                if d.get("Name"):
                    self.gpu_drivers.append(
                        (str(d["Name"]), str(d.get("DriverVersion") or "")))
                    self.gpu_adapters.append({"name": str(d["Name"]), "pnp": str(d.get("PNPDeviceID") or "")})
        except Exception:
            Logger.error("system info: video controllers")
        try:  # physical drives: type and the health Windows reports
            for d in self._json(
                    "Get-PhysicalDisk | Select-Object DeviceId,FriendlyName,"
                    "@{n='Media';e={\"$($_.MediaType)\"}},"
                    "@{n='Bus';e={\"$($_.BusType)\"}},"
                    "@{n='Health';e={\"$($_.HealthStatus)\"}},"
                    "@{n='State';e={\"$($_.OperationalStatus)\"}},Size,SpindleSpeed,Model | "
                    "ConvertTo-Json -Compress"):
                self.disks.append({
                    "id": str(d.get("DeviceId")), "name": str(d.get("FriendlyName") or d.get("Model") or ""),
                    "media": str(d.get("Media") or ""), "bus": str(d.get("Bus") or ""),
                    "health": str(d.get("Health") or ""), "state": str(d.get("State") or ""),
                    "size": d.get("Size"), "spindle": d.get("SpindleSpeed"), "pnp": ""})
            # the device path tells NVMe drives that sit behind Intel RST / VMD or an old vendor
            # driver (their bus then reads "RAID" / "SCSI"): ...\DISK&VEN_NVME&...
            try:
                pnp = {str(x.get("Index")): str(x.get("PNPDeviceID") or "")
                       for x in self._json("Get-CimInstance Win32_DiskDrive | Select-Object Index,PNPDeviceID | ConvertTo-Json -Compress")}
                for d in self.disks:
                    d["pnp"] = pnp.get(d["id"], "")
            except Exception:
                Logger.error("system info: disk drives")
            for p in self._json("Get-Partition | Where-Object DriveLetter | "
                                "Select-Object DriveLetter,DiskNumber | "
                                "ConvertTo-Json -Compress"):
                self.letter_disk[str(p["DriveLetter"]).upper()] = str(p["DiskNumber"])
        except Exception:
            Logger.error("system info: physical disks")
        try:  # battery health: designed vs. full-charge capacity
            des = self._json("Get-CimInstance -Namespace root\\wmi -ClassName "
                             "BatteryStaticData | Select-Object DesignedCapacity "
                             "| ConvertTo-Json -Compress")
            ful = self._json("Get-CimInstance -Namespace root\\wmi -ClassName "
                             "BatteryFullChargedCapacity | Select-Object "
                             "FullChargedCapacity | ConvertTo-Json -Compress")
            if des and ful and des[0].get("DesignedCapacity"):
                self.battery_wmi = (float(des[0]["DesignedCapacity"]),
                                    float(ful[0]["FullChargedCapacity"]))
        except Exception:
            pass  # no battery / not supported: shown as n/a
        self.ready = True

    def _windows(self):
        import platform
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")

            def get(name):
                try:
                    return str(winreg.QueryValueEx(key, name)[0])
                except OSError:
                    return ""
            name = get("ProductName")
            build, ubr = get("CurrentBuildNumber"), get("UBR")
            if build.isdigit() and int(build) >= 22000:  # 11 starts at 22000
                name = name.replace("Windows 10", "Windows 11")
            ver = get("DisplayVersion") or get("ReleaseId")
            self.windows = (f"{name} {ver} (build {build}"
                            f"{'.' + ubr if ubr else ''})").replace("  ", " ")
            try:
                cpu = winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                self.cpu_registry = str(
                    winreg.QueryValueEx(cpu, "ProcessorNameString")[0]).strip()
            except OSError:
                pass
        except ImportError:
            self.windows = platform.platform()


# =============================================================== Storage
class StorageReader:
    """Drives with size / used / free (cached for a few seconds)."""
    TTL = 5.0

    def __init__(self):
        self._t = 0.0
        self._rows = []

    @staticmethod
    def label(mount):
        """Volume name such as "Windows" ("" when it has none)."""
        try:
            buf = ctypes.create_unicode_buffer(261)
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                mount, buf, 261, None, None, None, None, 0)
            return buf.value if ok else ""
        except Exception:
            return ""

    def read(self):
        now = time.time()
        if self._t and now - self._t < self.TTL:
            return self._rows
        rows = []
        try:
            parts = psutil.disk_partitions(all=False)
        except Exception:
            parts = []
        for p in parts:
            if "cdrom" in p.opts or "remote" in p.opts or not p.fstype:
                continue  # empty optical slots; network drives (can hang)
            try:
                u = psutil.disk_usage(p.mountpoint)
            except Exception:
                continue
            rows.append({"mount": p.mountpoint, "fs": p.fstype,
                         "label": self.label(p.mountpoint), "total": u.total,
                         "used": u.used, "free": u.free, "pct": u.percent})
        self._rows, self._t = rows, now
        return rows


# =============================================================== Network
class _IfRow2(ctypes.Structure):
    """MIB_IF_ROW2 (1352 bytes): one network interface in Windows' table."""
    _fields_ = [("luid", ctypes.c_uint64), ("index", ctypes.c_ulong),
                ("guid", ctypes.c_byte * 16), ("alias", ctypes.c_wchar * 257),
                ("description", ctypes.c_wchar * 257), ("addr_len", ctypes.c_ulong),
                ("addr", ctypes.c_ubyte * 64), ("mtu", ctypes.c_ulong),
                ("type", ctypes.c_ulong), ("tunnel", ctypes.c_int),
                ("media", ctypes.c_int), ("physical", ctypes.c_int),
                ("access", ctypes.c_int), ("direction", ctypes.c_int),
                ("flags", ctypes.c_ubyte), ("oper", ctypes.c_int), ("admin", ctypes.c_int),
                ("connect", ctypes.c_int), ("netguid", ctypes.c_byte * 16), ("conntype", ctypes.c_int),
                ("tx_speed", ctypes.c_uint64), ("rx_speed", ctypes.c_uint64),
                ("in_octets", ctypes.c_uint64), ("_in", ctypes.c_uint64 * 8),
                ("out_octets", ctypes.c_uint64), ("_out", ctypes.c_uint64 * 8)]


IfInfo = namedtuple("IfInfo", "name recv sent up speed hardware kind", defaults=("",))
IF_KIND = {71: "Wi-Fi", 6: "Ethernet", 243: "Mobile", 244: "Mobile"}     # MIB_IF_ROW2.Type


def interface_table():
    """Every network interface: (name, bytes received, bytes sent, is up, link Mbit/s,
    is hardware). One call to Windows (GetIfTable2) through ctypes, which lets the other
    threads of Lmonitor run while Windows answers. (psutil's network calls keep Python's
    lock for their whole run; with FurMark's CPU burner they took up to 4 s, and every
    part of Lmonitor - the overlays too - stood still that long.)"""
    out = {}
    api = ctypes.windll.iphlpapi
    api.GetIfTable2.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    api.FreeMibTable.argtypes = [ctypes.c_void_p]
    table = ctypes.c_void_p()
    if api.GetIfTable2(ctypes.byref(table)) != 0 or not table.value:
        return out
    try:
        count = ctypes.c_ulong.from_address(table.value).value
        size = ctypes.sizeof(_IfRow2)
        for i in range(count):
            r = _IfRow2.from_address(table.value + 8 + i * size)
            name = r.alias
            if not name:
                continue
            old = out.get(name)                 # filter layers share the adapter's name
            info = IfInfo(name, r.in_octets, r.out_octets, r.oper == 1,
                          int(max(r.rx_speed, r.tx_speed) // 1000000), bool(r.flags & 1),
                          IF_KIND.get(r.type, ""))
            if old is None or (info.hardware and not old.hardware) or info.recv > old.recv:
                out[name] = info
    finally:
        api.FreeMibTable(table)
    return out


class NetworkReader:
    """Download / upload speed of every connected network interface."""

    def __init__(self):
        self.prev = None      # (time, counters)
        self.speeds = {}      # nic -> (down B/s, up B/s)
        self.info = {}        # nic -> (is up, link speed in Mbit/s)
        self.virtual = set()  # adapters that are not real hardware (VPN, tunnels...)
        self._known = None
        self._bg = BackgroundReader(self._read, 1.0, "network")

    @staticmethod
    def _real(name):
        n = name.lower()
        return not (n.startswith("lo") and len(n) <= 3 or "loopback" in n)

    def read(self):
        """Ask for fresh speeds. They are measured on a background thread (Windows'
        network calls get very slow on a fully loaded PC); total() / interfaces() give
        the newest ones."""
        self._bg.poke()

    def _read(self):
        # 1.31.0: the steady clock. With the wall clock (time.time) a clock set back (time sync,
        # time zone) gave a negative gap and the speeds froze until the clock caught up
        now = time.monotonic()
        try:
            table = interface_table()
        except Exception:
            Logger.error("network table")
            table = None
        if not table:                   # 1.31.0: no old speeds shown as live: "--" until it answers
            self.speeds, self.prev = {}, None
            return
        if set(table) != self._known:            # adapters came or went
            self._known = set(table)
            self.virtual = {n for n, t in table.items() if not t.hardware}
        self.info = {n: (t.up, t.speed) for n, t in table.items() if self._real(n)}
        self.kinds = {n: t.kind for n, t in table.items()}
        counters = {n: (t.recv, t.sent) for n, t in table.items()}
        if self.prev is None:
            self.prev = (now, counters)
            return
        dt = now - self.prev[0]
        if dt < 0.2:
            return
        old = self.prev[1]
        self.speeds = {
            n: (max(0.0, (c[0] - old[n][0]) / dt), max(0.0, (c[1] - old[n][1]) / dt))
            for n, c in counters.items() if n in old and self._real(n)}
        self.prev = (now, counters)

    def total(self):
        """(down, up) in bytes/s of the real adapters that are up. A VPN's traffic also
        passes through a real adapter, so adding the virtual ones would count it twice.
        Virtual adapters only count when no real adapter is up."""
        if not self.speeds or self._bg.stale():   # the reading stopped: its last speeds are old
            return None, None
        up_now = [n for n in self.speeds if self.info.get(n, (False, 0))[0]]
        use = [n for n in up_now if n not in self.virtual] or up_now
        return (sum(self.speeds[n][0] for n in use),
                sum(self.speeds[n][1] for n in use))

    def since_boot(self):
        """(received, sent) bytes of the real adapters that are up, counted by Windows since
        each adapter came up (normally: since start-up). (None, None) before the first reading."""
        if self.prev is None:
            return None, None
        up = [n for n, (isup, _sp) in self.info.items() if isup and n not in self.virtual]
        c = self.prev[1]
        return (sum(c[n][0] for n in up if n in c), sum(c[n][1] for n in up if n in c))

    def main_adapter(self):
        """(name, link Mbit/s) of the busiest real adapter that is up, or None."""
        items = [(n, sp, (d or 0) + (u or 0)) for n, sp, d, u in self.interfaces() if n not in self.virtual]
        if not items:
            return None
        n, sp, _ = max(items, key=lambda x: x[2])
        return n, sp

    def interfaces(self):
        """[(name, link Mbit/s, down, up)] for interfaces that are up."""
        return [(n, sp, *self.speeds.get(n, (None, None)))
                for n, (isup, sp) in sorted(self.info.items()) if isup]


# =============================================================== Network usage history
class _ColumnDef(ctypes.Structure):
    _fields_ = [("cbStruct", ctypes.c_ulong), ("columnid", ctypes.c_ulong), ("coltyp", ctypes.c_ulong),
                ("wCountry", ctypes.c_ushort), ("langid", ctypes.c_ushort), ("cp", ctypes.c_ushort),
                ("wCollate", ctypes.c_ushort), ("cbMax", ctypes.c_ulong), ("grbit", ctypes.c_ulong)]


class EseReader:
    """Reads tables of an ESE database file (Windows' own database engine, esent.dll),
    read-only. Used for a copy of Windows' usage database (see NetUsage)."""
    _n = 0

    def __init__(self, path, work_dir):
        self.E = ctypes.WinDLL("esent.dll")
        self.path, self.dir = path, work_dir.rstrip("\\") + "\\"
        self.inst, self.ses, self.db = ctypes.c_size_t(), ctypes.c_size_t(), ctypes.c_uint32()
        self._open = False

    def _ck(self, rc, what):
        if rc < 0:
            raise OSError("%s failed (%d)" % (what, rc))
        return rc

    @staticmethod
    def page_size(path):
        """cbDbPage from the database header (offset 236), 4096 when unreadable."""
        try:
            with open(path, "rb") as f:
                f.seek(236)
                v = int.from_bytes(f.read(4), "little")
            return v if v in (2048, 4096, 8192, 16384, 32768) else 4096
        except OSError:
            return 4096

    def __enter__(self):
        E, z = self.E, ctypes.c_size_t(0)
        EseReader._n += 1
        self._ck(E.JetCreateInstanceW(ctypes.byref(self.inst), "lmonitor-%d" % EseReader._n), "instance")
        sp = lambda pid, num, text: self._ck(E.JetSetSystemParameterW(
            ctypes.byref(self.inst), ctypes.c_size_t(0), ctypes.c_ulong(pid), ctypes.c_size_t(num), text),
            "parameter %d" % pid)
        for pid in (0, 1, 2):                         # system / temp / log folder: our work folder
            sp(pid, 0, self.dir)
        sp(34, 0, "Off")                              # no recovery logs: a read-only copy
        sp(64, self.page_size(self.path), None)       # the file's page size
        self._ck(E.JetInit(ctypes.byref(self.inst)), "init")
        self._open = True
        try:
            self._ck(E.JetBeginSessionW(self.inst, ctypes.byref(self.ses), None, None), "session")
            self._ck(E.JetAttachDatabaseW(self.ses, self.path, ctypes.c_ulong(1)), "attach")   # read-only
            self._ck(E.JetOpenDatabaseW(self.ses, self.path, None, ctypes.byref(self.db), ctypes.c_ulong(1)), "open")
        except Exception:
            E.JetTerm(self.inst)                      # let go of the copy (it may be recovered and read again)
            self._open = False
            raise
        return self

    def __exit__(self, *exc):
        E = self.E
        try:
            E.JetCloseDatabase(self.ses, self.db, 0)
            E.JetDetachDatabaseW(self.ses, self.path)
            E.JetEndSession(self.ses, 0)
        finally:
            if self._open:
                E.JetTerm(self.inst)

    def rows(self, table, columns):
        """[{column: raw bytes or None}] of every row."""
        E, t = self.E, ctypes.c_size_t()
        self._ck(E.JetOpenTableW(self.ses, self.db, table, None, 0, ctypes.c_ulong(4), ctypes.byref(t)),
                 "table " + table)
        try:
            ids = {}
            for c in columns:
                cd = _ColumnDef()
                cd.cbStruct = ctypes.sizeof(cd)
                self._ck(E.JetGetTableColumnInfoW(self.ses, t, c, ctypes.byref(cd), ctypes.sizeof(cd), 0),
                         "column " + c)
                ids[c] = cd.columnid
            out, size = [], 65536
            buf, got = ctypes.create_string_buffer(size), ctypes.c_ulong()
            rc = E.JetMove(self.ses, t, ctypes.c_long(-2147483648), 0)      # first row
            while rc >= 0:
                row = {}
                for c, cid in ids.items():
                    r = E.JetRetrieveColumn(self.ses, t, cid, buf, size, ctypes.byref(got), 0, None)
                    row[c] = buf.raw[:min(got.value, size)] if r >= 0 and r != 1004 else None  # 1004: null
                out.append(row)
                rc = E.JetMove(self.ses, t, ctypes.c_long(1), 0)
            return out
        finally:
            E.JetCloseTable(self.ses, t)


class NetMeter:
    """Lmonitor's own count of the internet traffic, for the hours Windows has not written
    to its usage records yet (Windows writes them about once an hour, sometimes hours late).

    Once a minute it reads the byte counters of the real network adapters (one cheap call,
    interface_table) and adds what came in / went out to a 5-minute slot. The slots are kept
    for 62 days in %APPDATA%\\Lmonitor\\netmeter.db (written every 5 minutes and at exit).
    Totals only: which program used it is known from Windows' records alone."""
    SLOT = 300
    EVERY = 60.0
    KEEP = 62 * 86400

    def __init__(self, path=None, read=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "netmeter.db")
        self.read = read or interface_table
        self._prev = None
        self._pending = {}                  # slot start -> [down, up] not written yet
        self._saved = time.time()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def _con(self):
        return db_open(self.path, "CREATE TABLE IF NOT EXISTS slots (t INTEGER PRIMARY KEY, down INTEGER, up INTEGER)")

    def clear(self):
        """Forget every count (About > Delete my history)."""
        with self._lock:
            self._pending = {}
            con = self._con()
            try:
                con.execute("DELETE FROM slots")
                con.commit()
            finally:
                con.close()

    def tick(self, now=None):
        """One reading: the bytes since the last one go to the slot of `now`."""
        now = time.time() if now is None else now
        try:
            cur = {n: (i.recv, i.sent) for n, i in self.read().items() if i.hardware}
        except Exception:
            Logger.error("network meter")
            return
        down = up = 0
        prev, self._prev = self._prev, cur
        if prev is not None:
            for n, (r, s_) in cur.items():
                p = prev.get(n)
                if p is None:
                    continue                 # a new adapter: counted from the next reading
                dr, ds = r - p[0], s_ - p[1]
                if dr >= 0 and ds >= 0:      # a counter that started again is skipped once
                    down += dr
                    up += ds
        if down or up:
            slot = int(now // self.SLOT) * self.SLOT
            with self._lock:
                a = self._pending.setdefault(slot, [0, 0])
                a[0] += down
                a[1] += up
        if now - self._saved >= self.SLOT:
            self.flush(now)

    def flush(self, now=None):
        now = time.time() if now is None else now
        with self._lock:
            items, self._pending = list(self._pending.items()), {}
        self._saved = now
        try:
            con = self._con()
            try:
                con.executemany("INSERT INTO slots (t, down, up) VALUES (?, ?, ?) ON CONFLICT(t) DO UPDATE "
                                "SET down = down + excluded.down, up = up + excluded.up",
                                [(t, d, u) for t, (d, u) in items])
                con.execute("DELETE FROM slots WHERE t < ?", (int(now - self.KEEP),))
                con.commit()
            finally:
                con.close()
        except Exception:
            Logger.error("network meter save")
            with self._lock:                 # keep them for the next try
                for t, (d, u) in items:
                    a = self._pending.setdefault(t, [0, 0])
                    a[0] += d
                    a[1] += u

    def slots(self, since=0.0):
        """[(slot start, down, up)] from `since` on (saved + not yet saved)."""
        out = {}
        try:
            con = self._con()
            try:
                for t, d, u in con.execute("SELECT t, down, up FROM slots WHERE t >= ?", (int(since),)):
                    out[t] = [d, u]
            finally:
                con.close()
        except Exception:
            Logger.error("network meter read")
        with self._lock:
            for t, (d, u) in self._pending.items():
                if t >= since:
                    a = out.setdefault(t, [0, 0])
                    a[0] += d
                    a[1] += u
        return sorted((t, d, u) for t, (d, u) in out.items())

    def start(self):
        if self._thread is not None:
            return

        def loop():
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(self.EVERY)
        self._thread = threading.Thread(target=loop, name="network meter", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self.tick()
            self.flush()


class NetUsage:
    """How much each program downloaded / uploaded, per hour, for the last weeks.

    Windows itself records this (System Resource Usage Monitor, the source of Settings >
    Network > Data usage) about once an hour, for 30 - 60 days, in
    C:\\Windows\\System32\\sru\\SRUDB.dat. Lmonitor reads a copy of it only when the
    Network usage view is opened: nothing runs while you play. Copying the open file needs
    administrator rights and a moment of Windows' Volume Shadow Copy (a few seconds).

    Only real network adapters are counted (Wi-Fi, Ethernet, USB tethering...). Traffic
    through a VPN is counted once, on the real adapter, by the VPN program or by Windows
    itself ("System") - that is what came off the internet connection."""
    SRUM = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "sru", "SRUDB.dat")
    TABLE = "{973F5D5C-1D90-4944-BE8E-24B94231A174}"          # Network Data Usage
    VIRTUAL_TYPES = {24, 53, 131}           # loopback, virtual adapter (VPN), tunnel
    MAX_AGE = 15 * 60                       # s: Windows writes once an hour; reread after this
    SYSTEM = "System (Windows)"
    LIVE = "Measured by Lmonitor"           # after Windows' newest record (see NetMeter)

    def __init__(self, meter=None):
        self.meter = meter
        self.rows = []                      # (local hour start, app, down, up)
        self.loaded = 0.0                   # when it was read (time.time)
        self.newest = None                  # newest record of Windows (time.time)
        self.error = ""
        self.busy = False
        self.version = 0
        self._lock = threading.Lock()

    # ---- names
    @classmethod
    def app_name(cls, blob, kind):
        """'\\device\\harddiskvolume4\\...\\chrome.exe' -> 'chrome.exe'; a service stays its
        name; '!!svchost.exe!2045/05/31...' -> 'svchost.exe'."""
        if not blob:
            return cls.SYSTEM
        try:
            text = blob.decode("utf-16-le", "replace").rstrip("\x00").strip()
        except Exception:
            return "?"
        if not text:
            return cls.SYSTEM
        if text.startswith("!!"):
            text = text[2:].split("!", 1)[0]
        if "\\" in text:
            return text.rsplit("\\", 1)[-1]
        m = re.match(r"^([\w.\-]+?)_[\d.]+_\w*__\w+$", text)     # a Store app's package name
        if m:
            name = m.group(1)
            return cls.PACKAGES.get(name, name.split(".")[-1] if name.startswith("Microsoft.") else name)
        if text in cls.SERVICES:
            return cls.SERVICES[text]
        return text if kind == 0 else text + " (service)"

    PACKAGES = {"Microsoft.WindowsStore": "Microsoft Store", "Microsoft.GamingApp": "Xbox",
                "Microsoft.XboxGamingOverlay": "Xbox Game Bar"}
    SERVICES = {"DoSvc": "Windows Update (Delivery Optimization)", "wuauserv": "Windows Update",
                "BITS": "Background downloads (BITS)", "UsoSvc": "Windows Update (Orchestrator)",
                "CryptSvc": "Certificates (CryptSvc)", "Dnscache": "DNS (Windows)"}

    @classmethod
    def is_virtual(cls, luid_raw):
        """Interface type from the LUID (its top 16 bits)."""
        if not luid_raw or len(luid_raw) < 8:
            return False
        return (int.from_bytes(luid_raw[:8], "little") >> 48) in cls.VIRTUAL_TYPES

    @staticmethod
    def ole_time(raw):
        """OLE Automation date (days since 1899-12-30, UTC) -> time.time() seconds."""
        import struct
        days = struct.unpack("<d", raw)[0]
        return (days - 25569.0) * 86400.0

    @classmethod
    def parse(cls, net_rows, id_rows):
        """Raw rows of the two tables -> ([(local hour start, app, down, up)], newest)."""
        import struct
        names = {}
        for r in id_rows:
            try:
                kind = r["IdType"][0] if r["IdType"] else -1
                idx = struct.unpack("<i", r["IdIndex"])[0]
            except Exception:
                continue
            if kind in (0, 1, 2):
                names[idx] = cls.app_name(r["IdBlob"], kind)
        agg, newest = {}, None
        for r in net_rows:
            try:
                if cls.is_virtual(r["InterfaceLuid"]):
                    continue
                t = cls.ole_time(r["TimeStamp"])
                app = names.get(struct.unpack("<i", r["AppId"])[0], "?")
                up = struct.unpack("<q", r["BytesSent"])[0] if r["BytesSent"] else 0
                down = struct.unpack("<q", r["BytesRecvd"])[0] if r["BytesRecvd"] else 0
            except Exception:
                continue
            if down <= 0 and up <= 0:
                continue
            newest = t if newest is None else max(newest, t)
            # a record covers about the hour before it was written
            lt = time.localtime(t - 1800)
            hour = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))
            k = (hour, app)
            a = agg.get(k)
            agg[k] = (down, up) if a is None else (a[0] + down, a[1] + up)
        return [(h, app, d, u) for (h, app), (d, u) in agg.items()], newest

    # ---- reading Windows' database
    def _copy(self, folder):
        dst = os.path.join(folder, "SRUDB.dat")
        r = subprocess.run([sys32("esentutl.exe"), "/y", self.SRUM, "/vss", "/d", dst],
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=90, creationflags=0x08000000)
        if r.returncode != 0 or not os.path.exists(dst):
            out = (r.stdout + r.stderr).strip().splitlines()
            raise OSError("Windows did not copy its usage database (%s)" % (out[-1] if out else r.returncode))
        return dst

    def _recover(self, folder):
        """The copy is in "dirty shutdown" state (-550: Windows was writing to it when the shadow
        copy was taken). Copy its transaction logs too and let esentutl replay them into the copy
        (soft recovery, the same thing Windows does at start-up); the original is never touched."""
        import glob
        src = os.path.dirname(self.SRUM)
        names = [os.path.basename(f) for f in glob.glob(os.path.join(src, "SRU*.log")) + glob.glob(os.path.join(src, "SRU*.jrs"))
                 + glob.glob(os.path.join(src, "SRU.chk"))]
        for n in names:
            subprocess.run([sys32("esentutl.exe"), "/y", os.path.join(src, n), "/vss", "/d", os.path.join(folder, n)],
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=90, creationflags=0x08000000)
        r = subprocess.run([sys32("esentutl.exe"), "/r", "SRU", "/l" + folder, "/s" + folder, "/d" + folder, "/i", "/o"],
                           cwd=folder, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=120, creationflags=0x08000000)
        return r.returncode == 0

    def _read_copy(self, path, folder):
        with EseReader(path, folder) as db:
            net = db.rows(self.TABLE, ["TimeStamp", "AppId", "InterfaceLuid", "BytesSent", "BytesRecvd"])
            ids = db.rows("SruDbIdMapTable", ["IdType", "IdIndex", "IdBlob"])
        return net, ids

    def _load(self):
        import shutil, tempfile
        folder = tempfile.mkdtemp(prefix="lmonitor_usage_")
        try:
            path = self._copy(folder)
            try:
                net, ids = self._read_copy(path, folder)
            except OSError as e:
                if "(-550)" not in str(e):
                    raise
                # dirty copy: replay its logs; if that does not work, a fresh copy a moment later
                if not self._recover(folder):
                    time.sleep(3)
                    shutil.rmtree(folder, ignore_errors=True)
                    os.makedirs(folder, exist_ok=True)
                    path = self._copy(folder)
                    self._recover(folder)
                try:
                    net, ids = self._read_copy(path, folder)
                except OSError as e2:
                    if "(-550)" in str(e2):
                        raise OSError("Windows was busy writing its records. Try again in a minute.")
                    raise
            rows, newest = self.parse(net, ids)
            with self._lock:
                self.rows, self.newest, self.loaded, self.error = rows, newest, time.time(), ""
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def refresh(self, force=False):
        """Read again on a worker thread when the data is older than MAX_AGE (or forced).
        -> True when a read started."""
        if self.busy or (not force and self.loaded and time.time() - self.loaded < self.MAX_AGE):
            return False
        if not WinApi.is_admin():
            self.error = "admin"
            self.version += 1
            return False
        self.busy = True
        self.version += 1

        def work():
            try:
                self._load()
            except Exception as e:
                Logger.error("network usage")
                self.error = str(e)[:200] or type(e).__name__
            finally:
                self.busy = False
                self.version += 1
        threading.Thread(target=work, name="network usage", daemon=True).start()
        return True

    # ---- views (plain data)
    def _all_rows(self):
        """Windows' records + Lmonitor's own count for the time after Windows' newest record."""
        with self._lock:
            rows, since = list(self.rows), self.newest or 0.0
        if self.meter is not None:
            for t, down, up in self.meter.slots(since):
                lt = time.localtime(t)
                hour = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))
                rows.append((hour, self.LIVE, down, up))
        return rows

    @staticmethod
    def day_start(t):
        lt = time.localtime(t)
        return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))

    def days(self, n, now=None):
        """The last n days (today last): [{start, down, up}]."""
        now = time.time() if now is None else now
        starts, d = [], self.day_start(now)
        for _ in range(n):
            starts.append(d)
            d = self.day_start(d - 43200)            # noon of the day before -> its start
        starts.reverse()
        idx = {s: i for i, s in enumerate(starts)}
        out = [{"start": s, "down": 0, "up": 0} for s in starts]
        for hour, _app, down, up in self._all_rows():
            i = idx.get(self.day_start(hour))
            if i is not None:
                out[i]["down"] += down
                out[i]["up"] += up
        return out

    def day(self, start, hour=None):
        """One day: 24 hours [{down, up}] and the programs [{name, down, up}] (of the whole
        day, of one hour 0-23, or of several hours), biggest first."""
        only = None if hour is None else {hour} if isinstance(hour, int) else set(hour)
        hours = [{"down": 0, "up": 0} for _ in range(24)]
        apps = {}
        for h, app, down, up in self._all_rows():
            if self.day_start(h) != start:
                continue
            hh = time.localtime(h).tm_hour
            hours[hh]["down"] += down
            hours[hh]["up"] += up
            if only is None or hh in only:
                a = apps.setdefault(app, [0, 0])
                a[0] += down
                a[1] += up
        progs = sorted(({"name": n, "down": d, "up": u} for n, (d, u) in apps.items()),
                       key=lambda p: -(p["down"] + p["up"]))
        return hours, progs


# =============================================================== Battery
class DriveTemps:
    """Drive temperatures from Windows itself (no admin, no driver): IOCTL_STORAGE_QUERY_PROPERTY
    with StorageDeviceTemperatureProperty on PhysicalDriveN opened with no access rights.
    NVMe and most SATA SSDs answer; ~2 ms per drive. {disk number: (temp, warning, critical)}."""
    IOCTL = 0x2D1400
    PROP = 52                       # StorageDeviceTemperatureProperty
    _cache, _t = {}, 0.0

    @classmethod
    def read(cls, numbers, max_age=5.0):
        now = time.monotonic()
        if cls._t and now - cls._t < max_age:
            return cls._cache
        out = {}
        if os.name == "nt":
            import struct
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateFileW.restype = wintypes.HANDLE
            k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                      wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                          wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            for n in numbers:
                try:
                    h = k.CreateFileW(r"\\.\PhysicalDrive%d" % int(n), 0, 3, None, 3, 0, None)
                    if not h or h == wintypes.HANDLE(-1).value:
                        continue
                    try:
                        q = struct.pack("<II4x", cls.PROP, 0)
                        buf = ctypes.create_string_buffer(512)
                        got = wintypes.DWORD()
                        if k.DeviceIoControl(h, cls.IOCTL, q, len(q), buf, 512, ctypes.byref(got), None):
                            _v, _s, crit, warn, cnt = struct.unpack_from("<IIhhH", buf.raw, 0)
                            if cnt:
                                t = struct.unpack_from("<Hh", buf.raw, 24)[1]      # sensor 0: the drive's own
                                if -40 < t < 150:
                                    out[str(n)] = (float(t), warn if 0 < warn < 150 else None,
                                                   crit if 0 < crit < 150 else None)
                    finally:
                        k.CloseHandle(h)
                except Exception:
                    continue
        cls._cache, cls._t = out, now
        return out


class AsusFans:
    """Fan speeds of ASUS laptops, read the way Armoury Crate reads them: the ASUS ACPI driver
    (the ATKACPI device) answers a "device status" question (DSTS) per fan. Read only - nothing is set.
    The answer has bit 16 = the fan exists, the low bits = speed in hundreds of RPM (0 = stopped,
    common when the laptop is idle). Not an ASUS laptop / no driver: available() is False."""
    DSTS = 0x53545344
    IOCTL = 0x0022240C
    FANS = (("CPU", 0x00110013), ("GPU", 0x00110014), ("Middle", 0x00110031))
    _h = None
    _tried = False
    _present = None                     # the fans this laptop has (asked once)

    @classmethod
    def _open(cls):
        if cls._tried:
            return cls._h
        cls._tried = True
        if os.name != "nt":
            return None
        try:
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateFileW.restype = wintypes.HANDLE
            k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                      wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                          ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
            h = k.CreateFileW("\\\\.\\ATKACPI", 0xC0000000, 3, None, 3, 0x80, None)
            if h is None or h in (0, -1, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF):
                return None
            cls._k, cls._h = k, h
        except Exception:
            Logger.error("asus fans open")
            cls._h = None
        return cls._h

    @classmethod
    def _status(cls, dev):
        from ctypes import wintypes
        inb = struct.pack("<IIII", cls.DSTS, 8, dev, 0)
        out = ctypes.create_string_buffer(16)
        n = wintypes.DWORD()
        if not cls._k.DeviceIoControl(cls._h, cls.IOCTL, inb, len(inb), out, 16, ctypes.byref(n), None):
            return None
        return struct.unpack("<I", out.raw[:4])[0]

    @classmethod
    def available(cls):
        return cls._open() is not None and bool(cls.fans())

    @classmethod
    def fans(cls):
        """[(name, device id)] of the fans this laptop reports."""
        if cls._present is None:
            cls._present = []
            if cls._open() is not None:
                for name, dev in cls.FANS:
                    try:
                        v = cls._status(dev)
                    except Exception:
                        v = None
                    if v is not None and v & 0x10000:
                        cls._present.append((name, dev))
        return cls._present

    @classmethod
    def read(cls):
        """[(name, RPM)] now (0 = the fan stands still), or [] when not available."""
        out = []
        if cls._open() is None:
            return out
        for name, dev in cls.fans():
            try:
                v = cls._status(dev)
            except Exception:
                v = None
            if v is None or not v & 0x10000:
                continue
            speed = v & 0xFFFF
            if speed <= 200:                    # hundreds of RPM (more would not be a fan speed)
                out.append((name, speed * 100))
        return out


def battery_pct(b):
    """The charge in % of a psutil battery, or None: Windows says 255 when it does not know it
    (seen on old laptops, 1.40.1: shown as "255%")."""
    p = getattr(b, "percent", None)
    return p if isinstance(p, (int, float)) and 0 <= p <= 100 else None


class BatteryReader:
    @staticmethod
    def read():
        """psutil battery info, or None on PCs without a battery."""
        try:
            return psutil.sensors_battery()
        except Exception:
            return None


# =============================================================== Sensors
class SensorReader:
    """Fans, board / drive temperatures, voltages (LibreHardwareMonitor)."""
    TTL = 2.0
    UNITS = {"Temperature": " °C", "Fan": " RPM", "Voltage": " V",
             "Control": " %", "Level": " %", "Load": " %", "Power": " W",
             "Clock": " MHz", "Current": " A"}

    FAST = 1.0              # s between readings while a fan display (overlay, chart) is shown

    def __init__(self, host, gpu):
        self.host, self.gpu = host, gpu
        self._data = []
        self.t = 0.0                # time.time() of the newest list (fan charts place it there)
        self._bg = BackgroundReader(self._read, self.TTL, "board sensors")

    def read(self, fast=False):
        """[(hardware type, hardware name, sensor type, sensor name, value)].
        Read on a background thread every TTL seconds (FAST while fan speeds are on screen);
        this returns the newest list."""
        self._bg.poke(self.FAST if fast else None)
        return self._data

    def _gpu_by_library(self):
        """Read the graphics card through the sensor library too? Not for an NVIDIA card that NVML
        reads (1.29.0): updating it there cost ~50 ms every 2 s on the author's RTX 4070 Laptop,
        all the time, for nothing NVML does not give (its fan speeds come from NVML below)."""
        g = self.gpu
        return not (g is not None and getattr(g, "available", False) and not getattr(g, "_lhm", False))

    @hw_locked
    def _read(self):
        h = self.host
        hardware = list(h.extra_hw)
        if h.gpu_hw is not None and self._gpu_by_library():
            hardware.append(h.gpu_hw)
        out = []
        if not self._gpu_by_library():       # NVIDIA via NVML: its fans in the same list
            name = getattr(self.gpu, "name", "") or "NVIDIA GPU"
            rpms = getattr(self.gpu, "fan_rpms", ()) or ()
            for i, r in enumerate(rpms):
                out.append(("GpuNvidia", name, "Fan", "GPU Fan" + (" %d" % (i + 1) if len(rpms) > 1 else ""), float(r)))
        for hw in hardware:
            try:
                hw.Update()
                kind, name = hw.HardwareType.ToString(), str(hw.Name)
                for x in hw.Sensors:
                    v = h.value(x)
                    if v is not None:
                        out.append((kind, name, x.SensorType.ToString(),
                                    str(x.Name), v))
            except Exception:
                Logger.error("sensor read")
        self._data = out
        self.t = time.time()
        return out


# =============================================================== Game sessions
class SessionStore:
    """Finished game sessions in one small SQLite file in %APPDATA%\\Lmonitor.

    A row holds the summary (JSON) and the samples (compressed JSON). The newest KEEP
    sessions are kept (for the trend over time); only the newest KEEP_SAMPLES keep their
    samples, older ones only the summary - so the file stays small."""
    KEEP = 200
    KEEP_SAMPLES = 60

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "sessions.db")

    def _con(self):
        return db_open(self.path, "CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                       "game TEXT, start REAL, duration REAL, summary TEXT, samples BLOB)")

    def save(self, summary, samples):
        con = self._con()
        try:
            cur = con.execute(
                "INSERT INTO sessions (game, start, duration, summary, samples)"
                " VALUES (?,?,?,?,?)",
                (summary["game"], summary["start"], summary["duration"],
                 json.dumps(summary),
                 zlib.compress(json.dumps(samples).encode("utf-8"))))
            sid = cur.lastrowid
            con.execute("DELETE FROM sessions WHERE id NOT IN (SELECT id FROM "
                        "sessions ORDER BY start DESC LIMIT ?)", (self.KEEP,))
            con.execute("UPDATE sessions SET samples=NULL WHERE samples IS NOT NULL AND id NOT IN "
                        "(SELECT id FROM sessions ORDER BY start DESC LIMIT ?)", (self.KEEP_SAMPLES,))
            con.commit()
            return sid
        finally:
            con.close()

    def clear_live(self):
        """After a crash a session may still be marked as running: it is not."""
        try:
            con = self._con()
            try:
                for sid, text in con.execute(
                        "SELECT id, summary FROM sessions").fetchall():
                    s = json.loads(text)
                    if s.get("live"):
                        s["live"] = False
                        con.execute("UPDATE sessions SET summary=? WHERE id=?",
                                    (json.dumps(s), sid))
                con.commit()
            finally:
                con.close()
        except Exception:
            Logger.error("session clear_live")

    def rename(self, sid, title):
        """Your own name for a session ("before new driver"); empty = the game's name again."""
        title = " ".join(str(title or "").split())[:60]
        con = self._con()
        try:
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is None:
                return False
            s = json.loads(row[0])
            if title:
                s["title"] = title
            else:
                s.pop("title", None)
            con.execute("UPDATE sessions SET summary=? WHERE id=?", (json.dumps(s), sid))
            con.commit()
            return True
        finally:
            con.close()

    def update(self, sid, summary, samples):
        con = self._con()
        try:
            row = con.execute("SELECT summary FROM sessions WHERE id=?", (sid,)).fetchone()
            if row is not None:                  # renamed while it was still recording: keep the name
                old = json.loads(row[0]).get("title")
                if old and not summary.get("title"):
                    summary = dict(summary, title=old)
            con.execute("UPDATE sessions SET game=?, start=?, duration=?, "
                        "summary=?, samples=? WHERE id=?",
                        (summary["game"], summary["start"], summary["duration"],
                         json.dumps(summary),
                         zlib.compress(json.dumps(samples).encode("utf-8")), sid))
            con.commit()
        finally:
            con.close()

    def samples(self, sid):
        """The readings of one session ({key: [values every 2 s]}), or None (older sessions keep
        only their summary)."""
        try:
            con = self._con()
            try:
                row = con.execute("SELECT samples FROM sessions WHERE id = ?", (sid,)).fetchone()
            finally:
                con.close()
            return json.loads(zlib.decompress(row[0]).decode("utf-8")) if row and row[0] else None
        except Exception:
            Logger.error("session samples")
            return None

    def list(self):
        """Newest first: [{'id', 'game', 'start', 'duration', 'summary'}]"""
        try:
            con = self._con()
            try:
                rows = con.execute("SELECT id, game, start, duration, summary "
                                   "FROM sessions ORDER BY start DESC").fetchall()
            finally:
                con.close()
        except Exception:
            Logger.error("session list")
            return []
        out = []
        for sid, game, start, dur, text in rows:
            try:
                out.append({"id": sid, "game": game, "start": start,
                            "duration": dur, "summary": json.loads(text)})
            except ValueError:
                continue
        return out


    def clear(self):
        con = self._con()
        try:
            con.execute("DELETE FROM sessions")
            con.commit()
            con.execute("VACUUM")
        finally:
            con.close()

    def delete(self, ids):
        con = self._con()
        try:
            con.executemany("DELETE FROM sessions WHERE id=?", [(i,) for i in ids])
            con.commit()
        finally:
            con.close()


class SessionAnalyzer:
    """Turns the samples of one game session into evidence-based findings.

    Nothing is guessed: every finding says what was measured. A high
    temperature alone is never called throttling - the clock must also fall
    while the chip is fully loaded. Missing sensors give "cannot judge"."""
    STEP = 2.0              # seconds between samples
    GPU_HOT, CPU_HOT = 80, 90   # deg C above which a clock drop counts as thermal
    GPU_LOAD, CPU_LOAD = 90, 50
    GPU_DROP, CPU_DROP = 0.10, 0.15
    MIN_SECS = 6            # evidence must last this long
    MIN_FRAMES_LOW1, MIN_FRAMES_LOW01 = 1000, 10000   # frames for a trustworthy 1% / 0.1% low
    HEAVY_CPU, HEAVY_MB = 3.0, 800

    @staticmethod
    def vals(xs):
        return [x for x in xs if x is not None]

    @classmethod
    def pct(cls, xs, p):
        xs = sorted(cls.vals(xs))
        return xs[min(len(xs) - 1, int(p / 100 * len(xs)))] if xs else None

    @classmethod
    def avg(cls, xs):
        xs = cls.vals(xs)
        return sum(xs) / len(xs) if xs else None

    @staticmethod
    def mx(xs):
        xs = [x for x in xs if x is not None]
        return max(xs) if xs else None

    @classmethod
    def throttle(cls, use, temp, clk, load_min, hot, drop, label, approx=False):
        """-> {'status', 'text', 'secs', 'base'}  (status: possible / clock_dip /
        hot_no_drop / ok / no_temp / no_clock / few)"""
        if not cls.vals(temp):
            return {"status": "no_temp", "secs": 0, "base": None,
                    "text": f"{label} temperature not available - cannot judge "
                            "throttling"}
        tmax = cls.mx(temp)
        peak = cls.mx(use)
        cool = {"status": "cool", "secs": 0, "base": None,
                "text": f"{label}: max {tmax:.0f} °C, under {hot} °C - thermal "
                        "throttling unlikely" + (f" (load peaked at {peak:.0f} %)"
                                                 if peak is not None else "")}
        loaded = [i for i in range(len(clk)) if clk[i] is not None
                  and use[i] is not None and use[i] >= load_min]
        if not cls.vals(clk):
            return cool if tmax < hot else {
                "status": "no_clock", "secs": 0, "base": None,
                "text": f"{label} clock not available - cannot tell "
                        "throttling from a hot chip"}
        if len(loaded) < 8:
            return cool if tmax < hot else {
                "status": "few", "secs": 0, "base": None,
                "text": f"{label} reached {tmax:.0f} °C but was rarely fully "
                        "loaded - too little data to judge throttling"}
        base = cls.pct([clk[i] for i in loaded], 90)
        lim = base * (1 - drop)
        dips = [i for i in loaded if clk[i] < lim]
        hot_dips = [i for i in dips if temp[i] is not None and temp[i] >= hot]
        note = " (clock reported by Windows - less exact)" if approx else ""
        if len(hot_dips) * cls.STEP >= cls.MIN_SECS:
            s = len(hot_dips) * cls.STEP
            return {"status": "possible", "secs": s, "base": base,
                    "text": f"Possible thermal throttling: {label} clock fell "
                            f"under {lim:.0f} MHz (usual {base:.0f}) for {s:.0f} s"
                            f" while at {hot}+ °C{note}"}
        if len(dips) * cls.STEP >= cls.MIN_SECS:
            s = len(dips) * cls.STEP
            return {"status": "clock_dip", "secs": s, "base": base,
                    "text": f"{label} clock dipped for {s:.0f} s but the chip was"
                            f" under {hot} °C - not thermal (power limit, game "
                            f"load or boost behaviour){note}"}
        if tmax is not None and tmax >= hot:
            return {"status": "hot_no_drop", "secs": 0, "base": base,
                    "text": f"{label} reached {tmax:.0f} °C but its clock did "
                            f"not fall - no evidence of throttling{note}"}
        return {"status": "ok", "secs": 0, "base": base,
                "text": f"{label}: no throttling evidence (max {tmax:.0f} °C, "
                        f"clock stable){note}"}

    @classmethod
    def drops(cls, c, g_base, c_base):
        """Moments where the frame rate fell far below the last minute."""
        fps, n = c["fps"], len(c["fps"])
        flagged = []
        for i in range(n):
            if fps[i] is None:
                continue
            past = cls.vals(fps[max(0, i - 30):i])
            if len(past) < 10:
                continue
            med = sorted(past)[len(past) // 2]
            if med >= 20 and fps[i] < 0.6 * med:
                flagged.append((i, med))
        groups = []
        for i, med in flagged:
            if groups and i - groups[-1][-1][0] <= 5:
                groups[-1].append((i, med))
            else:
                groups.append([(i, med)])
        out = []
        for g in groups:
            i0, i1 = g[0][0], g[-1][0]
            lo = min(c["fps"][i] for i, _ in g)
            med = g[0][1]
            out.append({"at": c["t"][i0] - c["t"][0], "secs": (i1 - i0 + 1) * cls.STEP,
                        "before": med, "low": lo,
                        "cause": cls.cause(c, max(0, i0 - 1), min(n - 1, i1 + 1),
                                           g_base, c_base)})
        out.sort(key=lambda e: e["low"] / e["before"])
        return sorted(out[:30], key=lambda e: e["at"])

    @classmethod
    def cause(cls, c, a, b, g_base, c_base):
        def m(key):
            return cls.avg(c[key][a:b + 1])
        ram, avail = m("ram"), m("avail")
        gt, gk, gu = m("g_temp"), m("g_clk"), m("g_use")
        ct, ck, cu = m("c_temp"), m("c_clk"), m("c_use")
        if (ram is not None and ram >= 90) or (avail is not None and avail < 1.5):
            return "RAM was nearly full"
        if gt is not None and gk and g_base and gt >= cls.GPU_HOT \
                and gk < g_base * (1 - cls.GPU_DROP):
            return "GPU clock fell while hot (possible thermal throttling)"
        if ct is not None and ck and c_base and ct >= cls.CPU_HOT \
                and ck < c_base * (1 - cls.CPU_DROP):
            return "CPU clock fell while hot (possible thermal throttling)"
        if gu is not None and gu >= 95:
            return "GPU was fully loaded (GPU-limited moment)"
        if cu is not None and cu >= 90:
            return "CPU was fully loaded (CPU-limited moment)"
        return "No limit visible in the recorded sensors"

    @classmethod
    def memory(cls, c):
        ram, avail = c["ram"], c["avail"]
        bad = [i for i in range(len(ram)) if (ram[i] is not None and ram[i] >= 90)
               or (avail[i] is not None and avail[i] < 1.5)]
        peak = cls.mx(ram)
        if peak is None:
            return {"status": "unknown", "text": "RAM usage was not recorded"}
        if len(bad) * cls.STEP >= cls.MIN_SECS:
            low = min(cls.vals(avail)) if cls.vals(avail) else None
            extra = f", lowest free {low:.1f} GB" if low is not None else ""
            return {"status": "low", "text": f"Low RAM: {len(bad) * cls.STEP:.0f}"
                    f" s at 90%+ used (peak {peak:.0f}%{extra})"}
        return {"status": "ok", "text": f"RAM was fine (peak {peak:.0f}% used)"}

    @classmethod
    def vram(cls, c):
        used, tot = c["vram"], c["vram_total"]
        fr = [used[i] / tot[i] for i in range(len(used))
              if used[i] is not None and tot[i]]
        if not fr:
            return {"status": "unknown", "text": "VRAM usage not available"}
        full = [f for f in fr if f >= 0.95]
        if len(full) * cls.STEP >= cls.MIN_SECS:
            return {"status": "full", "text": f"VRAM was almost full for "
                    f"{len(full) * cls.STEP:.0f} s (peak {max(fr) * 100:.0f}%) "
                    "- textures may be swapped to RAM"}
        return {"status": "ok", "text": f"VRAM was fine (peak {max(fr) * 100:.0f}%)"}

    HEAVY_DISK = 20.0       # MB/s on average

    @classmethod
    def apps(cls, scans, n_scans):
        """scans: {name: [cpu_sum, peak_rss_bytes, disk_MBs_sum]} -> heavy background apps
        (with what made them heavy: processor, memory or disk)."""
        out = []
        for name, v in scans.items():
            cpu_sum, rss = v[0], v[1]
            disk = (v[2] if len(v) > 2 else 0.0) / max(1, n_scans)
            cpu = cpu_sum / max(1, n_scans)
            mb = rss / 1024 ** 2
            if cpu >= cls.HEAVY_CPU or mb >= cls.HEAVY_MB or disk >= cls.HEAVY_DISK:
                out.append({"name": name, "cpu": round(cpu, 1), "mb": round(mb), "disk": round(disk, 1)})
        out.sort(key=lambda a: a["cpu"] * 10 + a["mb"] / 100 + a["disk"] / 2, reverse=True)
        return out[:12]

    @classmethod
    def fade(cls, c):
        """First third against last third of the session: did the frame rate fall while the
        chips got hotter? -> {"fps": % change, "g_temp": °C change, "c_temp": °C change} or None
        (needs 3 minutes with a frame rate)."""
        fps = c.get("fps") or []
        n = len(fps)
        if len([f for f in fps if f]) < 90:
            return None
        a, b = slice(0, n // 3), slice(n - n // 3, n)
        f0, f1 = cls.avg(fps[a]), cls.avg(fps[b])
        if not f0 or f1 is None:
            return None
        out = {"fps": (f1 - f0) / f0 * 100}
        for k in ("g_temp", "c_temp"):
            xs = c.get(k) or []
            t0, t1 = cls.avg(xs[a]), cls.avg(xs[b])
            out[k] = None if t0 is None or t1 is None else t1 - t0
        return out

    LIMIT_MIN = 30          # samples (1 minute) before saying what limited the frame rate

    @classmethod
    def limits(cls, c):
        """Shares of the game time (only moments with a frame rate). None = not measured.
        gpu_full: GPU at 95 %+; gpu_spare: GPU under 75 %; cpu_busy: CPU at 85 %+ while the GPU
        had power to spare; power: the driver said "power limit" while the GPU was busy."""
        n = len(c.get("t", []))
        fps, gu, cu = c.get("fps", [None] * n), c.get("g_use", [None] * n), c.get("c_use", [None] * n)
        pl = c.get("g_plim", [None] * n)
        idx = [i for i in range(n) if fps[i] is not None and gu[i] is not None]
        out = {"gpu_full": None, "gpu_spare": None, "cpu_busy": None, "power": None, "samples": len(idx)}
        if len(idx) < cls.LIMIT_MIN:
            return out
        full = [i for i in idx if gu[i] >= 95]
        spare = [i for i in idx if gu[i] < 75]
        out["gpu_full"] = len(full) / len(idx)
        out["gpu_spare"] = len(spare) / len(idx)
        sc = [i for i in spare if cu[i] is not None]
        if sc:
            out["cpu_busy"] = sum(1 for i in sc if cu[i] >= 85) / len(sc)
        busy = [i for i in idx if gu[i] >= 80 and pl[i] is not None]
        if len(busy) >= cls.LIMIT_MIN // 2:
            out["power"] = sum(1 for i in busy if pl[i]) / len(busy)
        return out

    @classmethod
    def summarize(cls, c, meta, frames):
        """c: dict of equal-length lists. meta: names/times. frames: dict with
        count / total_ms / low1 / low01 from PresentMon's frame times."""
        n = len(c["t"])
        approx = bool(meta.get("c_approx"))
        gt = cls.throttle(c["g_use"], c["g_temp"], c["g_clk"], cls.GPU_LOAD,
                          cls.GPU_HOT, cls.GPU_DROP, "GPU")
        ct = cls.throttle(c["c_use"], c["c_temp"], c["c_clk"], cls.CPU_LOAD,
                          cls.CPU_HOT, cls.CPU_DROP, "CPU", approx)
        mem, vr = cls.memory(c), cls.vram(c)
        apps = cls.apps(meta.get("apps", {}), meta.get("scans", 0))
        events = cls.drops(c, gt["base"], ct["base"])
        finds = []

        def add(sev, title, text):
            finds.append({"sev": sev, "title": title, "text": text})
        for key, title, r in (("gpu", "GPU temperature / clock", gt),
                              ("cpu", "CPU temperature / clock", ct)):
            sev = {"possible": "warn", "clock_dip": "notice", "ok": "ok",
                   "cool": "ok", "hot_no_drop": "notice"}.get(r["status"], "unknown")
            add(sev, title, r["text"])
        add({"low": "warn", "ok": "ok"}.get(mem["status"], "unknown"),
            "RAM", mem["text"])
        add({"full": "notice", "ok": "ok"}.get(vr["status"], "unknown"),
            "VRAM", vr["text"])
        heavy = [a for a in apps]
        if heavy:
            names = ", ".join(a["name"] for a in heavy[:3])
            add("notice", "Background apps",
                f"{len(heavy)} heavy app(s) ran during the game, e.g. {names}")
        else:
            add("ok", "Background apps", "No heavy background apps seen")
        if events:
            worst = min(events, key=lambda e: e["low"] / e["before"])
            add("notice", "Frame-rate drops",
                f"{len(events)} drop(s); worst: {worst['before']:.0f} -> "
                f"{worst['low']:.0f} FPS - {worst['cause']}")
        else:
            add("ok", "Frame-rate drops", "No big frame-rate drops")
        a = cls.avg
        limit = cls.limits(c)
        count = frames.get("count", 0) or 0
        avg_fps = 1000.0 * count / frames["total_ms"] if frames.get("total_ms") else None
        # 1% / 0.1% lows need enough frames to mean something: at least 10 frames in the slice
        low1 = frames.get("low1") if count >= cls.MIN_FRAMES_LOW1 else None
        low01 = frames.get("low01") if count >= cls.MIN_FRAMES_LOW01 else None
        ms = lambda f: 1000.0 / f if f else None
        return {
            "game": meta["game"], "start": meta["start"], "end": meta["end"],
            "duration": meta["end"] - meta["start"], "samples": n,
            "cpu_name": meta.get("cpu_name", ""), "gpu_name": meta.get("gpu_name", ""),
            "avg_fps": avg_fps, "low1": low1, "low01": low01, "frames": count,
            # frame time (ms): average, and the slowest 1 % / 0.1 % of frames
            "ft": [ms(avg_fps), ms(low1), ms(low01)],
            "c_pow": [a(c.get("c_pow", [])), cls.mx(c.get("c_pow", []))],
            "g_pow": [a(c.get("g_pow", [])), cls.mx(c.get("g_pow", []))],
            "plan": meta.get("plan", ""), "driver": meta.get("driver", ""),
            "windows": meta.get("windows", ""), "limit": limit, "fade": cls.fade(c),
            "c_use": [a(c["c_use"]), cls.mx(c["c_use"])],
            "g_use": [a(c["g_use"]), cls.mx(c["g_use"])],
            "ram": [a(c["ram"]), cls.mx(c["ram"])],
            "c_temp": [a(c["c_temp"]), cls.mx(c["c_temp"])],
            "g_temp": [a(c["g_temp"]), cls.mx(c["g_temp"])],
            "c_clk": [a(c["c_clk"]), cls.mx(c["c_clk"])],
            "g_clk": [a(c["g_clk"]), cls.mx(c["g_clk"])],
            "vram_peak": cls.mx(c["vram"]), "vram_total": cls.mx(c["vram_total"]),
            "c_approx": approx, "gpu_status": gt["status"],
            "cpu_status": ct["status"], "mem_status": mem["status"],
            "findings": finds, "drops": events, "apps": apps,
        }


class SessionRecorder:
    """Watches for a game (a program that draws frames in front, seen by
    PresentMon), records it every 2 s and saves a session when it ends.

    Programs that are almost never games (browsers, players) are ignored.
    Sessions shorter than a minute are dropped. step() does one cycle and
    runs in a worker thread, so the window never waits for it."""
    STEP = 2.0
    safe = False            # anti-cheat safe mode: do not look at other programs
    START_AFTER = 6         # s of steady frames before a session starts
    END_AFTER = 20          # s without frames = the game ended
    MIN_SECONDS = 60
    SCAN_EVERY = 10         # background-app scan every N samples (20 s)
    CHECKPOINT = 15         # save the running session every N samples (30 s)
    IGNORE = {"lmonitor.exe", "python.exe", "pythonw.exe",     # Lmonitor's own window
              "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
              "vivaldi.exe", "vlc.exe", "mpv.exe", "wmplayer.exe", "spotify.exe",
              "discord.exe", "steamwebhelper.exe", "steam.exe", "obs64.exe",
              "teams.exe", "slack.exe", "code.exe", "devenv.exe", "notepad.exe",
              "searchhost.exe", "startmenuexperiencehost.exe",
              "shellexperiencehost.exe", "taskmgr.exe", "mspaint.exe"}
    SKIP_APPS = {"system idle process", "system", "registry", "memcompression", "memory compression", "secure system",
                 "presentmon.exe", "lmonitor.exe", "python.exe", "pythonw.exe",
                 "searchindexer.exe", "msmpeng.exe"}
    KEYS = ("t", "fps", "c_use", "c_temp", "c_clk", "c_pow", "g_use", "g_temp", "g_clk",
            "g_pow", "vram", "vram_total", "ram", "avail", "g_plim")

    def __init__(self, fps, cpu, gpu, store, enabled=lambda: True):
        self.fps, self.cpu, self.gpu, self.store = fps, cpu, gpu, store
        self.enabled = enabled
        self.load = CpuLoad()
        self.cur = None
        self.cand = None            # (pid, since) while a game is being confirmed
        self.busy = False
        self.version = 0            # +1 whenever a session was saved
        self.last_id = None
        self.procs = {}             # psutil.Process objects (cpu% needs history)
        self._bg = None
        self.extra = lambda: {}     # the backend adds the power plan / graphics driver

    # ---- scheduling
    def tick(self):
        """One cycle on the recorder's own thread (one thread for good: starting a new
        thread every 2 s took 40+ ms each when all cores were busy)."""
        if self.busy:
            return
        self.busy = True
        if self._bg is None:
            self._bg = BackgroundReader(self._run, 2.0, "session recorder")
            self._bg.IDLE = 30.0
        self._bg.poke()

    def _run(self):
        try:
            self.step(time.time())
        except Exception:
            Logger.error("session step")
        finally:
            self.busy = False

    # ---- one cycle
    def step(self, now):
        if not self.enabled() and not self.bench:
            self.cand = None
            if self.cur is not None:
                self.finish(now)
            return
        if self.cur is None:
            self._look_for_game(now)
        else:
            self._sample(now)

    # ---- benchmark: one minute of the game in front, started on request
    BENCH_SECS = 60
    BENCH_START = 3         # s the game must be in front (time to switch back to it)
    BENCH_WAIT = 600        # s to wait for a game before giving up
    bench = None            # None / {"state": "waiting" | "running", "asked": t}
    bench_done = None       # set when one finished: (session id or None, text) - the window takes it

    def start_bench(self, now=None):
        """The user pressed "Run a benchmark": the next game in front is recorded for a minute."""
        now = time.time() if now is None else now
        if self.cur is not None and not self.cur.get("bench"):
            self.finish(now)                 # the normal session so far is kept
        self.cur, self.cand = None, None
        self.bench = {"state": "waiting", "asked": now}
        return True

    def stop_bench(self):
        """Cancel: nothing is saved."""
        if self.cur is not None and self.cur.get("bench"):
            self.cur = None
        self.bench = None

    def _bench_end(self, cur, now):
        cur["bench_left"] = 0
        sid = self._save(cur, now, live=False, bench=True)
        self.cur, self.bench = None, None
        self.bench_done = (sid, "Benchmark finished")

    def _look_for_game(self, now):
        cur = self.fps.current()
        if self.bench and now - self.bench["asked"] > self.BENCH_WAIT:
            self.bench, self.bench_done = None, (None, "Benchmark cancelled: no game was started")
        if cur is None or cur[1].lower() in self.IGNORE:
            self.cand = None
            return
        pid, name = cur
        if self.cand is None or self.cand[0] != pid:
            self.cand = (pid, now)
            return
        wait = self.BENCH_START if self.bench else self.START_AFTER
        if now - self.cand[1] >= wait:
            base = self.fps.counters(pid)
            if base is None:
                return
            self.cand = None
            self.cur = {"pid": pid, "name": name, "start": now, "base": base,
                        "last": base[:2], "last_frame": now, "n": 0,
                        "c": {k: [] for k in self.KEYS}, "apps": {},
                        "scans": 0, "approx": False, "hist": base[2],
                        "sid": None, "extra": self._extra(), "bench": bool(self.bench),
                        "ptime": self._ptime(pid), "paused": False,
                        "acc": [0, 0.0, [0] * 4001, {}]}
            if self.bench:
                self.bench["state"] = "running"

    PAUSE_MAX = 1800        # s a launch may draw no frames (minimized / alt-tab) and still be the same session

    @staticmethod
    def _ptime(pid):
        try:
            return psutil.Process(pid).create_time()
        except Exception:
            return None

    def _alive(self, cur):
        """Is the game's process (the same launch, not a new program with a reused number) still there?"""
        try:
            return psutil.pid_exists(cur["pid"]) and (cur.get("ptime") is None
                                                       or abs(self._ptime(cur["pid"]) - cur["ptime"]) < 1)
        except Exception:
            return False

    def _extra(self):
        try:
            return dict(self.extra() or {})
        except Exception:
            Logger.error("session extra")
            return {}

    def _sample(self, now):
        cur, fps = self.cur, self.fps
        if not fps.recent(cur["pid"], self.END_AFTER):
            if cur.get("bench"):             # the game closed before the minute was over
                self.cur, self.bench = None, None
                self.bench_done = (None, "Benchmark stopped: the game was closed before the minute was over")
                return
            # No frames for a while. If the same launch of the game is still running (it was
            # minimized, or you alt-tabbed away) this is NOT the end of the session: nothing is
            # recorded meanwhile and it goes on when the game draws again. Before, every
            # alt-tab of 20 s+ ended the session and coming back made a second one.
            if self._alive(cur) and now - cur["last_frame"] < self.PAUSE_MAX:
                cur["paused"] = True
                return
            self.finish(cur["last_frame"])
            return
        cur["paused"] = False
        c = cur["c"]
        counters = fps.counters(cur["pid"])
        f = None
        if counters is not None and counters[0] < cur["last"][0]:
            # PresentMon forgot the game while it drew nothing and counts from 0 again:
            # keep what was counted so far
            acc, b = cur["acc"], cur["base"]
            acc[0] += cur["last"][0] - b[0]
            acc[1] += cur["last"][1] - b[1]
            acc[2] = [x + y - z for x, y, z in zip(acc[2], cur["hist"], b[2])]
            m0 = b[3] if len(b) > 3 else {}
            for k, v in (cur.get("modes") or {}).items():
                acc[3][k] = acc[3].get(k, 0) + v - m0.get(k, 0)
            cur["base"] = (0, 0.0, [0] * 4001, {})
            cur["last"], cur["hist"], cur["modes"] = (0, 0.0), [0] * 4001, {}
        if counters is not None:
            dc, dms = counters[0] - cur["last"][0], counters[1] - cur["last"][1]
            cur["last"] = counters[:2]
            cur["hist"] = counters[2]   # kept: PresentMon forgets a program 10 s after its last frame
            if len(counters) > 3:
                cur["modes"] = counters[3]
            if dc > 0 and dms > 0:
                f = 1000.0 * dc / dms
                cur["last_frame"] = now
        vm = psutil.virtual_memory()
        ct = cc = cp = None
        try:
            ct, cp, cc, approx = self.cpu.read(True, True, True)
            cur["approx"] = cur["approx"] or approx
        except Exception:
            Logger.error("session cpu")
        gu = gt = gp = gk = mem = None
        try:
            gu, gt, gp, gk, mem = self.gpu.read(Telemetry.ALL)
        except Exception:
            Logger.error("session gpu")
        row = {"t": now, "fps": f, "c_use": self.load.read(), "c_temp": ct,
               "c_clk": cc, "c_pow": cp, "g_use": gu, "g_temp": gt, "g_clk": gk, "g_pow": gp,
               "vram": mem[0] if mem else None,
               "vram_total": mem[1] if mem else None,
               "ram": vm.percent, "avail": vm.available / 1024 ** 3,
               "g_plim": getattr(self.gpu, "power_limit", None)}
        for k in self.KEYS:
            c[k].append(row[k])
        cur["n"] += 1
        if cur["n"] % self.SCAN_EVERY == 1 and not self.safe:
            self._scan_apps(cur)
        if cur.get("bench"):
            if now - cur["start"] >= self.BENCH_SECS:
                self._bench_end(cur, now)
            return
        if cur["n"] % self.CHECKPOINT == 0 and now - cur["start"] >= self.MIN_SECONDS:
            self._save(cur, now, live=True)   # visible in the list while playing

    def _scan_apps(self, cur):
        """CPU % (of the whole PC) and memory per program name - from one Windows call
        (process_usage), compared with the previous scan."""
        me = os.getpid()
        per = {}
        ncpu = psutil.cpu_count() or 1
        now = time.monotonic()
        try:
            snap = process_usage()
        except Exception:
            Logger.error("process usage")
            snap = {}
        prev, prev_t = self.procs.get("snap"), self.procs.get("t", now)
        dt = max(1e-3, now - prev_t)
        for pid, row in snap.items():
            name, cpu_t, ws = row[0], row[1], row[2]
            io = row[3] if len(row) > 3 else 0
            name = (name or "").lower()
            if pid in (cur["pid"], me, 0) or not name or name in self.SKIP_APPS:
                continue
            old = prev.get(pid) if prev else None
            cpu = disk = 0.0
            if old is not None and old[0].lower() == name:
                cpu = max(0.0, (cpu_t - old[1]) / 1e7 / dt * 100.0 / ncpu)
                if len(old) > 3:
                    disk = max(0.0, (io - old[3]) / dt / 2 ** 20)     # MB/s
            e = per.setdefault(name, [0.0, 0, 0.0])
            e[0] += cpu
            e[1] += ws
            e[2] += disk
        self.procs = {"snap": snap, "t": now}
        if cur["n"] > 1:   # the first pass only primes the CPU counters
            cur["scans"] += 1
            for name, (cpu, rss, disk) in per.items():
                e = cur["apps"].setdefault(name, [0.0, 0, 0.0])
                e[0] += cpu
                e[1] = max(e[1], rss)
                if len(e) < 3:
                    e.append(0.0)
                e[2] += disk

    # ---- end of a session
    def finish(self, end):
        cur, self.cur = self.cur, None
        if cur is None:
            return None
        if end - cur["start"] < self.MIN_SECONDS or cur["n"] < 5:
            return None
        return self._save(cur, end, live=False)

    def _save(self, cur, end, live, bench=False):
        """Write the session so far (a new row, then updates of that row).
        Uses the counters kept at the last sample: PresentMon may already have
        forgotten the program when the game has just closed."""
        b = cur["base"]
        acc = cur.get("acc") or [0, 0.0, [0] * 4001, {}]
        count, ms = acc[0] + cur["last"][0] - b[0], acc[1] + cur["last"][1] - b[1]
        hist = [a + x - y for a, x, y in zip(acc[2], cur["hist"], b[2])]
        frames = {"count": count, "total_ms": ms}
        m0, m1 = (b[3] if len(b) > 3 else {}), cur.get("modes") or {}
        modes = dict(acc[3])
        for k, v in m1.items():
            modes[k] = modes.get(k, 0) + v - m0.get(k, 0)
        modes = {k: v for k, v in modes.items() if v > 0}
        frames.update(FpsMonitor.lows(hist, count))
        meta = {"game": cur["name"], "start": cur["start"], "end": end,
                "c_approx": cur["approx"], "apps": cur["apps"],
                "scans": cur["scans"], "cpu_name": getattr(self.cpu, "name", ""),
                "gpu_name": self.gpu.display_name()}
        meta.update(cur.get("extra") or {})
        summary = SessionAnalyzer.summarize(cur["c"], meta, frames)
        tot = sum(modes.values())
        # how Windows showed the game: a window above a full-screen game (an overlay) can take
        # it out of the fast "independent flip" path - this shows whether that happened
        summary["present_modes"] = {k: round(v / tot, 3) for k, v in modes.items()} if tot else {}
        summary["overlay"] = meta.get("overlay")
        summary["live"] = live
        summary["benchmark"] = bool(bench)
        try:
            if cur["sid"] is None:
                cur["sid"] = self.store.save(summary, cur["c"])
            else:
                self.store.update(cur["sid"], summary, cur["c"])
        except Exception:
            Logger.error("session save")
            return None
        self.last_id = cur["sid"]
        self.version += 1
        return self.last_id

    def stop(self):
        if self.cur is not None:
            self.finish(time.time())

    # ---- what the window shows
    def status(self):
        """-> (text, recording?)"""
        cur = self.cur
        if self.bench:
            if cur is not None and cur.get("bench"):
                left = max(0, int(self.BENCH_SECS - (time.time() - cur["start"])))
                return f"Benchmark running: {cur['name']} - {left} s left", True
            return "Benchmark: switch to your game - it starts by itself", False
        if not self.enabled():
            return "Session recording is off", False
        if cur is not None:
            s = int(time.time() - cur["start"])
            return (f"Recording {cur['name']}  {s // 3600:d}:{s % 3600 // 60:02d}"
                    f":{s % 60:02d}", True)
        if not self.fps.alive:
            return "The frame counter (PresentMon) is not running", False
        return "Waiting for a game (a program drawing frames in front)", False


class SessionView:
    """Text rows for the Sessions page (same row format as the Hardware page)."""

    @staticmethod
    def clock(sec):
        sec = int(sec)
        return (f"{sec // 3600:d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
                if sec >= 3600 else f"{sec // 60:d}:{sec % 60:02d}")

    @staticmethod
    def pair(v, unit="", spec=".0f"):
        if not v or v[0] is None:
            return "n/a"
        return f"{v[0]:{spec}}{unit}  (max {v[1]:{spec}}{unit})"

    @staticmethod
    def wrap(text, first, width=54):
        return [("row", "  " + ln, "") for ln in textwrap.wrap(text, width) or [""]]

    SEV = {"ok": ("OK", "C_OK"), "notice": ("Notice", "YELLOW"),
           "warn": ("Warning", "RED"), "unknown": ("Unknown", "DIM")}

    @classmethod
    def sev(cls, key):
        word, col = cls.SEV.get(key, cls.SEV["unknown"])
        return word, getattr(Theme, col)

    @classmethod
    def rows_summary(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        f = lambda v, u="", sp=".0f": "n/a" if v is None else f"{v:{sp}}{u}"
        when = time.strftime("%d %b %Y  %H:%M", time.localtime(s["start"]))
        lows = " / ".join("n/a" if s[k] is None else f"{s[k]:.1f}"
                          for k in ("low1", "low01"))
        rows = [("row", s["game"], f"{when}   {cls.clock(s['duration'])}"),
                ("head", "Frame rate (from PresentMon frame times)"),
                ("row", "Average FPS", f(s["avg_fps"], "", ".1f")),
                ("row", "1% low / 0.1% low", lows),
                ("head", "Load"),
                ("row", "CPU usage", cls.pair(s["c_use"], " %")),
                ("row", "GPU usage", cls.pair(s["g_use"], " %")),
                ("row", "RAM used", cls.pair(s["ram"], " %")),
                ("row", "VRAM peak", "n/a" if s.get("vram_peak") is None
                 or not s.get("vram_total") else
                 f"{s['vram_peak']:.1f} / {s['vram_total']:.1f} GB"),
                ("head", "Temperature and clocks"),
                ("row", "CPU temperature", cls.pair(s["c_temp"], " °C")),
                ("row", "GPU temperature", cls.pair(s["g_temp"], " °C")),
                ("row", "CPU clock", cls.pair(s["c_clk"], " MHz")
                 + ("  ~" if s.get("c_approx") else "")),
                ("row", "GPU clock", cls.pair(s["g_clk"], " MHz"))]
        pm = s.get("present_modes") or {}
        if pm:
            rows.append(("head", "How Windows showed the game (PresentMon)"))
            for k, v in sorted(pm.items(), key=lambda kv: -kv[1])[:4]:
                rows.append(("row", k or "Unknown", "%.0f %% of frames" % (v * 100)))
            if s.get("overlay") is not None:
                rows.append(("row", "Lmonitor overlay", "on" if s["overlay"] else "off"))
        return rows

    @classmethod
    def rows_findings(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        rows = []
        for fd in s["findings"]:
            word, col = cls.sev(fd["sev"])
            rows.append(("row", fd["title"], word, col))
            rows += cls.wrap(fd["text"], "", 74)
        if len(rows) <= 11:
            rows.append(("row", "", ""))
            rows += cls.wrap("Shown only when the sensors prove it. 'Unknown' = "
                             "a sensor was missing, not 'fine'.", "", 92)
        return rows

    @classmethod
    def rows_drops(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        if not s["drops"]:
            return [("head", "Frame-rate drops"),
                    ("row", "No drop below 60% of the previous minute", "OK",
                     Theme.C_OK)]
        rows = [("head", f"{len(s['drops'])} frame-rate drop(s)")]
        for e in s["drops"]:
            rows.append(("row", f"at {cls.clock(e['at'])}  ({e['secs']:.0f} s)",
                         f"{e['before']:.0f} -> {e['low']:.0f} FPS", Theme.YELLOW))
            rows.append(("row", "  " + e["cause"], ""))
        return rows

    @classmethod
    def rows_apps(cls, s):
        if s is None:
            return [("row", "Select a session in the list above", "")]
        if not s["apps"]:
            return [("head", "Background apps"),
                    ("row", "No heavy background apps were seen", "OK", Theme.C_OK)]
        rows = [("head", "Heavy background apps during the game")]
        for a in s["apps"]:
            mb = a.get("mb", 0)
            mem = f"{mb / 1024:.1f} GB" if mb >= 1024 else f"{mb} MB"
            rows.append(("row", a["name"], f"CPU {a.get('cpu', 0):.1f} %   RAM {mem}",
                         Theme.YELLOW))
        rows.append(("row", "", ""))
        rows += cls.wrap(f"Listed: average over {SessionAnalyzer.HEAVY_CPU:.0f} % "
                         f"of the PC's CPU or over {SessionAnalyzer.HEAVY_MB} MB. "
                         "Close what you do not need before playing.", "")
        return rows

class Alerts:
    """Warnings about things that really matter, in plain words - checked on every reading.

    A problem must last a while before it is reported (no warning for one hot second),
    an ongoing problem is reported once, and the same warning comes back at the earliest
    after COOLDOWN seconds and only after the problem had gone away. Only real readings
    are used: a missing sensor never raises (or hides) a warning by guessing."""
    COOLDOWN = 15 * 60
    CLEAR_AFTER = 60            # s the problem must be gone before it counts as over
    KEEP = 20                   # recent warnings kept for the Hardware page

    # key: (seconds it must last, title, what to do)
    RULES = {
        "cpu_hot": (30, "Your processor is running very hot.",
                    "Make sure the air vents are free and the fans are clean. A laptop cools better on a hard surface."),
        "gpu_hot": (30, "Your graphics card is running very hot.",
                    "Make sure the air vents are free and the fans are clean, or lower the graphics settings a little."),
        "gpu_throttle": (5, "Your graphics card is reducing its performance because of high temperature.",
                         "Your games may run slower until it cools down. Clean the fans and vents and give it more air."),
        "cpu_jump": (0, "Your processor heated up very fast without more work to do.",
                     "A fan may have stopped or an air vent may be blocked. Check that the fans are spinning."),
        "gpu_jump": (0, "Your graphics card heated up very fast without more work to do.",
                     "A fan may have stopped or an air vent may be blocked. Check that the fans are spinning."),
        "vram_full": (30, "Your graphics card's memory is almost full.",
                      "The game may stutter. Lower the texture quality in the game's settings."),
        "ram_full": (30, "Your PC is almost out of memory (RAM).",
                     "Close programs you do not need, for example a browser with many tabs."),
        "disk_full": (0, "A drive is almost full.",
                      "Less than a tenth is free. Open Storage to see what can be cleaned."),
        "batt_worn": (0, "Your battery has worn down.",
                      "It holds less than 70% of the charge it held when new. That is normal after a few years."),
        "fps_drop": (3, "Your frame rate dropped a lot.",
                     "Something took the PC's power away from the game. Open Sessions after playing to see what it was."),
    }
    # the tray message is made in Python, so its Persian text lives here (fa.js has the same)
    FA = {
        "cpu_hot": ("پردازنده خیلی داغ شده است.",
                    "مطمئن شو دریچه‌های هوا باز و فن‌ها تمیز هستند. لپ‌تاپ روی سطح سفت بهتر خنک می‌شود."),
        "gpu_hot": ("کارت گرافیک خیلی داغ شده است.",
                    "مطمئن شو دریچه‌های هوا باز و فن‌ها تمیز هستند، یا تنظیمات گرافیک را کمی پایین بیاور."),
        "gpu_throttle": ("کارت گرافیک به‌خاطر دمای بالا کارایی‌اش را کم کرده است.",
                         "تا خنک شود بازی‌ها ممکن است کندتر اجرا شوند. فن‌ها و دریچه‌ها را تمیز کن و جای هوا بده."),
        "cpu_jump": ("پردازنده بدون کار بیشتر، خیلی سریع داغ شد.",
                     "شاید یک فن از کار افتاده یا دریچه‌ی هوا بسته شده است. چرخیدن فن‌ها را بررسی کن."),
        "gpu_jump": ("کارت گرافیک بدون کار بیشتر، خیلی سریع داغ شد.",
                     "شاید یک فن از کار افتاده یا دریچه‌ی هوا بسته شده است. چرخیدن فن‌ها را بررسی کن."),
        "vram_full": ("حافظه‌ی کارت گرافیک تقریباً پر است.",
                      "ممکن است بازی لگ بزند. کیفیت بافت‌ها (Texture) را در تنظیمات بازی پایین بیاور."),
        "ram_full": ("رم کامپیوتر تقریباً پر شده است.",
                     "برنامه‌هایی را که لازم نداری ببند، مثلاً مرورگری با تب‌های زیاد."),
        "disk_full": ("یک درایو تقریباً پر شده است.",
                      "کمتر از یک‌دهم آن خالی است. «ذخیره‌سازی» را باز کن تا ببینی چه چیزی پاک‌شدنی است."),
        "batt_worn": ("باتری فرسوده شده است.",
                      "کمتر از ۷۰٪ شارژ روز اولش را نگه می‌دارد. بعد از چند سال این عادی است."),
        "fps_drop": ("نرخ فریم خیلی افت کرد.",
                     "چیزی توان کامپیوتر را از بازی گرفت. بعد از بازی در «جلسه‌ها» ببین چه بود."),
    }
    CPU_HOT, GPU_HOT = 96, 88           # °C, held for the rule's time
    JUMP, JUMP_SECS, JUMP_LOAD = 25, 20, 15   # +25 °C within 20 s while the load rose < 15 points ...
    # ... and ending this hot. A laptop processor jumps 20 °C in seconds from a short burst on one
    # core (hardly visible in the total load) - that is normal and gave a false "fan stopped?".
    JUMP_END = {1: 90, 2: 80}                 # °C at the end: processor (index 1), graphics card (2)
    VRAM_FULL, RAM_FULL = 0.95, 92
    # 1.40.0: each kind of warning can be switched off on the Hardware page (settings "alerts_off")
    GROUPS = {"cpu": ("cpu_hot", "cpu_jump"), "gpu": ("gpu_hot", "gpu_throttle", "gpu_jump", "vram_full"),
              "ram": ("ram_full",), "fps": ("fps_drop",), "disk": ("disk_full",), "batt": ("batt_worn",)}
    DISK_FREE, BATT_HEALTH = 0.10, 70    # share of a drive that is free; % of the first charge
    ONCE_A_DAY = ("disk_full", "batt_worn")     # slow things: the same warning at most once a day
    CPU_RANGE, GPU_RANGE = (80, 100), (75, 95)      # °C the user may pick for "very hot"
    FPS_MIN_USUAL, FPS_FALL = 40, 0.5    # usual FPS of the last minute at least 40; now under half

    def __init__(self):
        self.since = {}             # key -> when the condition started
        self.gone = {}              # key -> when it stopped
        self.active = set()         # reported and not over yet
        self.last = {}              # key -> when it was last reported
        self.recent = deque(maxlen=self.KEEP)
        self.hist = deque(maxlen=40)    # (t, c_temp, g_temp, c_use, g_use)
        self.fps_hist = deque(maxlen=120)  # (t, fps of the game in front)
        self.lock = threading.Lock()
        self.pending = []           # new warnings for the window / tray
        self.off = set()            # groups switched off (GROUPS keys)
        self.cpu_hot, self.gpu_hot = self.CPU_HOT, self.GPU_HOT
        self.drive_free = None      # the smallest free share of the inside drives (0..1), None = not read
        self.batt_health = None     # %, None = not reported

    def configure(self, off=(), cpu=None, gpu=None):
        """The user's choices (Hardware page): groups switched off, the "very hot" temperatures."""
        self.off = {g for g in off if g in self.GROUPS}
        if isinstance(cpu, (int, float)) and self.CPU_RANGE[0] <= cpu <= self.CPU_RANGE[1]:
            self.cpu_hot = cpu
        if isinstance(gpu, (int, float)) and self.GPU_RANGE[0] <= gpu <= self.GPU_RANGE[1]:
            self.gpu_hot = gpu

    def _jump(self, now, i_temp, i_use):
        """Temperature rose JUMP °C in JUMP_SECS while the load hardly changed."""
        old = [h for h in self.hist if now - h[0] <= self.JUMP_SECS and h[i_temp] is not None]
        if len(old) < 2:
            return False
        first, last = old[0], old[-1]
        if last[0] - first[0] < 3:
            return False
        rise = last[i_temp] - first[i_temp]
        u0, u1 = first[i_use], last[i_use]
        return (rise >= self.JUMP and last[i_temp] >= self.JUMP_END.get(i_temp, 90)
                and u0 is not None and u1 is not None and abs(u1 - u0) < self.JUMP_LOAD)

    def conditions(self, snap, fps, now, thermal=None):
        """Which problems are there right now. -> set of rule keys"""
        ct, gt = snap.get("c_temp"), snap.get("g_temp")
        cu, gu = snap.get("c_use"), snap.get("g_use")
        self.hist.append((now, ct, gt, cu, gu))
        on = set()
        if ct is not None and ct >= self.cpu_hot:
            on.add("cpu_hot")
        if gt is not None and gt >= self.gpu_hot:
            on.add("gpu_hot")
        if thermal and gu is not None and gu >= 50:
            on.add("gpu_throttle")
        if self._jump(now, 1, 3):
            on.add("cpu_jump")
        if self._jump(now, 2, 4):
            on.add("gpu_jump")
        mem = snap.get("g_mem")
        if mem and mem[1] and mem[0] / mem[1] >= self.VRAM_FULL:
            on.add("vram_full")
        r = snap.get("r_use")
        if r is not None and r >= self.RAM_FULL:
            on.add("ram_full")
        if self.drive_free is not None and self.drive_free < self.DISK_FREE:
            on.add("disk_full")
        if self.batt_health is not None and self.batt_health < self.BATT_HEALTH:
            on.add("batt_worn")
        if fps is not None:
            self.fps_hist.append((now, fps))
            past = [f for t, f in self.fps_hist if 5 < now - t <= 65]
            if len(past) >= 10:
                usual = sorted(past)[len(past) // 2]
                if usual >= self.FPS_MIN_USUAL and fps < usual * self.FPS_FALL:
                    on.add("fps_drop")
        else:
            self.fps_hist.clear()       # no game in front: start again
        return on

    def check(self, snap, fps, now=None, thermal=None):
        """One reading. -> list of new warnings [{key, title, tip, t}]"""
        now = time.time() if now is None else now
        on = self.conditions(snap, fps, now, thermal)
        for g in self.off:
            on.difference_update(self.GROUPS[g])
        new = []
        with self.lock:
            for key in self.RULES:
                if key in on:
                    self.since.setdefault(key, now)
                    self.gone.pop(key, None)
                    hold = self.RULES[key][0]
                    if (key not in self.active and now - self.since[key] >= hold
                            and now - self.last.get(key, -1e12) >= (86400 if key in self.ONCE_A_DAY else self.COOLDOWN)):
                        self.active.add(key)
                        self.last[key] = now
                        a = {"key": key, "title": self.RULES[key][1], "tip": self.RULES[key][2], "t": now}
                        self.recent.appendleft(a)
                        new.append(a)
                else:
                    self.since.pop(key, None)
                    if key in self.active:
                        g = self.gone.setdefault(key, now)
                        if now - g >= self.CLEAR_AFTER:
                            self.active.discard(key)
                            self.gone.pop(key, None)
            self.pending.extend(new)
        return new

    def take(self):
        """New warnings since the last call (the window shows them next to the clock)."""
        with self.lock:
            out, self.pending = self.pending, []
        return out


def windows_build():
    """'26100.2314' (build.update) - to notice a Windows update between two sessions."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            build = str(winreg.QueryValueEx(k, "CurrentBuild")[0])
            try:
                ubr = winreg.QueryValueEx(k, "UBR")[0]
            except OSError:
                ubr = None
        return build + ("." + str(ubr) if ubr is not None else "")
    except Exception:
        return ""


class Baseline:
    """What this PC looked like last time (graphics driver, Windows build, processor,
    graphics card, memory) in %APPDATA%/Lmonitor/baseline.json, and the changes seen since
    (newest 20). Read once a day at most - no background monitoring."""
    KEEP = 20
    KEYS = (("driver", "Graphics driver"), ("windows", "Windows build"), ("cpu", "Processor"),
            ("gpu", "Graphics card"), ("ram_gb", "Memory (RAM)"))

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "baseline.json")

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def update(self, now_vals, t=None):
        """now_vals: {key: value} (empty values are skipped - unknown is not a change).
        -> the changes found this time [{key, label, before, after, t}]"""
        t = time.time() if t is None else t
        d = self.load()
        base, hist, new = d.get("values") or {}, d.get("changes") or [], []
        for key, label in self.KEYS:
            v = now_vals.get(key)
            if v in (None, ""):
                continue
            old = base.get(key)
            if old not in (None, "") and str(old) != str(v):
                new.append({"key": key, "label": label, "before": old, "after": v, "t": t})
            base[key] = v
        d = {"values": base, "changes": (hist + new)[-self.KEEP:], "t": t}
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except Exception:
            Logger.error("baseline save")
        return new

    def changes(self, since=None):
        ch = self.load().get("changes") or []
        return [c for c in ch if since is None or c.get("t", 0) >= since]


class Insights:
    """The few most important things right now, in plain words, each with its reason.
    Built only from what Lmonitor already measured (sessions, warnings, PC check, the
    baseline). Nothing is said without data behind it; a change is never called the cause
    of another one."""
    MAX = 4
    SEV = {"warn": 0, "notice": 1, "info": 2, "ok": 3}

    @staticmethod
    def comparable(xs):
        return [x for x in xs if not x.get("live") and not x.get("benchmark") and x.get("avg_fps")
                and (x.get("duration") or 0) >= SessionReport.MIN_COMPARE_SECS]

    @classmethod
    def change_effect(cls, sessions, t, label):
        """Average FPS of each game before / after the moment `t` (a driver / Windows change),
        only games with comparable sessions on both sides. -> sentences"""
        out, by = [], {}
        for s in sessions:
            by.setdefault((s.get("game") or "").lower(), []).append(s)
        med = lambda xs: sorted(xs)[len(xs) // 2]
        for game, xs in by.items():
            xs = cls.comparable(xs)
            before = [x["avg_fps"] for x in xs if x["start"] < t][-5:]
            after = [x["avg_fps"] for x in xs if x["start"] >= t][:5]
            if not before or not after:
                continue
            d = (med(after) - med(before)) / med(before) * 100
            name = xs[0].get("display") or xs[0]["game"]
            if abs(d) < SessionReport.SAME_FPS:
                out.append("%s: about the same FPS as before (%d session(s) before, %d after)." % (name, len(before), len(after)))
            else:
                out.append("%s: about %.0f %% %s average FPS than before (%d session(s) before, %d after)."
                           % (name, abs(d), "more" if d > 0 else "less", len(before), len(after)))
        return out

    @classmethod
    def build(cls, sessions, changes, alerts=(), scan_issues=None, now=None):
        """sessions: summaries (oldest first, with "display" = the name shown).
        changes: Baseline changes. alerts: recent warnings. -> [{sev, text, why}]"""
        now = time.time() if now is None else now
        out = []
        def add(sev, text, why=""):
            if not any(o["text"] == text for o in out):
                out.append({"sev": sev, "text": text, "why": why})
        for a in alerts:
            if now - a.get("t", 0) <= 86400:
                add("warn", a["title"], "Warned at %s." % time.strftime("%H:%M", time.localtime(a["t"])))
        done = [s for s in sessions if not s.get("live")]
        # what changed on this PC (last 14 days) - and what happened to the games since
        for c in changes:
            if now - c.get("t", 0) > 14 * 86400:
                continue
            text = "%s changed: %s -> %s." % (c["label"], c["before"], c["after"])
            if c["key"] in ("driver", "windows"):
                eff = cls.change_effect(done, c["t"], c["label"])
                why = (" ".join(eff[:2]) + " Lmonitor cannot tell if the change caused this.") if eff else \
                    "Not enough comparable sessions before and after it yet to tell if games run differently."
            else:
                eff = []
                why = "Detected %s." % time.strftime("%d %b", time.localtime(c["t"]))
            # games run measurably differently since then: worth more attention (still no blame)
            add("notice" if any("average FPS than before" in e for e in eff) else "info", text, why)
        # the latest game against its own usual
        if done:
            last = done[-1]
            same = [x for x in done[:-1] if (x.get("game") or "").lower() == (last.get("game") or "").lower()]
            name = last.get("display") or last.get("game")
            for t in SessionReport.trend(last, same):
                if t["better"] is None:
                    continue
                if t["label"] == "Average FPS":
                    add("ok" if t["better"] else "notice",
                        "%s ran %s than in your earlier sessions." % (name, "better" if t["better"] else "worse"),
                        "Average FPS %s (usual = the middle of up to 5 earlier sessions)." % t["text"])
                if t["label"] == "GPU hottest" and not t["better"]:
                    add("notice", "Your graphics card got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
                if t["label"] == "CPU hottest" and not t["better"]:
                    add("notice", "Your processor got hotter than usual in %s." % name, "Hottest point %s." % t["text"])
            vp, vt = last.get("vram_peak"), last.get("vram_total")
            if vp and vt and vp / vt >= 0.9:
                add("notice", "Graphics memory was almost full in %s." % name,
                    "Peak %.1f of %.1f GB. Lower texture quality if the game stutters." % (vp, vt))
            for n in SessionReport.noticed(last):
                if n["sev"] == "warn":
                    add("warn", n["text"], "In your last session of %s." % name)
        if scan_issues:
            for i in scan_issues:
                if i.get("id") in ("ev_kernel41", "ev_bugcheck") and i.get("sev") in ("warn", "notice"):
                    add("notice", i["title"], (i.get("evidence") or [""])[0])
        if not out:
            if done:
                add("ok", "Your system has been running normally.",
                    "No warnings, no changes and your games run as usual.")
            else:
                add("info", "Lmonitor is still learning your PC.",
                    "Play a game for a minute or longer: its numbers become the usual to compare with.")
        out.sort(key=lambda o: cls.SEV.get(o["sev"], 9))
        return out[:cls.MAX]


class SessionReport:
    """What the Sessions page shows for one game: the important numbers first, in plain
    words what was noticed, and a comparison of two sessions. Only measured values;
    None means "not measured" and is never filled in with a guess."""

    @staticmethod
    def _m(pair, i):
        return pair[i] if isinstance(pair, (list, tuple)) and len(pair) > i else None

    @classmethod
    def tiles(cls, s):
        """The main numbers. value None = not measured."""
        m = cls._m
        return [
            {"key": "avg_fps", "label": "Average FPS", "value": s.get("avg_fps"), "unit": ""},
            {"key": "low1", "label": "1% low FPS", "value": s.get("low1"), "unit": ""},
            {"key": "low01", "label": "0.1% low FPS", "value": s.get("low01"), "unit": ""},
            {"key": "duration", "label": "Played", "value": s.get("duration"), "unit": "time"},
            {"key": "c_temp", "label": "CPU hottest", "value": m(s.get("c_temp"), 1), "unit": "°C"},
            {"key": "g_temp", "label": "GPU hottest", "value": m(s.get("g_temp"), 1), "unit": "°C"},
            {"key": "c_pow", "label": "CPU power (average)", "value": m(s.get("c_pow"), 0), "unit": "W"},
            {"key": "g_pow", "label": "GPU power (average)", "value": m(s.get("g_pow"), 0), "unit": "W"},
        ]

    # (summary key, status) -> (severity, what happened, what to do)
    PLAIN = (
        ("gpu_status", "possible", "GPU temperature / clock", "warn",
         "Your graphics card slowed itself down because it got too hot.",
         "Clean the fans and air vents, keep a laptop on a hard surface or a cooling pad, "
         "or lower the graphics settings a little."),
        ("cpu_status", "possible", "CPU temperature / clock", "warn",
         "Your processor slowed itself down because it got too hot.",
         "Clean the fans and air vents and make sure air can get in and out. "
         "Old thermal paste can also cause this."),
        ("mem_status", "low", "RAM", "warn",
         "Your PC ran low on memory (RAM). This can cause stutters.",
         "Close programs you do not need (a browser with many tabs) before playing."),
    )

    @classmethod
    def noticed(cls, s):
        """[{sev, text, tip, more}] - what was found, in plain words, worst first."""
        out = []
        more = {f["title"]: f["text"] for f in s.get("findings", [])}
        for key, status, src, sev, text, tip in cls.PLAIN:
            if s.get(key) == status:
                out.append({"sev": sev, "text": text, "tip": tip, "more": more.get(src, "")})
        for f in s.get("findings", []):
            if f["title"] == "VRAM" and f["sev"] == "notice":
                out.append({"sev": "notice", "text": "The graphics card's memory was almost full.",
                            "tip": "Lower the texture quality in the game's settings.", "more": f["text"]})
        if s.get("apps"):
            def why(a):
                w = []
                if a.get("cpu", 0) >= SessionAnalyzer.HEAVY_CPU:          # older sessions may lack a field
                    w.append("processor %.0f %%" % a["cpu"])
                if a.get("mb", 0) >= SessionAnalyzer.HEAVY_MB:
                    w.append("memory %.1f GB" % (a["mb"] / 1024))
                if a.get("disk", 0) >= SessionAnalyzer.HEAVY_DISK:
                    w.append("disk %.0f MB/s" % a["disk"])
                return "%s (%s)" % (a["name"], ", ".join(w))
            names = ", ".join(why(a) for a in s["apps"][:3])
            out.append({"sev": "notice", "text": "Other programs used a lot of your PC while you played.",
                        "tip": "Close what you do not need before playing: " + names + ".",
                        "more": "Listed: average over %.0f %% of the CPU, over %d MB of memory or over %.0f MB/s "
                                "of disk use. This does not prove they slowed the game - only that they were busy."
                                % (SessionAnalyzer.HEAVY_CPU, SessionAnalyzer.HEAVY_MB, SessionAnalyzer.HEAVY_DISK)})
        lim = s.get("limit") or {}
        if (lim.get("power") or 0) >= 0.3:
            out.append({"sev": "notice",
                        "text": "Your graphics card's performance may have been limited by its power settings.",
                        "tip": "On a laptop: plug it in and choose a performance mode. On a desktop this is "
                               "how the card is set up, and it is normal.",
                        "more": "The graphics driver reported its power limit for %.0f %% of the time the card was busy."
                                % (lim["power"] * 100)})
        if (lim.get("gpu_full") or 0) >= 0.6:
            out.append({"sev": "info",
                        "text": "Your graphics card set the frame rate: it worked at full power most of the time.",
                        "tip": "That is normal in demanding games. Lower graphics settings or resolution give more FPS.",
                        "more": "Graphics card at 95 %% or more for %.0f %% of the game." % (lim["gpu_full"] * 100)})
        elif (lim.get("gpu_spare") or 0) >= 0.5:
            cpu = (lim.get("cpu_busy") or 0) >= 0.5
            out.append({"sev": "info",
                        "text": "Your graphics card often had power to spare, so something else set the frame rate.",
                        "tip": ("The processor was very busy at the same time, so it is probably the limit. "
                                if cpu else "") + "Other possible reasons: an FPS limit or V-Sync, or the game itself.",
                        "more": "Graphics card under 75 %% for %.0f %% of the game%s." % (
                            lim["gpu_spare"] * 100,
                            "; processor at 85 %% or more in %.0f %% of those moments" % (lim["cpu_busy"] * 100)
                            if lim.get("cpu_busy") is not None else "")})
        fd = s.get("fade") or {}
        if fd and fd.get("fps") is not None and fd["fps"] <= -10:
            hot = [(k, v) for k, v in (("graphics card", fd.get("g_temp")), ("processor", fd.get("c_temp")))
                   if v is not None and v >= 5]
            out.append({"sev": "notice",
                        "text": "The game got slower the longer you played (%.0f %% fewer FPS at the end)." % -fd["fps"],
                        "tip": ("The %s got %.0f °C hotter at the same time, so heat is a likely reason: give it more air."
                                % hot[0]) if hot else "Temperatures stayed about the same, so heat is not the likely reason "
                                                     "- it may be the game itself (a busier part of it).",
                        "more": "Average of the first third of the session against the last third."})
        drops = s.get("drops") or []
        if drops:
            worst = min(drops, key=lambda e: e["low"] / e["before"])
            out.append({"sev": "notice", "text": "The frame rate dropped sharply %d time(s)." % len(drops),
                        "tip": "",
                        "more": "Worst: %.0f -> %.0f FPS. %s" % (worst["before"], worst["low"], worst["cause"])})
        out.sort(key=lambda x: {"warn": 0, "notice": 1}.get(x["sev"], 2))
        return out

    @staticmethod
    def verdict(s, noticed):
        if s.get("avg_fps") is None:
            return "The frame rate was not measured for this game, so only temperatures and load are shown."
        if not [n for n in noticed if n["sev"] in ("warn", "notice")]:
            return "A smooth session: nothing slowed the game down."
        if any(n["sev"] == "warn" for n in noticed):
            return "Something slowed the game down - see below."
        return "Mostly fine, with a few things worth knowing."

    @classmethod
    def what_if(cls, s):
        """'What if I change ...?' answered only from what this session measured - a direction
        ("likely more FPS"), never a number, and saying when it cannot be told."""
        lim, out = s.get("limit") or {}, []
        if s.get("avg_fps") is None or lim.get("gpu_full") is None:
            return [{"text": "Not enough measurements in this session to say what a change would do.", "sure": False}]
        if lim["gpu_full"] >= 0.6:
            out.append({"text": "Lower resolution or graphics settings: likely more FPS - the graphics card was the limit "
                                "%.0f %% of the time. How much more depends on the game." % (lim["gpu_full"] * 100), "sure": True})
            out.append({"text": "A faster processor: unlikely to help much in this game.", "sure": True})
        elif lim.get("gpu_spare") is not None and lim["gpu_spare"] >= 0.5:
            out.append({"text": "Higher graphics settings: likely little FPS lost - the graphics card had power to spare "
                                "%.0f %% of the time." % (lim["gpu_spare"] * 100), "sure": True})
            out.append({"text": "Lower resolution or settings: unlikely to give much more FPS here.", "sure": True})
        else:
            out.append({"text": "Changing graphics settings: the effect cannot be told - the graphics card was neither "
                                "clearly at its limit nor clearly idle.", "sure": False})
        if s.get("mem_status") == "low":
            out.append({"text": "More RAM: likely to help - your PC ran low on memory.", "sure": True})
        elif (s.get("ram") or [None, None])[1] is not None:
            out.append({"text": "More RAM: unlikely to raise FPS - memory peaked at %.0f %%." % s["ram"][1], "sure": True})
        if any(f["title"] == "VRAM" and f["sev"] == "notice" for f in s.get("findings", [])):
            out.append({"text": "Lower texture quality: likely smoother - the graphics memory was almost full.", "sure": True})
        return out

    # ---- the same game over time
    @classmethod
    def trend(cls, s, earlier):
        """This session against the usual of earlier sessions of the same game (median of up
        to 5). -> [{label, text, better}] - empty with fewer than 2 earlier sessions."""
        earlier = [e for e in earlier if bool(e.get("benchmark")) == bool(s.get("benchmark"))][-5:]
        if len(earlier) < 2:
            return []
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        out = []
        for label, get, same, unit, higher_better, pct in (
                ("Average FPS", lambda x: x.get("avg_fps"), cls.SAME_FPS, "", True, True),
                ("1% low FPS", lambda x: x.get("low1"), cls.SAME_FPS, "", True, True),
                ("GPU usage", lambda x: cls._m(x.get("g_use"), 0), 8.0, "points", None, False),
                ("Graphics memory", lambda x: x.get("vram_peak"), 0.5, "GB", None, False),
                ("GPU hottest", lambda x: cls._m(x.get("g_temp"), 1), cls.SAME_TEMP, "°C", False, False),
                ("CPU hottest", lambda x: cls._m(x.get("c_temp"), 1), cls.SAME_TEMP, "°C", False, False)):
            now, usual = get(s), med([v for v in map(get, earlier) if v is not None])
            if now is None or usual is None or (pct and usual <= 0):
                continue
            d = (now - usual) / usual * 100 if pct else now - usual
            if abs(d) < same:
                if higher_better is not None:     # "about the same" only for the main numbers
                    out.append({"label": label, "text": "about the same as usual", "better": None})
            else:
                out.append({"label": label, "better": None if higher_better is None else (d > 0) == higher_better,
                            "text": ("%.1f" if unit == "GB" else "%.0f") % abs(d) + " %s %s than usual" % (
                                "%" if pct else unit, "higher" if d > 0 else "lower")})
        return out

    # ---- two sessions side by side
    MIN_COMPARE_SECS = 120          # shorter sessions vary too much to compare
    SAME_FPS, SAME_TEMP, SAME_POW = 3.0, 2.0, 3.0   # smaller differences = "about the same"

    @classmethod
    def compare(cls, a, b, changes=()):
        """Two session summaries; the older one is "before".
        -> {ok, note, rows: [{label, before, after, unit, text, better}], changed: [text]}"""
        if a["start"] > b["start"]:
            a, b = b, a
        res = {"ok": False, "note": "", "rows": [], "changed": []}
        if a.get("game") != b.get("game"):
            res["note"] = ("These are two different games, so the numbers cannot be compared fairly. "
                           "Pick two sessions of the same game.")
            return res
        if bool(a.get("benchmark")) != bool(b.get("benchmark")):
            res["note"] = "A benchmark and a normal session are not compared: pick two benchmarks or two sessions."
            return res
        need = 50 if a.get("benchmark") else cls.MIN_COMPARE_SECS
        if min(a.get("duration") or 0, b.get("duration") or 0) < need:
            res["note"] = "One of the sessions is shorter than 2 minutes - too short for a fair comparison."
            return res
        m, rows = cls._m, []

        def row(label, va, vb, unit, noun, same, pct, higher_better):
            if va is None or vb is None or (pct and va <= 0):
                return
            d = (vb - va) / va * 100 if pct else vb - va
            if abs(d) < same:
                text, better = "Your %s stayed about the same." % noun, None
            else:
                text = "Your %s %s by %.0f %s." % (noun, "increased" if d > 0 else "decreased", abs(d),
                                                   "%" if pct else unit)
                better = (d > 0) == higher_better
            rows.append({"label": label, "before": va, "after": vb, "unit": unit, "text": text, "better": better})

        row("Average FPS", a.get("avg_fps"), b.get("avg_fps"), "", "average FPS", cls.SAME_FPS, True, True)
        row("1% low FPS", a.get("low1"), b.get("low1"), "", "1% low FPS", cls.SAME_FPS, True, True)
        row("CPU temperature", m(a.get("c_temp"), 0), m(b.get("c_temp"), 0), "°C",
            "average CPU temperature", cls.SAME_TEMP, False, False)
        row("GPU temperature", m(a.get("g_temp"), 0), m(b.get("g_temp"), 0), "°C",
            "average GPU temperature", cls.SAME_TEMP, False, False)
        row("CPU power", m(a.get("c_pow"), 0), m(b.get("c_pow"), 0), "W", "average CPU power", cls.SAME_POW, False, False)
        row("GPU power", m(a.get("g_pow"), 0), m(b.get("g_pow"), 0), "W", "average GPU power", cls.SAME_POW, False, False)
        res["rows"], res["ok"] = rows, bool(rows)
        if not rows:
            res["note"] = "Not enough measured values in both sessions to compare."
        ch = []                         # what changed in between - only what Lmonitor knows for sure
        if a.get("driver") and b.get("driver") and a["driver"] != b["driver"]:
            ch.append("Graphics driver: %s -> %s" % (a["driver"], b["driver"]))
        if a.get("plan") and b.get("plan") and a["plan"] != b["plan"]:
            ch.append("Power plan: %s -> %s" % (a["plan"], b["plan"]))
        if a.get("overlay") is not None and b.get("overlay") is not None and a["overlay"] != b["overlay"]:
            ch.append("Overlay: %s -> %s" % ("on" if a["overlay"] else "off", "on" if b["overlay"] else "off"))
        if a.get("windows") and b.get("windows") and a["windows"] != b["windows"]:
            ch.append("Windows update: build %s -> %s" % (a["windows"], b["windows"]))
        end_a = a["start"] + (a.get("duration") or 0)
        for c in changes:
            if end_a <= c.get("t", 0) <= b["start"] and c.get("status") in ("applied", "reverted") and c.get("title"):
                ch.append(c["title"])
        res["changed"] = ch[:8]
        return res


# =============================================================== Diagnostics
class ScanStore:
    """The last scans (issues only), kept in %APPDATA%\\Lmonitor\\scans.json.
    Reports and before/after comparisons read them later."""
    KEEP = 20

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "scans.json")

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def add(self, scan):
        scans = (self.load() + [scan])[-self.KEEP:]
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(scans, f)
            os.replace(tmp, self.path)
        except Exception:
            Logger.error("scan store")


class DiagCollector:
    """Reads the facts from Windows (PowerShell, registry, psutil). Every
    reader returns None when Windows did not answer - never a guess."""
    APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"

    @staticmethod
    def _reg(hive, path, name=None):
        import winreg
        h = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}[hive]
        key = winreg.OpenKey(h, path)
        try:
            return winreg.QueryValueEx(key, name)[0] if name is not None else key
        except OSError:
            return None

    @classmethod
    def reg_value(cls, hive, path, name):
        try:
            return cls._reg(hive, path, name)
        except Exception:
            return None

    # ---- each reader
    @classmethod
    def startup(cls):
        return [{"name": i["name"], "cmd": i["cmd"], "where": i["where"],
                 "enabled": i["enabled"]} for i in StartupManager.list()]

    @staticmethod
    def power():
        out = SystemInfo._powershell("powercfg /getactivescheme", 8)
        m = re.search(r"([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})\s*\(([^)]*)\)", out or "")
        if not m:
            return None
        return {"guid": m.group(1).lower(), "name": m.group(2)}

    @staticmethod
    def battery():
        try:
            b = psutil.sensors_battery()
        except Exception:
            b = None
        return {"present": b is not None, "plugged": bool(b.power_plugged) if b else None}

    @staticmethod
    def disks():
        out = []
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in p.opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except OSError:
                continue
            out.append({"mount": p.mountpoint, "total": u.total, "free": u.free})
        return out

    @classmethod
    def events(cls):
        rows = SystemInfo._json_t(
            "Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3; "
            "StartTime=(Get-Date).AddDays(-7)} -MaxEvents 1500 -ErrorAction "
            "SilentlyContinue | Select-Object ProviderName,Id,Level,"
            "@{n='T';e={$_.TimeCreated.ToString('s')}} | ConvertTo-Json -Compress", 40)
        return [{"p": str(r.get("ProviderName") or ""), "id": int(r.get("Id") or 0),
                 "lvl": int(r.get("Level") or 0), "t": str(r.get("T") or "")}
                for r in rows]

    @staticmethod
    def gpu_drivers():
        rows = SystemInfo._json_t(
            "Get-CimInstance Win32_VideoController | Select-Object Name,"
            "DriverVersion,@{n='Date';e={if($_.DriverDate){$_.DriverDate.ToString("
            "'yyyy-MM-dd')}else{''}}} | ConvertTo-Json -Compress", 20)
        return [{"name": str(r.get("Name") or ""), "ver": str(r.get("DriverVersion") or ""),
                 "date": str(r.get("Date") or "")} for r in rows]

    @staticmethod
    def problem_devices():
        rows = SystemInfo._json_t(
            "Get-CimInstance Win32_PnPEntity | Where-Object {$_.ConfigManagerErrorCode"
            " -ne 0 -and $_.ConfigManagerErrorCode -ne 22} | Select-Object Name,"
            "PNPClass,ConfigManagerErrorCode | ConvertTo-Json -Compress", 25)
        return [{"name": str(r.get("Name") or "?"), "cls": str(r.get("PNPClass") or ""),
                 "code": r.get("ConfigManagerErrorCode")} for r in rows]

    @staticmethod
    def services():
        rows = SystemInfo._json_t(
            "Get-Service -Name SysMain,WSearch,DiagTrack,wuauserv,Audiosrv "
            "-ErrorAction SilentlyContinue | Select-Object Name,@{n='S';e={\"$($_.Status)\"}}"
            ",@{n='T';e={\"$($_.StartType)\"}} | ConvertTo-Json -Compress", 15)
        return {str(r.get("Name")): {"status": str(r.get("S")), "start": str(r.get("T"))}
                for r in rows}

    @classmethod
    def settings(cls):
        g = cls.reg_value
        return {
            "game_mode": g("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"),
            "game_dvr": g("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"),
            "capture": g("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                         "AppCaptureEnabled"),
            "hags": g("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"),
            "fast_startup": g("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                              "HiberbootEnabled")}

    @staticmethod
    def memory():
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        return {"ram_gb": vm.total / 1024 ** 3, "swap_gb": sw.total / 1024 ** 3}

    @classmethod
    def collect(cls, progress=lambda i, n, name: None):
        """-> facts dict. A reader that fails gives None and an entry in errors."""
        steps = [("startup", cls.startup), ("power", cls.power), ("battery", cls.battery),
                 ("disks", cls.disks), ("events", cls.events),
                 ("gpu_drivers", cls.gpu_drivers), ("devices", cls.problem_devices),
                 ("services", cls.services), ("settings", cls.settings),
                 ("memory", cls.memory)]
        facts, errors = {}, {}
        for i, (key, fn) in enumerate(steps):
            progress(i, len(steps), key)
            try:
                facts[key] = fn()
            except Exception as e:
                facts[key] = None
                errors[key] = (str(e) or type(e).__name__)[:120]
                Logger.error(f"diagnostics: {key}")
        facts["errors"] = errors
        return facts


class DiagAnalyzer:
    """Turns facts into issues. An issue = {id, area, title, sev, evidence,
    explain, fix, open}. sev: ok / info / notice / warn / unknown.

    'warn' needs hard evidence. A missing answer is 'unknown', never red.
    Thresholds that are our own choice are named in the text."""
    GIB = 1024 ** 3
    PLANS = {"381b4222-f694-41f0-9685-ff5bb260df2e": "balanced",
             "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "high",
             "a1841308-3541-4fab-bc81-f71556f20b4a": "saver",
             "e9a42b02-d5df-448d-aa00-03f14749eb61": "ultimate"}
    STARTUP_MANY = 10               # our threshold for "many" enabled items
    LOW_FREE_PCT, CRIT_FREE_PCT, LOW_FREE_GB = 20, 10, 10
    DRIVER_OLD_DAYS = 365
    ORDER = {"warn": 0, "notice": 1, "unknown": 2, "info": 3, "ok": 4}
    SEV_WORD = {"warn": "Warning", "notice": "Notice", "unknown": "Unknown",
                "info": "Info", "ok": "OK"}

    @staticmethod
    def issue(id_, area, title, sev, evidence, explain, fix, open_=None):
        return {"id": id_, "area": area, "title": title, "sev": sev,
                "evidence": list(evidence), "explain": explain, "fix": fix,
                "open": open_}

    @classmethod
    def unknown(cls, id_, area, title, facts, key):
        why = (facts.get("errors") or {}).get(key) or "Windows did not answer"
        return cls.issue(id_, area, title, "unknown", [why],
                         "This check could not be done, so nothing can be said "
                         "about it - it is not a sign of a problem.",
                         "Run the scan again. If it stays unknown, the Windows "
                         "component may be disabled or blocked.")

    @classmethod
    def analyze(cls, facts, now=None):
        out = []
        for fn in (cls.startup, cls.power, cls.disks, cls.events, cls.drivers,
                   cls.devices, cls.memory, cls.services, cls.settings):
            try:
                out += fn(facts)
            except Exception:
                Logger.error(f"diagnostics analyze {fn.__name__}")
        out.sort(key=lambda i: (cls.ORDER[i["sev"]], i["area"]))
        return out

    # ---- startup
    @classmethod
    def startup(cls, f):
        items = f.get("startup")
        if items is None:
            return [cls.unknown("startup", "Startup", "Startup items", f, "startup")]
        on = [i for i in items if i["enabled"]]
        off = len(items) - len(on)
        ev = [f"{len(on)} enabled, {off} disabled (Run keys, Startup folders)"]
        ev += [f"{i['name']}  -  {i['where']}" for i in on[:6]]
        if len(on) > 6:
            ev.append(f"+{len(on) - 6} more")
        many = len(on) >= cls.STARTUP_MANY
        return [cls.issue(
            "startup", "Startup", "Programs that start with Windows",
            "notice" if many else "ok", ev,
            ("Programs that start with Windows use memory and some CPU in the "
             "background and slow the start. "
             + (f"{len(on)} is above our guideline of {cls.STARTUP_MANY}."
                if many else "The number is reasonable.")
             + " Only you know which ones you need, so Lmonitor judges none."),
            "Open Startup Apps and switch off what you do not need at every start. "
            "You can switch it on again at any time.",
            "ms-settings:startupapps")]

    # ---- power plan
    @classmethod
    def power(cls, f):
        p = f.get("power")
        if p is None:
            return [cls.unknown("power", "Power", "Power plan", f, "power")]
        kind = cls.PLANS.get(p["guid"], "custom")
        bat = f.get("battery") or {}
        laptop, plugged = bat.get("present"), bat.get("plugged")
        ev = [f"Active plan: {p['name']}"]
        if laptop:
            ev.append("Laptop, " + ("plugged in" if plugged else "on battery"))
        if kind == "saver" and not (laptop and not plugged):
            return [cls.issue(
                "power", "Power", "Power plan limits performance", "notice", ev,
                "Power saver holds the CPU back to save energy. That costs frame "
                "rate in games" + (" - and you are plugged in, so there is no "
                                   "battery reason for it." if laptop else "."),
                "Switch to Balanced, or to High performance for gaming.",
                "control powercfg.cpl")]
        if kind == "custom":
            return [cls.issue(
                "power", "Power", "Power plan", "info", ev,
                "This is a custom plan, so Lmonitor cannot say whether it limits "
                "performance.", "Nothing to do unless games feel slow; then try "
                "Balanced or High performance.", "control powercfg.cpl")]
        note = {"balanced": "Balanced is fine for most PCs.",
                "high": "High performance keeps clocks up - good for gaming.",
                "ultimate": "Ultimate Performance keeps clocks up - good for gaming.",
                "saver": "Power saver on battery is normal."}[kind]
        return [cls.issue("power", "Power", "Power plan", "ok", ev, note,
                          "No change needed.", "control powercfg.cpl")]

    # ---- disk space
    @classmethod
    def disks(cls, f):
        disks = f.get("disks")
        if disks is None:
            return [cls.unknown("disks", "Storage", "Free disk space", f, "disks")]
        out = []
        for d in disks:
            if not d["total"]:
                continue
            pct = 100.0 * d["free"] / d["total"]
            gb = d["free"] / cls.GIB
            ev = [f"{d['mount']}  {gb:.1f} GB free of {d['total'] / cls.GIB:.0f} GB "
                  f"({pct:.0f} % free)"]
            if pct < cls.CRIT_FREE_PCT or gb < cls.LOW_FREE_GB:
                sev = "warn"
            elif pct < cls.LOW_FREE_PCT:
                sev = "notice"
            else:
                sev = "ok"
            low = sev != "ok"
            out.append(cls.issue(
                "disk_" + d["mount"].rstrip(":\\").lower(), "Storage",
                f"Free space on {d['mount'].rstrip(chr(92))}", sev, ev,
                ("Windows and games need free space for updates, the page file, "
                 "shader caches and saves. Below "
                 f"{cls.CRIT_FREE_PCT} % or {cls.LOW_FREE_GB} GB free (our limits) "
                 "things get slow or fail." if low else "Enough free space."),
                ("Uninstall games you no longer play, empty the recycle bin or use "
                 "Storage Sense. Storage & Cleanup (next) lists what is safe to "
                 "remove." if low else "No change needed."),
                "ms-settings:storagesense" if low else None))
        return out

    # ---- event log
    GROUPS = [
        ("kernel41", "Unexpected shutdowns / restarts",
         lambda p, i: "kernel-power" in p and i == 41, "warn",
         "Windows found that the PC did not shut down cleanly: it crashed, hung, "
         "or lost power (Microsoft: Kernel-Power event 41). The event alone does "
         "not say which.",
         "Check temperatures and the power supply, undo any overclock, and test "
         "the memory. Event Viewer shows the details."),
        ("whea", "Hardware errors reported (WHEA)",
         lambda p, i: "whea" in p, None,
         "The CPU / PCIe hardware reported an error to Windows. Corrected "
         "(Warning) errors are usually harmless when they are rare; "
         "uncorrected (Error) ones are serious.",
         "Update the BIOS and chipset / GPU drivers, undo overclocking and XMP / "
         "EXPO if you use it, and re-seat cards and memory if it keeps happening."),
        ("tdr", "Graphics driver stopped responding",
         lambda p, i: p == "display" and i == 4101, "notice",
         "The graphics driver hung and Windows reset it (Timeout Detection and "
         "Recovery). You may have seen the screen flicker or a game crash.",
         "Install the latest graphics driver, close overlays and tools you do "
         "not need, and check GPU temperature and any overclock."),
        ("storage", "Disk / file system errors",
         lambda p, i: (p in ("disk", "storport", "stornvme", "iastora", "iastorv")
                       and i in (7, 11, 51, 129, 153, 157))
                      or ("ntfs" in p and i in (50, 55, 98, 140)), "warn",
         "Windows logged errors from a drive or the file system (for example "
         "paging errors, retried I/O, or file system corruption). A failing "
         "drive, a loose cable or a driver can cause them.",
         "Back up important files first. Then check the drive's health (Hardware "
         "> Storage) and run 'chkdsk' on the volume."),
        ("bugcheck", "Blue screen (crash) reports",
         lambda p, i: ("systemerrorreporting" in p or p == "bugcheck") and i == 1001, "warn",
         "Windows recorded that it restarted after a crash (blue screen).",
         "Note the stop code in Event Viewer; common causes are drivers, "
         "memory and overheating."),
    ]

    @classmethod
    def events(cls, f):
        ev = f.get("events")
        if ev is None:
            return [cls.unknown("events", "Event Log", "System Event Log (7 days)",
                                f, "events")]
        out, used = [], set()
        for key, title, test, sev, why, fix in cls.GROUPS:
            hit = [e for e in ev if test(e["p"].lower(), e["id"])]
            if not hit:
                continue
            used.update(id(e) for e in hit)
            s = sev
            if key == "whea":
                errs = [e for e in hit if e["lvl"] <= 2]
                s = "warn" if errs else ("notice" if len(hit) >= 5 else "info")
            ids = sorted({(e["p"], e["id"]) for e in hit})[:4]
            last = max(e["t"] for e in hit)
            evid = [f"{len(hit)} event(s) in 7 days, last {last.replace('T', ' ')}",
                    "Sources: " + ", ".join(f"{p} {i}" for p, i in ids)]
            if key == "kernel41" and len(hit) == 1:
                s = "notice"     # a single one can be a power cut
            out.append(cls.issue("ev_" + key, "Event Log", title, s, evid, why,
                                 fix, "eventvwr.msc"))
        rest = [e for e in ev if id(e) not in used and e["lvl"] <= 2]
        if rest:
            top = {}
            for e in rest:
                top[(e["p"], e["id"])] = top.get((e["p"], e["id"]), 0) + 1
            best = sorted(top.items(), key=lambda kv: -kv[1])[:3]
            out.append(cls.issue(
                "ev_other", "Event Log", "Other errors in the System log", "info",
                [f"{len(rest)} error event(s) in 7 days"]
                + [f"{p} {i}: {n}x" for (p, i), n in best],
                "These are not ones Lmonitor recognises as a PC-health problem. "
                "Many Windows errors are harmless, so this is only shown for "
                "your information.",
                "Only act if you also see crashes or slowdowns - then look the "
                "source up in Event Viewer.", "eventvwr.msc"))
        if not out:
            out.append(cls.issue(
                "ev_clean", "Event Log", "System Event Log (7 days)", "ok",
                [f"{len(ev)} warning/error events checked, no known problem"],
                "No crash, hardware error or disk error was logged in the last 7 days.",
                "No change needed.", "eventvwr.msc"))
        return out

    # ---- drivers
    @classmethod
    def drivers(cls, f, today=None):
        drv = f.get("gpu_drivers")
        if drv is None:
            return [cls.unknown("gpu_driver", "Drivers", "Graphics driver", f, "gpu_drivers")]
        out = []
        today = today or time.strftime("%Y-%m-%d")
        for d in drv:
            name = d["name"] or "Display adapter"
            ev = [f"{name}  version {d['ver'] or '?'}"
                  + (f"  dated {d['date']}" if d["date"] else "")]
            if "basic display" in name.lower() or "basic render" in name.lower():
                out.append(cls.issue(
                    "gpu_" + name.lower()[:12], "Drivers", "No graphics driver installed",
                    "warn", ev,
                    "Windows is using its basic display driver, so games run very "
                    "slowly and the GPU is not used properly.",
                    "Install the driver from NVIDIA / AMD / Intel or via Windows Update.",
                    "devmgmt.msc"))
                continue
            age = cls._days(d["date"], today)
            if age is None:
                out.append(cls.issue(
                    "gpu_" + name.lower()[:12], "Drivers", f"Graphics driver: {name}",
                    "unknown", ev + ["Windows did not give a driver date"],
                    "Without the date Lmonitor cannot tell how old it is. It also "
                    "cannot know the newest version (no online check in this "
                    "version).", "Check the vendor's driver app or website.", None))
                continue
            old = age > cls.DRIVER_OLD_DAYS
            ev.append(f"{age // 30} months old")
            out.append(cls.issue(
                "gpu_" + name.lower()[:12], "Drivers", f"Graphics driver: {name}",
                "notice" if old else "ok", ev,
                ("A driver this old (our limit: 12 months) may miss fixes and "
                 "optimisations for new games. Lmonitor cannot check online "
                 "whether a newer one exists." if old else
                 "The driver date is recent. Lmonitor cannot check online whether "
                 "a newer version exists."),
                ("Look for a newer driver in the NVIDIA / AMD / Intel app or on "
                 "their website." if old else "No change needed."), None))
        return out

    @staticmethod
    def _days(date, today):
        try:
            a = time.mktime(time.strptime(date, "%Y-%m-%d"))
            b = time.mktime(time.strptime(today, "%Y-%m-%d"))
            return int((b - a) // 86400)
        except (ValueError, TypeError):
            return None

    @classmethod
    def devices(cls, f):
        dev = f.get("devices")
        if dev is None:
            return [cls.unknown("devices", "Drivers", "Devices with problems", f, "devices")]
        if not dev:
            return [cls.issue("devices", "Drivers", "Devices with problems", "ok",
                              ["Windows reports no device with an error"],
                              "Every device Windows knows about reports no error.",
                              "No change needed.", "devmgmt.msc")]
        ev = [f"{d['name']}  (code {d['code']})" for d in dev[:5]]
        if len(dev) > 5:
            ev.append(f"+{len(dev) - 5} more")
        return [cls.issue(
            "devices", "Drivers", "Devices with problems", "notice", ev,
            "Windows reports an error code for these devices (usually a missing or "
            "failing driver). Some are harmless, e.g. unused virtual devices.",
            "Open Device Manager, select the device and read the message under "
            "Properties; update or reinstall its driver.", "devmgmt.msc")]

    # ---- memory and page file
    @classmethod
    def memory(cls, f):
        m = f.get("memory")
        if m is None:
            return [cls.unknown("memory", "Memory", "Memory and page file", f, "memory")]
        out = []
        ram, sw = m["ram_gb"], m["swap_gb"]
        out.append(cls.issue(
            "ram_size", "Memory", "Installed memory",
            "notice" if ram < 8 else "ok", [f"{ram:.1f} GB RAM"],
            ("Many current games want 16 GB; under 8 GB (our limit) they stutter "
             "or fail." if ram < 8 else "Enough for most current games (16 GB or "
                                        "more is comfortable)."),
            "More RAM is the fix; check that both memory slots are used." if ram < 8
            else "No change needed."))
        out.append(cls.issue(
            "pagefile", "Memory", "Page file",
            "notice" if sw <= 0 else "ok",
            [f"Page file total: {sw:.1f} GB" if sw > 0 else "No page file is set"],
            ("Without a page file some games and programs crash when memory runs "
             "low." if sw <= 0 else "A page file exists."),
            "Set 'Automatically manage paging file size' in Advanced system "
            "settings > Performance." if sw <= 0 else "No change needed.",
            "SystemPropertiesPerformance.exe" if sw <= 0 else None))
        return out

    # ---- services
    @classmethod
    def services(cls, f):
        s = f.get("services")
        if s is None:
            return [cls.unknown("services", "Services", "Selected services", f, "services")]
        out = []
        au = s.get("Audiosrv")
        if au and au["status"] != "Running":
            out.append(cls.issue(
                "audiosrv", "Services", "Windows Audio service is not running", "warn",
                [f"Audiosrv: {au['status']} (start type {au['start']})"],
                "Without it there is no sound.", "Start 'Windows Audio' in Services.",
                "services.msc"))
        lines = [f"{n}: {v['status']}, start type {v['start']}"
                 for n, v in sorted(s.items()) if n != "Audiosrv"]
        out.append(cls.issue(
            "services", "Services", "Selected services (information only)", "info",
            lines or ["None of the selected services was found"],
            "SysMain (Superfetch), Windows Search and Telemetry (DiagTrack) can use "
            "disk and CPU in the background, but disabling services has side "
            "effects and the benefit varies. Lmonitor only reports them.",
            "Leave them as they are unless you know why you want to change them.",
            "services.msc"))
        return out

    # ---- gaming related settings
    @classmethod
    def settings(cls, f):
        s = f.get("settings")
        if s is None:
            return [cls.unknown("settings", "Settings", "Windows gaming settings", f, "settings")]
        names = {1: "on", 0: "off", 2: "on"}
        ev = []
        gm = s.get("game_mode")
        ev.append("Game Mode: " + ("not set (Windows default)" if gm is None
                                   else names.get(gm, str(gm))))
        hags = s.get("hags")
        ev.append("Hardware-accelerated GPU scheduling: " + (
            "not set / not supported" if hags is None else
            {2: "on", 1: "off"}.get(hags, str(hags))))
        cap = s.get("capture")
        ev.append("Background game recording: " + ("not set" if cap is None
                                                    else names.get(cap, str(cap))))
        fs = s.get("fast_startup")
        ev.append("Fast Startup: " + ("not set" if fs is None else names.get(fs, str(fs))))
        issues = []
        if gm == 0:
            issues.append("Game Mode is off")
        if cap == 1:
            issues.append("background recording is on")
        return [cls.issue(
            "win_settings", "Settings", "Windows gaming settings",
            "notice" if issues else "info", ev + (["Noticed: " + ", ".join(issues)]
                                                  if issues else []),
            "Game Mode asks Windows to favour the game. Background recording keeps "
            "capturing video and can cost some performance. GPU scheduling and Fast "
            "Startup help some PCs and hurt others, so Lmonitor shows them without "
            "an opinion.",
            "Turn Game Mode on in Settings > Gaming; switch background recording "
            "off if you do not use it.", "ms-settings:gaming-gamemode")]

    # ---- one scan = facts + issues
    @classmethod
    def summary(cls, issues):
        c = {k: 0 for k in cls.ORDER}
        for i in issues:
            c[i["sev"]] += 1
        return c


class DiagRunner:
    """Runs one scan in a worker thread; the window polls .status / .version."""

    def __init__(self, store, collector=DiagCollector):
        self.store, self.collector = store, collector
        self.issues, self.summary, self.when = [], None, None
        self.running, self.progress = False, ""
        self.version = 0
        last = store.load()
        if last:
            self.issues, self.when = last[-1]["issues"], last[-1]["t"]
            self.summary = DiagAnalyzer.summary(self.issues)

    def start(self):
        if self.running:
            return False
        self.running, self.progress = True, "Starting"
        threading.Thread(target=self._run, daemon=True).start()
        return True


    def _run(self):
        try:
            facts = self.collector.collect(self._progress)
            issues = DiagAnalyzer.analyze(facts)
            self.issues, self.when = issues, time.time()
            self.summary = DiagAnalyzer.summary(issues)
            self.store.add({"t": self.when, "issues": issues,
                            "counts": self.summary})
        except Exception:
            Logger.error("diagnostics scan")
        finally:
            self.running, self.progress = False, ""
            self.version += 1

    def _progress(self, i, n, name):
        self.progress = f"Checking {name} ({i + 1}/{n})"


# =============================================================== Safe Optimizer
class Reg:
    """A tiny registry layer. Tests replace these methods with a dict."""
    HIVES = {"HKCU": "HKEY_CURRENT_USER", "HKLM": "HKEY_LOCAL_MACHINE"}

    @classmethod
    def _h(cls, hive):
        import winreg
        return getattr(winreg, cls.HIVES[hive])

    @classmethod
    def get(cls, hive, path, name):
        """-> (value, type) or None when it does not exist."""
        import winreg
        try:
            k = winreg.OpenKey(cls._h(hive), path)
            try:
                return winreg.QueryValueEx(k, name)
            finally:
                winreg.CloseKey(k)
        except OSError:
            return None

    @classmethod
    def set(cls, hive, path, name, value, kind):
        import winreg
        k = winreg.CreateKeyEx(cls._h(hive), path, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.SetValueEx(k, name, 0, {"dword": winreg.REG_DWORD, "sz": winreg.REG_SZ}.get(kind, winreg.REG_BINARY), value)
        finally:
            winreg.CloseKey(k)

    @classmethod
    def delete(cls, hive, path, name):
        import winreg
        try:
            k = winreg.OpenKey(cls._h(hive), path, 0, winreg.KEY_SET_VALUE)
            try:
                winreg.DeleteValue(k, name)
            finally:
                winreg.CloseKey(k)
        except OSError:
            pass

    @classmethod
    def names(cls, hive, path):
        """[(value name, data)] of one key ([] when the key is missing)."""
        import winreg
        out = []
        try:
            k = winreg.OpenKey(cls._h(hive), path)
        except OSError:
            return out
        try:
            i = 0
            while True:
                try:
                    n, v, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out.append((n, v))
                i += 1
        finally:
            winreg.CloseKey(k)
        return out


class StartupManager:
    """Startup programs of the Run keys and the Startup folders. They are
    switched with the same 'StartupApproved' value Task Manager uses: the entry
    itself is never deleted, so enabling it again restores everything."""
    BASE = r"Software\Microsoft\Windows\CurrentVersion"
    RUN = BASE + r"\Run"
    APPROVED = BASE + r"\Explorer\StartupApproved"
    SOURCES = [("HKCU", "Run", RUN, "HKCU Run"),
               ("HKLM", "Run", RUN, "HKLM Run"),
               ("HKLM", "Run32", r"Software\WOW6432Node\Microsoft\Windows"
                                 r"\CurrentVersion\Run", "HKLM Run (32-bit)")]
    FOLDERS = [("HKCU", "APPDATA", "Startup folder (user)"),
               ("HKLM", "PROGRAMDATA", "Startup folder (all users)")]
    ENABLED = b"\x02\x00\x00\x00" + b"\x00" * 8

    @staticmethod
    def state(raw):
        """02 / 06 = enabled, 03 = disabled; nothing stored = enabled (a
        published description of the format, not a Microsoft document)."""
        return not (raw and raw[0] == 3)

    @staticmethod
    def disabled_value(now=None):
        ft = int(((time.time() if now is None else now) + 11644473600) * 1e7)
        return b"\x03\x00\x00\x00" + ft.to_bytes(8, "little")

    @classmethod
    def _raw(cls, hive, sub, name):
        r = Reg.get(hive, cls.APPROVED + "\\" + sub, name)
        return bytes(r[0]) if r else None

    @classmethod
    def list(cls):
        items = []
        for hive, sub, path, where in cls.SOURCES:
            for name, cmd in Reg.names(hive, path):
                raw = cls._raw(hive, sub, name)
                items.append({"key": f"{hive}|{sub}|{name}", "hive": hive,
                              "sub": sub, "value": name, "name": name,
                              "where": where, "cmd": str(cmd)[:160],
                              "enabled": cls.state(raw)})
        for hive, env, where in cls.FOLDERS:
            d = os.path.join(os.environ.get(env, ""), r"Microsoft\Windows"
                             r"\Start Menu\Programs\Startup")
            try:
                files = os.listdir(d)
            except OSError:
                continue
            for f in files:
                if f.lower() == "desktop.ini":
                    continue
                raw = cls._raw(hive, "StartupFolder", f)
                items.append({"key": f"{hive}|StartupFolder|{f}", "hive": hive,
                              "sub": "StartupFolder", "value": f,
                              "name": os.path.splitext(f)[0], "where": where,
                              "cmd": os.path.join(d, f), "enabled": cls.state(raw)})
        return items

    @classmethod
    def find(cls, key):
        return next((i for i in cls.list() if i["key"] == key), None)

    @classmethod
    def set_enabled(cls, item, enabled):
        """Write the new state. -> the previous raw value (to undo it)."""
        before = cls._raw(item["hive"], item["sub"], item["value"])
        Reg.set(item["hive"], cls.APPROVED + "\\" + item["sub"], item["value"],
                cls.ENABLED if enabled else cls.disabled_value(), "binary")
        return before

    @classmethod
    def restore(cls, item_key, raw_hex):
        hive, sub, name = item_key.split("|", 2)
        # the history file can be changed by any program; with administrator rights only this one kind
        # of value is ever written from it (1.40.0)
        if hive not in Reg.HIVES or sub not in ("Run", "Run32", "StartupFolder"):
            raise ValueError("not a startup entry")
        path = cls.APPROVED + "\\" + sub
        if raw_hex is None:
            Reg.delete(hive, path, name)
        else:
            Reg.set(hive, path, name, bytes.fromhex(raw_hex), "binary")


class PowerManager:
    """Windows power plans through powercfg (only plans Windows lists)."""
    GUID = r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}"
    HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
    BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
    SAVER = "a1841308-3541-4fab-bc81-f71556f20b4a"

    @staticmethod
    def run(args):
        r = subprocess.run([sys32("powercfg.exe")] + args, capture_output=True, text=True, encoding=OEM, errors="replace",
                           stdin=subprocess.DEVNULL, timeout=12,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        return r.returncode, r.stdout

    @classmethod
    def plans(cls):
        rc, out = cls.run(["/list"])
        if rc != 0:
            return None
        res = []
        for line in out.splitlines():
            m = re.search(r"(" + cls.GUID + r")\s+\(([^)]*)\)(\s*\*)?", line)
            if m:
                res.append({"guid": m.group(1).lower(), "name": m.group(2),
                            "active": bool(m.group(3))})
        return res

    @classmethod
    def active(cls):
        rc, out = cls.run(["/getactivescheme"])
        m = re.search(r"(" + cls.GUID + r")\s*\(([^)]*)\)", out or "")
        return {"guid": m.group(1).lower(), "name": m.group(2)} if rc == 0 and m else None

    @classmethod
    def set_active(cls, guid):
        if not re.fullmatch(cls.GUID, guid or ""):
            return False
        rc, _ = cls.run(["/setactive", guid])
        return rc == 0


class GameSettings:
    """The few Windows values Lmonitor may change (nothing else). "values": what is best for games;
    "other": the opposite. "good_is_off": the best state is the feature switched off. Not set =
    Windows' default, said by "default_on"; "need_set": only shown when Windows has the value."""
    MOUSE = r"Control Panel\Mouse"
    ITEMS = {
        "game_mode": {
            "title": "Game Mode", "sub": "Lets Windows favour the game you play",
            "values": [("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1)],
            "other": (0,), "default_on": True,
            "on": "On", "off": "Off", "button": "Turn on"},
        "hags": {
            "title": "Hardware-accelerated GPU scheduling",
            "sub": "Can lower input delay. Takes effect after a restart.",
            "values": [("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2)],
            "other": (1,), "need_set": True,
            "on": "On", "off": "Off", "button": "Turn on"},
        "capture": {
            "title": "Background game recording",
            "sub": "Windows keeps recording the last minutes of a game. Off frees a little FPS.",
            "values": [("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                        "AppCaptureEnabled", 0),
                       ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", 0)],
            "other": (1, 1), "default_on": True, "good_is_off": True,
            "on": "Off", "off": "On", "button": "Turn off"},
        "fso": {
            "title": "Full-screen optimizations",
            "sub": "Lets Windows show notifications and the volume over full-screen games.",
            "values": [("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 0)],
            "other": (2,), "default_on": True,
            "on": "On", "off": "Off", "button": "Turn on"},
        "mouse": {
            "title": "Enhance pointer precision",
            "sub": "Mouse acceleration. Many players switch it off for steady aim.",
            "values": [("HKCU", MOUSE, "MouseSpeed", "0"), ("HKCU", MOUSE, "MouseThreshold1", "0"),
                       ("HKCU", MOUSE, "MouseThreshold2", "0")],
            "other": ("1", "6", "10"), "default_on": True, "good_is_off": True,
            "on": "Off", "off": "On", "button": "Turn off"}}

    @classmethod
    def state(cls, sid, st):
        """The feature itself: True = on, False = off, None = do not show it (Windows does not
        have this setting here). st: what read() returned."""
        it, (cur, good, _) = cls.ITEMS[sid], st
        if all(v is None for v in cur.values()):
            return None if it.get("need_set") else bool(it.get("default_on"))
        return (not good) if it.get("good_is_off") else bool(good)

    @classmethod
    def read(cls, sid):
        """-> ({value: current or None}, good?, text)"""
        it = cls.ITEMS[sid]
        cur = {}
        for hive, path, name, _ in it["values"]:
            r = Reg.get(hive, path, name)
            cur[f"{hive}|{path}|{name}"] = r[0] if r else None
        good = all(cur[f"{h}|{p}|{n}"] == g for h, p, n, g in it["values"])
        if good:
            text = it["on"]
        elif all(v is None for v in cur.values()):
            text = "Not set (Windows default)"
        else:
            text = it["off"]
        return cur, good, text

    @classmethod
    def apply(cls, sid, good=True):
        """Set the 'good' values. -> the previous values (to undo)."""
        it = cls.ITEMS[sid]
        before, _, _ = cls.read(sid)
        for i, (hive, path, name, g) in enumerate(it["values"]):
            v = g if good else it["other"][i]
            Reg.set(hive, path, name, v, "sz" if isinstance(v, str) else "dword")
        if sid == "mouse":
            cls.mouse_now()
        return before

    @classmethod
    def mouse_now(cls):
        """Windows reads the mouse values at sign-in; this makes them count right away."""
        try:
            import winreg           # the registry itself, also in tests (they fake Reg): never a made-up value
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.MOUSE) as k:
                vals = [int(winreg.QueryValueEx(k, n)[0]) for n in ("MouseThreshold1", "MouseThreshold2", "MouseSpeed")]
            arr = (ctypes.c_int * 3)(*vals)
            ctypes.windll.user32.SystemParametersInfoW(4, 0, arr, 0)        # SPI_SETMOUSE
        except Exception:
            Logger.error("mouse setting")

    @classmethod
    def restore(cls, before):
        known = {"|".join(v[:3]) for it in cls.ITEMS.values() for v in it["values"]}
        if not set(before) <= known:            # see StartupManager.restore
            raise ValueError("not one of Lmonitor's settings")
        for k, old in before.items():
            hive, path, name = k.split("|", 2)
            if old is None:
                Reg.delete(hive, path, name)
            else:
                Reg.set(hive, path, name, old, "sz" if isinstance(old, str) else "dword")
        if any(cls.MOUSE in k for k in before):
            cls.mouse_now()


class TempCleaner:
    """Clean the two Windows temp folders - only files older than a day, never
    anything through a link, never outside the temp folder."""
    MIN_AGE = 24 * 3600
    MAX_ENTRIES = 300000
    LOCATIONS = [
        ("user_temp", "Your temp folder", lambda: os.environ.get("TEMP") or ""),
        ("win_temp", "Windows temp folder",
         lambda: os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Temp"))]

    @staticmethod
    def safe_root(root):
        """Only a real folder called 'Temp' (any case) qualifies."""
        return bool(root) and os.path.isdir(root) and \
            os.path.basename(os.path.normpath(root)).lower() in ("temp", "tmp")

    @staticmethod
    def is_link(st):
        return bool(getattr(st, "st_file_attributes", 0) & 0x400)  # reparse point

    @classmethod
    def _walk(cls, root):
        """Yield (path, stat, is_dir) without following links."""
        stack, seen = [root], 0
        while stack:
            d = stack.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    seen += 1
                    if seen > cls.MAX_ENTRIES:
                        return
                    try:
                        if e.is_symlink():
                            continue
                        st = e.stat(follow_symlinks=False)
                        if cls.is_link(st):
                            continue
                        isdir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    yield e.path, st, isdir
                    if isdir:
                        stack.append(e.path)

    @classmethod
    def scan(cls, root, now=None):
        now = time.time() if now is None else now
        r = {"files": 0, "bytes": 0, "old_files": 0, "old_bytes": 0}
        if not cls.safe_root(root):
            return None
        for path, st, isdir in cls._walk(root):
            if isdir:
                continue
            r["files"] += 1
            r["bytes"] += st.st_size
            if now - st.st_mtime >= cls.MIN_AGE:
                r["old_files"] += 1
                r["old_bytes"] += st.st_size
        return r

    @classmethod
    def clean(cls, root, now=None):
        """-> {'freed', 'deleted', 'skipped'}. Files in use are skipped."""
        now = time.time() if now is None else now
        out = {"freed": 0, "deleted": 0, "skipped": 0}
        if not cls.safe_root(root):
            return out
        real = os.path.realpath(root)
        dirs = []
        for path, st, isdir in cls._walk(root):
            if not os.path.realpath(path).startswith(real + os.sep):
                continue                      # never leave the temp folder
            if isdir:
                dirs.append((path, st))
                continue
            if now - st.st_mtime < cls.MIN_AGE:
                continue
            try:
                os.remove(path)
                out["freed"] += st.st_size
                out["deleted"] += 1
            except OSError:
                out["skipped"] += 1          # in use or no permission
        for path, st in sorted(dirs, key=lambda d: -len(d[0])):
            if now - st.st_mtime >= cls.MIN_AGE:
                try:
                    os.rmdir(path)            # only empty folders
                except OSError:
                    pass
        return out


class ChangeLog:
    """Everything the Optimizer changed, with what is needed to undo it
    (%APPDATA%\\Lmonitor\\changes.json, newest 100)."""
    KEEP = 100

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "changes.json")
        self.lock = threading.Lock()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, list) else []
        except Exception:
            return []

    def _save(self, items):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(items[-self.KEEP:], f)
            os.replace(tmp, self.path)
        except Exception:
            Logger.error("change log")

    def add(self, entry):
        with self.lock:
            items = self.load()
            entry["id"] = (max((i["id"] for i in items), default=0)) + 1
            items.append(entry)
            self._save(items)
            return entry["id"]

    def update(self, id_, **kw):
        with self.lock:
            items = self.load()
            for i in items:
                if i["id"] == id_:
                    i.update(kw)
            self._save(items)


class Optimizer:
    """Safe, reversible changes. Every change: read the state before, ask (the
    window does), change one thing, read it back, and log it so it can be undone.
    Not done on purpose: disabling services, bulk registry edits, overclocking."""

    def __init__(self, log):
        self.log = log
        self.startup, self.plans = [], None
        self.settings = {}
        self.temp = {}              # location id -> scan result / None
        self.free_gb = None
        self.busy, self.version = False, 0
        self.last = None            # result of the last action (dict)
        self.refreshed = False

    # ---- reading the current state
    def refresh(self):
        try:
            self.startup = StartupManager.list()
        except Exception:
            self.startup = []
            Logger.error("optimizer startup")
        try:
            self.plans = PowerManager.plans()
        except Exception:
            self.plans = None
            Logger.error("optimizer plans")
        for sid in GameSettings.ITEMS:
            try:
                self.settings[sid] = GameSettings.read(sid)
            except Exception:
                self.settings[sid] = None
        self.refreshed = True
        self.version += 1


    def run(self, fn, *args):
        """Run one action in a worker thread (the window polls .busy)."""
        if self.busy:
            return False
        self.busy = True

        def work():
            try:
                fn(*args)
            except Exception:
                Logger.error("optimizer action")
                self.last = {"ok": False, "title": "Action failed",
                             "before": "", "after": "", "message":
                             "Something went wrong. Nothing was changed that "
                             "could not be undone - see error.log."}
            finally:
                self.busy = False
                self.version += 1
        threading.Thread(target=work, daemon=True).start()
        return True

    # ---- helpers
    def _result(self, **kw):
        kw.setdefault("ok", True)
        self.last = kw
        return kw

    def _log(self, kind, title, before, after, revert, verified):
        return self.log.add({"t": time.time(), "kind": kind, "title": title,
                             "before": before, "after": after,
                             "revert": revert, "verified": verified,
                             "status": "applied" if verified else "failed"})

    # ---- startup
    def set_startup(self, key, enable, group=""):
        item = StartupManager.find(key)
        if item is None:
            return self._result(ok=False, title="Startup item not found", before="",
                                after="", message="It is no longer in the list.")
        word = "Enable" if enable else "Disable"
        title = f"{group}{word} at startup: {item['name']}"
        raw = StartupManager.set_enabled(item, enable)
        now = StartupManager.find(key)
        ok = now is not None and now["enabled"] == enable
        revert = {"type": "startup", "key": key, "raw": raw.hex() if raw else None}
        if not ok:
            StartupManager.restore(key, revert["raw"])
        cid = self._log("startup", title, "Enabled" if item["enabled"] else "Disabled",
                        "Enabled" if enable else "Disabled", revert, ok)
        self.startup = StartupManager.list()
        n_on = sum(1 for i in self.startup if i["enabled"])
        return self._result(
            ok=ok, id=cid, title=title,
            before="Enabled" if item["enabled"] else "Disabled",
            after=("Enabled" if enable else "Disabled") if ok else "unchanged",
            message=(f"{n_on} program(s) now start with Windows. You can undo this "
                     "in History." if ok else "Windows did not keep the change - "
                     "it was put back."))

    # ---- power plan
    def set_power(self, guid, group=""):
        old = PowerManager.active()
        plans = PowerManager.plans() or []
        name = next((p["name"] for p in plans if p["guid"] == guid), None)
        if old is None or name is None:
            return self._result(ok=False, title="Power plan", before="", after="",
                                message="Windows did not list that plan.")
        PowerManager.set_active(guid)
        now = PowerManager.active()
        ok = now is not None and now["guid"] == guid
        if not ok and old:
            PowerManager.set_active(old["guid"])
        title = f"{group}Power plan: {name}"
        cid = self._log("power", title, old["name"], name if ok else old["name"],
                        {"type": "power", "guid": old["guid"]}, ok)
        self.plans = PowerManager.plans()
        return self._result(ok=ok, id=cid, title=title, before=old["name"],
                            after=name if ok else "unchanged",
                            message="You can undo this in History." if ok else
                            "Windows did not switch - the old plan was kept.")

    # ---- game settings
    def set_setting(self, sid, group="", good=True):
        """good: the value that is best for games; False = the opposite."""
        it = GameSettings.ITEMS[sid]
        cur, _, text = GameSettings.read(sid)
        before = GameSettings.apply(sid, good)
        cur2, is_good, text2 = GameSettings.read(sid)
        good2 = is_good == good
        if not good2:
            GameSettings.restore(before)
        title = f"{group}{it['title']}: {it['on'] if good else it['off']}"
        cid = self._log("setting", title, text, text2 if good2 else text,
                        {"type": "setting", "before": before}, good2)
        self.settings[sid] = GameSettings.read(sid)
        return self._result(ok=good2, id=cid, title=title, before=text,
                            after=text2 if good2 else "unchanged",
                            message="You can undo this in History." if good2 else
                            "Windows did not keep the change - it was put back.")

    # ---- temp files (cannot be undone)

    # ---- undo
    def revert(self, change_id):
        item = next((i for i in self.log.load() if i["id"] == change_id), None)
        rv = item and item.get("revert")
        if not item or not rv or item["status"] != "applied":
            return self._result(ok=False, title="Undo", before="", after="",
                                message="This change cannot be undone.")
        t = rv["type"]
        if t == "startup":
            StartupManager.restore(rv["key"], rv["raw"])
        elif t == "power":
            PowerManager.set_active(rv["guid"])
        elif t == "setting":
            GameSettings.restore(rv["before"])
        self.log.update(change_id, status="reverted")
        self.refresh()
        return self._result(ok=True, title="Undone: " + item["title"],
                            before=item["after"], after=item["before"],
                            message="Back to how it was.")

    # ---- presets (a few changes together; each is logged on its own)
    PRESETS = (("gaming", "Gaming", "Most FPS and steady frame times"),
               ("quiet", "Quiet", "Cooler and quieter for everyday work"),
               ("battery", "Battery saver", "Longest time away from the charger"))
    # the plan each preset wants: Windows' own plan, or the maker's plan with such a name
    PLAN_NAMES = {"gaming": ("turbo", "performance"), "quiet": ("silent", "quiet"), "battery": ("power saver", "saver", "eco")}

    def preset_plan(self, name):
        """The power plan of a preset among the ones this PC has -> plan or None."""
        plans = self.plans or []
        guid = {"gaming": PowerManager.HIGH, "battery": PowerManager.SAVER}.get(name)
        hit = next((p for p in plans if p["guid"] == guid), None)
        if hit is None:
            hit = next((p for w in self.PLAN_NAMES.get(name, ()) for p in plans if w in p["name"].lower()), None)
        if hit is None and name in ("quiet", "balanced"):
            hit = next((p for p in plans if p["guid"] == PowerManager.BALANCED), None)
        return hit

    def preset_steps(self, name):
        """-> [(text, kind, args)] only for what would really change."""
        steps = []
        act = next((p for p in self.plans or [] if p["active"]), None)
        target = self.preset_plan(name)
        if target and act and act["guid"] != target["guid"]:
            steps.append((f"Power plan: {act['name']} -> {target['name']}",
                          "power", (target["guid"],)))
        if name == "gaming":
            for sid in ("game_mode", "capture", "mouse"):
                st = self.settings.get(sid)
                if st and not st[1] and not (sid == "game_mode" and GameSettings.state(sid, st)):
                    it = GameSettings.ITEMS[sid]
                    steps.append((f"{it['title']}: {st[2]} -> {it['on']}",
                                  "setting", (sid,)))
        return steps

    def preset_note(self, name):
        if self.plans is not None and self.preset_plan(name) is None:
            return ("High performance is not offered by this PC, so it is skipped." if name == "gaming"
                    else "This PC has no power plan for it.")
        return ""

    def apply_preset(self, name):
        steps = self.preset_steps(name)
        if not steps:
            return self._result(ok=True, title=f"{name.title()} preset", before="",
                                after="", message="Everything is already set.")
        group = f"[{name.title()}] "
        done, ok = [], True
        for text, kind, args in steps:
            if kind == "power":
                r = self.set_power(*args, group=group)
            else:
                r = self.set_setting(*args, group=group)
            done.append(text)
            ok = ok and r["ok"]
        return self._result(ok=ok, title=f"{name.title()} preset",
                            before=f"{len(done)} change(s)", after=
                            "applied" if ok else "partly applied",
                            message="; ".join(done) + ". Undo each one in History.")


# =============================================================== Storage
class StorageGuard:
    """What may never be offered for deletion. Old does not mean unneeded: game
    libraries, saves, system folders and personal folders are show-only."""
    GAME_OR_SYSTEM = {
        "steamapps", "steamlibrary", "epic games", "riot games", "battle.net",
        "gog galaxy", "gog games", "origin games", "ea games", "ubisoft",
        "xboxgames", "windowsapps", "program files", "program files (x86)",
        "programdata", "windows", "games", "my games", "saved games",
        "savegames", "saves", "save", "saved", "$recycle.bin",
        "system volume information"}
    PERSONAL = {"documents", "pictures", "desktop", "music", "videos",
                "photos", "onedrive"}

    @staticmethod
    def parts(path):
        return [p.lower() for p in re.split(r"[\\/]+", path or "") if p]

    @classmethod
    def reason(cls, path):
        """Why this path must not be deleted ('' = no objection)."""
        ps = cls.parts(path)
        if any(p in cls.GAME_OR_SYSTEM for p in ps):
            return "Game, save or system files"
        if any(p in cls.PERSONAL for p in ps):
            return "Personal files"
        return ""

    @staticmethod
    def downloads():
        return os.path.join(os.path.expanduser("~"), "Downloads")

    @classmethod
    def deletable(cls, path):
        """Only a single regular file inside Downloads may be sent to the
        Recycle Bin - and only after the guard has no objection."""
        try:
            if not path or cls.reason(path) or not os.path.isfile(path):
                return False
            st = os.lstat(path)
            if TempCleaner.is_link(st) or os.path.islink(path):
                return False
            root = os.path.normcase(os.path.realpath(cls.downloads()))
            return os.path.normcase(os.path.realpath(path)).startswith(root + os.sep)
        except OSError:
            return False


class StorageCleaner(TempCleaner):
    """TempCleaner for a fixed list of cache folders (nothing else qualifies)."""

    @classmethod
    def safe_root(cls, root):
        if not root or not os.path.isdir(root):
            return False
        want = os.path.normcase(os.path.realpath(root))
        return any(os.path.normcase(os.path.realpath(p)) == want
                   for _, _, p, _ in Storage.cache_locations() if p)


class Storage:
    """Find what takes space. Cleaning is limited to known cache folders (files
    older than a day) and single files in Downloads (to the Recycle Bin)."""
    RECOMMENDED = ("user_temp", "win_temp", "dumps")   # ticked by default
    LARGE_MIN = 500 * 1024 ** 2        # "large file" = 500 MB or more (my choice)
    LARGE_SHOW, FOLDER_SHOW = 30, 20
    SKIP = {"windows", "program files", "program files (x86)", "programdata",
            "$recycle.bin", "system volume information", "appdata"}
    BUDGET_S = 25

    @staticmethod
    def cache_locations():
        """(id, title, path, note)"""
        la = os.environ.get("LOCALAPPDATA") or ""
        j = lambda *a: os.path.join(la, *a) if la else ""
        locs = [(lid, t, g(), "Windows recreates them as needed")
                for lid, t, g in TempCleaner.LOCATIONS]
        locs += [
            ("nv_dx", "NVIDIA shader cache", j("NVIDIA", "DXCache"),
             "Rebuilt by games; first launch may stutter a little"),
            ("nv_gl", "NVIDIA OpenGL cache", j("NVIDIA", "GLCache"),
             "Rebuilt by games"),
            ("d3d", "DirectX shader cache", j("D3DSCache"),
             "Rebuilt by games; first launch may stutter a little"),
            ("dumps", "Crash dumps", j("CrashDumps"),
             "Only useful when debugging a crash"),
            ("chrome", "Chrome cache", j("Google", "Chrome", "User Data", "Default", "Cache"),
             "Pages load slower once; sign-ins are kept"),
            ("edge", "Edge cache", j("Microsoft", "Edge", "User Data", "Default", "Cache"),
             "Pages load slower once; sign-ins are kept")]
        return locs

    def __init__(self, log):
        self.log = log
        self.caches = {}               # id -> scan dict / None
        self.folders = self.large = None
        self.busy, self.version, self.last = False, 0, None
        self.progress = ""
        self.scanned = False

    # ---- worker
    def run(self, fn, *args):
        if self.busy:
            return False
        self.busy = True

        def work():
            try:
                fn(*args)
            except Exception:
                Logger.error("storage action")
                self.last = {"ok": False, "title": "Action failed", "before": "",
                             "after": "", "message": "Something went wrong; "
                             "nothing was deleted - see error.log."}
            finally:
                self.busy = False
                self.progress = ""
                self.version += 1
        threading.Thread(target=work, daemon=True).start()
        return True

    def _result(self, **kw):
        kw.setdefault("ok", True)
        self.last = kw
        return kw

    # ---- measuring (nothing is deleted here)
    def scan_caches(self):
        for lid, title, path, note in self.cache_locations():
            try:
                self.caches[lid] = StorageCleaner.scan(path) if path else None
            except Exception:
                self.caches[lid] = None
                Logger.error("storage cache scan")
        self.scanned = True
        self.version += 1

    def reclaimable(self):
        return sum(r["old_bytes"] for r in self.caches.values() if r)

    @staticmethod
    def _walk(root, deadline, skip=()):
        """(path, stat, isdir) - no links, skipping named folders, time-limited."""
        stack, n = [root], 0
        while stack and time.time() < deadline:
            d = stack.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    n += 1
                    if n > TempCleaner.MAX_ENTRIES * 3:
                        return
                    try:
                        if e.is_symlink():
                            continue
                        st = e.stat(follow_symlinks=False)
                        if TempCleaner.is_link(st):
                            continue
                        isdir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    if isdir and e.name.lower() in skip:
                        continue
                    yield e.path, st, isdir
                    if isdir:
                        stack.append(e.path)

    @staticmethod
    def scan_roots():
        roots = [os.path.expanduser("~")]
        try:
            for p in psutil.disk_partitions(all=False):
                if "fixed" in (p.opts or "").lower() and p.mountpoint:
                    drive = os.path.splitdrive(os.path.expanduser("~"))[0].lower()
                    if os.path.splitdrive(p.mountpoint)[0].lower() != drive:
                        roots.append(p.mountpoint)
        except Exception:
            pass
        return roots

    def scan_folders(self, roots=None):
        out = []
        for root in (roots or self.scan_roots()):
            deadline = time.time() + self.BUDGET_S
            try:
                kids = [e.path for e in os.scandir(root)
                        if e.is_dir(follow_symlinks=False)
                        and e.name.lower() not in ("windows", "$recycle.bin",
                                                   "system volume information")
                        and not e.name.startswith(".")]
            except OSError:
                continue
            for k in kids:
                self.progress = os.path.basename(k)
                total = files = 0
                for path, st, isdir in self._walk(k, deadline):
                    if not isdir:
                        total += st.st_size
                        files += 1
                out.append({"path": k, "bytes": total, "files": files,
                            "partial": time.time() >= deadline,
                            "reason": StorageGuard.reason(k)})
        out.sort(key=lambda d: -d["bytes"])
        self.folders = out[:self.FOLDER_SHOW]
        self.version += 1

    def scan_large(self, roots=None, min_bytes=None):
        min_bytes = self.LARGE_MIN if min_bytes is None else min_bytes
        out = []
        for root in (roots or self.scan_roots()):
            deadline = time.time() + self.BUDGET_S
            for path, st, isdir in self._walk(root, deadline, skip=self.SKIP - {"appdata"}):
                if not isdir and st.st_size >= min_bytes:
                    out.append({"path": path, "bytes": st.st_size, "mtime": st.st_mtime,
                                "reason": StorageGuard.reason(path),
                                "deletable": StorageGuard.deletable(path)})
        out.sort(key=lambda d: -d["bytes"])
        self.large = out[:self.LARGE_SHOW]
        self.version += 1

    # ---- the only things that delete

    def clean_many(self, ids):
        """Clean the chosen cache folders in one go (one log entry)."""
        locs = [l for l in self.cache_locations() if l[0] in ids and l[2]]
        if not locs:
            return self._result(ok=False, title="Clean up", before="", after="",
                                message="Nothing was selected.")
        free0 = self._free(locs[0][2])
        freed = deleted = skipped = 0
        for lid, title, path, why in locs:
            r = StorageCleaner.clean(path)
            freed += r["freed"]
            deleted += r["deleted"]
            skipped += r["skipped"]
            self.caches[lid] = StorageCleaner.scan(path)
        free1 = self._free(locs[0][2])
        title = f"Cleaned {len(locs)} location(s)"
        self.log.add({"t": time.time(), "kind": "storage", "title": title,
                      "before": "", "after": fmt_size(freed) + " freed",
                      "revert": None, "verified": True, "status": "applied"})
        return self._result(
            ok=True, title=title,
            before=f"{free0 / 1024 ** 3:.2f} GB free" if free0 is not None else "",
            after=f"{free1 / 1024 ** 3:.2f} GB free" if free1 is not None else "",
            message=f"{deleted} file(s) removed, {fmt_size(freed)} freed"
                    + (f"; {skipped} in use were left" if skipped else "")
                    + ". This cannot be undone.")

    @staticmethod
    def _to_recycle(path):
        script = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
                  "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile("
                  "$env:LM_PATH,'OnlyErrorDialogs','SendToRecycleBin')")
        powershell(script, 60, {**os.environ, "LM_PATH": path})

    def recycle(self, path):
        known = any(i["path"] == path for i in (self.large or []))
        if not known or not StorageGuard.deletable(path):
            return self._result(ok=False, title="Not deleted", before="", after="",
                                message="This file is not one Lmonitor may delete.")
        size = os.path.getsize(path)
        try:
            self._to_recycle(path)
        except Exception:
            Logger.error("recycle")
        gone = not os.path.exists(path)
        title = "Recycle: " + os.path.basename(path)
        self.log.add({"t": time.time(), "kind": "storage", "title": title,
                      "before": path, "after": "Recycle Bin" if gone else "kept",
                      "revert": None, "verified": gone,
                      "status": "applied" if gone else "failed"})
        if gone:
            self.large = [i for i in self.large if i["path"] != path]
        return self._result(
            ok=gone, title=title, before=fmt_size(size),
            after="in the Recycle Bin" if gone else "unchanged",
            message=("Restore it from the Recycle Bin if you need it: " + path)
            if gone else "Windows did not move the file - it was left where it is.")

    def show(self, path):
        known = any(i["path"] == path for i in (self.large or []) + (self.folders or []))
        if not known or not os.path.exists(path):
            return self._result(ok=False, title="Show", before="", after="",
                                message="That path is no longer there.")
        try:
            subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe"), "/select,", path],
                             creationflags=0x08000000 if os.name == "nt" else 0)
        except Exception:
            Logger.error("show in explorer")
        return self._result(ok=True, title="Opened in Explorer", before="", after="",
                            message=path)

    @staticmethod
    def _free(path):
        try:
            return psutil.disk_usage(path).free
        except Exception:
            return None


# =============================================================== Slowdown check
class SlowdownCheck:
    """"Is something slowing my PC right now?" (PC check page, 1.29.0).

    Measures for a few seconds - which programs keep the processor, the memory and the drives
    busy, known Windows background work (virus scan, updates, search indexing), heat limits and
    the power state - and explains what it found in plain words, with the programs by name.
    It only reads. Nothing is closed or changed; the findings say what the user can do.

    measure() takes two snapshots `seconds` apart; analyze() is pure (tests feed it numbers)."""
    SECONDS = 4.0
    CPU_BUSY = 85.0          # % of the whole processor, averaged over the measurement
    PROC_CPU = 25.0          # % of the whole processor for one program to be named as the cause
    RAM_FULL = 90.0          # % of memory in use
    RAM_LOW_GB = 1.0         # available memory
    COMMIT_FULL = 90.0       # % of the commit limit (memory + page file) in use
    PROC_IO_MB = 20.0        # MB/s read + written by one program
    DISK_BUSY_MB = 60.0      # MB/s on all drives together
    CPU_HOT = 95.0           # °C: most processors slow themselves down from about here
    GPU_HOT = 87.0
    # Windows' own background work, by process name -> what it is
    BACKGROUND = {"msmpeng.exe": "Microsoft Defender (virus scan)",
                  "mpdefendercoreservice.exe": "Microsoft Defender (virus scan)",
                  "tiworker.exe": "Windows Update (installing)",
                  "trustedinstaller.exe": "Windows Update (installing)",
                  "mousocoreworker.exe": "Windows Update",
                  "wuauclt.exe": "Windows Update",
                  "searchindexer.exe": "Windows Search (indexing files)",
                  "searchprotocolhost.exe": "Windows Search (indexing files)",
                  "compattelrunner.exe": "Windows compatibility check",
                  "onedrive.exe": "OneDrive (syncing files)",
                  "sdxhelper.exe": "Microsoft Office (updating)",
                  "officeclicktorun.exe": "Microsoft Office (updating)"}
    BACKGROUND_CPU = 8.0     # % of the whole processor
    BACKGROUND_IO_MB = 5.0

    def __init__(self):
        self.busy = False
        self.result = None       # the last analyze() output
        self.version = 0
        self.when = 0.0

    # ---- reading
    @staticmethod
    def _snapshot():
        """{pid: (name, cpu seconds, working set bytes, io bytes)} of every program, in one Windows
        call (process_usage: a few ms, and it sees protected ones like the virus scanner too -
        asking each program through psutil took ~0.4 s and was refused for those)."""
        return {pid: (name, cpu / 1e7, ws, io) for pid, (name, cpu, ws, io) in process_usage().items()}

    @staticmethod
    def _commit():
        """(% of the commit limit in use) from GetPerformanceInfo, or None."""
        class PI(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("CommitTotal", ctypes.c_size_t), ("CommitLimit", ctypes.c_size_t),
                        ("CommitPeak", ctypes.c_size_t), ("PhysicalTotal", ctypes.c_size_t),
                        ("PhysicalAvailable", ctypes.c_size_t), ("SystemCache", ctypes.c_size_t),
                        ("KernelTotal", ctypes.c_size_t), ("KernelPaged", ctypes.c_size_t),
                        ("KernelNonpaged", ctypes.c_size_t), ("PageSize", ctypes.c_size_t),
                        ("HandleCount", wintypes.DWORD), ("ProcessCount", wintypes.DWORD),
                        ("ThreadCount", wintypes.DWORD)]
        try:
            pi = PI()
            pi.cb = ctypes.sizeof(pi)
            if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(pi), pi.cb) and pi.CommitLimit:
                return pi.CommitTotal / pi.CommitLimit * 100.0
        except Exception:
            pass
        return None

    @staticmethod
    def _power():
        """(on battery?, Windows battery saver on?) - (None, None) when unknown."""
        class SPS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]
        try:
            s = SPS()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
                no_battery = s.BatteryFlag == 128
                on_batt = None if s.ACLineStatus == 255 or no_battery else s.ACLineStatus == 0
                return on_batt, bool(s.SystemStatusFlag & 1)
        except Exception:
            pass
        return None, None

    def measure(self, sensors=None, seconds=None):
        """Two snapshots `seconds` apart -> the numbers analyze() needs. sensors() -> {c_temp, g_temp,
        g_use, gpu_thermal, gpu_power_limit, plan} from the readings Lmonitor already has."""
        seconds = self.SECONDS if seconds is None else seconds
        load = CpuLoad()
        disk0 = psutil.disk_io_counters()
        a, t0 = self._snapshot(), time.perf_counter()
        time.sleep(seconds)
        b, dt = self._snapshot(), time.perf_counter() - t0
        cpu = load.read()
        disk1 = psutil.disk_io_counters()
        n = psutil.cpu_count() or 1
        procs = []
        for pid, (name, cs, rss, io) in b.items():
            old = a.get(pid)
            if old is None or old[0] != name or pid == 0:      # pid 0 = "System Idle Process"
                continue
            cpu_p = max(0.0, (cs - old[1]) / dt / n * 100.0)
            io_mb = (io - old[3]) / dt / 2**20 if io is not None and old[3] is not None else None
            procs.append({"name": name, "cpu": cpu_p, "rss_gb": rss / 2**30, "io_mb": io_mb})
        vm = psutil.virtual_memory()
        disk_mb = None
        if disk0 and disk1:
            disk_mb = ((disk1.read_bytes - disk0.read_bytes) + (disk1.write_bytes - disk0.write_bytes)) / dt / 2**20
        on_batt, saver = self._power()
        s = {}
        try:
            s = sensors() if sensors else {}
        except Exception:
            Logger.error("slowdown sensors")
        return {"cpu": cpu, "procs": procs, "ram_pct": vm.percent, "ram_avail_gb": vm.available / 2**30,
                "ram_total_gb": vm.total / 2**30, "commit_pct": self._commit(), "disk_mb": disk_mb,
                "on_battery": on_batt, "saver": saver, "seconds": dt, **s}

    # ---- explaining
    @classmethod
    def _top(cls, procs, key, n=3, floor=0.0):
        """The n programs with the most `key`, the same program's copies added up (chrome.exe x 20)."""
        agg = {}
        for p in procs:
            v = p.get(key)
            if v is None:
                continue
            k = p["name"]
            agg[k] = agg.get(k, 0.0) + v
        rows = sorted(agg.items(), key=lambda x: -x[1])
        return [(k, v) for k, v in rows[:n] if v > floor]

    @classmethod
    def analyze(cls, m):
        """-> {"ok": bool, "findings": [{sev, kind, title, items: [[name, value text]], explain, fix}],
        "summary": [[label, value text]]}. Plain data; texts are English (fa.js translates)."""
        f = []
        procs = m.get("procs") or []
        # windows' background work first: it explains much of what follows
        bg = {}
        for p in procs:
            what = cls.BACKGROUND.get(p["name"].lower())
            if what and (p["cpu"] >= cls.BACKGROUND_CPU or (p.get("io_mb") or 0) >= cls.BACKGROUND_IO_MB):
                a = bg.setdefault(what, [0.0, 0.0])
                a[0] += p["cpu"]
                a[1] += p.get("io_mb") or 0.0
        if bg:
            f.append({"sev": "notice", "kind": "background", "title": "Windows is working in the background",
                      "items": [[k, "%d%% CPU · %.0f MB/s" % (round(v[0]), v[1])] for k, v in sorted(bg.items(), key=lambda x: -x[1][0])],
                      "explain": "Windows runs these by itself now and then. They take processor time and drive speed while they run, so games and programs can feel slower.",
                      "fix": "Usually it is done within minutes - let it finish, ideally not while you play. Windows Update and virus scans can be scheduled for times you are away."})
        cpu = m.get("cpu")
        if cpu is not None and cpu >= cls.CPU_BUSY:
            top = cls._top(procs, "cpu", floor=1.0)
            f.append({"sev": "warn", "kind": "cpu", "title": "The processor is almost fully busy",
                      "items": [[k, "%d%%" % round(v)] for k, v in top],
                      "explain": "The processor was almost fully in use. Everything else has to wait for it, which feels like lag and stutter.",
                      "fix": "Close what you do not need from the list (Task Manager: Ctrl + Shift + Esc). If it is a game or a video export, that is simply its work."})
        else:
            hog = cls._top(procs, "cpu", n=1, floor=cls.PROC_CPU)
            if hog:
                f.append({"sev": "notice", "kind": "cpu_one", "title": "One program uses a lot of the processor",
                          "items": [[hog[0][0], "%d%%" % round(hog[0][1])]],
                          "explain": "It keeps a large part of the processor busy even though the processor as a whole still has room.",
                          "fix": "If you are not using it right now, closing it frees that time for your game or work."})
        ram, avail, commit = m.get("ram_pct"), m.get("ram_avail_gb"), m.get("commit_pct")
        if (ram is not None and ram >= cls.RAM_FULL) or (avail is not None and avail < cls.RAM_LOW_GB) \
                or (commit is not None and commit >= cls.COMMIT_FULL):
            top = cls._top(procs, "rss_gb", floor=0.05)
            f.append({"sev": "warn", "kind": "ram", "title": "Memory is almost full",
                      "items": [[k, "%.1f GB" % v] for k, v in top],
                      "explain": "When memory runs out, Windows moves data to the drive, which is much slower - programs pause and games stutter.",
                      "fix": "Close programs you are not using, starting with the biggest in the list. Many browser tabs add up too."})
        top_io = cls._top(procs, "io_mb", floor=cls.PROC_IO_MB)
        disk = m.get("disk_mb")
        if top_io or (disk is not None and disk >= cls.DISK_BUSY_MB):
            f.append({"sev": "notice", "kind": "disk", "title": "The drives are very busy",
                      "items": [[k, "%.0f MB/s" % v] for k, v in (top_io or cls._top(procs, "io_mb", floor=1.0))],
                      "explain": "While a drive is this busy, opening programs and loading games takes longer - especially on a hard drive.",
                      "fix": "Downloads, game updates, copies and backups do this. Let them finish, or pause them while you play."})
        ct, gt = m.get("c_temp"), m.get("g_temp")
        if ct is not None and ct >= cls.CPU_HOT:
            f.append({"sev": "warn", "kind": "cpu_hot", "title": "The processor is at its heat limit",
                      "items": [["CPU", "%d °C" % round(ct)]],
                      "explain": "At this temperature the processor slows itself down to protect itself, so you lose performance.",
                      "fix": "Make sure the vents are free (a laptop on a bed or a lap blocks them), clean dust from the fans, and check that the fans run."})
        if m.get("gpu_thermal") or (gt is not None and gt >= cls.GPU_HOT):
            f.append({"sev": "warn", "kind": "gpu_hot", "title": "The graphics card is slowing down from heat",
                      "items": [["GPU", "%d °C" % round(gt)]] if gt is not None else [],
                      "explain": "The graphics driver reports that it holds the card's speed down because it is hot (or it is close to that).",
                      "fix": "Give the PC more air, clean the card's fans, or cap the frame rate in the game so the card works less."})
        if m.get("saver"):
            f.append({"sev": "notice", "kind": "saver", "title": "Battery saver is on",
                      "items": [],
                      "explain": "Windows limits the processor and background activity to make the battery last longer.",
                      "fix": "Plug the laptop in, or turn Battery saver off in Settings > System > Power & battery."})
        elif m.get("on_battery"):
            f.append({"sev": "info", "kind": "battery", "title": "Running on battery",
                      "items": [],
                      "explain": "Most laptops run slower on battery - the processor and graphics card get less power.",
                      "fix": "Plug it in for full speed when you play."})
        g_use = m.get("g_use")
        summary = [["Processor", "--" if cpu is None else "%d%%" % round(cpu)],
                   ["Memory", "--" if ram is None else "%d%%" % round(ram)],
                   ["Drives", "--" if disk is None else "%.0f MB/s" % disk],
                   ["CPU temperature", "--" if ct is None else "%d °C" % round(ct)],
                   ["GPU", ("--" if g_use is None else "%d%%" % round(g_use)) + ("" if gt is None else " · %d °C" % round(gt))]]
        order = {"warn": 0, "notice": 1, "info": 2}
        f.sort(key=lambda x: order.get(x["sev"], 3))
        return {"ok": not any(x["sev"] in ("warn", "notice") for x in f), "findings": f, "summary": summary}

    def run(self, sensors=None):
        """measure + analyze on the calling thread (the UI starts a thread)."""
        self.busy = True
        self.version += 1
        try:
            self.result = self.analyze(self.measure(sensors))
            self.when = time.time()
        except Exception:
            Logger.error("slowdown check")
            self.result = {"ok": None, "findings": [], "summary": [], "error": True}
        finally:
            self.busy = False
            self.version += 1


# =============================================================== Reports
class ReportBuilder:
    """Builds one report from what was measured: the last Diagnostics scans,
    the game sessions and the Optimizer / Storage change log.

    The score is explainable: it starts at 100 and every deduction is listed
    with its reason. A check that could not be done is NEVER counted as
    healthy - it is listed as 'not counted', and with too little data there is
    no score at all. The point values are Lmonitor's own choice."""
    AREAS = ["Startup", "Power", "Storage", "Event Log", "Drivers", "Memory",
             "Services", "Settings"]
    WARN_PTS, NOTICE_PTS, AREA_CAP = 15, 5, 25
    MIN_COVERAGE = 0.5            # fewer answered areas than this: no score
    SESSIONS_SHOWN = 10

    @classmethod
    def score(cls, issues):
        """-> {'value': int|None, 'covered', 'total', 'deductions', 'unknown',
               'text'}"""
        if not issues:
            return {"value": None, "covered": 0, "total": len(cls.AREAS),
                    "deductions": [], "unknown": [],
                    "text": "No scan yet - press Scan PC first."}
        answered = {i["area"] for i in issues if i["sev"] != "unknown"}
        covered = len([a for a in cls.AREAS if a in answered])
        unknown = [{"area": i["area"], "title": i["title"]}
                   for i in issues if i["sev"] == "unknown"]
        per_area, deductions = {}, []
        for i in issues:
            pts = {"warn": cls.WARN_PTS, "notice": cls.NOTICE_PTS}.get(i["sev"], 0)
            if not pts:
                continue
            room = cls.AREA_CAP - per_area.get(i["area"], 0)
            take = min(pts, max(0, room))
            per_area[i["area"]] = per_area.get(i["area"], 0) + take
            deductions.append({"area": i["area"], "title": i["title"],
                               "sev": i["sev"], "points": take,
                               "why": (i.get("evidence") or [""])[0]})
        total = len(cls.AREAS)
        if covered / total < cls.MIN_COVERAGE:
            return {"value": None, "covered": covered, "total": total,
                    "deductions": deductions, "unknown": unknown,
                    "text": f"Only {covered} of {total} areas could be checked - "
                            "not enough data for a score."}
        value = max(0, 100 - sum(d["points"] for d in deductions))
        text = f"{value} / 100 - based on {covered} of {total} areas"
        if covered < total:
            text += f" ({total - covered} could not be checked and are not counted as healthy)"
        return {"value": value, "covered": covered, "total": total,
                "deductions": deductions, "unknown": unknown, "text": text}

    @staticmethod
    def compare_scans(old, new):
        """Issues by id: resolved / new / worse / better / unchanged."""
        rank = DiagAnalyzer.ORDER
        o = {i["id"]: i for i in old.get("issues", [])}
        n = {i["id"]: i for i in new.get("issues", [])}
        out = {"resolved": [], "new": [], "worse": [], "better": [], "unknown": [],
               "same": 0}
        for k, i in n.items():
            if k not in o:
                if i["sev"] in ("warn", "notice"):
                    out["new"].append(i["title"])
                continue
            if i["sev"] == "unknown":
                out["unknown"].append(i["title"])       # could not be checked now
                continue
            if o[k]["sev"] == "unknown":
                if i["sev"] in ("warn", "notice"):
                    out["new"].append(i["title"])
                continue
            a, b = rank[o[k]["sev"]], rank[i["sev"]]
            if b < a and i["sev"] in ("warn", "notice"):
                out["worse"].append(i["title"])
            elif b > a and o[k]["sev"] in ("warn", "notice"):
                out["resolved" if i["sev"] in ("ok", "info") else "better"].append(i["title"])
            else:
                out["same"] += 1
        for k, i in o.items():
            if k not in n and i["sev"] in ("warn", "notice"):
                out["resolved"].append(i["title"])
        return out

    @staticmethod
    def compare_sessions(old, new):
        """Differences between two session summaries of the same game."""
        def pick(s, key, idx=None):
            v = s.get(key)
            if idx is not None and isinstance(v, list):
                v = v[idx] if len(v) > idx else None
            return v
        rows = []
        for label, key, idx, unit, better in (
                ("Average FPS", "avg_fps", None, "", "up"),
                ("1% low FPS", "low1", None, "", "up"),
                ("0.1% low FPS", "low01", None, "", "up"),
                ("GPU temperature (max)", "g_temp", 1, " °C", "down"),
                ("CPU temperature (max)", "c_temp", 1, " °C", "down")):
            a, b = pick(old, key, idx), pick(new, key, idx)
            if a is None or b is None:
                rows.append({"label": label, "old": a, "new": b, "delta": None,
                             "verdict": "not comparable"})
                continue
            d = b - a
            same = abs(d) < max(0.5, abs(a) * 0.03)     # within 3 %: no change
            verdict = "about the same" if same else (
                "better" if (d > 0) == (better == "up") else "worse")
            rows.append({"label": label, "old": a, "new": b, "delta": d,
                         "unit": unit, "verdict": verdict})
        return rows

    @classmethod
    def latest_session_pair(cls, sessions):
        """The newest session and the one before it for the same game."""
        ss = sorted(sessions, key=lambda s: s["start"])
        for s in reversed(ss):
            prev = [p for p in ss if p["game"] == s["game"] and p["start"] < s["start"]]
            if prev:
                return prev[-1], s
        return None

    @classmethod
    def build(cls, scans, sessions, changes, app_version="", now=None):
        now = time.time() if now is None else now
        last = scans[-1] if scans else None
        issues = last["issues"] if last else []
        rep = {"generated": now, "app": "Lmonitor " + app_version,
               "scan_time": last["t"] if last else None,
               "score": cls.score(issues),
               "issues": [i for i in issues if i["sev"] != "ok"],
               "ok_count": sum(1 for i in issues if i["sev"] == "ok"),
               "scan_changes": None, "session_changes": None,
               "sessions": [], "changes": []}
        if len(scans) >= 2:
            a, b = scans[-2], scans[-1]
            rep["scan_changes"] = dict(cls.compare_scans(a, b), before=a["t"], after=b["t"])
            rep["scan_changes"]["made_between"] = [
                c["title"] for c in changes
                if a["t"] <= c["t"] <= b["t"] and c.get("status") == "applied"]
        pair = cls.latest_session_pair(sessions)
        if pair:
            o, n = pair
            rep["session_changes"] = {
                "game": n["game"], "before": o["start"], "after": n["start"],
                "rows": cls.compare_sessions(o["summary"], n["summary"])}
        for s in sorted(sessions, key=lambda s: -s["start"])[:cls.SESSIONS_SHOWN]:
            sm = s["summary"]
            rep["sessions"].append({
                "game": s["game"], "start": s["start"], "duration": s["duration"],
                "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                "low01": sm.get("low01"),
                "findings": [f for f in sm.get("findings", [])
                             if f["sev"] in ("warn", "notice", "unknown")]})
        rep["changes"] = [{"t": c["t"], "title": c["title"], "before": c.get("before", ""),
                           "after": c.get("after", ""), "status": c.get("status", "")}
                          for c in reversed(changes[-30:])]
        return rep

    # ---- export
    @staticmethod
    def redact(text):
        """Hide the Windows user name in paths (C:\\Users\\name -> C:\\Users\\<user>)."""
        return re.sub(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\s\"']+", r"\1<user>", text)

    @classmethod
    def to_json(cls, rep):
        return cls.redact(json.dumps(rep, indent=2, ensure_ascii=False))

    @classmethod
    def to_html(cls, rep):
        import html
        e = lambda x: html.escape(str(x if x is not None else "-"))
        tm = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "-"
        f1 = lambda v: "-" if v is None else f"{v:.0f}"
        sc = rep["score"]
        parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lmonitor report</title><style>
:root{{--bg:#fff;--card:#f4f5f7;--tx:#16181d;--dim:#5b6270;--ok:#1b8a3a;--warn:#c2410c;--note:#a16207}}
@media (prefers-color-scheme:dark){{:root{{--bg:#131417;--card:#1d1f24;--tx:#eceef2;--dim:#9aa1ad;--ok:#4ade80;--warn:#fb923c;--note:#facc15}}}}
body{{background:var(--bg);color:var(--tx);font:15px/1.5 Segoe UI,system-ui,sans-serif;margin:0;padding:24px 16px}}
main{{max-width:860px;margin:auto}}h1{{margin:0 0 4px}}h2{{margin:28px 0 8px;font-size:18px}}
.dim{{color:var(--dim)}}.card{{background:var(--card);border-radius:12px;padding:14px 16px;margin:10px 0}}
.big{{font-size:44px;font-weight:700}}table{{width:100%;border-collapse:collapse}}
td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid rgba(128,128,128,.25);vertical-align:top}}
.warn{{color:var(--warn)}}.notice{{color:var(--note)}}.ok{{color:var(--ok)}}
</style></head><body><main>
<h1>Lmonitor report</h1><div class="dim">{e(rep['app'])} · generated {tm(rep['generated'])}
 · last scan {tm(rep['scan_time'])}</div>
<h2>Health score</h2><div class="card">"""]
        parts.append(f'<div class="big">{e(sc["value"]) if sc["value"] is not None else "No score"}</div>'
                     f'<div>{e(sc["text"])}</div>'
                     '<div class="dim">How: start at 100; a warning costs '
                     f'{cls.WARN_PTS}, a notice {cls.NOTICE_PTS} (at most {cls.AREA_CAP} per area). '
                     'These point values are Lmonitor\'s own choice, not a standard. '
                     'A check that could not be done is never counted as healthy.</div>')
        if sc["deductions"]:
            parts.append("<table><tr><th>Area</th><th>Item</th><th>Points</th><th>Evidence</th></tr>")
            for d in sc["deductions"]:
                parts.append(f'<tr><td>{e(d["area"])}</td><td class="{e(d["sev"])}">{e(d["title"])}</td>'
                             f'<td>-{e(d["points"])}</td><td>{e(d["why"])}</td></tr>')
            parts.append("</table>")
        if sc["unknown"]:
            parts.append('<p class="dim">Not counted (no answer from Windows): '
                         + e(", ".join(u["title"] for u in sc["unknown"])) + "</p>")
        parts.append("</div>")
        sy = rep.get("system")
        if sy:
            parts.append("<h2>This PC</h2><div class=\"card\"><table>")
            for k, v in (("Processor", sy.get("cpu")), ("Graphics card", sy.get("gpu")),
                         ("Graphics driver", sy.get("gpu_driver")),
                         ("Memory (RAM)", "%s GB" % sy["ram_gb"] if sy.get("ram_gb") else None),
                         ("Graphics memory", "%s GB" % sy["vram_gb"] if sy.get("vram_gb") else None),
                         ("Windows", sy.get("windows")),
                         ("Lmonitor runs as administrator", "yes" if sy.get("admin") else "no (CPU sensors need it)")):
                parts.append(f"<tr><td>{e(k)}</td><td>{e(v or 'not known')}</td></tr>")
            parts.append("</table></div><h2>Sensors</h2><div class=\"card\"><table>")
            for k, v in (sy.get("sensors") or {}).items():
                c = "ok" if v == "available" else "warn"
                parts.append(f'<tr><td>{e(k)}</td><td class="{c}">{e(v)}</td></tr>')
            parts.append('</table><div class="dim">"Not available" values are never shown as zero '
                         'anywhere in Lmonitor.</div></div><h2>Lmonitor\'s own errors</h2><div class="card">')
            if sy.get("errors"):
                parts.append(f'<div>{e(sy["error_count"])} logged (newest last):</div><ul>'
                             + "".join(f"<li>{e(x)}</li>" for x in sy["errors"]) + "</ul>")
            else:
                parts.append('<div class="ok">None logged.</div>')
            parts.append("</div>")
        parts.append("<h2>Issues</h2>")
        if not rep["issues"]:
            parts.append(f'<div class="card ok">No warnings or notices ({rep["ok_count"]} checks OK).</div>')
        for i in rep["issues"]:
            ev = "".join(f"<li>{e(x)}</li>" for x in i.get("evidence", []))
            parts.append(f'<div class="card"><b class="{e(i["sev"])}">{e(DiagAnalyzer.SEV_WORD.get(i["sev"], i["sev"]))}</b> · '
                         f'<b>{e(i["title"])}</b> <span class="dim">({e(i["area"])})</span>'
                         f'<ul>{ev}</ul><div>{e(i["explain"])}</div>'
                         f'<div class="dim">Safe fix: {e(i["fix"])}</div></div>')
        sc_ch = rep.get("scan_changes")
        parts.append("<h2>Before / after (last two scans)</h2>")
        if not sc_ch:
            parts.append('<div class="card dim">Needs two scans.</div>')
        else:
            def li(lbl, xs, cls_):
                return (f'<tr><td>{lbl}</td><td class="{cls_}">{e(", ".join(xs)) if xs else "-"}</td></tr>')
            parts.append(f'<div class="card dim">{tm(sc_ch["before"])} → {tm(sc_ch["after"])}</div><table>'
                         + li("Resolved", sc_ch["resolved"], "ok") + li("Better", sc_ch["better"], "ok")
                         + li("New", sc_ch["new"], "warn") + li("Worse", sc_ch["worse"], "warn")
                         + li("Could not be checked now", sc_ch["unknown"], "")
                         + li("Changes made in between", sc_ch["made_between"], "")
                         + f'<tr><td>Unchanged</td><td>{sc_ch["same"]}</td></tr></table>')
        parts.append("<h2>Game sessions</h2>")
        if rep["sessions"]:
            parts.append("<table><tr><th>Game</th><th>Date</th><th>Length</th><th>Avg FPS</th><th>1% low</th><th>0.1% low</th></tr>")
            for s in rep["sessions"]:
                parts.append(f'<tr><td>{e(s["game"])}</td><td>{tm(s["start"])}</td>'
                             f'<td>{int(s["duration"] // 60)} min</td><td>{f1(s["avg_fps"])}</td>'
                             f'<td>{f1(s["low1"])}</td><td>{f1(s["low01"])}</td></tr>')
                for fd in s["findings"]:
                    parts.append(f'<tr><td></td><td colspan="5" class="{e(fd["sev"])}">{e(fd["title"])}: {e(fd["text"])}</td></tr>')
            parts.append("</table>")
        else:
            parts.append('<div class="card dim">No sessions recorded.</div>')
        sn = rep.get("session_changes")
        if sn:
            parts.append(f'<h2>Latest vs previous session: {e(sn["game"])}</h2><table>'
                         "<tr><th></th><th>Before</th><th>After</th><th>Result</th></tr>")
            for r in sn["rows"]:
                parts.append(f'<tr><td>{e(r["label"])}</td><td>{f1(r["old"])}</td><td>{f1(r["new"])}</td>'
                             f'<td>{e(r["verdict"])}</td></tr>')
            parts.append("</table>")
        parts.append("<h2>Changes made with Lmonitor</h2>")
        if rep["changes"]:
            parts.append("<table><tr><th>When</th><th>Change</th><th>Before → After</th><th>Status</th></tr>")
            for c in rep["changes"]:
                parts.append(f'<tr><td>{tm(c["t"])}</td><td>{e(c["title"])}</td>'
                             f'<td>{e(c["before"])} → {e(c["after"])}</td><td>{e(c["status"])}</td></tr>')
            parts.append("</table>")
        else:
            parts.append('<div class="card dim">Nothing changed yet.</div>')
        parts.append('<p class="dim">Created locally by Lmonitor. Nothing was uploaded. '
                     'Windows user names in paths are hidden.</p></main></body></html>')
        return cls.redact("".join(parts))


class Reports:
    """Builds and saves reports in a worker thread (the window polls .busy)."""

    def __init__(self, scans, sessions, log):
        self.scans, self.sessions, self.log = scans, sessions, log
        self.system = lambda: None          # the backend gives "This PC" (hardware, sensors)
        self.report = None
        self.busy, self.version, self.last = False, 0, None

    @staticmethod
    def folder():
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        base = docs if os.path.isdir(docs) else Paths.CFG_DIR
        return os.path.join(base, "Lmonitor Reports")

    def run(self, fn, *args):
        if self.busy:
            return False
        self.busy = True

        def work():
            try:
                fn(*args)
            except Exception:
                Logger.error("report")
                self.last = {"ok": False, "title": "Report failed",
                             "message": "The report could not be made - see error.log."}
            finally:
                self.busy = False
                self.version += 1
        threading.Thread(target=work, daemon=True).start()
        return True

    def build(self):
        self.report = ReportBuilder.build(self.scans.load(), self.sessions.list(),
                                          self.log.load(), AppInfo.VERSION)
        try:
            self.report["system"] = self.system()
        except Exception:
            Logger.error("report system")
            self.report["system"] = None
        self.version += 1
        return self.report

    def save(self, kind):
        rep = self.report or self.build()
        ext = {"html": ".html", "json": ".json"}[kind]
        folder = self.folder()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, time.strftime("Lmonitor_report_%Y%m%d_%H%M%S") + ext)
        text = ReportBuilder.to_html(rep) if kind == "html" else ReportBuilder.to_json(rep)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        ok = os.path.isfile(path) and os.path.getsize(path) > 0
        self.last = {"ok": ok, "title": f"Saved {kind.upper()} report", "path": path,
                     "message": path + "  (private: nothing was uploaded; "
                                "Windows user names are hidden)"}
        return self.last

    def open_folder(self):
        folder = self.folder()
        if os.path.isdir(folder):
            try:
                os.startfile(folder)
            except Exception:
                Logger.error("open reports folder")


# =============================================================== Telemetry
class Telemetry:
    """One place that reads everything the window shows and keeps history.

    sample() is called by the App only while the window is open on a page that
    needs live data, at the user's Refresh interval. Nothing runs otherwise.
    """
    HISTORY = 120                       # samples kept per chart
    CHARTS = ("g_use", "c_use", "r_use", "g_temp", "c_temp", "net_down",
              "net_up", "g_hot")
    ALL = {k: True for k in Metrics.KEYS}

    def __init__(self, host, cpu, gpu, memory):
        self.host, self.cpu, self.gpu, self.memory = host, cpu, gpu, memory
        self.load = CpuLoad()
        self.storage = StorageReader()
        self.network = NetworkReader()
        self.battery = BatteryReader()
        self.sensors = SensorReader(host, gpu)
        self.info = SystemInfo(host, gpu)
        self.history = {k: deque(maxlen=self.HISTORY) for k in self.CHARTS}
        self.snap = {}
        self.interval = 1.0
        self.sample_ms = 0.0
        self._last = 0.0
        self.driver_ok = lambda: True   # the App connects these two
        self.is_admin = lambda: True
        self.fan_source = None          # Backend.fan_list (the Sensors tab lists every fan it knows)

    # ---- sampling
    def set_interval(self, seconds):
        if seconds != self.interval:
            self.interval = float(seconds)
            for h in self.history.values():
                h.clear()  # samples of another interval would mislead

    def sample(self):
        self.info.start()
        t0, now = time.perf_counter(), time.time()
        if self._last and now - self._last > self.interval * 3 + 1:
            for h in self.history.values():
                h.append(None)  # the window was closed: show a gap
        self._last = now
        use, temp, pw, clk, mem = self.gpu.read(self.ALL)
        t, p, c, approx = self.cpu.read(True, True, True)
        self.network.read()
        down, up = self.network.total()
        self.storage.read()   # cached; read here so the window never waits
        vm, sw = self.memory.ram(), self.memory.swap()
        s = {"g_use": use, "g_temp": temp, "g_pow": pw, "g_clk": clk,
             "g_mem": mem, "g_fan": self.gpu.fan(), "g_hot": self.gpu.hot(),
             "c_use": self.load.read(), "c_temp": t, "c_pow": p, "c_clk": c,
             "c_approx": approx, "vm": vm, "sw": sw, "r_use": vm.percent,
             "net_down": down, "net_up": up}
        for k in self.CHARTS:
            self.history[k].append(s[k])
        self.snap = s
        self.sample_ms = (time.perf_counter() - t0) * 1000
        return s

    # ---- text rows for the Hardware page
    # ("head", title) | ("row", label, value[, color]) | ("bar", label, value, frac)
    STOPPED = "n/a (the sensor stopped answering - no old value is shown)"

    def _cpu_hint(self, v):
        if v is not None:
            return None
        if self.cpu.stale:
            return self.STOPPED
        if self.cpu.available and not self.driver_ok():
            return "n/a (PawnIO driver missing)"
        if not self.cpu.available and getattr(self.host, "loading", False):
            return "reading..."
        if not self.cpu.available:
            return "n/a (sensor library not loaded)"
        return "n/a"

    def _gpu_vendor(self):
        v = self.gpu.vendor()
        if v == "other":
            return "Intel" if self.host.gpu_type.endswith("Intel") else "Unknown"
        return {"nvidia": "NVIDIA", "amd": "AMD"}[v]

    def rows_processor(self):
        s, h = self.snap, self.host
        name = h.cpu_name_raw or self.info.cpu_registry or "Unknown"
        low = name.lower()
        vendor = ("Intel" if "intel" in low else
                  "AMD" if ("amd" in low or "ryzen" in low) else "Unknown")
        phys, logical = psutil.cpu_count(logical=False), psutil.cpu_count()
        ct, cp, cc = s.get("c_temp"), s.get("c_pow"), s.get("c_clk")
        rows = [("head", "CPU"), ("row", "Model", name),
                ("row", "Vendor", vendor),
                ("row", "Cores", fmt_value(phys, "d")),
                ("row", "Threads", fmt_value(logical, "d")),
                ("row", "Usage", fmt_value(s.get("c_use"), ".0f", " %"),
                 Thresholds.use(s.get("c_use"))),
                ("row", "Temperature", self._cpu_hint(ct) or f"{ct:.0f} °C",
                 Thresholds.temp(ct)),
                ("row", "Clock", fmt_value(cc, ".0f", " MHz")
                 + (" (Windows value)" if cc and s.get("c_approx") else "")),
                ("row", "Power", self._cpu_hint(cp) or f"{cp:.0f} W"),
                ("head", "GPU"), ("row", "Vendor", self._gpu_vendor()),
                ("row", "Model", pretty_name(self.gpu.display_name())
                 if self.gpu.display_name() else
                 (self.info.gpu_drivers[0][0] if self.info.gpu_drivers
                  else "Not detected")),
                ("row", "Driver", self._gpu_driver()),
                ("row", "Usage", fmt_value(s.get("g_use"), ".0f", " %"),
                 Thresholds.use(s.get("g_use"))),
                ("row", "Temperature", self._gpu_hint(s.get("g_temp")) or fmt_value(s.get("g_temp"), ".0f", " °C"),
                 Thresholds.temp(s.get("g_temp"), "gpu")),
                ("row", "Hot spot", fmt_value(s.get("g_hot"), ".0f", " °C") if s.get("g_hot") is not None
                 else "n/a (not reported by this card)", Thresholds.temp(s.get("g_hot"), "hot")),
                ("row", "Clock", fmt_value(s.get("g_clk"), ".0f", " MHz")),
                ("row", "Power", fmt_value(s.get("g_pow"), ".0f", " W"))]
        mem = s.get("g_mem")
        rows.append(("row", "VRAM", f"{mem[0]:.1f} / {mem[1]:.1f} GB"
                     if mem else "n/a"))
        if s.get("g_fan") is not None:
            rows.append(("row", "Fan", f"{s['g_fan']:.0f} %"))
        return rows

    def _gpu_hint(self, v):
        return self.STOPPED if v is None and self.gpu.stale else None

    def _gpu_driver(self):
        inf = self.info
        if inf.nvidia_driver:
            return f"{inf.nvidia_driver} (NVIDIA)"
        if inf.gpu_drivers:
            return inf.gpu_drivers[0][1] or "n/a"
        return "reading..." if not inf.ready else "n/a"

    def rows_memory(self):
        s = self.snap
        vm, sw = s.get("vm"), s.get("sw")
        rows = [("head", "Memory (RAM)")]
        if vm is not None:
            rows += [("row", "Total", fmt_size(vm.total)),
                     ("row", "Used", fmt_size(vm.used)),
                     ("row", "Free", fmt_size(vm.available)),
                     ("bar", "Usage", f"{vm.percent:.0f} %", vm.percent / 100)]
        if sw is not None:
            rows.append(("row", "Swap (page file)", "off" if not sw.total else
                         f"{fmt_size(sw.used)} of {fmt_size(sw.total)}"))
        return rows

    def rows_storage(self):
        rows = [("head", "Storage")]
        drives = self.storage.read()
        if not drives:
            rows.append(("row", "Drives", "n/a"))
        for d in drives:
            name = d["mount"].rstrip("\\") + (f"  {d['label']}" if d["label"]
                                              else "")
            disk = self.info.disk_for(d["mount"])
            kind = self.info.disk_kind(disk) if disk else ""
            rows.append(("bar", f"{name} ({d['fs']}{' · ' + kind if kind else ''})",
                         f"{fmt_size(d['used'])} used · {fmt_size(d['free'])} free"
                         f" of {fmt_size(d['total'])}", d["pct"] / 100))
        rows += self.rows_drive_health()
        return rows

    WEAR = ("remaining", "life", "spare", "percentage used", "wear",
            "written", "read", "power on", "power cycle")

    def rows_drive_health(self):
        """Health Windows reports + the wear / SMART values the drive exposes.

        Only what is really readable is shown; a drive that gives nothing
        says so (an empty value is never shown as "healthy")."""
        rows = [("row", " ", " "), ("head", "Drive health")]  # blank line first
        disks = self.info.disks
        if not disks:
            rows.append(("row", "Drives", "n/a (Windows did not answer)"
                         if self.info.ready else "reading..."))
            return rows
        self.host.enable_extras()
        data = [x for x in self.sensors.read() if x[0] == "Storage"]
        colors = {"Healthy": Theme.C_OK, "Warning": Theme.YELLOW,
                  "Unhealthy": Theme.RED}
        for dk in disks[:6]:
            kind = self.info.disk_kind(dk)
            title = f"{dk['name'][:26]}" + (f" ({kind})" if kind else "")
            health = dk["health"] or "unknown"
            rows.append(("row", title, health, colors.get(health)))
            if dk["state"] and dk["state"] not in ("OK", "Unknown"):
                rows.append(("row", "  Status", dk["state"], Theme.YELLOW))
            mine = [x for x in data if dk["name"] and (
                dk["name"].lower() in x[1].lower() or x[1].lower() in dk["name"].lower())]
            shown = 0
            for kind_, hw, st, name, v in mine:
                if st == "Temperature" or any(w in name.lower() for w in self.WEAR):
                    unit = SensorReader.UNITS.get(st, "")
                    rows.append(("row", f"  {name[:26]}", f"{v:.0f}{unit}",
                                 Thresholds.temp(v, "drive") if st == "Temperature" else None))
                    shown += 1
            if not shown:
                rows.append(("row", "  Wear / SMART", "not provided by this drive"))
        return rows

    def rows_network(self):
        rows = [("head", "Network")]
        net = self.network
        d, u = net.total()
        rows.append(("row", "Total", f"↓ {fmt_rate(d)}   ↑ {fmt_rate(u)}"))
        items = net.interfaces()
        # 1.29.0: the network cards themselves. Windows also lists every filter layer (QoS, WFP,
        # VPN drivers...) as an adapter of its own with the same traffic - those are counted, not listed
        real = [it for it in items if it[0] not in net.virtual]
        hidden = len(items) - len(real) if real else 0
        if not items:
            rows.append(("row", "Interfaces", "none connected"))
        for name, speed, down, up in (real or items):
            link = f"{speed} Mbit/s" if speed else "link speed n/a"
            rows.append(("head", f"{name[:36]}  ({link})"))
            rows.append(("row", "Speed", f"↓ {fmt_rate(down)}   ↑ {fmt_rate(up)}"))
        if hidden:
            rows.append(("head", "Other adapters"))
            rows.append(("row", "Virtual / VPN / filter layers", f"{hidden} (not listed)"))
        return rows

    def rows_sensors(self):
        rows = [("head", "Battery")]
        b = self.battery.read()
        if b is None:
            rows.append(("row", "Battery", "none detected"))
        else:
            if b.power_plugged is None:
                state = "unknown"
            else:
                state = ("charging" if b.power_plugged and (battery_pct(b) or 0) < 100
                         else "fully charged" if b.power_plugged
                         else "on battery")
            left = ""
            if (not b.power_plugged and b.secsleft is not None
                    and b.secsleft >= 0):
                left = f" · {b.secsleft // 3600}h {b.secsleft % 3600 // 60}m left"
            pc = battery_pct(b)
            rows += [("bar", "Charge", (f"{pc:.0f} %" if pc is not None else "--") + f" ({state}){left}",
                      (pc or 0) / 100),
                     ("row", "Health", self._battery_health())]
        rows.append(("head", "Fans and sensors"))
        self.host.enable_extras()
        data = self.sensors.read()
        fan = self.snap.get("g_fan")
        if fan is not None:
            rows.append(("row", "GPU fan", f"{fan:.0f} %"))
        shown = 0
        for kind, hw, st, name, v in data:
            if st == "Fan":
                rows.append(("row", f"{name[:28]}", f"{v:.0f} RPM"))
                shown += 1
        if not shown and self.fan_source is not None:        # e.g. ASUS laptops' own fan driver
            try:
                for name, v in self.fan_source():
                    rows.append(("row", f"{name[:28]}", "--" if v is None else f"{v:.0f} RPM"))
                    shown += 1
            except Exception:
                Logger.error("sensors tab fans")
        if not shown and fan is None:
            rows.append(("row", "Fans", "n/a (no readable fan sensor)"))
        board = [x for x in data if x[0] in ("Motherboard", "SuperIO",
                                             "EmbeddedController", "Cooler")]
        temps = [x for x in board if x[2] == "Temperature"][:5]
        for kind, hw, st, name, v in temps:
            rows.append(("row", f"Board · {name[:24]}", f"{v:.0f} °C",
                         Thresholds.temp(v, "board")))
        for kind, hw, st, name, v in [x for x in data if x[0] == "Storage"
                                      and x[2] == "Temperature"][:4]:
            rows.append(("row", f"Drive · {hw[:18]}", f"{v:.0f} °C",
                         Thresholds.temp(v, "drive")))
        for kind, hw, st, name, v in [x for x in board
                                      if x[2] == "Voltage"][:4]:
            rows.append(("row", f"Voltage · {name[:22]}", f"{v:.2f} V"))
        if not board:
            why = ("run as Administrator" if not self.is_admin() else
                   "driver or board not supported")
            rows.append(("row", "Motherboard sensors", f"n/a ({why})"))
        return rows

    def _battery_health(self):
        wmi = self.info.battery_wmi
        if wmi and wmi[0] > 0:
            return f"{wmi[1] / wmi[0] * 100:.0f} % of design capacity"
        for kind, hw, st, name, v in self.sensors.read():
            if kind == "Battery" and "Degradation" in name:
                return f"{100 - v:.0f} % of design capacity"
        return "n/a" if self.info.ready else "reading..."

    def rows_system(self):
        inf, h = self.info, self.host
        gpus = inf.gpu_drivers or ([(pretty_name(self.gpu.display_name()), "")]
                                   if self.gpu.display_name() else [])
        rows = [("head", "Windows"),
                ("row", "Version", inf.windows or ("reading..." if not inf.ready
                                                   else "n/a")),
                ("row", "Administrator", "yes" if self.is_admin() else "no"),
                ("head", "Hardware"),
                ("row", "CPU", h.cpu_name_raw or inf.cpu_registry or "n/a"),
                ("row", "Motherboard", h.board_name or "n/a")]
        for i, (name, drv) in enumerate(gpus[:3]):
            rows.append(("row", f"GPU {i + 1}", name[:40]))
            rows.append(("row", "  driver", drv or (
                inf.nvidia_driver if "nvidia" in name.lower() else "") or "n/a"))
        if inf.nvidia_driver:
            rows.append(("row", "NVIDIA driver", inf.nvidia_driver))
        rows += [("row", "PawnIO driver", "installed" if self.driver_ok()
                  else "missing"),
                 ("head", AppInfo.NAME),
                 ("row", "Version", AppInfo.VERSION),
                 ("row", "Python", sys.version.split()[0])]
        return rows


# =============================================================== CPU usage
class CpuLoad:
    """CPU usage of the whole PC in % since the last read (own counters per instance).

    Uses Windows' GetSystemTimes: one cheap call. (psutil.cpu_times() asks for every
    core and took 80 ms per call on a fully loaded 20-thread CPU.)"""

    last = None

    def __init__(self):
        self.prev = self._times()

    @staticmethod
    def _times():
        """-> (idle, busy + idle) in 100 ns units."""
        try:
            idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel),
                                                     ctypes.byref(user)):
                v = lambda f: (f.dwHighDateTime << 32) | f.dwLowDateTime
                return v(idle), v(kernel) + v(user)        # kernel time includes idle time
        except Exception:
            pass
        t = psutil.cpu_times()
        return t.idle * 1e7, sum(t) * 1e7

    def read(self):
        cur = self._times()
        a, b = self.prev, cur
        self.prev = cur
        total = b[1] - a[1]
        idle = b[0] - a[0]
        if total <= 0 and self.last is None:        # asked right after it was made: wait for the next clock tick
            time.sleep(0.02)
            self.prev = self._times()
            total, idle = self.prev[1] - a[1], self.prev[0] - a[0]
        if total > 0:                   # asked twice within one clock tick: the value before, never a made-up 0
            self.last = max(0.0, min(100.0, (1 - idle / total) * 100))
        return self.last or 0.0


def pretty_name(raw):
    """'nvidia geforce rtx 3060 laptop gpu' -> 'GeForce RTX 3060' (short)."""
    if not raw:
        return "Not detected"
    fix = {"geforce": "GeForce", "rtx": "RTX", "gtx": "GTX", "radeon": "Radeon",
           "ryzen": "Ryzen", "gpu": "GPU", "core": "Core", "graphics": "Graphics",
           "iris": "Iris", "arc": "Arc", "xe": "Xe", "uhd": "UHD", "rx": "RX",
           "ti": "Ti", "super": "Super", "xt": "XT", "ultra": "Ultra"}
    drop = {"nvidia", "amd", "intel", "(r)", "(tm)", "cpu", "processor", "@",
            "laptop", "with"}
    words = []
    for w in raw.split():
        low = w.lower().replace("(r)", "").replace("(tm)", "")
        if not low or low in drop or low.endswith("ghz"):
            continue
        if low in fix:
            words.append(fix[low])
        elif any(ch.isdigit() for ch in low):
            up = low.upper()
            words.append(up[0].lower() + up[1:] if low[:2] in
                         ("i3", "i5", "i7", "i9") else up)
        else:
            words.append(low.capitalize())
    while words and words[-1] in ("GPU", "Graphics"):
        words.pop()  # "... Laptop GPU" -> model name only
    text = " ".join(words) or raw
    return text if len(text) <= 24 else text[:23].rstrip() + "…"


# =============================================================== Card status
class CardStatus:
    """Status word of a dashboard card (shared by every UI).

    Limits are Lmonitor's own choices (see SessionAnalyzer / DiagAnalyzer):
    hot = GPU 80 / CPU 90 C, warm = 10 C below, high load = 90 %,
    RAM warm >= 80 %, disk low < 20 % free, almost full < 10 % free.
    Missing data is "none" - never a guess.
    """

    @staticmethod
    def heat(use, temp, hot):
        if use is None and temp is None:
            return "none"
        if temp is not None and temp >= hot:
            return "hot"
        if use is not None and use >= 90:
            return "high"
        if temp is not None and temp >= hot - 10:
            return "warm"
        return "ok"

    @staticmethod
    def ram(use):
        return "none" if use is None else "high" if use >= 90 else \
            "warm" if use >= 80 else "ok"

    @staticmethod
    def disk(free_pct):
        return "full" if free_pct < DiagAnalyzer.CRIT_FREE_PCT else \
            "low" if free_pct < DiagAnalyzer.LOW_FREE_PCT else "ok"


# =============================================================== Overlay data
class CalmNumbers:
    """Numbers that follow the game at once and can still be read (1.40.0). Every reading (10 a second)
    counts. A number that stood for EVERY s changes with the next real difference: BIG away at once, MOVE
    away when two readings in a row say so (one hitch made 72 -> 69 -> 72 within 0.2 s: seen in a real
    game, not readable) - and the numbers next to it with it, so they belong together. After that it stands
    for EVERY s again (QUICK when the next difference is BIG too: the first reading after a drop still
    holds old frames). Smaller differences are averaged and shown every EVERY s. A number that comes or
    goes ("N/A") is shown at once."""
    EVERY, QUICK = 0.5, 0.2         # s
    MOVE, BIG = 0.03, 0.15          # part of the number on screen

    def __init__(self, steps):
        self.steps = steps              # key -> the smallest difference worth showing
        self.shown, self._sum, self._far = {}, {}, {}
        self._t = self._turn = 0.0      # the last change; the start of the readings that are averaged now

    def read(self, vals, now, newest=()):
        """vals: {key: number or None} -> the ones to show. newest: keys that are averages already."""
        moved = big = False
        for k, v in vals.items():
            old = self.shown.get(k)
            if v is None or old is None:
                self.shown[k] = v
                self._sum[k], self._far[k] = [] if v is None else [v], 0
                continue
            self._sum.setdefault(k, []).append(v)
            far = max(self.MOVE * abs(old), min(self.steps.get(k, 1.0), self.MOVE * 2 * abs(old)))
            way = 0 if abs(v - old) <= far else 1 if v > old else -1
            if way and abs(v - old) > self.BIG * abs(old):
                big = True
            elif way and way == self._far.get(k):
                moved = True
            self._far[k] = way
        stood = now - self._t
        moved = (moved or big) and not 0 <= stood < (self.QUICK if big else self.EVERY) - 0.02
        due = not 0 <= stood < self.EVERY - 0.02 and not 0 <= now - self._turn < self.EVERY - 0.02
        if moved or due:
            changed = False
            for k, xs in self._sum.items():
                old = self.shown.get(k)
                if not xs or old is None:
                    continue
                v = xs[-1] if moved or k in newest else sum(xs) / len(xs)
                if moved or abs(v - old) >= min(self.steps.get(k, 1.0), 0.05 * abs(old)):
                    changed = changed or v != old
                    self.shown[k] = v
                self._sum[k] = []
            self._turn = now
            if changed:
                self._t = now           # else: ready for the next real change, whenever it comes
        return {k: self.shown.get(k) for k in vals}


class OverlayModel:
    """What the overlay bar shows: text + color per item, no drawing.

    Both the Tk bar and the Qt bar use this. ``color`` is a Thresholds color,
    or None for "normal" (the UI then uses the user's value color).
    """

    def __init__(self, settings, cpu, gpu, memory, fps):
        self.settings = settings
        self.cpu, self.gpu, self.memory, self.fps = cpu, gpu, memory, fps
        self.network = NetworkReader()      # its own counters
        self.fan_source = None              # Backend.fan_list: [(name, rpm or None)]

    @staticmethod
    def fan_label(name):
        """'CPU Fan' -> 'CPU', 'Fan #2' -> '#2', 'GPU fan 2' -> 'GPU 2': short, still telling."""
        n = re.sub(r"(?i)\bfans?\b", "", str(name)).strip(" :-_")
        return re.sub(r"\s+", " ", n) or str(name)

    def fans_text(self):
        """The bar's fan item: every fan with its speed ('CPU 2400 · GPU 2700 rpm'); a fan whose
        sensor gave no value now shows '--'; no fans reported: 'N/A'."""
        fans = self.fan_source() if self.fan_source else []
        if not fans:
            return "N/A"
        parts = ["%s %s" % (self.fan_label(n), "--" if r is None else "%d" % round(r)) for n, r in fans]
        return " · ".join(parts) + " rpm"

    # 1.31.2: the Card design shows a fixed set (no choosing): FPS + frame time + its line, CPU / GPU
    # temperature and load, RAM used. These are read whatever the bar's own choice is.
    CARD_KEYS = ("fps", "ft", "graph", "c_temp", "c_use", "g_temp", "g_use", "r_use", "r_amt")
    CARD_SHOW = dict.fromkeys(Metrics.KEYS, False)
    CARD_SHOW.update(dict.fromkeys(CARD_KEYS, True))

    @property
    def show(self):
        """What is read: the user's items for the bar; the fixed set for the card."""
        return self.CARD_SHOW if self.settings.get("ov_design") == "card" else self.settings.show

    def need(self):
        """group name -> is any item of it switched on"""
        show = self.show
        return {g: any(show.get(k) for k, _, _ in items)
                for g, items in Metrics.GROUPS}

    _calm = None
    CALM = {"fps": 1.0, "avg": 1.0, "low": 1.0, "ft": 0.0}      # frames a second worth a new number
    _calm_of = None
    FAST = 0.5      # s; 1.30.1: the graphics card / network readings while a game draws (see system)
    CPU_FAST = 1.0  # s; 1.31.0: the CPU sensors while a game draws and the bar shows them

    def system(self, need=None, fast=False):
        """GPU / CPU / RAM / NET items -> {key: (text, color|None)}.
        fast (a game draws, the bar shows it): the NVIDIA card and the network are read every FAST s
        instead of every second, so the bar is never more than about half a second behind."""
        show = self.show
        need = self.need() if need is None else need
        out = {}
        if fast:
            try:
                if need.get("GPU") and self.gpu.available and not self.gpu._lhm:   # NVML only: cheap
                    self.gpu._reader().poke(self.FAST)
                if need.get("NET"):
                    self.network._bg.poke(self.FAST)
                # 1.31.0: the CPU sensors stayed at the game pace (every 2 s): a CPU temperature,
                # power or clock in the bar could be 2 s old. While the bar shows one of them they
                # are read every CPU_FAST s (one visit of the CPU cores per second, as outside a game).
                if (need.get("CPU") and getattr(self.cpu, "available", False)
                        and any(show.get(k) for k in ("c_temp", "c_pow", "c_clk"))):
                    self.cpu._bg.poke(self.CPU_FAST)
            except Exception:
                Logger.error("overlay fast readings")
        if need.get("GPU"):
            use, temp, pw, clk, mem = self.gpu.read(show)
            out["g_use"] = (f"{use:.0f}%" if use is not None else "--", Thresholds.use(use))
            out["g_temp"] = (f"{temp:.0f}°C" if temp is not None else "--", Thresholds.temp(temp, "gpu"))
            if show.get("g_hot"):
                hot = self.gpu.hot()
                out["g_hot"] = (f"{hot:.0f}°C" if hot is not None else "--", Thresholds.temp(hot, "hot"))
            out["g_pow"] = (f"{pw:.0f}W" if pw is not None else "--", None)
            out["g_clk"] = (f"{clk:.0f}MHz" if clk is not None else "--", None)
            if mem is not None:
                out["g_mem"] = (f"{mem[0]:.1f}/{mem[1]:.0f}GB",
                                Thresholds.use(mem[0] / mem[1] * 100))
            else:
                out["g_mem"] = ("--", None)
        if need.get("CPU"):
            if show["c_use"]:
                v = self.cpu.usage()
                out["c_use"] = (f"{v:.0f}%", Thresholds.use(v))
            if show["c_temp"] or show["c_pow"] or show["c_clk"]:
                t, p, c, approx = self.cpu.read(show["c_temp"], show["c_pow"],
                                                show["c_clk"])
                out["c_temp"] = (f"{t:.0f}°C" if t is not None else "--", Thresholds.temp(t))
                out["c_pow"] = (f"{p:.0f}W" if p is not None else "--", None)
                out["c_clk"] = ((f"{'~' if approx else ''}{c:.0f}MHz"
                                 if c is not None else "--"), None)
        if need.get("RAM"):
            if show["r_use"] or show["r_amt"]:
                vm = self.memory.ram()
                out["r_use"] = (f"{vm.percent:.0f}%", Thresholds.use(vm.percent))
                out["r_amt"] = (f"{vm.used / 1024**3:.1f}/{vm.total / 1024**3:.0f}GB", None)
            if show["r_swap"]:
                sw = self.memory.swap()
                if sw.total:
                    out["r_swap"] = (f"Swap {sw.percent:.0f}% {sw.used / 1024**3:.1f}GB",
                                     Thresholds.use(sw.percent))
                else:
                    out["r_swap"] = ("Swap off", None)
        if need.get("FAN"):
            try:
                out["fans"] = (self.fans_text(), None)
            except Exception:
                Logger.error("overlay fans")
                out["fans"] = ("--", None)
        if need.get("NET"):
            self.network.read()
            down, up = self.network.total()
            unit = self.settings["net_unit"]
            out["n_down"] = ("↓ " + fmt_net(down, unit), None)
            out["n_up"] = ("↑ " + fmt_net(up, unit), None)
        return out

    CARD_GRAPH_SECS = 2.0   # s of frames in the Card's frame-time graph (1.31.5: a fixed time scale)

    shown_frames = None             # (time.monotonic(), FPS, frame time in ms) of the newest reading

    def frames(self, want_graph, graph_secs=None):
        """FPS items -> ({key: (text, color|None)}, graph list | None).
        graph is None when there is nothing to draw. graph_secs: see FpsMonitor.snapshot; the
        items then also hold "__graph_gap" (s)."""
        data = self.fps.snapshot(want_graph, graph_secs + 0.3) if graph_secs else self.fps.snapshot(want_graph)
        if data is None:
            self._calm, self.shown_frames = None, None
            return ({"fps": ("N/A", None), "avg": ("Avg N/A", None),
                     "low": ("1%Low N/A", None), "ft": ("-- ms", None)}, None)
        fps, avg, low, ft, graph = data
        pid = getattr(self.fps, "_target", None)
        if self._calm is None or pid != self._calm_of:      # another program: its numbers at once
            self._calm, self._calm_of = CalmNumbers(self.CALM), pid
        # "ft" is the same FPS without a smallest step (the frame time stood still while the FPS moved by
        # less than 1: at 30 FPS more than a millisecond, at 1 FPS for ever)
        c = self._calm.read({"fps": fps, "ft": fps, "avg": avg, "low": low}, time.monotonic(), newest=("avg", "low"))
        fps, avg, low = c["fps"], c["avg"], c["low"]
        ft = 1000.0 / c["ft"] if c["ft"] else ft
        self.shown_frames = (time.monotonic(), fps, ft)     # the graph overlays show the same two numbers
        items = {"fps": (f"{fps:.0f}", None), "avg": (f"Avg {avg:.0f}", None),
                 "low": (f"1%Low {low:.0f}" if low else "1%Low --", None),
                 "ft": (f"{ft:.1f}ms" if ft else "-- ms", None)}
        if graph_secs and graph is not None:
            items["__graph_gap"] = getattr(self.fps, "graph_gap", 0.0)
            items["__graph_ms"] = getattr(self.fps, "graph_ms", 0.0)
        return items, graph

