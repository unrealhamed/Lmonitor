"""python tools/dev.py verify [--quick] [--only part,part] [--soak MINUTES] [--wait MINUTES]
Everything about Lmonitor that a program can check, one report: _verify/report/index.html (Persian; stays on this PC).
  --quick   during work: the unit tests, made-up PCs, the overlay's numbers, two of the eight picture sets (about 2 minutes, takes no screen)
  --stop    ends at the first part that fails (the run is red then anyway)
  full      before every report and every build: all of it (about 90 minutes and the two hours). The parts that take the screen wait until nobody has touched the PC for a minute.
The end is 0 only when every part ran and passed. A part that could not run is not passed. See tools/verify/README.md."""
import concurrent.futures as cf
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); R = os.path.join(V, "report")
sys.path[:0] = [HERE, os.path.join(ROOT, "native", "core")]
PY = sys.executable
FA = {"phone": "صفحه‌ی گوشی در مرورگر واقعی", "android": "اپ اندروید روی شبیه‌ساز: نصب، QR، هشدار، به‌روزرسانی، عکس‌ها، هزینه", "phonecost": "هزینه‌ی گوشی برای کامپیوتر", "build": "ساخت هسته از همین سورس", "unit": "آزمون‌های واحد (Python)", "core": "محاسبه‌های هسته C++ برابر موتور Python", "hardware": "کامپیوترهای ساختگی و بازپخش بازی واقعی", "numbers": "عددهای اورلی برابر سنسور", "records": "ضبط بازی",
      "upgrade": "ارتقا از 1.44.0 و به‌روزرسان", "pictures": "عکس همه‌ی صفحه‌ها در برابر عکس‌های تأییدشده", "settings": "هر صفحه و هر تنظیم در پنجره‌ی واقعی", "flows": "رفتار پنجره و هسته", "screen": "اورلی واقعاً روی صفحه", "clock": "فرکانس کارت بعد از بستن پنجره",
      "window": "مصرف پنجره در برابر 1.44.0", "beside": "بی‌اثر روی بازی، قفل 60 FPS: همه‌ی ظاهرها، و مصرف در برابر 1.44.0", "full": "بی‌اثر روی بازی، کارت کاملاً پر: همه‌ی ظاهرها، ضبط روشن و خاموش", "smooth": "پنجره گیر نمی‌کند", "idle": "وقتی چیزی دیده نمی‌شود", "cooling": "آزمون خنک‌کاری از شروع تا پایان", "soak": "کار طولانی با اورلی و ضبط", "bugs": "باگ‌های گزارش‌شده؛ هر کدام با آزمون خودش"}
NOT = ["نصب و حذف واقعی با نصب‌کننده: به یک Windows تمیز نیاز دارد (Windows Sandbox روی این کامپیوتر فعال نیست). داده و تنظیمات روی کپی آزموده شده‌اند.",
       "دمای پردازنده، FPS واقعی از Windows و بعضی فن‌ها: به دسترسی مدیر نیاز دارند؛ اینجا با خوانش ساختگی یا ضبط‌شده آزموده شده‌اند.",
       "قطعه‌های واقعی AMD و Intel: اینجا فقط نمونه‌ی ساختگی دارند.", "حس G-SYNC در یک بازی واقعی: عددها اندازه گرفته می‌شوند، حس را فقط انسان می‌فهمد."]
SCREEN = ("settings", "phonecost", "flows", "screen", "clock", "window", "smooth", "idle", "cooling", "beside", "full")


def sh(cmd, secs, env=None, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, env=dict(os.environ, PYTHONIOENCODING="utf-8", **(env or {})), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=secs); return r.returncode, r.stdout + r.stderr


def build():
    c, o = sh([PY, os.path.join(ROOT, "tools", "build_core.py")], 300); return [("LmonitorCore.exe is made from this source", c == 0, o.strip()[-300:] if c else o.strip().splitlines()[-2], [])]


def tidy():
    """The folders of earlier test runs in Windows' Temp go away (2500 of them, 7 GB, on 2026-12-31). Those of the last hour may still be in use."""
    for e in os.scandir(tempfile.gettempdir()):
        try:
            if re.match(r"(lmonitor_(tests|hw|upd|new|shot|perf|p6|sim)|lm_[a-z]+|lm\d+s?)_", e.name) and e.is_dir(follow_symlinks=False) and time.time() - e.stat().st_mtime > 3600:
                shutil.rmtree(e.path, ignore_errors=True)
        except OSError:
            pass


def unit():
    tidy()
    def one(p):
        for again in (True, False):
            try:
                c, o = sh([PY, "-u", p], 280, {"APPDATA": tempfile.mkdtemp(prefix="lmonitor_tests_")}); break
            except subprocess.TimeoutExpired:
                c, o = 1, "no end after 280 s"
        bad = c != 0 or re.search(r"^FAIL |\b[1-9]\d* failed|FAILED: [1-9]|Traceback", o, re.M); w = [ln for ln in o.splitlines() if ln.startswith("FAIL") or "Error" in ln][:4]
        return os.path.basename(p)[:-3], not bad, "; ".join(w) if bad else (re.findall(r"\d+ passed|Ran \d+ tests?", o) or [""])[-1], []
    with cf.ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 4) // 3))) as ex:
        every = sorted(glob.glob(os.path.join(ROOT, "tests", "test_*.py"))); alone = [p for p in every if "test_phase68" in p]
        out = list(ex.map(one, [p for p in every if p not in alone]))
    out += [one(p) for p in alone]                  # the updater's script in it ends every LmonitorCore.exe, also those that tests 130 and 133 talk to
    c, o = sh([PY, os.path.join(ROOT, "tools", "dev.py"), "check"], 200); return out + [("dev.py check (syntax, names, QML)", c == 0, "" if c == 0 else o[-400:], [])]


def core():
    c, o = sh([PY, os.path.join(ROOT, "native", "core", "check.py")], 120)
    return [(ln.split("  ")[0].split(":")[0].strip(), not re.search("DIFFERENT|BROKEN|WRONG", ln), " ".join(ln.split())[:200], []) for ln in o.splitlines() if re.search(r"\b(same|DIFFERENT|BROKEN|right|WRONG)\b", ln)] + [("check.exe and the Python engine agree", c == 0 and "Traceback" not in o, "" if c == 0 else o[-300:], [])]


def hardware():
    import replay
    names = list(replay.PCS) + ["mine"]

    def one(n):
        c, o = sh([PY, os.path.join(HERE, "hardware.py"), n], 120, {"LMONITOR_TRACE": os.path.join(V, "trace.json")}); i = o.find("RESULT")
        return [("%s: %s" % (n, a), b, w[:300] if not b else "", []) for a, b, w in json.loads(o[i + 6:].splitlines()[0])] if i >= 0 else [(n, False, o[-400:], [])]
    with cf.ThreadPoolExecutor(6) as ex:
        return [x for r in ex.map(one, names) for x in r]


def lines(script, *a, secs=400):
    """A part that runs as its own program and prints ok / FAIL lines."""
    c, o = sh([PY, os.path.join(HERE, script), *a], secs); out = []
    for ln in o.splitlines():
        m = re.match(r"(ok  |FAIL) (.+?)(?: \| (.*))?$", ln)
        if m:
            out.append((m[2], m[1] == "ok  ", m[3] or "", []))
    return out if out and "Traceback" not in o else out + [(script + " " + " ".join(a), False, o[-600:], [])]


def settings():
    c, o = sh([PY, os.path.join(ROOT, "tests", "ui_smoke", "smoke.py")], 700); out = [(ln[6:].split(" - ")[0], ln.startswith("ok"), ln[6:].partition(" - ")[2], []) for ln in o.splitlines() if ln.startswith(("ok    ", "FAIL  "))]
    return out + [("the whole run", c == 0 and len(out) > 20, "" if c == 0 else o[-400:], [])]


def bugs(res):
    """Every bug somebody reported (bugs.json) has a check that ran and passed."""
    out = []
    for words, part, check in json.load(open(os.path.join(HERE, "bugs.json"), encoding="utf-8")):
        if part in res:
            hit = [x for x in res[part][0] if check in x[0]]; out.append((words, bool(hit) and all(x[1] is True for x in hit), "%s: %s" % (part, check if hit else check + " - NO SUCH CHECK"), []))
    return out


def screen():
    out = lines("overlay.py", "screen"); return [(n, ok, w, [p for p in [os.path.join(V, "ov", "screen_%s.png" % n.rsplit(" ", 1)[-1])] if os.path.exists(p)]) for n, ok, w, _ in out]


def pictures(quick):
    import pictures as p
    return p.check(quick)


def wait_free(minutes, say):
    import sim_test as S
    t = time.time(); told = False
    while S.names() & {"gowr.exe", "cod.exe", "lmonitor.exe", "lmonitorcore.exe"} or S.idle() < 60000:
        if time.time() - t > minutes * 60:
            return False
        if not told:
            say("... waits until nobody uses the PC (or Lmonitor / a game is closed)"); told = True
        time.sleep(3)
    return True


def report(res, t0, quick):
    os.makedirs(R, exist_ok=True); e = html.escape; n = sum(len(r) for r, _ in res.values()); bad = [(k, x) for k, (r, _) in res.items() for x in r if x[1] is not True]; body = []
    for k, (r, secs) in res.items():
        good = sum(x[1] is True for x in r); ok = good == len(r) and r; rows = []
        for i, (name, passed, words, pics) in enumerate(sorted(r, key=lambda x: x[1] is True)):
            im = ""
            for j, q in enumerate(pics):
                f = "%s_%d_%d.png" % (k, i, j); shutil.copy2(q, os.path.join(R, f)); im += '<a href="%s"><img src="%s" loading="lazy"></a>' % (f, f)
            rows.append('<tr class="%s"><td>%s</td><td dir="ltr">%s</td><td dir="ltr">%s</td></tr>' % ("g" if passed is True else "b", "✅️" if passed is True else "❌️" if passed is False else "⏳", e(name), e(words) + ('<div class="p">%s</div>' % im if im else "")))
        body.append('<details %s><summary>%s %s <span>%d از %d · %d ثانیه</span></summary><table>%s</table></details>' % ("" if ok else "open", "✅️" if ok else "❌️", e(FA.get(k, k)), good, len(r), secs, "".join(rows)))
    missing = [] if quick is False else [FA[k] for k in FA if k not in res]
    head = "همه سبز" if not bad else "%d مورد رد شد" % len(bad)
    open(os.path.join(R, "index.html"), "w", encoding="utf-8").write('''<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>Lmonitor verify</title><meta name="viewport" content="width=device-width"><style>
body{font:15px/1.7 "Segoe UI",Tahoma,sans-serif;background:#0f1116;color:#e8eaf0;margin:0 auto;max-width:1100px;padding:24px}h1{font-size:24px;margin:0}p{color:#a5abba}details{background:#181b23;border:1px solid #2a2f3b;border-radius:12px;margin:10px 0;padding:10px 16px}
summary{cursor:pointer;font-weight:600}summary span{color:#8f96a8;font-weight:400;margin-inline-start:10px}table{width:100%%;border-collapse:collapse;margin-top:8px;font-size:13px}td{border-top:1px solid #262b36;padding:5px 8px;vertical-align:top;text-align:left;word-break:break-word}td:first-child{width:30px}.b td{background:#2a1a1c}
.p img{max-height:190px;max-width:32%%;margin:6px 6px 0 0;border-radius:6px}li{margin:4px 0}</style><h1>%s <bdi dir="ltr">Lmonitor %s</bdi>: <bdi>%s</bdi></h1><p>%s · %d بررسی · %d دقیقه · %s</p>%s<h2>چه چیزی خودکار آزموده نشد</h2><ul>%s</ul></html>''' % (
        "✅️" if not bad else "❌️", e(version()), head, time.strftime("%Y-%m-%d %H:%M"), n, (time.time() - t0) / 60, "کوتاه (حین کار)" if quick else "کامل", "".join(body), "".join("<li>%s</li>" % e(x) for x in ([("اجرا نشد: " + "، ".join(missing))] if missing else []) + NOT)))
    json.dump({"when": time.time(), "quick": bool(quick), "commit": sh(["git", "rev-parse", "--short", "HEAD"], 20)[1].strip(), "clean": not sh(["git", "status", "--porcelain"], 20)[1].strip(), "failed": [(k, x[0], x[2]) for k, x in bad], "checks": n, "parts": {k: [sum(x[1] is True for x in r), len(r), round(s)] for k, (r, s) in res.items()}},
              open(os.path.join(R, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return bad


def source_mark():
    """One number for everything that goes into Lmonitor (tests and notes left out)."""
    import hashlib
    h = hashlib.sha256(); fs = sh(["git", "ls-files", "-co", "--exclude-standard", "lmonitor", "native/core", "android", "assets", "scripts"], 30)[1].splitlines()
    for f in sorted(set(fs)):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p) and "/data/" not in f.replace("lmonitor/data/", ""):
            h.update(f.encode() + b"\0" + open(p, "rb").read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def version():
    return re.search(r'VERSION = "([^"]+)"', open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read())[1]


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(__doc__); return 0
    val = lambda k, d: float(argv[argv.index(k) + 1]) if k in argv else d; quick = "--quick" in argv; only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None; t0 = time.time(); res = {}
    if not os.path.isdir(os.path.join(V, "base")):
        print("No approved pictures here yet: python tools/verify/pictures.py freeze, then: pictures.py base <folder of the approved source>"); return 2
    mark = source_mark(); say = lambda x: print(x, flush=True); shutil.rmtree(R, ignore_errors=True)
    parts = {"build": build, "core": core, "hardware": hardware, "phone": lambda: lines("phone.py", "--quick"), "phonecost": lambda: lines("phone.py", "cost"), "android": lambda: lines("android.py", secs=1500), "numbers": lambda: lines("overlay.py", "numbers"), "records": lambda: lines("overlay.py", "records"), "upgrade": lambda: lines("upgrade.py"), "unit": unit, "pictures": lambda: pictures(quick),
             "flows": lambda: lines("flows.py"), "screen": screen, "clock": lambda: lines("perf.py", "clock", secs=400 + 480 * 60), "window": lambda: lines("perf.py", "window", secs=1500), "settings": settings, "beside": lambda: lines("effect.py", "60", "3", secs=6000 + 240 * 60), "full": lambda: lines("effect.py", "free", "3", secs=6000 + 240 * 60), "smooth": lambda: lines("smooth.py", "ui"), "idle": lambda: lines("smooth.py", "idle"), "cooling": lambda: lines("cooling.py", secs=1000), "soak": lambda: lines("soak.py", str(val("--soak", 120)), secs=int(val("--soak", 120) * 60 + 300))}
    names = [k for k in parts if (only is None or k in only) and not (quick and only is None and k in SCREEN + ("records", "upgrade", "soak"))]

    def do(k):
        t = time.time()
        try:
            r = parts[k]()
        except Exception:
            r = [(k, False, traceback.format_exc()[-700:], [])]
        res[k] = (r, time.time() - t); b = [x for x in r if x[1] is not True]
        say("%-9s %s  %d of %d  (%d s)" % (k, "ok    " if not b else "FAILED", len(r) - len(b), len(r), time.time() - t))
        for x in b[:12]:
            say("     %s | %s" % (x[0], x[2][:300]))
    if "build" in names:
        do("build")
    # nothing of these measures time or cost and none touches another's files: side by side. Whatever measures runs alone, after them (SCREEN, soak)
    together = [k for k in ("settings", "phone", "pictures", "unit", "upgrade", "records", "numbers", "hardware", "core") if k in names]
    if "settings" in names and not wait_free(val("--wait", 240), say):
        together.remove("settings"); res["settings"] = ([("settings", None, "somebody used the PC the whole time: not run", [])], 0)
    together += [k for k in ("android",) if k in names]
    last = [k for k in together if k in ("phone", "android", "upgrade", "numbers", "records")]    # upgrade, and test_phase68 in unit: the updater's script ends every LmonitorCore.exe, as the real one does; numbers: looks at moments, a busy PC moves them
    with cf.ThreadPoolExecutor(8) as ex:
        list(ex.map(do, [k for k in together if k not in last]))
    for k in last:
        do(k)
    red = lambda: "--stop" in argv and any(x[1] is not True for r, _ in res.values() for x in r)      # it cannot pass any more: no hours for nothing
    for k in SCREEN[1:]:
        if k in names and not red():
            if wait_free(val("--wait", 240), say):
                do(k)
            else:
                res[k] = ([(k, None, "somebody used the PC the whole time: not run", [])], 0); say("%-9s NOT RUN" % k)
    if "soak" in names and not red():
        do("soak")
    if only is None:
        res["bugs"] = (bugs(res), 0); b = [x for x in res["bugs"][0] if x[1] is not True]; say("%-9s %s  %d of %d" % ("bugs", "ok    " if not b else "FAILED", len(res["bugs"][0]) - len(b), len(res["bugs"][0])))
    bad = report({k: res[k] for k in FA if k in res}, t0, quick or only is not None)
    p = os.path.join(V, "passes.json"); old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []
    old.append({"when": time.strftime("%Y-%m-%d %H:%M"), "full": not quick and only is None, "soak": val("--soak", 120) if "soak" in names else 0, "ok": not bad and mark == source_mark(), "source": mark})
    json.dump(old[-60:], open(p, "w", encoding="utf-8"), indent=1); say("%s   %s" % ("ALL PASSED" if not bad else "%d FAILED" % len(bad), os.path.join(R, "index.html"))); return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
