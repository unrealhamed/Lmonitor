"""The key that turns the overlay on and off (1.42.0: any key the user wants; F9 is the default), and the one that leaves the
player's own mark on a session's graph (1.43.0: Ctrl+Shift+M).

A key is kept as plain text in settings.json ("F9", "Ctrl+O", "Mouse 4"). Keys are read with GetAsyncKeyState (WinApi.key_down),
the same way while it is picked and while a game is open: what can be picked also works. Nothing is registered or hooked."""
import ctypes

from lmonitor.engine.base import Logger

MODS = (("Ctrl", 0x11), ("Alt", 0x12), ("Shift", 0x10))
_MOD_FLAG = {"Alt": 1, "Ctrl": 2, "Shift": 4}


def _names():
    n = {"F%d" % i: 0x6F + i for i in range(1, 25)}
    n.update({chr(c): c for c in range(0x41, 0x5B)})
    n.update({chr(c): c for c in range(0x30, 0x3A)})
    n.update({"Num %d" % i: 0x60 + i for i in range(10)})
    n.update({"Num *": 0x6A, "Num +": 0x6B, "Num -": 0x6D, "Num .": 0x6E, "Num /": 0x6F, "Num Lock": 0x90,
              "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23, "Page Up": 0x21, "Page Down": 0x22,
              "Pause": 0x13, "Scroll Lock": 0x91, "Caps Lock": 0x14, "Print Screen": 0x2C, "Tab": 0x09, "Space": 0x20,
              "Enter": 0x0D, "Backspace": 0x08, "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
              ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF, "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
              "Mouse 4": 0x05, "Mouse 5": 0x06, "Volume Mute": 0xAD, "Volume Down": 0xAE, "Volume Up": 0xAF,
              "Next Track": 0xB0, "Previous Track": 0xB1, "Play / Pause": 0xB3})
    return n


class Hotkey:
    DEFAULT = "F9"
    VK = _names()
    NAME = {v: k for k, v in VK.items()}
    ESC = 0x1B
    # Windows' own and Lmonitor's own keys: never taken
    TAKEN = {"Alt+Tab": "windows", "Alt+F4": "windows", "Alt+Space": "windows", "Ctrl+Alt+Delete": "windows",
             "Alt+Left": "lmonitor", "Alt+Right": "lmonitor", "Ctrl+K": "lmonitor"}
    # Lmonitor's own keys that came later (Main.qml): never refused as an overlay key somebody already has, only not used for the look
    APP = {"Ctrl+F", "Ctrl+0", "Ctrl+-", "Ctrl+=", "Ctrl+Num 0", "Ctrl+Num +", "Ctrl+Num -", "Ctrl+Shift+=", "F11"}
    # keys well-known programs use in games, as they come out of the box
    KNOWN = {"F12": "Steam", "Shift+Tab": "Steam", "Alt+Z": "NVIDIA / AMD", "Alt+R": "NVIDIA / AMD", "Alt+F1": "NVIDIA", "Alt+F9": "NVIDIA", "Alt+F10": "NVIDIA"}
    PLAY = {"Tab", "Space", "Enter", "Left", "Up", "Right", "Down", "Caps Lock", "Backspace"}      # and every letter, digit and sign
    CALM = {"Pause", "Scroll Lock", "Insert", "Home", "End", "Page Up", "Page Down", "Mouse 4", "Mouse 5", "Num Lock", "Print Screen", "Delete"}

    @classmethod
    def parse(cls, text):
        """"Ctrl+F9" -> (("Ctrl",), 0x78), or None when it is no key."""
        if not isinstance(text, str) or not text or len(text) > 40:
            return None
        mods, rest = [], text
        for _ in MODS:
            for m, _vk in MODS:
                if rest.startswith(m + "+") and m not in mods and len(rest) > len(m) + 1:
                    mods.append(m)
                    rest = rest[len(m) + 1:]
        vk = cls.VK.get(rest)
        return None if vk is None else (tuple(m for m, _ in MODS if m in mods), vk)

    @classmethod
    def text(cls, mods, vk):
        name = cls.NAME.get(vk)
        return "" if name is None else "+".join([m for m, _ in MODS if m in mods] + [name])

    @classmethod
    def clean(cls, text):
        """What settings.json may hold: a usable key in one spelling, else F9."""
        p = cls.parse(text)
        t = cls.text(*p) if p else ""
        return cls.DEFAULT if not t or t in cls.TAKEN else t

    MARK = ("Ctrl+Shift+M", "Ctrl+Shift+J")     # the key for the player's own mark (1.43.0); the second one when M is the overlay's key

    @classmethod
    def clean_mark(cls, text, overlay):
        """The same for the mark's key: never on the overlay's own key, with or without Ctrl beside it (one press would do both)."""
        ov = (cls.parse(overlay) or (None, None))[1]
        p = cls.parse(text)
        t = cls.text(*p) if p else ""
        return t if t and t not in cls.TAKEN and p[1] != ov else next(k for k in cls.MARK if cls.parse(k)[1] != ov)

    @classmethod
    def down(cls, text, key_down):
        """Is it held right now? Other keys held beside it (Shift while running) do not matter."""
        p = cls.parse(text)
        return bool(p) and key_down(p[1]) and all(key_down(vk) for m, vk in MODS if m in p[0])

    @classmethod
    def others(cls, text, key_down):
        """Is what is held right now another program's key (Alt + F9 records with NVIDIA, Alt + F4 closes the game), not this one?"""
        p = cls.parse(text)
        now = cls.text([m for m, vk in MODS if key_down(vk)], p[1]) if p else ""
        return now != cls.text(*p) and (now in cls.KNOWN or now in cls.TAKEN) if p else False

    @classmethod
    def look(cls, text):
        """The key that shows the next look (1.43.0): the overlay's key with Ctrl ("F9" -> "Ctrl+F9"), so it follows when that
        one is changed. A key that has Ctrl already, or a pair that is taken, gets Shift, then Alt. "" = no key is left."""
        p = cls.parse(text)
        for m in ("Ctrl", "Shift", "Alt") if p else ():
            if m in p[0] or m == "Shift" and cls.NAME[p[1]].startswith("Num "):        # Shift turns Num 1 into End
                continue
            t = cls.text(p[0] + (m,), p[1])
            if t not in cls.TAKEN and t not in cls.APP and t not in cls.KNOWN:
                return t
        return ""

    @staticmethod
    def in_use(mods, vk):
        """Has another program registered this very key with Windows? Asked by registering it for an instant."""
        if vk in (0x05, 0x06):          # mouse buttons cannot be registered
            return False
        try:
            u = ctypes.WinDLL("user32", use_last_error=True)
            ident, flags = 0x4C4D, sum(_MOD_FLAG[m] for m in mods) | 0x4000
            if u.RegisterHotKey(None, ident, flags, vk):
                u.UnregisterHotKey(None, ident)
                return False
            return ctypes.get_last_error() == 1409      # ERROR_HOTKEY_ALREADY_REGISTERED
        except Exception:
            Logger.error("hotkey check")
            return False

    @classmethod
    def check(cls, text, in_use=None, other=None, mark=False):
        """other: Lmonitor's other key in games; mark: it is for the player's mark. May this key be used? -> {key, level: "ok" / "warn" / "no", text: [en, fa]}. "warn" = the user decides."""
        p = cls.parse(text)
        t = cls.text(*p) if p else ""
        out = lambda level, en, fa: {"key": t, "level": level, "text": [en, fa]}
        if not t:
            return out("no", "Lmonitor cannot use this key. Press another one.", "Lmonitor نمی‌تواند از این کلید استفاده کند. یکی دیگر را بزن.")
        if cls.TAKEN.get(t) == "windows":
            return out("no", "Windows itself uses this key. Press another one.", "خود ویندوز از این کلید استفاده می‌کند. یکی دیگر را بزن.")
        if t in cls.TAKEN:
            return out("no", "Lmonitor already uses this key for something else. Press another one.",
                       "Lmonitor از این کلید برای کار دیگری استفاده می‌کند. یکی دیگر را بزن.")
        mods, vk = p
        name = cls.NAME[vk]
        if other and vk == (cls.parse(other) or (None, None))[1]:
            return out("no", "Lmonitor already uses \u2066%s\u2069 for something else in games. Press another key." % other,
                       "Lmonitor در بازی از \u2066%s\u2069 برای کار دیگری استفاده می‌کند. یک کلید دیگر بزن." % other)
        if (in_use or cls.in_use)(mods, vk):
            return out("warn", "Another open program uses this key too. One press would do both things.",
                       "یک برنامه‌ی باز دیگر هم از این کلید استفاده می‌کند. با یک بار زدن، هر دو کار انجام می‌شود.")
        if t in cls.KNOWN:
            return out("warn", "%s often uses this key in games. One press could do both things." % cls.KNOWN[t],
                       "%s هم معمولاً در بازی از این کلید استفاده می‌کند. شاید با یک بار زدن، هر دو کار انجام شود." % cls.KNOWN[t])
        if not mods or mods == ("Shift",):
            if len(name) == 1 or name in cls.PLAY or name.startswith("Num ") and name not in cls.CALM:
                return out("warn", "You also press this key while playing. Each time would leave a mark on the graph.",
                           "این کلید را موقع بازی هم می‌زنی. هر بار یک علامت روی نمودار می‌ماند.") if mark else \
                    out("warn", "You also press this key while playing or writing. The overlay would turn on and off each time.",
                        "این کلید را موقع بازی یا نوشتن هم می‌زنی. هر بار اورلی روشن و خاموش می‌شود.")
        return out("ok", "", "")
