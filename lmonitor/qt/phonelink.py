"""Settings > Phone (1.45.0): the window's side of "Lmonitor on your phone". The server is in LmonitorCore (native/core/phone.h); this only shows
what the core says about it (phone_state.json), makes the one-time secret of the QR code and passes on "take this phone's access away"."""
import base64
import json
import os
import secrets
import select
import socket
import sys
import threading
import time

from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from lmonitor import core, launcher, updater
from lmonitor.engine import Logger, Paths, WinApi, write_file
from lmonitor.engine.qr import Qr


def _file(name):
    return os.path.join(Paths.CFG_DIR, name)


def _json(name):
    try:
        with open(_file(name), encoding="utf-8", errors="replace") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def wish():
    """What a phone changed while this window holds the settings, once: {"on": bool} / {"look": key}."""
    d = _json("phone_wish.json")
    try:
        os.remove(_file("phone_wish.json"))
    except OSError:
        pass
    out = {"on": d["on"]} if isinstance(d.get("on"), bool) else {}
    return dict(out, look=d["look"]) if d.get("look") in ("minimal", "custom", "card", "graph") else out


def closed(ip, port=9):
    """Does a program on this PC (most often a VPN without "Allow LAN traffic") close the home network? Windows then refuses a connection to a neighbour's address
    at once ("access denied", 10013). Anything else, an answer or silence, means that the way is open."""
    net, own = ip.rpartition(".")[::2]
    with socket.socket() as s:
        s.setblocking(False)
        try:
            s.bind((ip, 0))
            e = s.connect_ex((net + "." + ("2" if own == "1" else "1"), port))
            if e == 10035:                      # under way: a refusal comes within some milliseconds
                e = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) if select.select([], [], [s], 0.3)[2] else 0
        except OSError as x:
            e = getattr(x, "winerror", 0)
    return e == 10013


class PhoneLink(QObject):
    changed = Signal()
    homeChanged = Signal()
    LIFE = 300                  # s a QR code can be used
    SLOW = 45                   # s without any phone knocking: then the page explains what usually is in the way
    WAIT = 25                   # s the core may take to start it (the firewall's two commands: 16 at most)

    def __init__(self, backend, parent=None):
        super().__init__(parent)
        self.b = backend
        self._home = {}                         # the row on Home
        self._now, self._code = {}, {}          # what the page shows; the code on the screen: {secret, until, png, url, known, at}
        self._since = None                      # since when the page waits for the core
        self._shut, self._looked, self._busy = False, -1e9, False       # closed(): what it said, when it was asked, whether it is being asked
        self._new = ""                          # the phone that came in with it
        self._app = ("", "")                    # the small code: (address, picture) of the page that gives the app for Android

    def _ask(self, d):
        write_file(_file("phone_ask.json"), json.dumps(d))
        core.tell("Phone")

    @Property("QVariantMap", notify=changed)
    def state(self):
        """{here, why ("" / "missing" / "alone" / "gone" / "late" / "blocked"), on, state, net, address, phones: [{id, name, live, seen}], code: png, left: s, slow, came: name}"""
        return self._now

    @Property("QVariantMap", notify=homeChanged)
    def home(self):
        """The row on Home: {on, live: how many phones look right now, name, seen: of the last one, ok: phones can come in}"""
        return self._home

    @Slot()
    def lookHome(self):
        """Every two seconds while Home is on the screen: one small file, and nothing while it is off (no code, no network)."""
        on = bool(self.b.settings["phone_on"])
        s = _json("phone_state.json") if on and core.alive() else {}
        phones = sorted((p for p in s.get("phones") or [] if isinstance(p, dict) and p.get("id")), key=lambda p: (bool(p.get("live")), p.get("seen") or 0), reverse=True)
        last = phones[0] if phones else {}
        out = {"on": on, "live": sum(bool(p.get("live")) for p in phones), "name": last.get("name") or "", "ok": s.get("state") in ("on", "start"),
               "seen": self.b._when(last["seen"]) if last.get("seen") else ""}
        if out != self._home:
            self._home = out
            self.homeChanged.emit()

    @Slot()
    def look(self):
        """Once a second while the page is on the screen."""
        s, now, c = _json("phone_state.json"), time.time(), self._code
        phones = [p for p in s.get("phones") or [] if isinstance(p, dict) and p.get("id")]
        url = "http://%s:%d/#p=" % (s.get("ip"), s.get("port") or 0) if s.get("state") == "on" and s.get("port") else ""
        if c:
            new = [p for p in phones if p["id"] not in c["known"]]
            if new:
                self._new, self._code = new[0].get("name") or "", {}
            elif now >= c["until"] or not url or not self.b.settings["phone_on"]:
                self._code = {}
            elif c["url"] != url:               # another address: the same secret, a new picture
                c.update(url=url, png="data:image/png;base64," + base64.b64encode(Qr.png(url + c["secret"])).decode())
        c = self._code
        app = url[:-3] + "app" if url and self.b.settings["phone_on"] else ""
        if app != self._app[0]:
            self._app = (app, "data:image/png;base64," + base64.b64encode(Qr.png(app)).decode() if app else "")
        here = core.alive()
        out = {"here": here, "why": self._why(here, s), "on": bool(self.b.settings["phone_on"]), "state": s.get("state") or "off", "net": s.get("net") or "", "address": url[7:-4],
               "phones": [{"id": p["id"], "name": p.get("name") or "Phone", "live": bool(p.get("live")), "seen": self.b._when(p.get("seen")) if p.get("seen") else ""} for p in phones],
               "live": sum(bool(p.get("live")) for p in phones), "code": c.get("png", ""), "app": self._app[1], "left": max(0, int(c["until"] - now)) if c else 0,
               "slow": bool(c) and now - c["at"] > self.SLOW and not s.get("reached"), "came": self._new}
        if out != self._now:
            self._now = out
            self.changed.emit()

    def _why(self, here, s):
        """What keeps the phone page from starting: "missing" (LmonitorCore.exe is not there), "alone" (Lmonitor runs as one program, launcher.py),
        "gone" (the core ended), "late" (it runs and does not answer), "blocked" (another program closes the home network). "One moment..." must never stay for ever."""
        if not here:
            return "gone" if core.WINDOW else "missing" if getattr(sys, "frozen", False) and not launcher.core_path() else "alone"
        if not self.b.settings["phone_on"] or s.get("state") not in (None, "off", "start"):
            self._since = None
            return "blocked" if self.b.settings["phone_on"] and self._closed(s) else ""
        now = time.monotonic()
        self._since = self._since or now
        if now - self._since < self.WAIT:
            return ""
        if self._now.get("why") != "late":
            Logger.note("phone", "no answer from the core for %d s (%s %s)" % (self.WAIT, s.get("state") or "nothing written", s.get("step") or ""))
        return "late"

    def _closed(self, s):
        """While no phone is there, every five seconds, away from the window's thread."""
        if s.get("state") != "on" or not s.get("ip") or any(p.get("live") for p in s.get("phones") or [] if isinstance(p, dict)):
            self._shut, self._looked = False, -1e9
        elif not self._busy and time.monotonic() - self._looked > 5:
            self._busy, self._looked = True, time.monotonic()

            def ask():
                try:
                    self._shut = closed(s["ip"])
                finally:
                    self._busy = False
            threading.Thread(target=ask, daemon=True).start()
        return self._shut

    @Slot()
    def startAgain(self):
        """The button: all of Lmonitor starts again, with the part beside the clock (and it is tried again even if it crashed today)."""
        try:
            os.remove(_file("core_crashes.txt"))
        except OSError:
            pass
        if WinApi.relaunch_as_admin("--again"):
            core.tell("End")
            QCoreApplication.quit()

    @Slot()
    def openDownload(self):
        QDesktopServices.openUrl(QUrl(updater.PAGE))

    @Slot()
    def newCode(self):
        """A new secret: one use, five minutes. Only the core and the picture on the screen know it."""
        now = time.time()
        self._new = ""
        self._code = {"secret": secrets.token_hex(32), "until": now + self.LIFE, "at": now, "url": "", "png": "",
                      "known": [p.get("id") for p in _json("phone_state.json").get("phones") or [] if isinstance(p, dict)]}
        self._ask({"pair": self._code["secret"], "until": self._code["until"]})
        self.look()

    @Slot()
    def hideCode(self):
        """The page is left or "Close" was pressed: a code nobody sees must not work any more."""
        if self._code:
            self._code = {}
            self._ask({"pair": secrets.token_hex(32), "until": 1})
            self.look()

    @Slot(str)
    def revoke(self, pid):
        self._ask({"revoke": pid})

    @Slot()
    def openNetwork(self):
        """Windows' own page: "public" or "private" is the person's decision."""
        try:
            os.startfile("ms-settings:network-status")
        except OSError:
            Logger.error("network settings")
