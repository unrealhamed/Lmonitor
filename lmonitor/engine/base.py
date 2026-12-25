"""Lmonitor engine - Paths, theme, logging, settings, PowerShell and file helpers: what every other part uses.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from copy import deepcopy


# =============================================================== Paths
class Paths:
    # HERE is the project folder (one level above this package); in a built EXE, _MEIPASS, where
    # the DLLs, PresentMon and the icon lie side by side. From source they are in third_party/ and assets/.
    HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    BIN_DIR = HERE if hasattr(sys, "_MEIPASS") else os.path.join(HERE, "third_party")
    ICON_DIR = HERE if hasattr(sys, "_MEIPASS") else os.path.join(HERE, "assets")
    APPDATA = os.environ.get("APPDATA", HERE)
    CFG_DIR = os.path.join(APPDATA, "Lmonitor")
    OLD_CFG_DIR = os.path.join(APPDATA, "SystemMonitor")  # before the rename
    CFG_FILE = os.path.join(CFG_DIR, "settings.json")
    CFG_BACKUP = os.path.join(CFG_DIR, "settings.bak.json")
    LOG_FILE = os.path.join(CFG_DIR, "error.log")
    LHM_DLL = os.path.join(BIN_DIR, "LibreHardwareMonitorLib.dll")
    PRESENTMON = os.path.join(BIN_DIR, "PresentMon.exe")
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
    RED = "#ff6a5a"
    DARKRED = "#f01030"             # (1.43.0: #b00020 could not be read on the dark overlays)
    GRAY = "#b0b0b0"
    # 1.43.0: a graphics card or processor is drawn in its maker's colour everywhere (user). (dark mode, light mode: NVIDIA's green
    # is too pale on white, on the overlays' dark glass as small text: Intel's blue and AMD's red are too dark there)
    BRANDS = {"nvidia": ("#76B900", "#568700", "#76B900"), "amd": ("#ED1C24", "#D5141B", "#FF5C62"), "intel": ("#0071C5", "#0071C5", "#4AA8EE")}
    # the processor's shade when both parts are of one maker: two lines of one colour could not be told apart
    BRANDS_2 = {"nvidia": ("#B6E45E", "#33520A", "#B6E45E"), "amd": ("#FF8F93", "#8A0C11", "#FFA3A6"), "intel": ("#6DB9F2", "#003E6E", "#9BD0F8")}

    @classmethod
    def brand(cls, cpu, gpu, i):
        """(processor, graphics card) in their makers' colours, "" = not known: the usual data colour. i: 0 dark, 1 light, 2 overlay."""
        c, g = cls.BRANDS.get(cpu), cls.BRANDS.get(gpu)
        return (cls.BRANDS_2[cpu] if c and cpu == gpu else c or ("",) * 3)[i], (g or ("",) * 3)[i]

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
    OVERLAY_GROUPS = {"FPS": "#ffffff", "GPU": "#7ee36a", "CPU": "#5fb0ff", "RAM": "#c49bff", "NET": "#5ac8fa",
                      "FAN": "#3fd0c2"}              # GPU and CPU: when the maker is unknown (BRANDS); none is yellow or orange, that is OVERLAY_OFF's place
    OVERLAY_OFF = "#ffb14a"                          # the one alarm colour: what is off right now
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

    # ---- main window (colors that do not depend on the GPU vendor)
    SUB = "#9a9aa8"
    C_OK = "#3ddc84"                    # "everything fine" dot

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
                return color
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
                 ("low", "1% Low", 9), ("ft", "Frame time", 8),
                 ("graph", "Graph", 0)]),
        ("GPU", [("g_use", "Usage", 5), ("g_temp", "Temperature", 6), ("g_hot", "Hot spot", 6),
                 ("g_pow", "Power", 5), ("g_clk", "Speed", 8),
                 ("g_mem", "VRAM", 11)]),
        ("CPU", [("c_use", "Usage", 5), ("c_temp", "Temperature", 6),
                 ("c_pow", "Power", 5), ("c_clk", "Speed", 8)]),
        ("RAM", [("r_use", "Usage", 5), ("r_amt", "Used", 12),
                 ("r_swap", "RAM reserve", 16)]),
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
    MAX_ITEMS = len(ORDER)       # 1.42.0: every chart can be on (it was 6; more of them make more columns)
    POS = ("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br", "custom")
    SIZES = ("s", "m", "l")
    STYLES = ("clean",)          # 1.41.0: the "gaming" look was removed; every graph overlay is clean
    WINDOWS = (0, 60)                       # time span of a chart: 0 = real time, or 1 minute
    REALTIME_SECONDS = 10                   # real time: the last 10 s, read 4 times a second
    CAPSULE_SECONDS = 6                     # 1.43.0: the graph overlay's small capsules: 10 s in 84 pixels crept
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
def proposals():
    """The design proposals being looked at (docs/PROPOSALS.md), "P7,P8": off for everybody; tools/review sets it."""
    return [x for x in os.environ.get("LMONITOR_PROPS", "").split(",") if x]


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
    TEMPS = {"cpu": ((95, Theme.DARKRED), (85, Theme.RED), (75, Theme.YELLOW)),
             "gpu": ((87, Theme.DARKRED), (80, Theme.RED), (72, Theme.YELLOW)),
             "hot": ((105, Theme.DARKRED), (95, Theme.RED), (85, Theme.YELLOW)),
             "drive": ((75, Theme.DARKRED), (65, Theme.RED), (55, Theme.YELLOW)),
             "board": ((95, Theme.DARKRED), (85, Theme.RED), (70, Theme.YELLOW))}
    TEMP = TEMPS["cpu"]
    # How full or busy (1.43.0; before, 30 % was yellow and 70 % dark red). A graphics card has no limit here: in a game 99 % is
    # what it is for. A processor at 95 % leaves nothing for the game; memory that runs full makes games stutter.
    USES = {"cpu": ((95, Theme.RED), (85, Theme.YELLOW)),
            "mem": ((98, Theme.DARKRED), (93, Theme.RED), (85, Theme.YELLOW))}
    # the overlay's numbers -> their table
    TONES = {"c_temp": TEMPS["cpu"], "g_temp": TEMPS["gpu"], "g_hot": TEMPS["hot"], "c_use": USES["cpu"],
             "g_mem": USES["mem"], "r_use": USES["mem"], "r_amt": USES["mem"]}
    STAY = 2                    # °C / %: a colour goes back only this far under its limit, so it does not flicker around it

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
    def tone(cls, key, text, was=""):
        """The colour of a number on the Custom bar and the Dashboard, from the text that is drawn ("88°C", "7.6/8GB"); "" = white.
        was: its colour until now."""
        table, m = cls.TONES.get(key), re.match(r"~?(\d+(?:\.\d+)?)(?:/(\d+(?:\.\d+)?))?", str(text))
        if not table or not m:
            return ""
        v = float(m.group(1))
        if m.group(2):
            v = 100.0 * v / float(m.group(2)) if float(m.group(2)) else 0.0
        for limit, color in table:
            if v >= limit - (cls.STAY if color == was else 0):
                return color
        return ""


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


def powershell(script, timeout=12, env=None, strict=False):
    """Run a fixed script without a window. -> its text output. strict: a script that failed without an answer raises
    (nothing found and could not look are not the same)."""
    r = subprocess.run([sys32("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", PS_UTF8 + script],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    out = r.stdout.decode("utf-8", "replace").strip()
    if strict and r.returncode and not out:
        raise RuntimeError("PowerShell: " + r.stderr.decode("utf-8", "replace").strip()[:200])
    return out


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
                "ov_preset": "",            # the Overlay page's last picked preset ("" = never picked; 1.41.0)
                "ov_custom": {},            # 1.41.0: the Custom preset's own numbers, kept while another preset is used
                "ov_last": [],              # 1.42.0: what was on ("on", "hud_on") when the overlay was switched off: that comes back
                # 1.31.3: the card's size (% of its small base size) and its background (% opacity)
                "card_size": 100, "card_alpha": 75,
                "ov_side": "",               # 1.43.0: the side a dragged bar holds on to (OverlayHost.side); "" = not known
                "bar_open": False,          # 1.43.0: the Simple bar always open (it opens by itself when something is off)
                "text": 11, "graph": 100, "alpha": 60, "on": True,
                "look": "dark", "bg": "black",
                "palette": "auto", "net_unit": "bytes",
                "ui_mode": "light", "ui_accent": "blue",
                "overlay_key": "F9",        # 1.42.0: the key that turns the overlay on and off (engine/hotkey.py)
                "mark_key": "Ctrl+Shift+M",         # 1.43.0: the key that marks a moment on the graph of the running game's session
                "language": "en",
                "font": "Consolas", "weight": "bold", "label_weight": "bold",
                "value_color": "white",
                # graph overlay (HUD) - see class Hud
                "hud_on": False, "hud_items": ["fps", "ft", "g_temp", "c_temp"],
                "hud_pos": "tr", "hud_x": None, "hud_y": None, "hud_monitor": "primary",
                "hud_size": "m",
                "hud_theme": "neon", "hud_alpha": 65, "hud_window": 0,
                "hud_motion": "smooth",
                # anti-cheat safe mode: auto / always / off (see class SafeMode)
                "safe_mode": "auto",
                # window look
                "ui_scale": 100,
                # the newest version whose "What's new" was shown (see class WhatsNew)
                "seen_version": "",
                "scan_ver": "",                    # 1.41.0: the version the PC check's full scan last ran on (auto scan)
                # the welcome and the guided tour (components/Tour.qml, 1.42.0): "pending" only on a new
                # install (Settings.__init__), so people who update never see them
                "onboard": "done",
                "err_offer": True,      # 1.41.0: offer to report a new error (never sent by itself)
                "cool_remind": False, "cool_reminded": 0,     # 1.41.1: remind of a cooling test every 3 months (when it last did)
                "err_seen": -1,         # error.log's size when last looked at (-1: not yet; old errors are not offered)
                # warnings next to the clock (see class Alerts); every game keeps its own
                # overlay settings (see Settings.begin_game)
                "alerts_on": True, "profiles_on": True, "game_profiles": {},
                # 1.40.0: kinds of warnings switched off (Alerts.GROUPS) and the "very hot" temperatures
                "alerts_off": [], "alert_cpu": 90, "alert_gpu": 85, "alert_v": 2,     # alert_v 2: the limits of 1.43.0
                # "Start with Windows" as the user chose it (None = not known yet). Windows'
                # task can get lost (an uninstall removes it); Lmonitor makes it again.
                "autostart_on": None,
                # your own names for programs in Sessions / Home: {"fortniteclient-win64-shipping.exe": "Fortnite"}
                "game_names": {},
                "game_titles": {},                 # 1.41.1: exe -> the game's own name, read from its file (Sessions)
                # Home page: "yourpc" (the drawing of this PC) or "classic" (the 1.22 cards);
                # motion (1.41.0: two choices): "full", or "saver" (1.40.4: 30 steps a second - about half
                # the processor; 1.42.0: and no air specks / heat dashes on the Home map). The old "auto" -> "full", "reduced" -> "saver".
                "home_style": "yourpc", "motion": "full",
                # Graphs page (1.40.0): the lines on the combined chart (keys of graph_series;
                # "fan:<name>" for a fan), the ones hidden for now, and the time range in seconds
                "graph_lines": ["c_temp", "g_temp"], "graph_off": [], "graph_secs": 0,
                # Settings > Lite mode for older PCs (1.41.0; was "Reduce transparency", same key): opaque
                # panels, no ambient motion (fans, air), 30 steps a second
                "ui_solid": False,
                # launch intro: "full" every time, "short" (the full one once after an update or
                # the first start, then about one second), "off"; the version that played it in full
                "intro": "short", "intro_version": "",
                # a mandatory update that was verified (its signed manifest, lmonitor/updater.py) and
                # how often its install was started - kept so it still applies offline
                "mandatory_manifest": None, "mandatory_tries": None,
                "order": Metrics.default_order(),
                # 1.42.0: a new install starts with the Simple bar (it was every number)
                "show": {k: k in ("fps", "g_use", "c_use", "r_use") for k in Metrics.KEYS}}

    # one graph overlay since 1.42.0; the second one ("hud2_") went into it (_merge_graph2)
    HUD_PREFIXES = ("hud_",)
    OLD_HUD2 = "hud2_"
    EXTRA_KEYS = ("safe_mode", "ui_scale", "ui_mode", "seen_version", "scan_ver", "alerts_on", "profiles_on",
                  "game_profiles", "autostart_on", "game_names", "game_titles", "home_style", "motion", "intro", "intro_version",
                  "mandatory_manifest", "mandatory_tries", "graph_lines", "graph_off", "graph_secs", "ui_solid",
                  "alerts_off", "alert_cpu", "alert_gpu", "alert_v", "ov_preset", "ov_custom", "ov_last", "onboard",
                  "err_offer", "err_seen", "cool_remind", "cool_reminded", "overlay_key", "mark_key")
    # what a game's own settings may hold: how the overlays look and what they show
    PROFILE_KEYS = ("on", "pos", "x", "y", "ov_side", "monitor", "layout", "ov_design", "card_size", "card_alpha", "bar_open", "text", "graph", "alpha",
                    "show", "order")
    MAX_PROFILES = 50
    _save_lock = threading.Lock()
    game = ""               # the game whose own settings are in use (see begin_game)
    base = {}               # the normal settings, kept aside while a game's are in use

    def __init__(self):
        Paths.migrate()
        self.existed = os.path.exists(Paths.CFG_FILE)    # False on a new install
        self.data = self._load()
        if not self.existed:
            self.data["onboard"] = "pending"            # a new install: the welcome card and the guided tour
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
            keys = list(set(keys) | {"pos", "x", "y", "monitor", "ov_side"})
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
            for k in ("pos", "x", "y", "ov_side", "layout", "ov_design", "card_size", "card_alpha", "bar_open", "text", "graph", "alpha", "on",
                      "look", "bg", "monitor", "refresh",
                      "palette", "net_unit",
                      "font", "weight",
                      "label_weight", "value_color", "language", "hud_on", "hud_items",
                      "hud_pos", "hud_x", "hud_y", "hud_monitor", "hud_size",
                      "hud_theme", "hud_alpha", "hud_window", "hud_motion"):
                if k in raw:
                    cfg[k] = raw[k]
            for k in self.EXTRA_KEYS:
                if k in raw:
                    cfg[k] = raw[k]
            if raw and raw.get("alert_v") != 2:     # 1.43.0: 96 / 88 °C came too late; a limit the user chose stays
                for k, old in (("alert_cpu", 96), ("alert_gpu", 88)):
                    if cfg[k] == old:
                        cfg[k] = self.DEFAULTS[k]
                cfg["alert_v"] = 2
            if raw:                                 # a number an older file does not know was shown
                cfg["show"] = {k: True for k in Metrics.KEYS}
            for k in raw:                           # the second graph overlay of 1.41 and older: _clean puts it into the first
                if k.startswith(self.OLD_HUD2):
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
        if cfg.get("onboard") not in ("pending", "done"):
            cfg["onboard"] = "done"
        cfg["cool_remind"] = cfg.get("cool_remind") is True
        if not isinstance(cfg.get("cool_reminded"), (int, float)) or isinstance(cfg["cool_reminded"], bool) or cfg["cool_reminded"] < 0:
            cfg["cool_reminded"] = 0
        if not isinstance(cfg.get("err_offer"), bool):
            cfg["err_offer"] = True
        if not isinstance(cfg.get("err_seen"), int) or isinstance(cfg.get("err_seen"), bool) or cfg["err_seen"] < -1:
            cfg["err_seen"] = -1
        if cfg.get("ov_preset") == "full":               # 1.42.0: "Full" is gone: the same numbers are now an own pick
            cfg["ov_preset"], cfg["ov_custom"] = "custom", {}
        if cfg.get("ov_preset") not in ("",) + OverlayPresets.KEYS:
            cfg["ov_preset"] = ""
        last = cfg.get("ov_last")
        cfg["ov_last"] = [k for k in ("on", "hud_on") if k in last] if isinstance(last, list) else []
        cfg.pop("f9_on", None)                           # 1.42.0: F9 always turns the overlay on and off
        oc = cfg.get("ov_custom")
        cfg["ov_custom"] = {k: bool(oc[k]) for k in Metrics.KEYS if k in oc} if isinstance(oc, dict) else {}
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
        cfg["alpha"] = cls._num(cfg["alpha"], 0, 100, 60, 5)          # 1.43.0: down to 0 (it was 40)
        cfg["card_size"] = cls._num(cfg["card_size"], 80, 160, 100, 5)
        cfg["card_alpha"] = cls._num(cfg["card_alpha"], 0, 100, 75, 5)
        cfg["bar_open"] = cfg.get("bar_open") is True
        if cfg.get("ov_side") not in ("left", "center", "right"):
            cfg["ov_side"] = ""
        if cfg["font"] == "Cascadia Mono":               # the first builds of 1.43.0; the bar has its own font again
            cfg["font"] = "Consolas"
        cfg["on"] = bool(cfg["on"])
        # settings of older versions that nothing reads any more (1.42.0: games are always recorded, the overlay is on or off)
        for k in ("sessions_on", "driver_asked", "show_mode", "hotkey_secs", "hud_style", "hud_mode",
                  "hud_layout"):              # the charts stand in one column (1.43.0); place and size stay
            cfg.pop(k, None)
        from lmonitor.engine.hotkey import Hotkey       # a later part: imported when used
        cfg["overlay_key"] = Hotkey.clean(cfg.get("overlay_key"))
        cfg["mark_key"] = Hotkey.clean_mark(cfg.get("mark_key"), cfg["overlay_key"])
        if cfg.get("home_style") not in ("yourpc", "classic"):
            cfg["home_style"] = "yourpc"
        for k, most in (("graph_lines", 8), ("graph_off", 8)):
            v = cfg.get(k)
            v = [x for x in v if isinstance(x, str) and 0 < len(x) <= 80] if isinstance(v, list) else []
            # 1.42.0: the network has its own page: its two lines leave the chart
            cfg[k] = [x for x in dict.fromkeys(v) if x not in ("net_down", "net_up")][:most]
        if not cfg["graph_lines"]:
            cfg["graph_lines"] = ["c_temp", "g_temp"]
        # 1.40.0: real time and one minute only; a saved 5 / 10 minutes becomes the minute
        if cfg.get("graph_secs") not in (0, 60):
            cfg["graph_secs"] = 60 if cfg.get("graph_secs") in (300, 600) else 0
        ao = cfg.get("alerts_off")
        from lmonitor.engine.sessions import Alerts  # a later part: imported when used
        cfg["alerts_off"] = sorted({g for g in ao if g in Alerts.GROUPS}) if isinstance(ao, list) else []
        for k, lo, hi, dv in (("alert_cpu", 80, 100, 90), ("alert_gpu", 75, 95, 85)):
            v = cfg.get(k)
            cfg[k] = int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else dv
        cfg["ui_solid"] = cfg.get("ui_solid") is True
        if cfg.get("motion") not in ("full", "saver"):           # 1.41.0: two choices
            cfg["motion"] = "saver" if cfg.get("motion") == "reduced" else "full"
        cfg.pop("view3d", None)              # the 3D view was removed in 1.28.0
        if not isinstance(cfg.get("mandatory_manifest"), dict):
            cfg["mandatory_manifest"] = None
        if not isinstance(cfg.get("mandatory_tries"), dict):
            cfg["mandatory_tries"] = None
        if cfg.get("intro") not in ("full", "short", "off"):
            cfg["intro"] = "short"
        if not isinstance(cfg.get("intro_version"), str):
            cfg["intro_version"] = ""
        cls._merge_graph2(cfg)
        # ---- the graph overlay
        for P in cls.HUD_PREFIXES:
            cfg[P + "on"] = bool(cfg[P + "on"])
            cfg[P + "items"] = Hud.clean_items(cfg[P + "items"])
            for key, allowed, default in ((P + "pos", Hud.POS, "tr"), (P + "size", Hud.SIZES, "m"),
                                          (P + "theme", [t[0] for t in Hud.THEMES], "neon"),
                                          (P + "window", Hud.WINDOWS, 0),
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
        if not isinstance(cfg.get("scan_ver"), str) or len(cfg["scan_ver"]) > 20:
            cfg["scan_ver"] = ""
        titles = cfg.get("game_titles") if isinstance(cfg.get("game_titles"), dict) else {}
        # 1.42.0: only up to the first NUL (a title read too far: "FurMark(GUI)\0\0..."); and a script's window that was taken for
        # a game called "Python" goes, with the overlay settings it got as one
        titles = {str(k)[:120].lower(): " ".join(str(v).split("\x00")[0].split())[:60] for k, v in list(titles.items())[-300:]}
        scripts = {k for k, v in titles.items() if v.lower() == "python" and not k.startswith("python")}
        cfg["game_titles"] = {k: v for k, v in titles.items() if v and k not in scripts}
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
                                if isinstance(p, dict) and str(g).lower() not in scripts}
        return cfg

    @classmethod
    def _merge_graph2(cls, cfg):
        """1.41 and older had two graph overlays. What was on screen stays: with both on, the second one's charts follow
        the first one's (none twice); with only the second one on, it becomes the one there is. The same for every game."""
        P2, profs = cls.OLD_HUD2, cfg.get("game_profiles")
        games = [p for p in profs.values() if isinstance(p, dict)] if isinstance(profs, dict) else []
        if not any(k.startswith(P2) for d in [cfg] + games for k in d):
            return
        one = {k: deepcopy(cfg[k]) for k in cfg if k.startswith("hud_")}
        two = {k: deepcopy(cfg[k]) for k in cfg if k.startswith(P2)}

        def merge(a, b):                                # the settings of the one graph overlay
            if not b.get(P2 + "on"):
                return {}
            if not a.get("hud_on"):
                return dict({"hud_" + k[len(P2):]: v for k, v in b.items()}, hud_on=True)
            la, lb = (x if isinstance(x, list) else [] for x in (a.get("hud_items"), b.get(P2 + "items")))
            return {"hud_items": la + [k for k in lb if k not in la]}

        def drop(d):
            for k in [k for k in d if k.startswith(P2)]:
                del d[k]
        for p in games:
            if any(k.startswith(P2) for k in p) or (two.get(P2 + "on") and any(k.startswith("hud_") for k in p)):
                new = merge(dict(one, **p), dict(two, **p))
                if not new and two.get(P2 + "on"):      # this game had the second one off
                    new = {k: deepcopy(p.get(k, one[k])) for k in ("hud_on", "hud_items") if k in one}
                p.update({k: v for k, v in new.items() if k in cls.DEFAULTS})
            drop(p)
        cfg.update({k: v for k, v in merge(one, two).items() if k in cls.DEFAULTS})
        drop(cfg)

    _to_save = None

    def save(self, wait=True):
        """wait=False: the file is written by a thread of its own (a slow drive or a virus scanner must not hold the window)."""
        try:
            out = self.data
            if self.game:               # a game's own settings are in use: save the normal ones
                out = dict(self.data)
                out.update(self.base)
            self._to_save = json.dumps(out)
        except Exception:
            Logger.error("settings save")
            return
        if wait:
            self._write()
        else:
            threading.Thread(target=self._write, name="settings save", daemon=True).start()

    def _write(self):
        try:
            os.makedirs(Paths.CFG_DIR, exist_ok=True)
            with self._save_lock:           # (always the newest text, whichever thread comes last)
                write_file(Paths.CFG_FILE, self._to_save)
        except Exception:
            Logger.error("settings save")

    # the overlay settings that "Put the overlay settings back" does not touch: shown or not
    OVERLAY_STAY = ("on", "hud_on", "ov_last", "ov_design", "ov_preset")

    def reset_overlay(self):
        """The overlays' look, place and numbers back to the start. Everything else stays -> the changed keys.
        1.42.0: the look that is picked (Simple / Custom / Dashboard / Graph) stays the picked one."""
        keys = [k for k in self.profile_keys() + ("look", "bg", "palette", "font", "weight", "label_weight", "value_color", "ov_custom")
                if k not in self.OVERLAY_STAY]
        for k in keys:
            self.data[k] = deepcopy(self.DEFAULTS[k])
        return keys

    def reset(self):
        seen, onboard = self.data.get("seen_version", ""), self.data.get("onboard", "done")
        self.game, self.base = "", {}
        self.data.clear()
        self.data.update(deepcopy(self.DEFAULTS))
        self.data["seen_version"] = seen          # "Reset" must not show What's new again
        self.data["onboard"] = onboard            # ... nor the welcome


# =============================================================== OverlayPresets
class OverlayPresets:
    """The four looks of the Overlay page (1.42.0; before: presets, with "Full" as a fifth).

    minimal (Simple): the bar with four fixed numbers; custom: the bar with the numbers the user picks; card (Dashboard):
    the small box; graph: the graph overlay. Two windows stand behind them: the game bar ("on", as a bar or as the
    dashboard: "ov_design") and the graph overlay ("hud_on"). So the bar and the dashboard are never on together, the
    graph overlay can be on beside either of them. ov_preset is the look whose settings the page shows."""
    KEYS = ("minimal", "custom", "card", "graph")
    PARTS = ("bar", "dash", "graph")            # the switches of the sidebar
    SIMPLE = ("fps", "g_use", "c_use", "r_use")

    @staticmethod
    def is_on(s):
        return bool(s.get("on")) or bool(s.get("hud_on"))

    @classmethod
    def simple_show(cls):
        return {m: m in cls.SIMPLE for m in Metrics.KEYS}

    @classmethod
    def _bar_look(cls, s):
        """Which bar it is: the Simple one shows its four numbers, everything else is the user's own pick."""
        if s.get("ov_preset") == "custom":
            return "custom"
        show = s.get("show") or {}
        return "minimal" if {m: bool(show.get(m)) for m in Metrics.KEYS} == cls.simple_show() else "custom"

    @classmethod
    def current(cls, s):
        """The look the page shows: the picked one while it is on, or else the one that is on."""
        kept, card = s.get("ov_preset"), s.get("ov_design") == "card"
        if kept == "graph" and (s.get("hud_on") or not s.get("on")):
            return "graph"
        if s.get("on") or not s.get("hud_on"):
            return "card" if card else cls._bar_look(s)
        return "graph"

    @classmethod
    def parts(cls, s):
        """{"bar", "dash", "graph"}: which overlays are on now."""
        card = s.get("ov_design") == "card"
        return {"bar": bool(s.get("on")) and not card, "dash": bool(s.get("on")) and card, "graph": bool(s.get("hud_on"))}

    @classmethod
    def values(cls, key, s):
        """The settings picking a look writes; the overlay stays on or off as it is. None: not a look."""
        if key not in cls.KEYS:
            return None
        on, cur, out = cls.is_on(s), cls.current(s), {"ov_preset": key}
        if key == "graph":
            if not s.get("hud_on"):
                out.update(hud_on=on, on=False)
                if not on:
                    out["ov_last"] = ["hud_on"]
            return out
        out["ov_design"] = "card" if key == "card" else "bar"
        if not s.get("on"):
            out.update(on=on, hud_on=False)
            if not on:
                out["ov_last"] = ["on"]
        # the own pick of numbers is kept while another look is used, and comes back
        was_custom = cur == "custom" or cur in ("card", "graph") and cls._bar_look(s) == "custom"
        if key != "custom" and was_custom:
            out["ov_custom"] = dict(s["show"])
        if key == "minimal":
            out["show"] = cls.simple_show()
        elif key == "custom" and cur != "custom" and s.get("ov_custom"):
            out["show"] = dict(s["show"], **s["ov_custom"])
        return out

    @classmethod
    def after(cls, s):
        """The look the key shows next (Ctrl + the overlay's key, 1.43.0), in the page's order. Every overlay off: the last look
        first comes back. A graph that is on beside another overlay stays: only that other one changes."""
        cur = cls.current(s)
        if not cls.is_on(s):
            return cur
        keys = [k for k in cls.KEYS if not (k == "graph" and s.get("on") and s.get("hud_on"))]
        return keys[(keys.index(cur) + 1) % len(keys)] if cur in keys else keys[0]

    @classmethod
    def switch(cls, s, on):
        """The one switch (the sidebar's, F9, the tray): off = everything off, and what was on is remembered; on = that
        comes back (nothing remembered: the look the page shows)."""
        if on:
            last = [k for k in s.get("ov_last") or [] if k in ("on", "hud_on")]
            return {k: True for k in last or ["hud_on" if cls.current(s) == "graph" else "on"]}
        out = {"ov_preset": cls.current(s), "on": False, "hud_on": False}
        if cls.is_on(s):
            out["ov_last"] = [k for k in ("on", "hud_on") if s.get(k)]
        return out

    @classmethod
    def part(cls, s, key, on):
        """One switch of the sidebar: the settings to write. The bar and the dashboard are one window: only one of them."""
        if key not in cls.PARTS:
            return None
        name = "hud_on" if key == "graph" else "on"
        if on:
            out = {name: True}
            if key == "graph":
                if not s.get("on"):
                    out["ov_preset"] = "graph"
            else:
                out["ov_design"] = "card" if key == "dash" else "bar"
                out["ov_preset"] = "card" if key == "dash" else cls._bar_look(s)
            return out
        if not cls.parts(s)[key]:
            return {}
        other = "on" if name == "hud_on" else "hud_on"
        if not s.get(other):                        # the last one: the overlay is off now, and this one comes back with it
            return dict(cls.switch(s, False))
        return {name: False}


# =============================================================== WinApi
