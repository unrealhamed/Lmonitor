"""From 1.44.0 to this version with real data (the frozen copy): every setting, session, history and cooling test is still there afterwards, also when the older version comes back.
And the updater when the network is slow, gone, or brings a wrong file. The installer itself needs a clean Windows (Windows Sandbox): not tested here, and the report says so."""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); OLD = os.environ.get("LMONITOR_144") or r"D:\Desktop\Lmonitor"
READ = """
import json, os, sys, hashlib
sys.path.insert(0, os.getcwd())
{first}
from lmonitor.engine import Settings, SessionStore, Paths
s = Settings(); st = SessionStore(os.path.join(Paths.CFG_DIR, "sessions.db")); ls = st.list()
print("RESULT" + json.dumps({{"set": {{k: s[k] for k in s.DEFAULTS}}, "ses": [[x["id"], x["game"], x["start"], x["duration"]] for x in ls],
    "rows": {{str(x["id"]): hashlib.md5(json.dumps(st.samples(x["id"]), sort_keys=True).encode()).hexdigest() for x in ls[:12]}}}}, default=str))
"""


def ask(root, d, first=""):
    r = subprocess.run([sys.executable, "-c", READ.format(first=first)], cwd=root, env=dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8"), capture_output=True, text=True, encoding="utf-8", timeout=90)
    if "RESULT" not in r.stdout:
        raise RuntimeError((r.stdout + r.stderr)[-600:])
    return json.loads(r.stdout[r.stdout.index("RESULT") + 6:])


def files(d):
    return {f: hashlib.md5(open(os.path.join(d, f), "rb").read()).hexdigest() for f in ("cooling_tests.json", "baseline.json", "changes.json", "scans.json", "parts_history.json", "netmeter_today.json") if os.path.exists(os.path.join(d, f))}


def run():
    out = []; chk = lambda n, ok, w="": out.append((n, bool(ok), str(w), []))
    d = os.path.join(V, "up"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(V, "profile"), d); L = os.path.join(d, "Lmonitor")
    s = json.load(open(os.path.join(L, "settings.json"), encoding="utf-8")); s.update(alert_cpu=87, alpha=55, ui_accent="violet", overlay_key="Ctrl+F8", x=321, y=123, pos="custom"); json.dump(s, open(os.path.join(L, "settings.json"), "w", encoding="utf-8"))
    old, f0 = ask(OLD, d), files(L); net = sqlite3.connect(os.path.join(L, "netmeter.db")); q = lambda c: {t: c.execute("select count(*) from " + t).fetchone()[0] for t, in c.execute("select name from sqlite_master where type='table'").fetchall()}; n0 = q(net); net.close()
    new = ask(ROOT, d, "from lmonitor import launcher; from lmonitor.engine import Paths; assert launcher.prepare(Paths.CFG_DIR)")
    lost = [k for k in old["set"] if k in new["set"] and new["set"][k] != old["set"][k]]
    chk("1.44.0 -> now: every setting is as it was", not lost, ", ".join("%s: %s -> %s" % (k, old["set"][k], new["set"][k]) for k in lost) or "%d settings" % len(old["set"]))
    chk("no setting of 1.44.0 disappeared", set(old["set"]) <= set(new["set"]), sorted(set(old["set"]) - set(new["set"])))
    chk("every session is there with its readings", new["ses"] == old["ses"] and new["rows"] == old["rows"] and len(new["ses"]) > 5, "%d sessions" % len(new["ses"]))
    # the core writes into the same files for some seconds
    subprocess.run([os.path.join(ROOT, "native", "core", "LmonitorCore.exe"), "--startup", "/quiet", "/data", d, "/name", "Vup", "/window", "none --window", "/for", "6"], timeout=40)
    after = ask(ROOT, d); chk("also after the core has run on them", after["ses"] == old["ses"] and after["rows"] == old["rows"] and after["set"] == new["set"])
    chk("cooling tests, histories and lists untouched", files(L) == f0, [k for k in f0 if files(L).get(k) != f0[k]])
    net = sqlite3.connect(os.path.join(L, "netmeter.db")); n1 = q(net); net.close(); chk("network history kept", all(n1.get(t, 0) >= n for t, n in n0.items() if n > 5), "%s -> %s" % (n0, n1))
    back = ask(OLD, d); lost = [k for k in old["set"] if back["set"][k] != old["set"][k]]
    chk("back to 1.44.0: it reads everything too", not lost and back["ses"] == old["ses"], ", ".join(lost))
    # a new PC: nothing there yet
    e = tempfile.mkdtemp(prefix="lmonitor_new_"); x = ask(ROOT, e, "from lmonitor import launcher; from lmonitor.engine import Paths; launcher.prepare(Paths.CFG_DIR)"); chk("a new install begins with the standard settings", x["ses"] == [] and os.path.exists(os.path.join(e, "Lmonitor", "settings.json")))
    # broken settings (a power cut)
    open(os.path.join(L, "settings.json"), "w").write('{"on": tru'); x = ask(ROOT, d); chk("a broken settings file does not stop it", x["ses"] == old["ses"])
    # ---- the updater
    sys.path.insert(0, ROOT)
    from lmonitor import updater
    from tools import fake_update as fu
    fu.SIZE = 3 * 1024 * 1024; import time; nap = time.sleep; fu.time = type("T", (), {"sleep": staticmethod(lambda t: nap(min(t, .4)))})
    info = {"version": "9.9.9", "name": "Lmonitor_Setup_9.9.9.exe", "size": fu.SIZE, "sha256": "0" * 64, "mandatory": True, "signed": True, "url": "https://github.com/simulated"}

    def off(req, timeout=None):
        raise ConnectionError("simulated: no connection")
    for mode in ("slow", "stall", "lost", "offline", "bad"):
        f, seen = tempfile.mkdtemp(prefix="lmonitor_upd_"), []
        try:
            updater.download(info, f, off if mode == "offline" else lambda r, timeout=None: fu.Body(mode), lambda a, b: seen.append(a)); err = None
        except Exception as x:
            err = x
        chk("updater, %s: nothing is installed, nothing stays behind" % mode, err is not None and os.listdir(f) == [] and (mode == "offline" or seen and seen == sorted(seen)), type(err).__name__)
    good = hashlib.sha256(bytes(fu.SIZE)).hexdigest(); f = tempfile.mkdtemp(prefix="lmonitor_upd_"); p = updater.download(dict(info, sha256=good), f, lambda r, timeout=None: fu.Body("x"))
    chk("updater, slow line and the right file: it is taken", updater.file_matches(p, fu.SIZE, good))
    return out


if __name__ == "__main__":
    for n, ok, words, _ in run():
        print("ok  " if ok else "FAIL", n, "|", words)
