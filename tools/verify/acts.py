"""What a person does in the window, done through its own code in the Python window and in the C++ one (LMONITOR_WINDOW), on the same copy of the data: the same answers, the same files after it.
    acts.py [part]     parts: sessions, look, rest        Nothing of Windows is changed (no start-up program, no power plan, no clean-up)."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, os.path.join(ROOT, "native", "window")]
import flows                                                                  # noqa: E402
from same import first                                                        # noqa: E402
SET, SES = "backend.settings", "tools.sessions"
PARTS = {
    "sessions": ["page Sessions", "2", "= " + SES, "= tools.sessionReport(%A%)", "= tools.sessionReport(%B%)", "= tools.shareCard(%A%, false)", "= tools.shareCard(%A%, true)", "= tools.sessionSuggest(%A%)", "= tools.sessionCompare(%A%, %B%)", "= tools.sessionCompareMany(%A%, [%B%, %C%])",
                 "! tools.sessionNote(%A%, 'a note \u06cc\u0627\u062f\u062f\u0627\u0634\u062a')", "1", "= tools.sessionReport(%A%)", "file tools.sessionAiExport(%A%)", "! tools.programRename('GoWR.exe', 'My game')", "1", "= " + SES, "! tools.sessionsDelete([%C%])", "2", "= " + SES,
                 "= tools.coolingSaved", "= tools.coolingOpen((tools.coolingSaved[0] || {}).start || 0)", "= tools.coolingCompare(tools.coolingSaved.slice(0, 3).map(function (x) { return x.start }))", "! backend.forgetGame('GoWR.exe')", "= " + SET],
    "look": ["page Overlay", "2"] + [y for p in ("minimal", "custom", "card", "graph", "custom") for y in ("! backend.setOverlayPreset('%s')" % p, "= " + SET, "= [backend.overlayPreset, backend.overlayParts, backend.overlayPlaces, backend.overlayHints]")]
            + [y for x in ("setOverlayPart('gpu', false)", "setOverlayPart('gpu', true)", "keepOverlayPreset('custom')", "setHudItem(0, 'c_use', true)", "setHudItem(0, 'fps', false)", "setHudSetting(0, 'hud_size', 'l')", "resetHud(0)", "moveGroup('CPU', 1)", "moveGroup('GPU', -1)", "setShow('cpu_temp', false)",
                           "setOverlayOn(false)", "setOverlayOn(true)", "setAlertsOn(false)", "setSetting('language', 'fa')", "setSetting('ui_accent', 'green')", "setSetting('refresh', 5)", "setSetting('no_such', 5)", "setSetting('refresh', 'x')") for y in ("! backend." + x, "= " + SET)]
            + ["= backend.hudStates", "= backend.groups", "! backend.resetSettings()", "= " + SET],
    "rest": ["= backend.errorReportText()", "= backend.whatsNew", "= backend.whatsNewLatest", "= backend.tourSteps", "= backend.hudCatalog", "= backend.hudThemes", "= backend.uiAccents", "= backend.introPlan", "! backend.setNetUsageOpen(true)", "2"]
            + [y for n in (7, 30, 1) for y in ("! backend.netUsageRange(%d)" % n, "1", "= backend.netUsage")] + ["! backend.netUsagePart(1)", "1", "= backend.netUsage", "! backend.netUsageHour(3)", "1", "= backend.netUsage",
             "= [backend.keyPicker.normalOf('overlay_key'), backend.keyPicker.lookOf('Ctrl+F8'), backend.keyPicker.lookOf('')]", "! backend.keyPicker.start('mark_key')", "= [backend.keyPicker.state, backend.keyPicker.what]", "! backend.keyPicker.cancel()", "= [backend.keyPicker.state, backend.keyPicker.key]",
             "! backend.setSetting('mark_key', 'Ctrl+F7')", "! backend.keyPicker.reset('mark_key')", "= " + SET, "! backend.clearHistory()", "1", "= backend.alerts"]}
LIVE = re.compile(r"err_seen|path|when_ago|age|\.(up|rx|tx|now|total|today)$|last_check")


def run(who, part):
    d = flows.data("acts_%s_%s" % (who, part), language="en", autostart_on=False, err_seen=0, **(dict(pos="custom", x=300, y=200, ov_places={"card": {"pos": "custom", "x": 900, "y": 500, "monitor": "auto"}, "minimal": {"pos": "br", "x": 0, "y": 0, "monitor": "auto"}}) if part == "look" else {})); w = flows.Win(d); out = []; db = sqlite3.connect(os.path.join(d, "Lmonitor", "sessions.db")); ids = [r[0] for r in db.execute("select id from sessions order by id desc limit 3")]; db.close()
    env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt")); exe = os.environ.get("LMONITOR_WINDOW")
    if who == "py":
        os.environ.pop("LMONITOR_WINDOW", None)
    cmd = flows.smoke.window("--window"); env["PATH"] = os.environ["PATH"]
    if exe:
        os.environ["LMONITOR_WINDOW"] = exe
    core = subprocess.Popen([flows.CORE, "/data", d, "/quiet", "/window", subprocess.list2cmdline(cmd)], cwd=ROOT, env=env)      # beside the core, as it is always used
    try:
        w.ready(); time.sleep(1.5); sub = dict(zip(("%A%", "%B%", "%C%"), ids))
        for a in PARTS[part]:
            for k, v in sub.items():
                a = a.replace(k, str(v))
            if a.replace(".", "").isdigit():
                time.sleep(float(a))
            elif a.startswith("= "):
                r = w.js("JSON.stringify(%s)" % a[2:]); out.append((a, json.loads(r) if isinstance(r, str) and r not in ("None", "undefined") else r))
            elif a.startswith("! "):
                try:
                    w.js(a[2:]); time.sleep(.3)
                except RuntimeError as e:
                    out.append((a, "error " + str(e)[-160:]))
            elif a.startswith("file "):
                p = w.js(a[5:]); out.append((a, open(p, encoding="utf-8").read().splitlines() if p and os.path.isfile(p) else repr(p)))
            else:
                w.send(a)
        time.sleep(1.5)
    finally:
        subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10); core.wait(15); t = time.time()
        while flows.windows() and time.time() - t < 8:
            time.sleep(.1)
    f = os.path.join(d, "Lmonitor"); db = sqlite3.connect(os.path.join(f, "sessions.db")); out.append(("sessions.db", [str(r)[:3000] for t, in db.execute("select name from sqlite_master where type='table'").fetchall() for r in db.execute("select * from " + t)])); db.close()
    out.append(("settings.json", json.load(open(os.path.join(f, "settings.json"), encoding="utf-8")))); out.append(("error log", w.errors()[-600:])); return out


def main():
    bad = 0; os.environ["PATH"] += ""
    for part in [a for a in sys.argv[1:] if a in PARTS] or list(PARTS):
        a, b = run("py", part), run("cpp", part); n = 0
        for (k, x), (_, y) in zip(a, b):
            where = first(x, y)
            near = re.search(r"(0\.\d+) / (0\.\d+)$", where or "")                  # (a place on the screen: less than a pixel apart)
            if where and not (near and abs(float(near[1]) - float(near[2])) < .001) and not LIVE.search(where.split(":")[0]):
                n += 1; print("  %s\n      %s" % (k[:110], where[:420]))
        print("%s: %d answers, %d not the same" % (part, len(a), n), flush=True); bad += n
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
