"""Lmonitor engine - Registry, startup, power plans, game settings, cleaning, the optimizer and storage.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import ctypes
import json
import os
import re
import subprocess
import threading
import time
import uuid
from ctypes import wintypes
import psutil
from lmonitor.engine.base import write_file, Logger, OEM, Paths, sys32
from lmonitor.engine.winapi import WinApi
from lmonitor.engine.readers import process_usage
from lmonitor.engine.appinfo import fmt_size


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
    FOLDERS = [("HKCU", "APPDATA", "Startup folder (you)"),
               ("HKLM", "PROGRAMDATA", "Startup folder (everyone)")]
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
        # Windows keeps bytes here; another program can leave text (or nothing) under the same name. That says nothing about on /
        # off, and one such entry must not take the whole list away (a user's PC, 2026-12-28)
        return r[0] if r and isinstance(r[0], bytes) else None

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

    @staticmethod
    def _ask():
        """The plans from Windows itself, without starting a program (4 ms, powercfg 27 ms). None: ask powercfg."""
        try:
            pw, buf, n = ctypes.WinDLL("powrprof"), (ctypes.c_ubyte * 16)(), wintypes.DWORD()
            text = lambda b: str(uuid.UUID(bytes_le=bytes(b)))
            at = ctypes.POINTER(ctypes.c_ubyte * 16)()
            if pw.PowerGetActiveScheme(None, ctypes.byref(at)) != 0:
                return None
            act = text(at.contents)
            free = ctypes.windll.kernel32.LocalFree
            free.argtypes = [ctypes.c_void_p]
            free(at)
            res = []
            for i in range(64):
                n.value = 16
                if pw.PowerEnumerate(None, None, None, 16, i, buf, ctypes.byref(n)) != 0:       # 16: ACCESS_SCHEME
                    break
                size = wintypes.DWORD(0)
                pw.PowerReadFriendlyName(None, buf, None, None, None, ctypes.byref(size))
                name = ctypes.create_string_buffer(max(2, size.value))
                if pw.PowerReadFriendlyName(None, buf, None, None, name, ctypes.byref(size)) != 0:
                    return None
                guid = text(buf)
                res.append({"guid": guid, "name": name.raw.decode("utf-16-le").split("\0")[0], "active": guid == act})
            return res if any(p["active"] for p in res) else None
        except Exception:
            Logger.error("power plans")
            return None

    @classmethod
    def plans(cls):
        res = cls._ask()
        if res is not None:
            return res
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
        now = next((p for p in cls._ask() or [] if p["active"]), None)
        if now:
            return {"guid": now["guid"], "name": now["name"]}
        rc, out = cls.run(["/getactivescheme"])
        m = re.search(r"(" + cls.GUID + r")\s*\(([^)]*)\)", out or "")
        return {"guid": m.group(1).lower(), "name": m.group(2)} if rc == 0 and m else None

    @classmethod
    def set_active(cls, guid):
        if not re.fullmatch(cls.GUID, guid or ""):
            return False
        rc, _ = cls.run(["/setactive", guid])
        return rc == 0

    # Windows' own energy saver (dimmer screen, less work in the background): the battery % under which it starts by
    # itself. 100 = as soon as the charger is out. Each power mode keeps its own number.
    SUB_SAVER = "de830923-a562-41af-a086-e3a2c6bad2da"
    SAVER_AT = "e69653ca-cf7f-4f05-aa73-cb833fa90ad4"

    @classmethod
    def saver_at(cls, guid):
        """-> the % for this power mode, or None when Windows does not say. Read only, no program is started."""
        try:
            g = lambda s: (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)
            v = wintypes.DWORD()
            fn = ctypes.WinDLL("powrprof").PowerReadDCValueIndex
            if fn(None, g(guid), g(cls.SUB_SAVER), g(cls.SAVER_AT), ctypes.byref(v)) == 0 and v.value <= 100:
                return int(v.value)
        except Exception:
            Logger.error("energy saver level")
        return None

    @classmethod
    def set_saver_at(cls, guid, pct):
        """Write it, then switch to the mode in use again: only then Windows takes the new number."""
        if not re.fullmatch(cls.GUID, guid or "") or not 0 <= int(pct) <= 100:
            return False
        rc, _ = cls.run(["/setdcvalueindex", guid, cls.SUB_SAVER, cls.SAVER_AT, str(int(pct))])
        act = cls.active()
        if rc == 0 and act and act["guid"] == guid:
            cls.set_active(guid)
        return rc == 0


class GameSettings:
    """The few Windows values Lmonitor may change (nothing else). "values": what is best for games;
    "other": the opposite. "good_is_off": the best state is the feature switched off. Not set =
    Windows' default, said by "default_on"; "need_set": only shown when Windows has the value."""
    MOUSE = r"Control Panel\Mouse"
    ITEMS = {
        "game_mode": {
            "title": "Game Mode", "sub": "Windows gives your game priority",
            "values": [("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1)],
            "other": (0,), "default_on": True,
            "on": "On", "off": "Off"},
        "hags": {
            "title": "Let the graphics card plan its own work",
            "sub": "The game may answer the mouse and keyboard a little faster. Works after a restart.",
            "values": [("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2)],
            "other": (1,), "need_set": True,
            "on": "On", "off": "Off"},
        "capture": {
            "title": "Background game recording",
            "sub": "Windows keeps filming the last minutes of your game. Switching it off can give a little more FPS.",
            "values": [("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                        "AppCaptureEnabled", 0),
                       ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", 0)],
            "other": (1, 1), "default_on": True, "good_is_off": True,
            "on": "Off", "off": "On"},
        "fso": {
            "title": "Windows' help for full-screen games",
            "sub": "Windows can show messages and the volume over a full-screen game.",
            "values": [("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 0)],
            "other": (2,), "default_on": True,
            "on": "On", "off": "Off"},
        "mouse": {
            "title": "Faster mouse when you move fast",
            "sub": "Many players switch it off, so aiming is always the same.",
            "values": [("HKCU", MOUSE, "MouseSpeed", "0"), ("HKCU", MOUSE, "MouseThreshold1", "0"),
                       ("HKCU", MOUSE, "MouseThreshold2", "0")],
            "other": ("1", "6", "10"), "default_on": True, "good_is_off": True,
            "on": "Off", "off": "On"}}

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
            text = "Not set (Windows decides)"
        else:
            text = it["off"]
        return cur, good, text

    @classmethod
    def apply(cls, sid, good=True):
        """Set the 'good' values. -> the previous values (to undo)."""
        it = cls.ITEMS[sid]
        before, _, _ = cls.read(sid)
        try:
            for i, (hive, path, name, g) in enumerate(it["values"]):
                v = g if good else it["other"][i]
                Reg.set(hive, path, name, v, "sz" if isinstance(v, str) else "dword")
        except Exception:                           # half of it done and nowhere written down: put back at once
            cls.restore(before)
            raise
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
    def back(cls, before):
        """Do Windows' values stand again as `before` says? (read back after an undo)"""
        def now(k):
            r = Reg.get(*k.split("|", 2))           # (value, type) or None
            return r[0] if r else None
        return all(now(k) == old for k, old in before.items())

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
        ("user_temp", "Your programs' temporary files", lambda: os.environ.get("TEMP") or ""),
        ("win_temp", "Windows' temporary files",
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
        r = {"old_files": 0, "old_bytes": 0}
        if not cls.safe_root(root):
            return None
        for path, st, isdir in cls._walk(root):
            if isdir:
                continue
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
        for i in range(5):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                return d if isinstance(d, list) else []
            except FileNotFoundError:
                return []
            except OSError:                         # a virus scanner holds it for a moment: an empty answer here made
                if i == 4:                          # the next change overwrite everything that could still be undone
                    raise
                time.sleep(0.1)
            except ValueError:                      # damaged: kept aside, a new one is started
                Logger.note("change log", "changes.json was damaged - a new one is started")
                try:
                    os.replace(self.path, self.path + ".damaged")
                except OSError:
                    pass
                return []

    def _save(self, items):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            write_file(self.path, json.dumps(items[-self.KEEP:]))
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
                             "Something went wrong. Everything changed can still be undone. The details are in error.log."}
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
            return self._result(ok=False, title="The program was not found", before="",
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
            message=(f"Now {n_on} program(s) open with Windows. You can undo this "
                     "under \"Changes so far\"." if ok else "Windows did not keep the change, so it was undone."))

    # ---- power plan
    def set_power(self, guid, group=""):
        old = PowerManager.active()
        plans = PowerManager.plans() or []
        name = next((p["name"] for p in plans if p["guid"] == guid), None)
        if old is None or name is None:
            return self._result(ok=False, title="Power mode", before="", after="",
                                message="Windows does not have that power mode.")
        PowerManager.set_active(guid)
        now = PowerManager.active()
        ok = now is not None and now["guid"] == guid
        if not ok and old:
            PowerManager.set_active(old["guid"])
        title = f"{group}Power mode: {name}"
        cid = self._log("power", title, old["name"], name if ok else old["name"],
                        {"type": "power", "guid": old["guid"]}, ok)
        self.plans = PowerManager.plans()
        return self._result(ok=ok, id=cid, title=title, before=old["name"],
                            after=name if ok else "unchanged",
                            message="You can undo this under \"Changes so far\"." if ok else
                            "Windows did not switch. The old power mode stays.")

    # ---- Windows' energy saver on the battery
    def set_saver(self, guid, group=""):
        old = PowerManager.saver_at(guid)
        if old is None:
            return self._result(ok=False, title=self.SAVER_TITLE, before="", after="",
                                message="Windows does not have this setting here.")
        PowerManager.set_saver_at(guid, 100)
        ok = PowerManager.saver_at(guid) == 100
        cid = self._log("saver", group + self.SAVER_TITLE, f"{old}%", "100%" if ok else f"{old}%",
                        {"type": "saver", "guid": guid, "at": old}, ok)
        return self._result(ok=ok, id=cid, title=group + self.SAVER_TITLE, before=f"{old}%",
                            after="100%" if ok else "unchanged",
                            message="You can undo this under \"Changes so far\"." if ok else
                            "Windows did not keep the change. Nothing was changed.")

    # ---- game settings
    def set_setting(self, sid, group="", good=True):
        """good: the value that is best for games; False = the opposite."""
        it = GameSettings.ITEMS[sid]
        cur, _, text = GameSettings.read(sid)
        before = GameSettings.apply(sid, good)
        _, is_good, text2 = GameSettings.read(sid)
        good2 = is_good == good
        if not good2:
            GameSettings.restore(before)
        title = f"{group}{it['title']}: {it['on'] if good else it['off']}"
        cid = self._log("setting", title, text, text2 if good2 else text,
                        {"type": "setting", "before": before}, good2)
        self.settings[sid] = GameSettings.read(sid)
        return self._result(ok=good2, id=cid, title=title, before=text,
                            after=text2 if good2 else "unchanged",
                            message="You can undo this under \"Changes so far\"." if good2 else
                            "Windows did not keep the change, so it was undone.")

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
        elif t == "saver":
            PowerManager.set_saver_at(rv["guid"], rv["at"])
        elif t == "setting":
            GameSettings.restore(rv["before"])
        self.refresh()
        now = {"startup": lambda: "Enabled" if (StartupManager.find(rv["key"]) or {}).get("enabled") else "Disabled",
               "power": lambda: (PowerManager.active() or {}).get("guid") == rv["guid"],
               "saver": lambda: PowerManager.saver_at(rv["guid"]) == rv["at"],
               "setting": lambda: GameSettings.back(rv["before"])}.get(t)
        ok = now is None or now() in (True, item["before"])          # read back: said only when it is so
        if not ok:
            return self._result(ok=False, title="Undo", before="", after="",
                                message="Windows did not keep the change. Nothing was undone.")
        self.log.update(change_id, status="reverted")
        return self._result(ok=True, title="Undone: " + item["title"],
                            before=item["after"], after=item["before"],
                            message="Back to how it was.")

    # ---- presets (a few changes together; each is logged on its own)
    PRESETS = (("gaming", "Gaming", "The most FPS, for games"),
               ("quiet", "Quiet", "Cooler and quieter, for everyday work"),
               ("battery", "Battery saver", "Slower, but the battery lasts longer"))
    SAVER_TITLE = "Windows saves energy as soon as the charger is out"
    # the plan each preset wants: Windows' own plan, or the maker's plan with such a name
    PLAN_NAMES = {"gaming": ("turbo", "performance"), "quiet": ("silent", "quiet"), "battery": ("power saver", "saver", "eco", "silent", "quiet")}

    def preset_plan(self, name):
        """The power plan of a preset among the ones this PC has -> plan or None."""
        plans = self.plans or []
        guid = {"gaming": PowerManager.HIGH, "battery": PowerManager.SAVER}.get(name)
        hit = next((p for p in plans if p["guid"] == guid), None)
        if hit is None:
            hit = next((p for w in self.PLAN_NAMES.get(name, ()) for p in plans if w in p["name"].lower()), None)
        if hit is None and name in ("quiet", "battery"):      # many laptops have only their maker's modes or Balanced (1.42.0)
            hit = next((p for p in plans if p["guid"] == PowerManager.BALANCED), None)
        return hit

    def preset_steps(self, name):
        """-> [(text, kind, args)] only for what would really change."""
        steps = []
        act = next((p for p in self.plans or [] if p["active"]), None)
        target = self.preset_plan(name)
        if target and act and act["guid"] != target["guid"]:
            steps.append((f"Power mode: {act['name']} -> {target['name']}",
                          "power", (target["guid"],)))
        if name == "battery" and target:
            at = PowerManager.saver_at(target["guid"])
            if at is not None and at < 100:
                steps.append((self.SAVER_TITLE, "saver", (target["guid"],)))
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
            return ("This PC has no \"High performance\" mode, so that step was skipped." if name == "gaming"
                    else "This PC has no power mode for it.")
        return ""

    def apply_preset(self, name):
        steps = self.preset_steps(name)
        if not steps:
            return self._result(ok=True, title=f"{name.title()} preset", before="",
                                after="", message="Everything is already set.")
        group = f"[{name.title()}] "
        failed = []                             # 1.42.0: the steps that did not work are named
        for text, kind, args in steps:
            r = {"power": self.set_power, "saver": self.set_saver, "setting": self.set_setting}[kind](*args, group=group)
            if not r["ok"]:
                failed.append({"power": "Power mode", "saver": self.SAVER_TITLE}.get(kind) or GameSettings.ITEMS[args[0]]["title"])
        if not failed:
            return self._result(ok=True, title=f"{name.title()} preset", before=f"{len(steps)} change(s)", after="applied",
                                message="You can undo each one under \"Changes so far\".")
        some = len(failed) < len(steps)
        return self._result(ok=False, title=f"{name.title()} preset", before="", after="only partly done" if some else "nothing was changed",
                            message="Windows did not accept: " + " · ".join(failed) + (
                                ". The rest is done, and you can undo it under \"Changes so far\"." if some else ". Everything is as it was before."))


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
            return "Game or Windows files"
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
    large_partial = False           # the time was up before every folder was seen
    BUDGET_S = 25

    @staticmethod
    def cache_locations():
        """(id, title, path, note)"""
        la = os.environ.get("LOCALAPPDATA") or ""
        j = lambda *a: os.path.join(la, *a) if la else ""
        locs = [(lid, t, g(), "Windows makes them again when needed.")
                for lid, t, g in TempCleaner.LOCATIONS]
        locs += [
            ("nv_dx", "Graphics files saved for games (NVIDIA)", j("NVIDIA", "DXCache"),
             "Games make them again. The first start may be a little less smooth."),
            ("nv_gl", "Graphics files saved for games (NVIDIA OpenGL)", j("NVIDIA", "GLCache"),
             "Games make them again by themselves."),
            ("d3d", "Graphics files saved for games (DirectX)", j("D3DSCache"),
             "Games make them again. The first start may be a little less smooth."),
            ("dumps", "Files left by crashed programs", j("CrashDumps"),
             "Only useful for finding out why a program crashed."),
            ("chrome", "Saved files of Chrome", j("Google", "Chrome", "User Data", "Default", "Cache"),
             "Web pages open slower once. You stay signed in."),
            ("edge", "Saved files of Edge", j("Microsoft", "Edge", "User Data", "Default", "Cache"),
             "Web pages open slower once. You stay signed in.")]
        return locs

    def __init__(self, log):
        self.log = log
        self.caches = {}               # id -> scan dict / None
        self.folders = self.large = None
        self.busy, self.version, self.last = False, 0, None
        self.progress = ""
        self.job = ""                  # what it does now: the name of the method (the page marks that button)
        self.scanned = False

    # ---- worker
    def run(self, fn, *args):
        if self.busy:
            return False
        self.busy, self.job = True, fn.__name__

        def work():
            try:
                fn(*args)
            except Exception:
                Logger.error("storage action")
                self.last = {"ok": False, "title": "Action failed", "before": "",
                             "after": "", "message": "Something went wrong. Nothing was deleted. The details are in error.log."}
            finally:
                self.busy, self.job = False, ""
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
        # the user's Temp folder can hold a hundred thousand files, the others a few hundred: they do not wait for it
        for lid, _, path, _ in sorted(self.cache_locations(), key=lambda x: x[0] == "user_temp"):
            try:
                self.caches[lid] = StorageCleaner.scan(path) if path else None
            except Exception:
                self.caches[lid] = None
                Logger.error("storage cache scan")
            self.version += 1          # each folder is shown as soon as it is counted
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
                        if e.is_dir(follow_symlinks=False) and not TempCleaner.is_link(e.stat(follow_symlinks=False))   # (a link's files are counted where they are)
                        and e.name.lower() not in ("windows", "$recycle.bin",
                                                   "system volume information")
                        and not e.name.startswith(".")]
            except OSError:
                continue
            for k in kids:
                self.progress = os.path.basename(k)
                total = 0
                for path, st, isdir in self._walk(k, deadline):
                    if not isdir:
                        total += st.st_size
                if not total:
                    continue                    # empty or never reached: not shown as "0 KB"
                out.append({"path": k, "bytes": total, "partial": time.time() >= deadline})
        out.sort(key=lambda d: -d["bytes"])
        self.folders = out[:self.FOLDER_SHOW]
        self.version += 1

    def scan_large(self, roots=None, min_bytes=None):
        min_bytes = self.LARGE_MIN if min_bytes is None else min_bytes
        out, late = [], False
        for root in (roots or self.scan_roots()):
            deadline = time.time() + self.BUDGET_S
            for path, st, isdir in self._walk(root, deadline, skip=self.SKIP - {"appdata"}):
                if not isdir and st.st_size >= min_bytes:
                    out.append({"path": path, "bytes": st.st_size,
                                "reason": StorageGuard.reason(path),
                                "deletable": StorageGuard.deletable(path)})
            late = late or time.time() >= deadline
        out.sort(key=lambda d: -d["bytes"])
        self.large, self.large_partial = out[:self.LARGE_SHOW], late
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
        for lid, _, path, _ in locs:
            r = StorageCleaner.clean(path)
            freed += r["freed"]
            deleted += r["deleted"]
            skipped += r["skipped"]
            self.caches[lid] = StorageCleaner.scan(path)
        free1 = self._free(locs[0][2])
        title = f"Cleaned {len(locs)} place(s)"
        self.log.add({"t": time.time(), "kind": "storage", "title": title,
                      "before": "", "after": fmt_size(freed) + " freed",
                      "revert": None, "verified": True, "status": "applied"})
        return self._result(
            ok=True, title=title,
            before=f"{free0 / 1024 ** 3:.2f} GB free" if free0 is not None else "",
            after=f"{free1 / 1024 ** 3:.2f} GB free" if free1 is not None else "",
            message=f"{deleted} file(s) deleted, {fmt_size(freed)} freed"
                    + (f"; {skipped} were in use and stayed" if skipped else "")
                    + ". This cannot be undone.")

    def _gone(self, title, path):
        """The person deleted or moved it in the meantime: off the lists, and said."""
        self.large = [i for i in self.large if i["path"] != path] if self.large else self.large
        self.folders = [i for i in self.folders if i["path"] != path] if self.folders else self.folders
        return self._result(ok=False, title=title, before="", after="",
                            message="This folder or file is no longer there.")

    def recycle(self, path):
        known = any(i["path"] == path for i in (self.large or []))
        if known and not os.path.exists(path):
            return self._gone("Not deleted", path)
        if not known or not StorageGuard.deletable(path):
            return self._result(ok=False, title="Not deleted", before="", after="",
                                message="Lmonitor does not delete this file, to be safe.")
        size, room = os.path.getsize(path), WinApi.bin_room(path)
        if room is not None and size > room:            # Windows would delete it for good, without a word
            return self._result(ok=False, title="Not deleted", before="", after="",
                                message="The Recycle Bin of this drive is switched off, so Windows would delete the file for good. It is still where it was." if not room else
                                "This file does not fit in the Recycle Bin of this drive, so Windows would delete it for good. It is still where it was.")
        try:
            WinApi.to_bin(path)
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
            message=("Need it back? It is in the Recycle Bin: " + path)
            if gone else "Windows did not move the file. It is still where it was.")

    def show(self, path):
        known = any(i["path"] == path for i in (self.large or []) + (self.folders or []))
        if not known or not WinApi.show_file(path):
            return self._gone("Show", path)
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
    BACKGROUND = {"msmpeng.exe": "Microsoft Defender (looking for viruses)",
                  "mpdefendercoreservice.exe": "Microsoft Defender (looking for viruses)",
                  "tiworker.exe": "Windows Update (installing)",
                  "trustedinstaller.exe": "Windows Update (installing)",
                  "mousocoreworker.exe": "Windows Update",
                  "wuauclt.exe": "Windows Update",
                  "searchindexer.exe": "Windows Search (listing your files)",
                  "searchprotocolhost.exe": "Windows Search (listing your files)",
                  "compattelrunner.exe": "Windows checking your programs",
                  "onedrive.exe": "OneDrive (copying files)",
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
        gpu_thermal, gpu_power_limit, plan} from the readings Lmonitor already has."""
        seconds = self.SECONDS if seconds is None else seconds
        from lmonitor.engine.telemetry import CpuLoad  # a later part: imported when used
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
                "on_battery": on_batt, "saver": saver, "energy": WinApi.energy_saver(), "seconds": dt, **s}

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
        """-> {"ok": bool, "findings": [{sev, kind, title, items: [[name, value text]], explain, fix}]}. Plain data; texts are English (fa.js translates)."""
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
            f.append({"sev": "notice", "kind": "background", "title": "Windows is doing its own work",
                      "items": [[k, "%d%% CPU · %.0f MB/s" % (round(v[0]), v[1])] for k, v in sorted(bg.items(), key=lambda x: -x[1][0])],
                      "explain": "Windows does this now and then. Until it is done, games and programs may be slower.",
                      "fix": "It is usually done in a few minutes. Let it finish, and play after that."})
        cpu = m.get("cpu")
        if cpu is not None and cpu >= cls.CPU_BUSY:
            top = cls._top(procs, "cpu", floor=1.0)
            f.append({"sev": "warn", "kind": "cpu", "title": "The processor is almost fully busy",
                      "items": [[k, "%d%%" % round(v)] for k, v in top],
                      "explain": "Everything else has to wait for the processor. That feels slow and not smooth.",
                      "fix": "Close what you do not need from this list. If it is a game or a video being made, this is normal."})
        else:
            hog = cls._top(procs, "cpu", n=1, floor=cls.PROC_CPU)
            if hog:
                f.append({"sev": "notice", "kind": "cpu_one", "title": "One program keeps the processor very busy",
                          "items": [[hog[0][0], "%d%%" % round(hog[0][1])]],
                          "explain": "One program keeps a large part of the processor busy.",
                          "fix": "If you are not using it now, close it. Your game gets faster."})
        ram, avail, commit = m.get("ram_pct"), m.get("ram_avail_gb"), m.get("commit_pct")
        if (ram is not None and ram >= cls.RAM_FULL) or (avail is not None and avail < cls.RAM_LOW_GB) \
                or (commit is not None and commit >= cls.COMMIT_FULL):
            top = cls._top(procs, "rss_gb", floor=0.05)
            f.append({"sev": "warn", "kind": "ram", "title": "RAM is almost full",
                      "items": [[k, "%.1f GB" % v] for k, v in top],
                      "explain": "When RAM is full, Windows uses the drive instead, which is much slower. Programs and games then pause.",
                      "fix": "Close programs you do not need. Start with the biggest one. Many browser tabs also add up."})
        top_io = cls._top(procs, "io_mb", floor=cls.PROC_IO_MB)
        disk = m.get("disk_mb")
        if top_io or (disk is not None and disk >= cls.DISK_BUSY_MB):
            f.append({"sev": "notice", "kind": "disk", "title": "The drives are very busy",
                      "items": [[k, "%.0f MB/s" % v] for k, v in (top_io or cls._top(procs, "io_mb", floor=1.0))],
                      "explain": "While a drive is this busy, programs and games take longer to open.",
                      "fix": "Downloads, game updates and copying files do this. Let them finish, or stop them while you play."})
        ct, gt = m.get("c_temp"), m.get("g_temp")
        if ct is not None and ct >= cls.CPU_HOT:
            f.append({"sev": "warn", "kind": "cpu_hot", "title": "The processor is as hot as it may get",
                      "items": [["CPU", "%d °C" % round(ct)]],
                      "explain": "At this heat the processor slows itself down so it is not damaged. Your PC gets slower.",
                      "fix": "Keep the air vents free: a bed or your lap blocks them. Clean the fans and check that they turn."})
        if m.get("gpu_thermal") or (gt is not None and gt >= cls.GPU_HOT):
            f.append({"sev": "warn", "kind": "gpu_hot", "title": "The graphics card is slower because of heat",
                      "items": [["GPU", "%d °C" % round(gt)]] if gt is not None else [],
                      "explain": "The card is hot, so it makes itself slower.",
                      "fix": "Leave room for the air and clean the fans. You can also set an FPS lock in the game, so the card works less."})
        if m.get("saver"):
            f.append({"sev": "notice", "kind": "saver", "title": "Battery saver is on",
                      "items": [],
                      "explain": "Windows slows the PC down so the battery lasts longer.",
                      "fix": "Plug in the charger, or switch Battery saver off in Windows Settings > System > Power & battery."})
        elif m.get("energy"):
            f.append({"sev": "notice", "kind": "energy", "title": "Energy saver is on",
                      "items": [],
                      "explain": "Windows holds the processor back to save electricity, also when the charger is in.",
                      "fix": "Switch Energy saver off in Windows Settings > System > Power & battery."})
        elif m.get("on_battery"):
            f.append({"sev": "info", "kind": "battery", "title": "The laptop is on its battery",
                      "items": [],
                      "explain": "Most laptops are slower on the battery, because the parts get less electricity.",
                      "fix": "Plug in the charger when you play."})
        order = {"warn": 0, "notice": 1, "info": 2}
        f.sort(key=lambda x: order.get(x["sev"], 3))
        return {"ok": not any(x["sev"] in ("warn", "notice") for x in f), "findings": f}

    def run(self, sensors=None):
        """measure + analyze on the calling thread (the UI starts a thread)."""
        self.busy = True
        self.version += 1
        try:
            self.result = self.analyze(self.measure(sensors))
            self.when = time.time()
        except Exception:
            Logger.error("slowdown check")
            self.result = {"ok": None, "findings": [], "error": True}
        finally:
            self.busy = False
            self.version += 1


# =============================================================== Reports
