"""The rare jobs of LmonitorCore (1.45.0): Lmonitor.exe --job. No window, no Qt: a few seconds, then it is gone.

The core starts it three minutes after itself and every three hours, never while a game runs or the window is open (the window
does all of this itself). The app's own code decides everything here: whether a signed update waits, whether the daily check of
the PC is due, whether it is time for a cooling test. What the person should hear goes into core_news.json; the core says it."""
import json
import os
import time

from lmonitor import updater
from lmonitor.engine import AppInfo, CoolingSmart, CoolingTest, DiagRunner, Logger, Paths, ScanStore, Settings, write_file

SCAN_EVERY = 24 * 3600          # as Backend.AUTO_SCAN_EVERY
SCAN_MOST = 300                 # s a check of the PC may take


def keep(**values):
    """Settings written the short way: read, changed, saved at once (a window that opened meanwhile has its own copy)."""
    s = Settings()
    if any(s.data.get(k) != v for k, v in values.items()):
        s.data.update(values)
        s.save()


def update(latest=updater.latest):
    """-> the new version ("" = none). A mandatory one is remembered by its signed manifest, as the window does it: the core
    sees it in the settings and opens the window, which checks the signature again."""
    info = latest(AppInfo.VERSION)          # (no connection: an error, and nothing that was known is forgotten)
    old = Settings().data.get("mandatory_manifest")
    if info and old and not info.get("mandatory") and not info.get("manifest"):
        m = updater.verify_manifest(old) if isinstance(old, dict) else None
        if m and updater.is_mandatory(m, AppInfo.VERSION):
            return m["version"]             # its signed file could not be read this time: still the same mandatory update
    keep(mandatory_manifest=info["manifest"] if info and info.get("mandatory") and info.get("manifest") else None)
    return info["version"] if info else ""


def cooling(now=None, tests=None):
    """Is it time to remind of a cooling test? (Backend.cooling_due: every three months, only when switched on.)"""
    now, s = time.time() if now is None else now, Settings().data
    if not s.get("cool_remind"):
        return False
    tests = CoolingTest(None).load_all() if tests is None else tests
    if now - max([x.get("when") or 0 for x in tests] + [s.get("cool_reminded") or 0]) < CoolingSmart.REMIND:
        return False
    keep(cool_reminded=int(now))
    return True


def scan(now=None, runner=None):
    """The daily check of the PC, also once after an update (Backend.auto_scan_tick). -> was it done?"""
    now, r = time.time() if now is None else now, runner or DiagRunner(ScanStore())
    if r.when is not None and now - r.when < SCAN_EVERY and Settings().data.get("scan_ver") == AppInfo.VERSION:
        return False
    keep(scan_ver=AppInfo.VERSION)
    r.start()
    end = time.time() + SCAN_MOST
    while r.running and time.time() < end:
        time.sleep(0.5)
    return True


def run():
    news = {}
    for name, fn in (("update", update), ("cool", cooling), ("scan", scan)):
        try:
            news[name] = fn()
        except OSError as e:                    # no internet, or a file that is held: the next time
            Logger.note("job " + name, repr(e)[:120])
        except Exception:
            Logger.error("job " + name)
        if name == "cool" and any(news.values()):       # said at once, the check of the PC takes a while longer
            write_file(os.path.join(Paths.CFG_DIR, "core_news.json"), json.dumps({k: v for k, v in news.items() if v}))
    return 0
