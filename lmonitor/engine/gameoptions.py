"""Lmonitor engine - the graphics settings of an offline game, read from the game's own settings file (1.42.0).

Only files and registry values the game itself wrote are read: never the game's memory, never changed, never sent anywhere.
There is no list of games: the place is worked out from the program's path and name, and a file counts only when at least two
settings in it are understood. Everything else = None, and the window then shows nothing at all.
No window code lives here."""
import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from lmonitor.engine.base import Logger

try:
    import winreg
except ImportError:                 # not Windows (tests of the parsers)
    winreg = None


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)).lower())


class GameOptions:
    # ---- what is not read
    ONLINE = {"robloxplayerbeta.exe", "cs2.exe", "csgo.exe", "valorant-win64-shipping.exe", "league of legends.exe", "dota2.exe",
              "fortniteclient-win64-shipping.exe", "r5apex.exe", "r5apex_dx12.exe", "cod.exe", "overwatch.exe", "tslgame.exe",
              "rainbowsix.exe", "rainbowsix_be.exe", "rustclient.exe", "escapefromtarkov.exe", "genshinimpact.exe", "wow.exe",
              "destiny2.exe", "rocketleague.exe", "marvel-win64-shipping.exe", "warthunder.exe", "aces.exe", "worldoftanks.exe"}
    ANTICHEAT = ("easyanticheat", "battleye", "anticheat", "vanguard", "eaanticheat", "punkbuster", "faceit")
    EXTS = (".ini", ".cfg", ".xml", ".json", ".scr", ".settings", ".config", ".conf", ".toml", ".opt", ".txt")
    WANT = re.compile(r"setting|config|graphic|video|option|display|pref|system|profile|^user", re.I)
    NOT = re.compile(r"default|template|input|keybind|binding|control|log|reshade|steam|audio|sound|crash|launcher|language|"
                     r"readme|licen|achiev|unins", re.I)
    SKIP_DIRS = re.compile(r"save(?!d$)|cache|log|crash|shader|mod|backup|screenshot|replay|webcache|telemetry", re.I)
    BINARIES = {"bin", "binaries", "win64", "win32", "x64", "x86", "retail", "wingdk", "release", "exec", "bin64", "game"}
    MAX_BYTES = 512 * 1024
    ALIASES = {"witcher3": ("The Witcher 3",)}      # a folder that is named neither after the program nor after the game

    # ---- what is understood: canonical key -> the names games use (compared without spaces, signs and capitals)
    KEYS = {
        "cap": r"(max|limit)?(framerate|frame|fps)(rate)?(limit|cap|max|limiter|limitvalue|target)|maxfps|maxframerate|limitfps|limitframerate",
        "vsync": r"(b?use|enable)?(vsync|verticalsync|vsyncmode)(enabled|mode|state)?",
        "fg": r"(b?enable|b?use)?(dlss|fsr3?|xess|nvidia|amd)?(framegen|framegeneration|frameinterpolation|dlssg|dlss3|dlssfg)(mode|enabled|method|type)?",
        "ups": r"(scaler|upscaler|upscaling|upsampling|superresolution|resolutionscaling|temporalupscaler|upscale)(method|type|mode|technique|technology)?",
        "ups_q": r"(scaler|upscaler|upscaling|superresolution|upscale)(quality|preset|qualitymode)",
        "dlss": r"(b?enable|b?use|nvidia)?dlss(sr)?(mode|quality|enabled|preset|qualitymode|superresolution)?",
        "fsr": r"(b?enable|b?use|amd)?fsr[1-4]?(mode|quality|enabled|preset|qualitymode)?",
        "xess": r"(b?enable|b?use|intel)?xess(mode|quality|enabled|preset|qualitymode)?",
        "rt": r"(b?enable|b?use)?(raytracing|raytracingenabled|rtx|raytracingmode|raytracingquality)",
        "preset": r"(preset|overall|graphics?|global|general)(quality|preset)(level|preset)?|(quality|graphics?)preset|qualitylevel|graphicsqualitylevel",
        "texture": r"(sg)?textures?(quality|detail|resolution|level|qualitylevel)?",
        "shadow": r"(sg)?shadows?(quality|detail|resolution|level|qualitylevel)?",
        "reflect": r"(sg)?reflections?(quality|detail|level)?|ssr(quality)?",
        "light": r"(sg)?(lighting|globalillumination|light)(quality|level|detail)",
        "view": r"(sg)?(viewdistance|drawdistance|leveldistance)(quality|level)?|lod(quality)?",
        "effect": r"(sg)?(effects?|particles?)(quality|detail|level)",
        "foliage": r"(sg)?(foliage|vegetation|grass)(quality|density|detail|level)?",
    }
    KEYS = {k: re.compile("^(?:%s)$" % v) for k, v in KEYS.items()}
    ITEMS = ("rt", "texture", "shadow", "reflect", "light", "view", "effect", "foliage")
    LEVELS = {"off": "off", "none": "off", "disabled": "off", "verylow": "low", "low": "low", "lowest": "low", "medium": "medium",
              "med": "medium", "normal": "medium", "middle": "medium", "high": "high", "veryhigh": "veryhigh", "highest": "veryhigh",
              "ultra": "ultra", "extreme": "ultra", "max": "ultra", "maximum": "ultra", "epic": "epic", "cinematic": "cinematic", "custom": "custom"}
    RANK = ("off", "low", "medium", "high", "veryhigh", "ultra", "epic", "cinematic")
    UPQ = {"dlaa": "native", "nativeaa": "native", "native": "native", "ultraquality": "uquality", "quality": "quality", "balanced": "balanced",
           "performance": "performance", "ultraperformance": "uperformance", "auto": "auto"}
    TECH = (("dlss", "DLSS"), ("fsr", "FSR"), ("fidelityfx", "FSR"), ("xess", "XeSS"))
    NO = {"off", "0", "false", "none", "disabled", "no", "native", "disable"}
    YES = {"on", "true", "enabled", "yes", "enable"}

    # ---- the words of the window: [en, fa]
    NAMES = {"res": ("Resolution", "رزولوشن"), "ups": ("DLSS / FSR / XeSS", "DLSS / FSR / XeSS"), "fg": ("Frame generation", "ساخت فریم اضافه"),
             "cap": ("FPS lock", "قفل FPS"), "vsync": ("V-Sync", "V-Sync"), "preset": ("Graphics quality", "کیفیت گرافیک"),
             "rt": ("Ray tracing", "Ray tracing"), "texture": ("Textures", "بافت‌ها"), "shadow": ("Shadows", "سایه‌ها"),
             "reflect": ("Reflections", "بازتاب‌ها"), "light": ("Lighting", "نورپردازی"), "view": ("View distance", "فاصله‌ی دید"),
             "effect": ("Effects", "جلوه‌ها"), "foliage": ("Plants and grass", "گیاه و چمن")}
    WORDS = {"off": ("off", "خاموش"), "on": ("on", "روشن"), "low": ("Low", "کم"), "medium": ("Medium", "متوسط"), "high": ("High", "زیاد"),
             "veryhigh": ("Very high", "خیلی زیاد"), "ultra": ("Ultra", "Ultra"), "epic": ("Epic", "Epic"), "cinematic": ("Cinematic", "Cinematic"),
             "custom": ("Custom", "دلخواه")}
    MODES = {"native": "Native", "uquality": "Ultra Quality", "quality": "Quality", "balanced": "Balanced", "performance": "Performance",
             "uperformance": "Ultra Performance", "auto": "Auto"}

    # ================================================================ finding the file
    @classmethod
    def _names(cls, exe, title=""):
        """The names this game's folder may have, without spaces and signs."""
        stem = os.path.splitext(os.path.basename(exe))[0]
        out, root = [], cls._root(exe)
        proj = re.search(r"[\\/]([^\\/]+)[\\/]Binaries[\\/]", exe, re.I)
        short = re.sub(r"(?i)[-_ ]?(win64|win32|wingdk|shipping|x64|x86|dx1[12]|game|client)", "", stem)
        for n in [os.path.basename(root), proj.group(1) if proj else "", title, (title or "").split(":")[0], stem, short] + list(cls.ALIASES.get(_norm(stem), ())):
            n = _norm(n)
            if len(n) >= 3 and n not in out and n not in ("game", "games", "app", "bin", "win", "client", "launcher", "windows", "engine", "common"):
                out.append(n)
        return out

    @classmethod
    def _root(cls, exe):
        d = os.path.dirname(exe)
        for _ in range(4):
            up = os.path.dirname(d)
            if os.path.basename(d).lower() not in cls.BINARIES or up == d:
                break
            d = up
        if os.path.basename(os.path.dirname(os.path.dirname(exe))).lower() == "binaries":       # Unreal: <game>/<project>/Binaries/Win64
            d = os.path.dirname(d)
        return d

    @staticmethod
    def _bases():
        """The folders games keep their settings in (a moved Documents folder too)."""
        out, env = [], os.environ
        home = env.get("USERPROFILE") or os.path.expanduser("~")
        local = env.get("LOCALAPPDATA") or ""
        docs, saved = os.path.join(home, "Documents"), os.path.join(home, "Saved Games")
        if winreg:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                    docs = os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0])
            except OSError:
                pass
        for p in (local, os.path.join(home, "AppData", "LocalLow"), env.get("APPDATA") or "", docs, os.path.join(docs, "My Games"), saved):
            if p and os.path.isdir(p) and p not in out:
                out.append(p)
        return out

    @staticmethod
    def _dirs(p):
        try:
            with os.scandir(p) as it:
                return [e.path for e in it if e.is_dir(follow_symlinks=False)]
        except OSError:
            return []

    @classmethod
    def _files(cls, top, depth, end, budget):
        """The files under a folder that look like graphics settings."""
        out, todo = [], [(top, 0)]
        while todo and budget[0] > 0 and time.monotonic() < end:
            p, lv = todo.pop(0)
            try:
                with os.scandir(p) as it:
                    for e in it:
                        budget[0] -= 1
                        if budget[0] <= 0:
                            break
                        if e.is_dir(follow_symlinks=False):
                            if lv < depth and not cls.SKIP_DIRS.search(e.name):
                                todo.append((e.path, lv + 1))
                        elif e.name.lower().endswith(cls.EXTS) and cls.WANT.search(e.name) and not cls.NOT.search(e.name):
                            if 20 < e.stat().st_size <= cls.MAX_BYTES:
                                out.append(e.path)
            except OSError:
                continue
        return out

    @classmethod
    def online(cls, exe):
        """A game with an anti-cheat, or one that is only played online: left alone."""
        if os.path.basename(exe).lower() in cls.ONLINE:
            return True
        for d in {os.path.dirname(exe), cls._root(exe)}:
            try:
                if any(a in _norm(n) for n in os.listdir(d) for a in cls.ANTICHEAT):
                    return True
            except OSError:
                pass
        return False

    @classmethod
    def candidates(cls, exe, title="", bases=None, secs=1.5):
        end, budget = time.monotonic() + secs, [6000]
        names, d, root = cls._names(exe, title), os.path.dirname(exe), cls._root(exe)
        out = []
        for p in dict.fromkeys((d, root)):                       # beside the game: that folder and its config folders only
            out += cls._files(p, 0, end, budget)
            for s in cls._dirs(p):
                if re.search(r"^(config|settings?|cfg|user|options|profiles?)$", os.path.basename(s), re.I):
                    out += cls._files(s, 1, end, budget)
        for b in cls._bases() if bases is None else bases:
            for one in cls._dirs(b):
                n = _norm(os.path.basename(one))
                if n in names:
                    out += cls._files(one, 4, end, budget)
                elif time.monotonic() < end and n not in ("microsoft", "packages", "temp", "google", "programs"):
                    for two in cls._dirs(one):                    # <maker>/<game>
                        if _norm(os.path.basename(two)) in names:
                            out += cls._files(two, 4, end, budget)
        return list(dict.fromkeys(out))

    # ================================================================ reading a file
    @staticmethod
    def text(raw):
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return raw.decode("utf-16", "replace")
        if b"\0" in raw[:400]:
            return raw.decode("utf-16-le", "replace") if raw[1:2] == b"\0" else ""
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            return raw.decode("latin-1")

    @classmethod
    def pairs(cls, text):
        """Any of the usual kinds of settings file -> [(key, value, the choices a comment names)]."""
        t, out = text.lstrip(), []
        if t[:1] in "{[" and t[:1]:
            try:
                def walk(x, key=""):
                    if isinstance(x, dict):
                        name = x.get("name") or x.get("key") or x.get("id")
                        if isinstance(name, str) and "value" in x and not isinstance(x["value"], (dict, list)):
                            out.append((name, x["value"], ""))
                            return
                        for k, v in x.items():
                            walk(v, k)
                    elif isinstance(x, list):
                        for v in x:
                            walk(v, key)
                    else:
                        out.append((key, x, ""))
                walk(json.loads(t))
                return out
            except (ValueError, RecursionError):
                out = []
        if t[:1] == "<":
            if "<!ENTITY" in t:
                return []
            try:
                for e in ET.fromstring(re.sub(r"^<\?xml[^>]*\?>", "", t)).iter():
                    tag = e.tag.split("}")[-1]
                    v = e.get("value") or e.get("Value") or e.get("val") or (e.text or "").strip()
                    if v:
                        out.append((e.get("name") or e.get("Name") or e.get("key") or tag, v, ""))
                    elif len(e.attrib) > 1:
                        out += [(k, x, "") for k, x in e.attrib.items()]
                return out
            except ET.ParseError:
                return []
        section = ""
        for ln in text.splitlines():
            ln = ln.strip()
            if not ln or ln[0] in ";#!" or ln.startswith("//"):
                continue
            m = re.match(r"^\[(.+)\]$", ln)
            if m:
                section = m.group(1)
                continue
            m = re.match(r"^(\w+)\(([^()]*)\)\s*(?://.*)?$", ln)                                  # Shadows("High")
            if m:
                out.append((m.group(1), m.group(2).replace('"', "").strip(), ""))
                continue
            m = re.match(r'^(?:seta?\s+)?([\w.\-]+)\s+"([^"]*)"$', ln) or re.match(r'^"?([\w.\- /()]+?)"?\s*[=:]\s*(.*)$', ln)
            if m:
                v, _, note = m.group(2).partition(" ;")
                k = m.group(1)
                out.append(("sg" + k[3:] if k.lower().startswith("sg.") and "scalability" in section.lower() else k, v.strip().strip('",'), note))
        return out

    # ================================================================ what the values mean
    @classmethod
    def _tech(cls, v):
        n = _norm(v)
        return next((name for k, name in cls.TECH if k in n), None)

    @classmethod
    def _level(cls, v, unreal=False):
        n = _norm(str(v).split("_")[-1] if "_" in str(v) else v)
        n = re.sub(r"^(k?settinglevel|quality|e(?=[a-z]{3}))", "", n) or n
        if unreal and n.isdigit():
            return ("low", "medium", "high", "epic", "cinematic")[int(n)] if int(n) < 5 else None
        return cls.LEVELS.get(n)

    @classmethod
    def understand(cls, pairs):
        """[(key, value, comment)] -> {canonical: value} with only what is certain. "?x" = a value whose meaning is not known:
        never shown, but a change of it is still a change."""
        o, w, h, can, tech, free = {}, None, None, set(), {}, False
        for key, val, note in pairs:
            k, v = _norm(key), re.sub(r"^k[A-Z]\w*?_", "", str(val).strip())           # kSettingLevel_High
            n = _norm(v)
            if not v or len(v) > 60:
                continue
            m = re.match(r"^\D{0,12}(\d{3,5})\s*[x×,* ]\s*(\d{3,5})\D{0,8}$", v)
            if m and re.search(r"resolution|windowsize|screensize|displaymode", k) and "render" not in k:
                o.setdefault("res", "%s×%s" % m.groups())
                continue
            if re.match(r"^\d{3,5}(\.0+)?$", v):
                if re.match(r"^(resolutionsizex|(screen|resolution|display|window|fullscreen|output)?(width|resx|resolutionx|resolutionwidth))$", k):
                    w = w or int(float(v))
                elif re.match(r"^(resolutionsizey|(screen|resolution|display|window|fullscreen|output)?(height|resy|resolutiony|resolutionheight))$", k):
                    h = h or int(float(v))
            for c, rx in cls.KEYS.items():
                if not rx.match(k):
                    continue
                was = o.get(c)
                if c == "cap":
                    if re.match(r"^\d+(\.\d+)?$", v):
                        f = float(v)
                        o[c] = "off" if f == 0 or f >= 1000 else int(round(f)) if f >= 20 else "?" + n
                    elif n in ("false", "no"):
                        free = True                                  # "limit the FPS: no" beside the number it would be
                    elif n in ("off", "unlimited", "none", "uncapped", "disabled"):
                        o[c] = "off"
                    else:
                        num = re.search(r"(?<!\d)(\d{2,3})(?!\d)", v)
                        o[c] = int(num.group(1)) if num and int(num.group(1)) >= 20 else "?" + n
                elif c in ("vsync", "rt"):
                    lv = cls._level(v)
                    o[c] = "off" if n in cls.NO else "on" if n in cls.YES or n == "1" or lv or (c == "vsync" and re.match(r"^\d/\d$", v)) else "?" + n
                elif c == "fg":
                    o[c] = "off" if n in cls.NO else "on" if n in cls.YES or n == "1" or cls._tech(v) or "fg" in n else "?" + n
                    for x in note.split(","):
                        t = cls._tech(x)
                        if t:
                            can.add(t + " FG")
                elif c == "ups":
                    t = cls._tech(v)
                    o[c] = t or ("off" if n in cls.NO - {"0"} or "taa" in n else "?" + n)
                    can.update(t for t in map(cls._tech, note.split(",")) if t)
                elif c == "ups_q":
                    o[c] = cls.UPQ.get(n) or "?" + n
                elif c in ("dlss", "fsr", "xess"):
                    q = cls.UPQ.get(n)
                    st = "off" if n in cls.NO - {"native"} and not (n == "0" and "quality" in k) else q or ("on" if n in cls.YES else "?" + n)
                    if tech.get(c, "?")[0] == "?" or st == "off" or tech[c] == "on" and st != "off" and st[0] != "?":
                        if tech.get(c) != "off":
                            tech[c] = st
                    can.add(dict(cls.TECH)[c])
                else:
                    o[c] = cls._level(v, unreal=k.startswith("sg")) or "?" + n
                if was is not None and str(was)[0] != "?" and str(o.get(c))[0] == "?":
                    o[c] = was                                       # what is certain stays
                break
        if free:
            o["cap"] = "off"
        if w and h and "res" not in o and w >= 640 and h >= 400:
            o["res"] = "%d×%d" % (w, h)
        if "ups" not in o and tech:                          # one switch for each: which one is on?
            on = [t for t, st in tech.items() if st != "off" and st[0] != "?"]
            if len(on) == 1:
                o["ups"] = dict(cls.TECH)[on[0]]
                if tech[on[0]] != "on":
                    o["ups_q"] = tech[on[0]]
            elif not on and all(st == "off" for st in tech.values()):
                o["ups"] = "off"
            else:
                o["ups"] = "?" + "/".join("%s%s" % x for x in sorted(tech.items()))
        mine = tech.get(next((k for k, name in cls.TECH if name == o.get("ups")), ""), "")
        if "ups_q" not in o and mine in cls.MODES:
            o["ups_q"] = mine
        if o.get("ups") in (None, "off") or str(o.get("ups"))[0] == "?":
            o.pop("ups_q", None)
        # a named preset is what the game uses; the single lines under it can be left from an earlier choice (God of War Ragnarok)
        if o.get("preset") not in (None, "custom") and o["preset"][0] != "?":
            for i in cls.ITEMS[1:]:
                o.pop(i, None)
        if can:
            o["can"] = sorted(can)
        return o

    @staticmethod
    def sure(o):
        """How many settings were really understood."""
        return sum(1 for k, v in (o or {}).items() if k in GameOptions.NAMES and str(v)[0] != "?")

    @classmethod
    def parse(cls, path):
        try:
            with open(path, "rb") as f:
                return cls.understand(cls.pairs(cls.text(f.read(cls.MAX_BYTES + 1))))
        except (OSError, ValueError):
            return {}

    # ================================================================ registry (Unity, and ports that keep it there)
    @classmethod
    def _reg(cls, path, depth=1):
        out = []
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                subs, vals, _ = winreg.QueryInfoKey(k)
                for i in range(min(vals, 400)):
                    n, v, t = winreg.EnumValue(k, i)
                    if t == winreg.REG_BINARY:
                        v = bytes(v or b"").rstrip(b"\0").decode("utf-8", "ignore")
                    if isinstance(v, (int, str)) and "default" not in n.lower():
                        out.append((re.sub(r"^Screenmanager ", "", re.sub(r"_h\d+$", "", n)), v, ""))
                names = [winreg.EnumKey(k, i) for i in range(min(subs, 40))] if depth else []
        except OSError:
            return out
        for n in names:
            out += cls._reg(path + "\\" + n, depth - 1)
        return out

    @classmethod
    def registry(cls, exe, title=""):
        if winreg is None:
            return {}
        paths, d = [], os.path.dirname(exe)
        info = os.path.join(d, os.path.splitext(os.path.basename(exe))[0] + "_Data", "app.info")
        try:
            with open(info, encoding="utf-8-sig") as f:
                maker, name = [x.strip() for x in f.read().splitlines()[:2]]
            if maker and name:
                paths.append("Software\\%s\\%s" % (maker, name))
        except (OSError, ValueError):
            names = cls._names(exe, title)
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software") as k:
                    makers = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
                for m in makers:
                    if m.lower() in ("microsoft", "classes", "policies", "wow6432node"):
                        continue
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\" + m) as k:
                        paths += ["Software\\%s\\%s" % (m, s) for s in (winreg.EnumKey(k, i) for i in range(min(200, winreg.QueryInfoKey(k)[0]))) if _norm(s) in names]
            except OSError:
                pass
        best = {}
        for p in paths[:4]:
            o = cls.understand(cls._reg(p))
            if cls.sure(o) > cls.sure(best):
                best = o
        return best

    # ================================================================ one game
    @staticmethod
    def shipped(exe):
        """What the game brings along (its files beside the program): DLSS, FSR, XeSS and their frame generation."""
        out = set()
        try:
            names = [n.lower() for n in os.listdir(os.path.dirname(exe))]
        except OSError:
            return out
        for n in names:
            for part, what in (("nvngx_dlssg.", "DLSS FG"), ("nvngx_dlss.", "DLSS"), ("libxess_fg", "XeSS FG"), ("libxess.", "XeSS"),
                               ("ffx_frameinterpolation", "FSR FG"), ("fidelityfx_framegeneration", "FSR FG"), ("ffx_fsr", "FSR"), ("fidelityfx_upscaler", "FSR")):
                if n.startswith(part) or part in n and part[0] == "f":
                    out.add(what)
        return out

    def __init__(self, exe, title="", bases=None):
        """Finds the settings of the game that just started. .now = {canonical: value} or None."""
        self.exe, self.title, self.path, self.stamp, self.now = exe, title, None, None, None
        self.has, self.states = [], []           # states: [(since, settings)], a new one when the game wrote others
        if not exe or self.online(exe):
            return
        found = []
        for p in self.candidates(exe, title, bases)[:60]:
            o = self.parse(p)
            if self.sure(o) >= 2:
                found.append((self.sure(o), os.path.getmtime(p), p, o))
        if found:
            _, self.stamp, self.path, self.now = max(found, key=lambda x: x[:2])
        elif bases is None:
            self.now = self.registry(exe, title) or None        # often only the resolution: enough to tell two sessions apart
        if self.now:
            self.has = sorted(self.shipped(exe))
            self.states = [(time.time(), self.now)]

    def again(self):
        """The settings as they are now (only read again when the file was written)."""
        try:
            if self.path is None:
                return self.registry(self.exe, self.title) or None if self.now else None
            if os.path.getmtime(self.path) == self.stamp:
                return self.states[-1][1]
            stamp, o = os.path.getmtime(self.path), self.parse(self.path)
            if self.sure(o) < 2:
                return None                     # (the game is writing it right now: tried again next time)
            self.stamp = stamp
            return o
        except OSError:
            return None

    EARLY = 0.1             # a change in the first tenth of a session (the menu before playing) = the settings of the session

    def session(self, start, now=None):
        """The settings of a whole session so far, or None. What was changed while playing belongs to neither half, so it is
        left out (some games write their file only when they close: then nobody knows when it was changed)."""
        if not self.states:
            return None
        now = time.time() if now is None else now
        o = self.again()
        if o is None:                           # not readable at this moment: nothing is said now, the next time counts
            return None
        if o != self.states[-1][1]:
            self.states.append((now, o))
        since, o = self.states[-1]
        if len(self.states) > 1 and since - start > self.EARLY * max(1.0, now - start):
            o = {k: v for k, v in o.items() if all(x.get(k) == v for _, x in self.states)}
            if "ups" not in o:
                o.pop("ups_q", None)
        return dict(o, has=self.has) if self.sure(o) else None

    # ================================================================ for the window
    @classmethod
    def word(cls, k, o):
        """The value of one setting in words, or None when it is not certain."""
        v = o.get(k)
        if v is None or str(v)[0] == "?":
            return None
        if k == "ups" and v != "off":
            q = cls.MODES.get(o.get("ups_q"))
            return ("%s %s" % (v, q),) * 2 if q else (v, v)
        return cls.WORDS.get(v, (str(v), str(v)))

    @classmethod
    def line(cls, o):
        """One quiet line for the report: [en, fa], or None."""
        if not o:
            return None
        en, fa = [], []
        for k in ("res", "preset", "ups", "fg", "rt", "cap"):
            w = cls.word(k, o)
            if w is None or k == "rt" and o[k] == "off" or k == "preset" and o[k] == "custom":
                continue
            bare = k == "res" or k == "ups" and o[k] != "off"
            for out, i, sep in ((en, 0, ": "), (fa, 1, ": ")):
                out.append(w[i] if bare else cls.NAMES[k][i] + sep + w[i])
        return [" · ".join(en), " · ".join(fa)] if en else None

    @classmethod
    def rows(cls, o):
        """The same, one by one: [[[name en, fa], [value en, fa]]] - only what is certain."""
        out = []
        for k in cls.NAMES if o else ():
            w = cls.word(k, o)
            if w is not None and not (k == "preset" and o[k] == "custom"):
                out.append([list(cls.NAMES[k]), list(w)])
        return out

    @classmethod
    def changes(cls, a, b):
        """What is different between two sessions: [[en, fa]] (a: before, b: after). Only what is known on both sides."""
        out = []
        for k in cls.NAMES:
            if not a or not b or k not in a or k not in b or (a[k] == b[k] and (k != "ups" or a.get("ups_q") == b.get("ups_q"))):
                continue
            wa, wb = cls.word(k, a), cls.word(k, b)
            if k == "ups" and wa == wb:
                continue
            en, fa = cls.NAMES[k]
            if wa and wb and k in ("ups", "fg", "rt", "vsync") and "off" in (a[k], b[k]):          # "DLSS was turned on (Quality)"
                on, x = b[k] != "off", b if b[k] != "off" else a
                if k == "ups":
                    en = fa = x["ups"]
                q = cls.MODES.get(x.get("ups_q")) if k == "ups" and on else None
                q = " (%s)" % q if q else ""
                out.append(["%s was turned %s%s" % (en, "on" if on else "off", q), "%s %s شد%s" % (fa, "روشن" if on else "خاموش", q)])
                continue
            out.append(["%s: %s → %s" % (en, wa[0], wb[0]), "%s: از %s به %s" % (fa, wa[1], wb[1])] if wa and wb
                       else [en + ": changed", fa + ": عوض شد"])
        return out

    @staticmethod
    def card(gpu):
        """What this graphics card can use: {"DLSS", "DLSS FG", "FSR", "FSR FG", "XeSS"}."""
        g = gpu or ""
        m = re.search(r"\bRTX\s*([2-9])0[5-9]0", g, re.I)
        if m:
            return {"DLSS", "FSR", "XeSS", "FSR FG"} | ({"DLSS FG"} if int(m.group(1)) >= 4 else set())
        if re.search(r"\bRX\s*[5-9]\d{3}", g, re.I):
            return {"FSR", "XeSS", "FSR FG"}
        if re.search(r"\bArc\b", g, re.I):
            return {"XeSS", "FSR", "FSR FG"}
        if re.search(r"radeon|geforce", g, re.I):
            return {"FSR"}
        return set()

    FG_FROM = 60            # real frames a second before frame generation makes sense (AMD's own guidance for FSR; NVIDIA gives no number)

    @classmethod
    def advice(cls, o, s, gpu, has=()):
        """The one thing to try when the graphics card is what holds the game back: [en, fa], or None (the usual tip stays).
        o: the settings, s: the session's analysis. Only options this game has and this card can use."""
        if not o:
            return None
        can, fps = (set(o.get("can") or ()) | set(has or ())) & cls.card(gpu), s.get("play_avg") or s.get("play_fps") or 0
        ups, q, hz = o.get("ups"), o.get("ups_q"), s.get("hz") or 0
        if ups == "off":
            t = next((x for x in ("DLSS", "FSR", "XeSS") if x in can), None)
            if t:
                return ["Want more FPS? Turn on %s in the game's settings and choose Quality. The picture usually stays almost as sharp." % t,
                        "FPS بیشتر می‌خواهی؟ در تنظیمات بازی %s را روشن کن و روی Quality بگذار. تصویر معمولاً تقریباً همان‌قدر واضح می‌ماند." % t]
        if o.get("rt") == "on" and fps < cls.FG_FROM:
            return ["Want more FPS? Turn off Ray tracing in the game's settings. It is very heavy for the graphics card.",
                    "FPS بیشتر می‌خواهی؟ در تنظیمات بازی Ray tracing را خاموش کن. برای کارت گرافیک خیلی سنگین است."]
        if (o.get("fg") == "off" and not s.get("fgen") and fps >= cls.FG_FROM and hz >= fps * 1.4 and any(x.endswith(" FG") for x in can)
                and (s.get("share") or {}).get("cap", 0) < 0.4):
            return ["Want a smoother picture? Turn on Frame generation in the game's settings. The game may react a little slower to your clicks.",
                    "تصویر روان‌تر می‌خواهی؟ در تنظیمات بازی Frame generation (ساخت فریم اضافه) را روشن کن. شاید بازی کمی دیرتر به کلیک‌هایت جواب بدهد."]
        if q in ("native", "uquality", "quality"):
            to = "Quality" if q != "quality" else "Balanced"
            return ["Want more FPS? In the game's settings, change %s from %s to %s. The picture gets a little less sharp." % (ups, cls.MODES[q], to),
                    "FPS بیشتر می‌خواهی؟ در تنظیمات بازی %s را از %s به %s ببر. تصویر کمی از وضوحش کم می‌شود." % (ups, cls.MODES[q], to)]
        for k in ("shadow", "reflect", "light", "preset"):
            v = o.get(k)
            if v in cls.RANK and cls.RANK.index(v) >= 3:
                en, fa = cls.NAMES[k]
                w = cls.WORDS[v]
                return ["Want more FPS? In the game's settings, lower \"%s\" by one step. It is on %s now." % (en, w[0]),
                        "FPS بیشتر می‌خواهی؟ در تنظیمات بازی «%s» را یک درجه پایین بیاور. الان روی «%s» است." % (fa, w[1])]
        return None

    @classmethod
    def tips(cls, tips, o, s, gpu, usual, texture):
        """The report's tips with the usual graphics-card tip made exact, and without advice the game already follows."""
        try:
            better = cls.advice(o, s, gpu, (o or {}).get("has"))
        except Exception:
            Logger.error("game options advice")
            better = None
        out = []
        for t in tips:
            if better and list(t) == list(usual):
                t = better
            elif (o or {}).get("texture") == "low" and list(t) == list(texture):
                continue
            out.append(t)
        return out
