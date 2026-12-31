"""The rare jobs of LmonitorCore (1.45.0): Lmonitor.exe --job. No window, no Qt: a few seconds, then it is gone.

The core starts it three minutes after itself and every three hours, never while a game runs or the window is open (the window
does all of this itself). The app's own code decides everything here: whether a signed update waits, whether the daily check of
the PC is due, whether it is time for a cooling test. What the person should hear goes into core_news.json; the core says it."""
import json
import os
import time

from lmonitor import updater
from lmonitor.engine import (AppInfo, CoolingSmart, CoolingTest, CoreSessions, DiagRunner, Logger, Paths, ScanStore, SessionReport, SessionSmart,
                             SessionStore, Settings, write_file)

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


CHART = 200                     # points of the phone's chart at most
RECENT = 6                      # sessions in the phone's list
RECORD = 300                    # s a session lasts at least to count for a record


def last_session(store=None, data=None):
    """The last finished game for the phone: its numbers, the player's marks and why it was like this. {} = there is none yet."""
    store, data = store or SessionStore(), Settings().data if data is None else data
    CoreSessions.adopt(store)
    rows = [x for x in store.list() if not x["summary"].get("live") and x["summary"].get("avg_fps")]
    fps = {}
    for x in rows:
        if not x["summary"].get("benchmark"):
            fps.setdefault((x["game"] or "").lower(), []).append(x["summary"]["avg_fps"])
    out = {"usuals": {g: round(sorted(v[:5])[len(v[:5]) // 2]) for g, v in fps.items() if len(v) >= SessionReport.NEED_USUAL},
           "names": dict(data.get("game_titles") or {}, **(data.get("game_names") or {}))}
    if not rows:
        return out
    out["recent"] = [dict(game=y["game"], end=y["summary"]["start"] + y["summary"]["duration"], secs=round(y["summary"]["duration"]), avg=round(p["avg_fps"]), low=None if p.get("low1") is None else round(p["low1"]))
                     for y in rows[:RECENT] for p in [SessionReport.played(y["summary"])]]
    x = rows[0]
    sm, c = SessionReport.played(x["summary"]), store.samples(x["id"]) or {}
    past = [SessionReport.played(y["summary"]) for y in reversed(rows[1:]) if y["game"] == x["game"]]
    v = SessionReport.versus(sm, [y for y in past if SessionReport.kin(sm, y)], past)["fps"]
    # a new record: the best 1% Low of this game, against at least three earlier sessions as long as RECORD; a whole FPS better, so that a game that is locked to 60 does not "win" every day
    lows = [y["low1"] for y in past if y.get("low1") and (y.get("duration") or 0) >= RECORD and not y.get("benchmark")]
    best = round(max(lows)) if len(lows) >= 3 else None
    record = best is not None and not sm.get("benchmark") and (sm.get("duration") or 0) >= RECORD and round(sm.get("low1") or 0) > best
    t, smart = c.get("t") or [], sm.get("smart") or {}
    t0, joints = (t[0] or 0) if t else 0, []
    joints = [t0 + g["at"] for g in sm.get("gaps") or []] if t else ()
    seen = SessionSmart.moments(c, (sm.get("marks") or [])[:6], sm.get("hz"), joints)
    why = [dict(en=m["text"][0], fa=m["text"][1], at=m["at"]) for m in seen]
    if smart.get("verdict"):
        en, fa = smart["verdict"]
        if any(m["kind"] != "none" for m in seen):      # not "smooth the whole time" right under a drop the player marked
            en = en.replace("The game was smooth the whole time", "Apart from that, the game was smooth")
            fa = fa.replace("بازی کل مدت روان بود", "جز این، بازی روان بود")
        why.append(dict(en=en, fa=fa))
        why += [dict(zip(("en", "fa"), tip)) for tip in SessionSmart.tips(smart)[:1]]
    step, chart = max(1, -(-len(t) // CHART)), []
    for i in range(0, len(t), step):
        got = [y for y in (c.get("fps") or [])[i:i + step] if y]
        chart.append([round((t[i] or t0) - t0), round(min(got), 1) if got else None])
    hot = [(sm[k][1], kind) for k, kind in (("c_temp", "cpu"), ("g_temp", "gpu")) if (sm.get(k) or [None, None])[1] is not None]
    top = max(hot, default=(None, "cpu"))
    r = lambda n: None if n is None else round(n)
    return dict(out, game=x["game"], end=sm["start"] + sm["duration"], secs=round(sm["duration"]), avg=r(sm.get("avg_fps")), low=r(sm.get("low1")), top=r(top[0]), topKind=top[1],
                vs=round(100 * v["diff"] / v["usual"]) if v else None, usual=v["usual"] if v else None, marks=sm.get("marks") or [], why=why, chart=chart,
                best=best, record=record)


def phone(what):
    """--job phone-map / phone-last: one file for the page on the phone (native/core/phone.h asks for it)."""
    if what == "phone-map":
        from lmonitor.qt import phonemap            # the only job that loads Qt: it reads the drawing back from its QML
        return phonemap.run()
    write_file(os.path.join(Paths.CFG_DIR, "phone_last.json"), json.dumps(last_session(), ensure_ascii=False, separators=(",", ":")))
    return 0


def run(argv=()):
    what = argv[argv.index("--job") + 1] if "--job" in argv[:-1] else ""
    if what.startswith("phone-"):
        try:
            return phone(what)
        except Exception:
            Logger.error("job " + what)
            return 1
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
