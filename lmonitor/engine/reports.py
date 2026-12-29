"""Lmonitor engine - Report building and the saved reports.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import re
import sys
import threading
import time
from lmonitor.engine.base import Logger, Paths
from lmonitor.engine.appinfo import AppInfo
from lmonitor.engine.coolingsmart import CoolingSmart
from lmonitor.engine.diag import DiagAnalyzer


class ReportBuilder:
    """Builds one report from what was measured: the last Diagnostics scans,
    the game sessions and the Optimizer / Storage change log.
"""
    SESSIONS_SHOWN = 10

    @staticmethod
    def compare_scans(old, new):
        """Issues by id: resolved / new / worse / better / unchanged."""
        rank = DiagAnalyzer.ORDER
        o = {i["id"]: i for i in old.get("issues", [])}
        n = {i["id"]: i for i in new.get("issues", [])}
        out = {"resolved": [], "new": [], "worse": [], "better": [], "unknown": [],
               "same": 0}
        for k, i in n.items():
            if k not in o:
                if i["sev"] in ("warn", "notice"):
                    out["new"].append(i["title"])
                continue
            if i["sev"] == "unknown":
                out["unknown"].append(i["title"])       # could not be checked now
                continue
            if o[k]["sev"] == "unknown":
                if i["sev"] in ("warn", "notice"):
                    out["new"].append(i["title"])
                continue
            a, b = rank[o[k]["sev"]], rank[i["sev"]]
            if b < a and i["sev"] in ("warn", "notice"):
                out["worse"].append(i["title"])
            elif b > a and o[k]["sev"] in ("warn", "notice"):
                out["resolved" if i["sev"] in ("ok", "info") else "better"].append(i["title"])
            else:
                out["same"] += 1
        for k, i in o.items():
            if k not in n and i["sev"] in ("warn", "notice"):
                out["resolved"].append(i["title"])
        return out

    @staticmethod
    def compare_sessions(old, new):
        """Differences between two session summaries of the same game."""
        def pick(s, key, idx=None):
            v = s.get(key)
            if idx is not None and isinstance(v, list):
                v = v[idx] if len(v) > idx else None
            return v
        rows = []
        for label, key, idx, unit, better in (
                ("Average FPS", "avg_fps", None, "", "up"),
                ("1% Low FPS", "low1", None, "", "up"),
                ("0.1% Low FPS", "low01", None, "", "up"),
                ("GPU temperature (max)", "g_temp", 1, " °C", "down"),
                ("CPU temperature (max)", "c_temp", 1, " °C", "down")):
            a, b = pick(old, key, idx), pick(new, key, idx)
            if a is None or b is None:
                rows.append({"label": label, "old": a, "new": b, "delta": None,
                             "verdict": "not comparable"})
                continue
            d = b - a
            same = abs(d) < max(0.5, abs(a) * 0.03)     # within 3 %: no change
            verdict = "about the same" if same else (
                "better" if (d > 0) == (better == "up") else "worse")
            rows.append({"label": label, "old": a, "new": b, "delta": d,
                         "unit": unit, "verdict": verdict})
        return rows

    @classmethod
    def latest_session_pair(cls, sessions):
        """The newest session and the one before it for the same game."""
        ss = sorted(sessions, key=lambda s: s["start"])
        for s in reversed(ss):
            prev = [p for p in ss if p["game"] == s["game"] and p["start"] < s["start"]]
            if prev:
                return prev[-1], s
        return None

    @classmethod
    def build(cls, scans, sessions, changes, app_version="", now=None):
        now = time.time() if now is None else now
        last = scans[-1] if scans else None
        issues = last["issues"] if last else []
        rep = {"generated": now, "app": "Lmonitor " + app_version,
               "scan_time": last["t"] if last else None,
               "issues": [i for i in issues if i["sev"] != "ok"],
               "ok_count": sum(1 for i in issues if i["sev"] == "ok"),
               "scan_changes": None, "session_changes": None,
               "sessions": [], "changes": []}
        if len(scans) >= 2:
            a, b = scans[-2], scans[-1]
            rep["scan_changes"] = dict(cls.compare_scans(a, b), before=a["t"], after=b["t"])
            rep["scan_changes"]["made_between"] = [
                c["title"] for c in changes
                if a["t"] <= c["t"] <= b["t"] and c.get("status") == "applied"]
        pair = cls.latest_session_pair(sessions)
        if pair:
            o, n = pair
            rep["session_changes"] = {
                "game": n["game"], "before": o["start"], "after": n["start"],
                "rows": cls.compare_sessions(o["summary"], n["summary"])}
        for s in sorted(sessions, key=lambda s: -s["start"])[:cls.SESSIONS_SHOWN]:
            sm = s["summary"]
            rep["sessions"].append({
                "game": s["game"], "start": s["start"], "duration": max(0, s["duration"] - (sm.get("paused") or 0)),
                "avg_fps": sm.get("avg_fps"), "low1": sm.get("low1"),
                "low01": sm.get("low01"),
                "findings": [f for f in sm.get("findings", [])
                             if f["sev"] in ("warn", "notice", "unknown")]})
        rep["changes"] = [{"t": c["t"], "title": c["title"], "before": c.get("before", ""),
                           "after": c.get("after", ""), "status": c.get("status", "")}
                          for c in reversed(changes[-30:])]
        return rep

    # ---- export
    @staticmethod
    def redact(text):
        """Hide the Windows user name in paths (C:\\Users\\name -> C:\\Users\\<user>)."""
        return re.sub(r"(?i)([A-Z]:[\\/]+Users[\\/]+)(?:[^\\/\"'<>|:*?\r\n]+(?=[\\/])|[^\\/\s\"'<>]+)", r"\1<user>", text)

    @classmethod
    def to_json(cls, rep):
        return cls.redact(json.dumps(rep, indent=2, ensure_ascii=False))

    @classmethod
    def to_html(cls, rep):
        import html
        e = lambda x: html.escape(str(x if x is not None else "-"))
        tm = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "-"
        f1 = lambda v: "-" if v is None else f"{v:.0f}"
        parts = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lmonitor report</title><style>
:root{{--bg:#fff;--card:#f4f5f7;--tx:#16181d;--dim:#5b6270;--ok:#1b8a3a;--warn:#c2410c;--note:#a16207}}
@media (prefers-color-scheme:dark){{:root{{--bg:#131417;--card:#1d1f24;--tx:#eceef2;--dim:#9aa1ad;--ok:#4ade80;--warn:#fb923c;--note:#facc15}}}}
body{{background:var(--bg);color:var(--tx);font:15px/1.5 Segoe UI,system-ui,sans-serif;margin:0;padding:24px 16px}}
main{{max-width:860px;margin:auto}}h1{{margin:0 0 4px}}h2{{margin:28px 0 8px;font-size:18px}}
.dim{{color:var(--dim)}}.card{{background:var(--card);border-radius:12px;padding:14px 16px;margin:10px 0}}
.big{{font-size:44px;font-weight:700}}table{{width:100%;border-collapse:collapse}}
td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid rgba(128,128,128,.25);vertical-align:top}}
.warn{{color:var(--warn)}}.notice{{color:var(--note)}}.ok{{color:var(--ok)}}
</style></head><body><main>
<h1>Lmonitor report</h1><div class="dim">{e(rep['app'])} · generated {tm(rep['generated'])}
 · last scan {tm(rep['scan_time'])}</div>
"""]
        # 1.41.0: no 0-100 health score (it contradicted the PC check's part grades); the findings follow
        sy = rep.get("system")
        if sy:
            parts.append("<h2>This PC</h2><div class=\"card\"><table>")
            for k, v in (("Processor", sy.get("cpu")), ("Graphics card", sy.get("gpu")),
                         ("Graphics driver", sy.get("gpu_driver")),
                         ("Memory (RAM)", "%s GB" % sy["ram_gb"] if sy.get("ram_gb") else None),
                         ("VRAM", "%s GB" % sy["vram_gb"] if sy.get("vram_gb") else None),
                         ("Windows", sy.get("windows")),
                         ("Lmonitor runs as administrator", "yes" if sy.get("admin") else "no (CPU sensors need it)")):
                parts.append(f"<tr><td>{e(k)}</td><td>{e(v or 'not known')}</td></tr>")
            parts.append("</table></div><h2>Sensors</h2><div class=\"card\"><table>")
            for k, v in (sy.get("sensors") or {}).items():
                c = "ok" if v == "available" else "warn"
                parts.append(f'<tr><td>{e(k)}</td><td class="{c}">{e(v)}</td></tr>')
            parts.append('</table><div class="dim">"Not available" values are never shown as zero '
                         'anywhere in Lmonitor.</div></div><h2>Lmonitor\'s own errors</h2><div class="card">')
            if sy.get("errors"):
                parts.append(f'<div>{e(sy["error_count"])} logged (newest last):</div><ul>'
                             + "".join(f"<li>{e(x)}</li>" for x in sy["errors"]) + "</ul>")
            else:
                parts.append('<div class="ok">None logged.</div>')
            parts.append("</div>")
        parts.append("<h2>Issues</h2>")
        if not rep["issues"]:
            parts.append(f'<div class="card ok">No warnings or notices ({rep["ok_count"]} checks OK).</div>')
        for i in rep["issues"]:
            ev = "".join(f"<li>{e(x)}</li>" for x in i.get("evidence", []))
            parts.append(f'<div class="card"><b class="{e(i["sev"])}">{e(DiagAnalyzer.SEV_WORD.get(i["sev"], i["sev"]))}</b> · '
                         f'<b>{e(i["title"])}</b> <span class="dim">({e(i["area"])})</span>'
                         f'<ul>{ev}</ul><div>{e(i["explain"])}</div>'
                         f'<div class="dim">Safe fix: {e(i["fix"])}</div></div>')
        sc_ch = rep.get("scan_changes")
        parts.append("<h2>Before / after (last two scans)</h2>")
        if not sc_ch:
            parts.append('<div class="card dim">Needs two scans.</div>')
        else:
            def li(lbl, xs, cls_):
                return (f'<tr><td>{lbl}</td><td class="{cls_}">{e(", ".join(xs)) if xs else "-"}</td></tr>')
            parts.append(f'<div class="card dim">{tm(sc_ch["before"])} → {tm(sc_ch["after"])}</div><table>'
                         + li("Resolved", sc_ch["resolved"], "ok") + li("Better", sc_ch["better"], "ok")
                         + li("New", sc_ch["new"], "warn") + li("Worse", sc_ch["worse"], "warn")
                         + li("Could not be checked now", sc_ch["unknown"], "")
                         + li("Changes made in between", sc_ch["made_between"], "")
                         + f'<tr><td>Unchanged</td><td>{sc_ch["same"]}</td></tr></table>')
        parts.append("<h2>Game sessions</h2>")
        if rep["sessions"]:
            parts.append("<table><tr><th>Game</th><th>Date</th><th>Length</th><th>Avg FPS</th><th>1% Low</th><th>0.1% Low</th></tr>")
            for s in rep["sessions"]:
                parts.append(f'<tr><td>{e(s["game"])}</td><td>{tm(s["start"])}</td>'
                             f'<td>{int(s["duration"] // 60)} min</td><td>{f1(s["avg_fps"])}</td>'
                             f'<td>{f1(s["low1"])}</td><td>{f1(s["low01"])}</td></tr>')
                for fd in s["findings"]:
                    parts.append(f'<tr><td></td><td colspan="5" class="{e(fd["sev"])}">{e(fd["title"])}: {e(fd["text"])}</td></tr>')
            parts.append("</table>")
        else:
            parts.append('<div class="card dim">No sessions recorded.</div>')
        sn = rep.get("session_changes")
        if sn:
            parts.append(f'<h2>Latest vs previous session: {e(sn["game"])}</h2><table>'
                         "<tr><th></th><th>Before</th><th>After</th><th>Result</th></tr>")
            for r in sn["rows"]:
                parts.append(f'<tr><td>{e(r["label"])}</td><td>{f1(r["old"])}</td><td>{f1(r["new"])}</td>'
                             f'<td>{e(r["verdict"])}</td></tr>')
            parts.append("</table>")
        parts.append("<h2>Changes made with Lmonitor</h2>")
        if rep["changes"]:
            parts.append("<table><tr><th>When</th><th>Change</th><th>Before → After</th><th>Status</th></tr>")
            for c in rep["changes"]:
                parts.append(f'<tr><td>{tm(c["t"])}</td><td>{e(c["title"])}</td>'
                             f'<td>{e(c["before"])} → {e(c["after"])}</td><td>{e(c["status"])}</td></tr>')
            parts.append("</table>")
        else:
            parts.append('<div class="card dim">Nothing changed yet.</div>')
        parts.append('<p class="dim">Created locally by Lmonitor. Nothing was uploaded. '
                     'Windows user names in paths are hidden.</p></main></body></html>')
        return cls.redact("".join(parts))


class Reports:
    """Builds and saves reports in a worker thread (the window polls .busy)."""

    def __init__(self, scans, sessions, log):
        self.scans, self.sessions, self.log = scans, sessions, log
        self.system = lambda: None          # the backend gives "This PC" (hardware, sensors)
        self.report = None
        self.busy, self.version, self.last = False, 0, None
        self.checking = False               # the check of the PC check page runs (Tools.pcCheck)

    @staticmethod
    def folder():
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        base = docs if os.path.isdir(docs) else Paths.CFG_DIR
        return os.path.join(base, "Lmonitor Reports")

    def run(self, fn, *args):
        if self.busy:
            return False
        self.busy = True

        def work():
            try:
                fn(*args)
            except Exception:
                Logger.error("report")
                self.last = {"ok": False, "title": "Report failed",
                             "message": "The report could not be made. The reason is in error.log."}
            finally:
                self.busy = False
                self.version += 1
        threading.Thread(target=work, daemon=True).start()
        return True

    def build(self):
        self.report = ReportBuilder.build(self.scans.load(), self.sessions.list(),
                                          self.log.load(), AppInfo.VERSION)
        try:
            self.report["system"] = self.system()
        except Exception:
            Logger.error("report system")
            self.report["system"] = None
        self.version += 1
        return self.report

    def save(self, kind):
        rep = self.report or self.build()
        ext = {"html": ".html", "json": ".json"}[kind]
        folder = self.folder()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, time.strftime("Lmonitor_report_%Y%m%d_%H%M%S") + ext)
        text = ReportBuilder.to_html(rep) if kind == "html" else ReportBuilder.to_json(rep)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        ok = os.path.isfile(path) and os.path.getsize(path) > 0
        self.last = {"ok": ok, "title": f"Saved {kind.upper()} report", "path": path,
                     "message": path + "  (private: nothing was uploaded; "
                                "Windows user names are hidden)"}
        return self.last

    def open_folder(self):
        folder = self.folder()
        if os.path.isdir(folder):
            try:
                os.startfile(folder)
            except Exception:
                Logger.error("open reports folder")


# =============================================================== Telemetry


class ErrorReport:
    """1.41.0: a new entry in error.log can be reported in one click - never by itself.
    Lmonitor notices that error.log grew (a file size, no reading), offers a report, shows the
    whole text first, and only a click opens a prefilled GitHub issue in the browser; the person
    sends it there (or not). The text: version, Windows, laptop / desktop, processor, graphics card
    and the last error entries, with user names, the PC's name, e-mail addresses and folders removed."""
    TAIL = 6                    # the newest entries in the report
    MAX_URL = 7000              # GitHub's "new issue" link has to stay short
    ISSUES = "https://github.com/%s/issues/new"

    def __init__(self, path=None):
        self.path = path or Paths.LOG_FILE

    def size(self):
        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0

    def has_new(self, seen):
        """New entries since `seen` (a byte size). A smaller file = it started again (200 KB)."""
        n = self.size()
        return n > 0 and n != seen

    @staticmethod
    def installed():
        """When this copy of Lmonitor was installed ("YYYY-MM-DD HH:MM:SS"; the uninstaller's file is written then), "" from source."""
        if not getattr(sys, "frozen", False):
            return ""
        try:
            t = os.path.getmtime(os.path.join(os.path.dirname(sys.executable), "unins000.dat"))
            return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))
        except OSError:
            return ""

    def only_old(self, since, installed):
        """Every new entry is from before this copy was installed: another build wrote it, it says nothing about this one."""
        ent = self.entries(since) if installed else []
        return bool(ent) and all(when < installed for when, _, _ in ent)

    def only_known(self, since, installed=""):
        """Every new entry was already there before `since` (written by this copy): offered once and answered, not again."""
        new = self.entries(since) if since > 0 else []
        if not new or self.size() < since:
            return False
        old = {(where, text) for when, where, text in self.entries()[:-len(new)] if when >= installed}
        return all((where, text) in old for _, where, text in new)

    def entries(self, since=0):
        """[(time, where, text)] of the file, oldest first; since: only what came after that byte size
        (a smaller file started again: all of it)."""
        try:
            with open(self.path, "rb") as f:
                if 0 < since < os.path.getsize(self.path):
                    f.seek(since)
                raw = f.read().decode("utf-8", errors="replace")
        except OSError:
            return []
        out = []
        for m in re.finditer(r"(?m)^\[(\d{4}-\d\d-\d\d [\d:]+)\] ?(.*)\n([\s\S]*?)(?=^\[\d{4}-\d\d-\d\d [\d:]+\]|\Z)", raw):
            out.append((m.group(1), m.group(2).strip(), m.group(3).strip()))
        return out

    @staticmethod
    def clean(text, names=None):
        """No user name, PC name, e-mail address or folder in what is shown / sent. A path keeps
        only Lmonitor's own part ("lmonitor/qt/...") or the file name."""
        names = [n for n in (names if names is not None else
                 (os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME"), os.environ.get("USERDOMAIN")))
                 if n and len(n) >= 2]
        def path(m):
            p = m.group(0).replace("\\", "/")
            i = p.lower().rfind("/lmonitor/")
            return "<...>" + p[i:] if i >= 0 else "<...>/" + p.rstrip("/").rsplit("/", 1)[-1]
        t = re.sub(r"file:///(?:[A-Za-z]:)?[^\s\"'<>):]+", path, text)
        t = re.sub(r"\b[A-Za-z]:[\\/][^\s\"'<>:|*?]+", path, t)
        t = re.sub(r"\\\\[^\s\\\"']+\\[^\s\"'<>|*?]+", "<network path>", t)
        t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<e-mail>", t)
        for n in sorted(set(names), key=len, reverse=True):
            t = re.sub(r"(?i)(?<![\w])" + re.escape(n) + r"(?![\w])", "<name>", t)
        return t

    def body(self, facts, names=None, since=0):
        """The issue text (markdown); facts: version, windows, kind, cpu, gpu; since: only the new errors."""
        ent = self.entries(since)[-self.TAIL:]
        lines = ["**Lmonitor:** %s" % facts.get("version", "?"),
                 "**Windows:** %s" % facts.get("windows", "?"),
                 "**PC:** %s" % facts.get("kind", "?"),
                 "**Processor:** %s" % (facts.get("cpu") or "?"),
                 "**Graphics card:** %s" % (facts.get("gpu") or "?"),
                 "", "**What I was doing:** ", "", "**The last errors (from error.log):**", "", "```"]
        for when, where, text in ent:
            lines.append("[%s] %s" % (when, where))
            lines += text.splitlines()[-25:]
            lines.append("")
        lines.append("```")
        return self.clean("\n".join(lines), names)

    def url(self, repo, body):
        from urllib.parse import quote
        title = "Error report " + (re.search(r"\*\*Lmonitor:\*\* (\S+)", body) or [None, "?"])[1]
        base = self.ISSUES % repo + "?labels=bug&title=" + quote(title) + "&body="
        while len(base + quote(body)) > self.MAX_URL and "\n" in body:
            head, _, rest = body.partition("```\n")        # drop the oldest error lines first
            rest = rest.split("\n", 1)[1] if "\n" in rest else ""
            body = head + "```\n" + rest
        return base + quote(body)


class PartGrades:
    """PC check (1.41.0): one grade per part - A (fine), B (worth watching), C (needs attention) or None (not
    enough data) - with plain lines, why (for B / C), one action where it helps, a labelled trend, made ONLY from
    what Lmonitor already keeps: game sessions (hottest temperatures, slowing down from heat, low memory, full
    graphics memory), the cooling over time, the cooling tests, the drives' health / wear / temperature they
    report, the free space, the battery's wear, the fans it can read, and the full scan's own results (the scan
    runs by itself once a day; its findings go into the matching part, the rest into "Good to know").
    Nothing is measured here and nothing is guessed: every rule is in docs/FEATURES.md (PC check).
    Each rule adds (grade, line, short, action): the part's grade is the worst; "why" is the line of that rule."""
    RECENT = 10                 # the last finished sessions looked at
    MIN_SESSIONS = 3            # with fewer (and no cooling test) a chip has no grade
    TREND = 12                  # points in a card's trend
    ORDER = {"C": 0, "B": 1, "A": 2, None: 3}
    CLEANED = ("After cleaning", "After service", "New thermal paste")     # tags of a cooling test: what is older says nothing about now
    SINCE = ["Only games after the last cleaning or service count.", "فقط بازی‌های بعد از آخرین تمیزکاری یا سرویس حساب شده‌اند."]
    OLD = 60 * 86400            # s: a reading this old is called old

    @classmethod
    def source(cls, ss=(), tests=(), now=None):
        """1.43.0: where a card's grade comes from, newest first of each: [{k: "game" / "test", when, id, old}]."""
        now = time.time() if now is None else now
        g = max((s for s in ss if s.get("start")), key=lambda s: s["start"], default=None)
        t = max((x for x in tests if x.get("when")), key=lambda x: x["when"], default=None)
        out = [] if g is None else [{"k": "game", "when": g["start"], "id": (g.get("ref") or {}).get("id"), "old": now - g["start"] > cls.OLD}]
        return out + ([] if t is None else [{"k": "test", "when": t["when"], "id": None, "old": now - t["when"] > cls.OLD}])

    @classmethod
    def no_data(cls, have, played, part=None):
        """1.42.0: what exactly is still missing. have: games with this reading, played: games looked at,
        part: "cpu" / "gpu" (the temperature, which the cooling test gives too) or None (RAM)."""
        if part and not have and played >= cls.MIN_SESSIONS:     # more games would not help: the temperature is not read
            if part == "cpu":
                return ["Not enough data. The processor's temperature was not read in your last %d games. Open Lmonitor as administrator, then play." % played,
                        "داده‌ی کافی نیست. در %d بازی آخر دمای پردازنده خوانده نشد. Lmonitor را با دسترسی مدیر باز کن و بعد بازی کن." % played]
            return ["Not enough data. The graphics card's temperature was not read in your last %d games." % played,
                    "داده‌ی کافی نیست. در %d بازی آخر دمای کارت گرافیک خوانده نشد." % played]
        n = max(1, cls.MIN_SESSIONS - have)
        return ["Not enough data yet. Play %d more %s%s." % (n, "game" if n == 1 else "games", ", or run the cooling test" if part else ""),
                "هنوز داده‌ی کافی نیست. %d بار دیگر بازی کن%s." % (n, " یا آزمون خنک‌کننده را اجرا کن" if part else "")]

    @staticmethod
    def _m(pair, i):
        return pair[i] if isinstance(pair, (list, tuple)) and len(pair) > i else None

    @staticmethod
    def _med(xs):
        xs = sorted(x for x in xs if x is not None)
        return xs[len(xs) // 2] if xs else None

    @classmethod
    def card(cls, key, rules, fig, trend, unit, none_line=None, chart=None, refs=()):
        """rules: [(grade or None, [en, fa], short [en, fa] or None, action or None)] - None grade = a plain line.
        fig (1.42.0): the card's one big number {"v": text, "label": [en, fa], "covers": [the lines it already says],
        "fine": what to say when an A has nothing else to say, "about": the reasons that are about this very number
        (then it takes the grade's colour)}; "say": the one or two sentences left for the card.
        chart: the name [en, fa] of a trend by day / by test, drawn under the bars where there is room.
        refs: the game behind each point of the trend ({id, name, when}): a click on its column opens that session."""
        graded = [r for r in rules if r[0]]
        grade = max((r[0] for r in graded), default=None)        # "A" < "B" < "C"
        worst = next((r for r in graded if r[0] == grade), None) if grade in ("B", "C") else None
        lines = [r[1] for r in rules if r[1]]
        if not graded and none_line:
            lines = [none_line] + lines
        fig = fig or {}
        covers = fig.get("covers") or []
        first = None
        if worst:                               # the number says it already: its short form carries the reason
            sh = worst[2] or ["", ""]
            first = worst[1] if worst[1] not in covers else [sh[0][:1].upper() + sh[0][1:] + ".", sh[1] + "."]
        say = ([first] if first else []) + [x for x in lines if x not in covers and (not worst or x != worst[1])]
        if not say and fig.get("fine"):
            say = [fig["fine"]]
        return {"key": key, "grade": grade, "fig": {"v": fig["v"], "label": fig["label"], "worst": bool(worst) and worst[1] in covers + (fig.get("about") or [])} if fig else None, "say": say[:2],
                "lines": lines[:4], "trend": trend[-cls.TREND:], "refs": list(refs)[-cls.TREND:], "unit": unit, "chart": chart,
                "why": worst[1] if worst else None, "short": worst[2] if worst else None,
                "action": next((r[3] for r in graded if r[0] == grade and r[3]), None) if grade in ("B", "C") else None}

    @classmethod
    def build(cls, f):
        """f: the facts (see Backend.part_facts) -> {"parts": [cards, worst first], "verdict": [en, fa],
        "extra": [scan findings for "Good to know"], "battery_note": bool}."""
        ss = [s for s in (f.get("sessions") or []) if not s.get("live")][-cls.RECENT:]
        cool = f.get("cooling") or {}
        tests = f.get("tests") or []
        scan, extra = cls.split_scan(f.get("scan") or [])
        parts = [cls.chip("cpu", ss, cool.get("cpu") or {}, tests, f, scan.get("cpu", [])),
                 cls.chip("gpu", ss, cool.get("gpu") or {}, tests, f, scan.get("gpu", [])),
                 cls.ram(ss, scan.get("ram", [])),
                 cls.storage(f.get("drives") or [], f.get("history") or [], scan.get("storage", [])),
                 cls.fans(f.get("fans") or [], cool, tests)]
        note = False
        if f.get("laptop") and f.get("battery_present"):
            hist = f.get("history") or []
            if f.get("battery") is None and not any(h.get("batt") is not None for h in hist):
                note = True                     # Windows never gave this laptop's capacity: one line, no card
            else:
                parts.append(dict(cls.battery(f.get("battery"), hist), wh=f.get("battery_wh")))
        for p in parts:
            if p["key"] == "fans":
                p["source"] = cls.source((), [t for t in tests if t.get("fan_max")])
        for p in parts:                         # 1.41.1: the free room of every drive, as bars
            if p["key"] == "storage":
                p["bars"] = [{"name": d.get("mount") or d["name"], "free_gb": d.get("free_gb"), "total_gb": d.get("total_gb"), "free_pct": d["free_pct"]}
                             for d in f.get("drives") or [] if d.get("free_pct") is not None][:6]
            elif p["key"] == "fans":            # 1.42.0: each fan now, against full speed (FULL_RPM), not the fastest seen: that made a slow fan look full
                seen = [(n, r) for n, r in f.get("fans") or [] if r is not None][:4]
                top = cls.fan_scale([r for _, r in seen] + [f.get("fan_top") or 0] + [t.get("fan_max") or 0 for t in tests], f.get("laptop"))
                p["fans"], p["fan_scale"] = [{"name": n, "rpm": int(r), "part": min(1.0, r / top)} for n, r in seen], top
                p["fan_usual"] = top == cls.FULL_RPM[bool(f.get("laptop"))]
        parts.sort(key=lambda p: cls.ORDER[p["grade"]])
        return {"parts": parts, "verdict": cls.verdict(parts), "extra": extra, "battery_note": note}

    # No maker tells Windows the top speed of its fans. A usual one is the end of the bar, and the page says so
    FULL_RPM = {True: 6000, False: 3000}        # laptop / desktop

    @classmethod
    def fan_scale(cls, seen, laptop):
        """The speed at the end of the fan bars: the usual full speed, or more when these fans were seen faster."""
        return max(cls.FULL_RPM[bool(laptop)], -(-int(max(seen, default=0)) // 1000) * 1000)

    # ---- the full scan's findings: into their part, or "Good to know"
    @staticmethod
    def split_scan(issues):
        out, extra = {}, []
        for i in issues:
            if i.get("sev") not in ("warn", "notice", "info", "unknown"):
                continue
            area, iid = i.get("area") or "", str(i.get("id") or "")
            key = ("storage" if area == "Storage" else "ram" if area == "Memory"
                   else "gpu" if area == "Drivers" and (iid.startswith("gpu") or "graphics" in (i.get("title") or "").lower()) else None)
            if key and i.get("sev") in ("warn", "notice"):
                out.setdefault(key, []).append(i)
            elif not (i.get("sev") == "info" and iid in PartGrades.FILLER):
                extra.append(dict(i, plain=PartGrades.plain(i)))
        return out, extra

    # nothing to know and nothing to do while they are only "info" (1.42.0): not shown; the saved report still has them
    FILLER = ("services", "win_settings", "power", "ev_other")

    @staticmethod
    def plain(i):
        """The plain sentence of a finding; Windows' game settings: the one that is worth a look."""
        iid = str(i.get("id") or "")
        if iid == "win_settings":
            ev = " ".join(str(x) for x in i.get("evidence") or [])
            iid = "game_mode" if "Game Mode is off" in ev else "game_rec"
        if iid == "power" and str(i.get("title") or "").startswith("Energy saver"):
            iid = "energy"
        return PartGrades.PLAIN.get(iid)

    # "Good to know": one plain sentence each (1.41.1; the title and technical lines are behind "More")
    PLAIN = {
        "power": ["Windows is saving power, so games get less FPS.",
                  "ویندوز در حال صرفه‌جویی در برق است، برای همین FPS بازی‌ها کمتر می‌شود."],
        "energy": ["Windows' Energy saver is on, also with the charger in. The processor runs slower then.",
                   "Energy saver ویندوز روشن است، حتی وقتی شارژر وصل است. پردازنده با آن کندتر کار می‌کند."],
        "game_mode": ["Windows' Game Mode is off. When it is on, Windows gives your game priority.",
                      "«حالت بازی» ویندوز خاموش است. وقتی روشن باشد، ویندوز به بازی‌ات اولویت می‌دهد."],
        "game_rec": ["Windows records your games all the time in the background. That can cost a little FPS.",
                     "ویندوز مدام در پس‌زمینه از بازی‌هایت فیلم می‌گیرد. این کار شاید کمی از FPS کم کند."],
        "startup": ["Some programs open together with Windows. With fewer of them, Windows starts faster.",
                    "چند برنامه با ویندوز باز می‌شوند. هرچه کمتر باشند، ویندوز زودتر آماده می‌شود."],
        "devices": ["Windows says one of your devices does not work properly.",
                    "ویندوز می‌گوید یکی از دستگاه‌ها درست کار نمی‌کند."],
    }

    @staticmethod
    def scan_rules(found):
        """Scan findings in a card: a warning = C, a notice = B; the title in the app's language (fa.js)."""
        rules = []
        for i in found:
            iid, title = str(i.get("id") or ""), i.get("title") or ""
            act = "storage" if iid.startswith("disk_") else ("open:" + i["open"]) if i.get("open") else None
            say = PartGrades.SCAN.get(iid)
            if iid.startswith("disk_"):
                d = iid[5:].upper()
                say = ["%s is getting full" % d, "%s دارد پر می‌شود" % d]
            elif iid.startswith("gpu_"):
                say = PartGrades.SCAN["no_driver" if "not installed" in title else "old_driver"]
            say = say or [title, ""]
            rules.append(("C" if i["sev"] == "warn" else "B", [say[0] + ".", say[1] + "."] if say[1] else say, say, act))
        return rules

    # a finding of the full scan in a card, in both languages: [English, Persian]
    SCAN = {"no_driver": ["The graphics driver is not installed", "درایور گرافیک نصب نیست"],
            "old_driver": ["The graphics driver is over a year old", "درایور گرافیک بیش از یک سال قدیمی است"],
            "ram_size": ["This PC has little RAM", "RAM این کامپیوتر کم است"],
            "pagefile": ["The RAM reserve on the drive is off", "ذخیره‌ی RAM روی درایو خاموش است"]}

    # ---- processor / graphics card
    @classmethod
    def chip(cls, k, ss, trend, tests, f, found=()):
        temp_key, hot_c, warm_c = ("c_temp", 95, 88) if k == "cpu" else ("g_temp", 87, 83)
        n_en, n_fa = ("processor", "پردازنده") if k == "cpu" else ("graphics card", "کارت گرافیک")
        # 1.43.0: after a cleaning only what came later counts, or the old heat would stay in the grade
        since = max((t.get("when") or 0 for t in tests if any(x in cls.CLEANED for x in t.get("tags") or [])), default=0)
        if since:
            tests = [t for t in tests if (t.get("when") or 0) >= since]
            ss = [s for s in ss if not s.get("start") or s["start"] >= since]
        temps = [cls._m(s.get(temp_key), 1) for s in ss]
        have = [t for t in temps if t is not None]
        if k == "cpu":
            slowed = sum(1 for s in ss if s.get("cpu_status") == "possible" and not s.get("c_approx"))
        else:
            slowed = sum(1 for s in ss if ((s.get("limit") or {}).get("thermal") or 0) >= 0.05 or s.get("gpu_status") == "possible")
        # the last cooling test of this part, against this PC's baseline (1.41.1: the words of the Cooling test page, no
        # 0-100 score; a test from before the baseline has none)
        mine = [t for t in tests if t.get("kind", "cpu") in (k, "both")]
        vs = next(((t["rel"] or {}).get("vs") for t in reversed(mine) if t.get("rel")), None)
        too_hot = bool(mine) and mine[-1].get("verdict") != "burst" and mine[-1].get("reason") in (("cpu_hot",) if k == "cpu" else ("gpu_hot", "spot_hot"))
        # its last full test: hot at full work although the games are fine (the baseline test alone said nothing about that)
        end_k, max_k, hot_end = ("cpu_end", "cpu_max", CoolingSmart.HOT_C) if k == "cpu" else ("gpu_end", "gpu_max", CoolingSmart.HOT_G)
        full_test = next((t for t in reversed(mine) if not t.get("reason") and t.get(end_k) is not None), None)
        full_hot = full_test is not None and not too_hot and ((k == "cpu" and bool(full_test.get("held"))) or full_test[end_k] >= hot_end)
        if f.get("driver_old"):                 # said below in its own words
            found = [i for i in found if not (str(i.get("id") or "").startswith("gpu_") and i.get("sev") == "notice")]
        rules, fig = cls.scan_rules(found), None
        if too_hot:
            rules.append(("C", ["Its last cooling test stopped because it got too hot.", "آخرین آزمون خنک‌کننده‌اش متوقف شد، چون خیلی داغ شد."],
                          ["the %s got too hot in its last test" % n_en, "%s در آخرین آزمون خیلی داغ شد" % n_fa], "cooling_test"))
        src = cls.source([s for s, t in zip(ss, temps) if t is not None], mine[-1:])
        if len(have) < cls.MIN_SESSIONS and vs is None and not too_hot and not full_hot:
            none = cls.no_data(len(have), len(ss), k)
            if since:                           # why the older games are gone
                none = [none[0] + " " + cls.SINCE[0], none[1] + " " + cls.SINCE[1]]
            return dict(cls.card(k, rules, None, [], "°", none), source=src)
        if have:
            med, top = cls._med(have), max(have)
            n = len(have)
            line = ["Hottest in your last %d games: %d °C (usually %d °C)." % (len(have), round(top), round(med)),
                    "داغ‌ترین لحظه در %d بازی آخر: %d درجه (معمولاً %d درجه)." % (len(have), round(top), round(med))]
            fig = {"v": "%d°" % round(top), "covers": [line], "about": [], "fine": ["Its temperature in games is fine.", "دمایش در بازی‌ها خوب است."],
                   "label": ["the hottest in your last %d games, usually %d°" % (n, round(med)), "داغ‌ترین لحظه در %d بازی آخر، معمولاً %d°" % (n, round(med))]}
            if top >= hot_c:
                rules.append(("C", ["It reached %d °C. That is as hot as it may get." % round(top), "به %d درجه رسید؛ از این داغ‌تر نباید بشود." % round(top)],
                              ["the %s gets very hot" % n_en, "%s خیلی داغ می‌شود" % n_fa], "cooling_test"))
                fig["about"] = [rules[-1][1]]
                rules.insert(0, (None, line, None, None))
            elif med >= warm_c:
                rules.append(("B", ["It usually reaches %d °C in games. That is a little warm." % round(med),
                                    "در بازی‌ها معمولاً به %d درجه می‌رسد. کمی گرم است." % round(med)],
                              ["the %s gets a little warm" % n_en, "%s کمی گرم می‌شود" % n_fa], "cooling_test"))
                fig["about"] = [rules[-1][1]]
                rules.insert(0, (None, line, None, None))
            else:
                rules.insert(0, ("A", line, None, None))
        if slowed:
            rules.append(("C" if slowed >= 2 else "B", ["In %d of your last %d games it got hot and slowed itself down." % (slowed, len(ss)),
                                                        "در %d بازی از %d بازی آخر از گرما کند شد." % (slowed, len(ss))],
                          ["the %s gets slower from heat" % n_en, "%s از گرما کند می‌شود" % n_fa], "cooling_test"))
        if full_hot and not (have and max(have) >= hot_c):
            fine = len(have) >= cls.MIN_SESSIONS and cls._med(have) < warm_c and not slowed
            n = round(full_test.get(max_k) or full_test[end_k])
            rules.append(("B", ["%s: up to %d °C in its last cooling test." % ("Fine in games, but hot at full work" if fine else "It gets hot at full work", n),
                                "%s: در آخرین آزمون تا %d درجه رفت." % ("در بازی‌ها خوب است، ولی زیر کار کامل داغ می‌شود" if fine else "زیر کار کامل داغ می‌شود", n)],
                          ["the %s gets hot at full work" % n_en, "%s زیر کار کامل داغ می‌شود" % n_fa], "cooling_test"))
        if since:
            rules.append((None, cls.SINCE, None, None))
        st, d = trend.get("status"), trend.get("diff")
        if st in ("same", "cooler", "warmer") and d is not None:
            if st == "warmer" and d >= 3:
                rules.append(("C" if d >= 6 else "B", ["With the same work it is %d° hotter than in its first week." % round(d),
                                                       "با همان کار، %d درجه داغ‌تر از هفته‌ی اولش است." % round(d)],
                              ["the %s gets hotter than before" % n_en, "%s داغ‌تر از قبل می‌شود" % n_fa], "cooling_test"))
            else:
                rules.append(("A", ["With the same work it is as cool as in its first week.", "با همان کار، به خنکی هفته‌ی اولش است."], None, None))
        if vs is not None and vs.get("changed"):        # the cooling was changed on the way: it says nothing about this PC over time
            pass
        elif vs is not None and vs["tone"] == "base" and not too_hot:
            rules.append((None, ["One cooling test so far. The next one is compared with it.", "تا حالا یک آزمون خنک‌کننده گرفته‌ای. بعدی با آن مقایسه می‌شود."], None, None))
        elif vs is not None and not too_hot:    # the baseline itself says nothing about good or bad: no grade
            g = {"good": "A", "same": "A", "warn": "C" if vs["n"] >= 20 else "B"}.get(vs["tone"])
            rules.append((g, ["Last cooling test: %s." % (vs["text"][0][0].lower() + vs["text"][0][1:]), "آخرین آزمون خنک‌کننده: %s." % vs["text"][1]],
                          ["the %s stayed less cool in its last test" % n_en, "%s در آخرین آزمون کمتر خنک ماند" % n_fa], "cooling_test"))
        if k == "gpu":
            if f.get("driver_old"):
                rules.append(("B", ["Its driver (the program that runs the card) is over a year old.", "درایورش (برنامه‌ای که کارت را راه می‌اندازد) بیش از یک سال قدیمی است."],
                              ["the graphics driver is old", "درایور گرافیک قدیمی است"], None))
            full = sum(1 for s in ss if any(x.get("title") == "VRAM" and x.get("sev") == "notice" for x in s.get("findings") or []))
            if full >= 2:
                rules.append(("B", ["Its memory (VRAM) was almost full in %d games. Lowering \"Texture quality\" in the game helps." % full,
                                    "حافظه‌اش (VRAM) در %d بازی تقریباً پر بود. پایین آوردن «کیفیت بافت» در بازی کمک می‌کند." % full],
                              ["VRAM gets full", "VRAM پر می‌شود"], None))
        return dict(cls.card(k, rules, fig, [round(t) for t in temps if t is not None], "°", refs=[s.get("ref") for s, t in zip(ss, temps) if t is not None]), source=src)

    # ---- memory
    @classmethod
    def ram(cls, ss, found=()):
        peaks = [cls._m(s.get("ram"), 1) for s in ss]
        have = [p for p in peaks if p is not None]
        rules = cls.scan_rules(found)
        if len(have) < cls.MIN_SESSIONS:
            return cls.card("ram", rules, None, [], "%", cls.no_data(len(have), len(ss)))
        low = sum(1 for s in ss if s.get("mem_status") == "low")
        med = cls._med(have)
        line = ["RAM used while you play: usually %d%%, at most %d%%." % (round(med), round(max(have))),
                                "RAM پرشده موقع بازی: معمولاً %d%%، حداکثر %d%%." % (round(med), round(max(have)))]
        rules.insert(0, (None, line, None, None))
        fig = {"v": "%d%%" % round(max(have)), "covers": [line],
               "label": ["the most used in your last %d games, usually %d%%" % (len(have), round(med)), "بیشترین مصرف در %d بازی آخر، معمولاً %d%%" % (len(have), round(med))]}
        if low:
            rules.append(("C" if low >= 2 else "B", ["It almost ran out in %d of your last %d games." % (low, len(ss)),
                                                     "در %d بازی از %d بازی آخر تقریباً تمام شد." % (low, len(ss))],
                          ["RAM almost runs out in games", "RAM در بازی‌ها کم می‌آید"], "slow_check"))
        elif med >= 90:
            rules.append(("B", ["It is usually almost full while you play.", "هنگام بازی معمولاً تقریباً پر است."],
                          ["RAM is almost full in games", "RAM در بازی‌ها تقریباً پر است"], "slow_check"))
        else:
            fig["about"] = []
            rules.append(("A", ["There was always enough in your last %d games." % len(ss), "در %d بازی آخر همیشه کافی بود." % len(ss)], None, None))
        if fig.setdefault("about", None) is None:
            fig["about"] = [rules[-1][1]]
        return dict(cls.card("ram", rules, fig, [round(p) for p in have], "%", refs=[s.get("ref") for s, p in zip(ss, peaks) if p is not None]),
                    source=cls.source([s for s, p in zip(ss, peaks) if p is not None]))

    # ---- drives
    FREE_C, FREE_B = 10, 20                     # % free: the Storage page and the scan (diag.LOW_FREE_PCT) use the same

    @classmethod
    def storage(cls, drives, history, found=()):
        """drives: [{name, health ("Healthy" / "Warning" / "Unhealthy" / ""), life (% left), used (% worn), temp (°C)}]
        and [{name, mount, free_pct}] for each letter."""
        known = [d for d in drives if d.get("health") in ("Healthy", "Warning", "Unhealthy") or d.get("life") is not None
                 or d.get("used") is not None]
        trend = [round(h["disk_free"]) for h in history if h.get("disk_free") is not None]
        chart = ["Free space on the fullest drive, by day", "فضای خالی پرترین درایو، روزبه‌روز"]
        free = [d for d in drives if d.get("free_pct") is not None]
        # the free space of this moment is read below: an older scan does not say it once more
        rules = cls.scan_rules([i for i in found if not (free and str(i.get("id") or "").startswith("disk_"))])
        fig = None
        if free:
            w = min(free, key=lambda d: d["free_pct"])
            line = ["Free space: %d%% on drive %s." % (w["free_pct"], str(w.get("mount") or w["name"]).rstrip(":\\")),
                    "فضای خالی %s: %d%%." % (w.get("mount", "").rstrip(":") or w["name"], w["free_pct"])]
            if w["free_pct"] < cls.FREE_B:      # one rule for the whole app: under 10 % red, under 20 % yellow
                rules.append(("C" if w["free_pct"] < cls.FREE_C else "B", line, ["%s is %s" % (w.get("mount") or w["name"], "almost full" if w["free_pct"] < cls.FREE_C else "getting full"),
                                               "%s %s" % ((w.get("mount") or w["name"]).rstrip(":"), "تقریباً پر است" if w["free_pct"] < cls.FREE_C else "دارد پر می‌شود")], "storage"))
            else:
                rules.append((None, line, None, None))
            m, many = str(w.get("mount") or w["name"]).rstrip(":\\"), len(free) > 1
            fig = {"v": "%d%%" % w["free_pct"], "covers": [line],
                   "label": ["free on %s, %s" % (m, "the fullest drive") if many else "free on %s" % m, "خالی در %s%s" % (m, "، پرترین درایو" if many else "")]}
        if not known:
            return cls.card("storage", rules, fig, trend, "%", ["Windows did not say if your drives are healthy, so there is no grade.",
                                                                         "ویندوز نگفت درایوها سالم‌اند یا نه، برای همین نمره ندارد."], chart)
        bad = [d for d in known if d.get("health") == "Unhealthy"]
        warn = [d for d in known if d.get("health") == "Warning"]
        if bad or warn:
            d = (bad or warn)[0]
            rules.insert(0, ("C", ["Windows says %s is not well (%s). Copy your important files somewhere else." % (d["name"], d["health"].lower()),
                                   "ویندوز می‌گوید حال %s خوب نیست («%s»). از فایل‌های مهمت جای دیگری کپی بگیر." % (d["name"], "ناسالم" if bad else "هشدار")],
                             ["a drive has a problem", "یک درایو مشکل دارد"], None))
        elif any(d.get("health") for d in known):
            rules.insert(0, ("A", ["Windows says %s healthy." % ("the drive is" if len(known) == 1 else "all %d drives are" % len(known)),
                                   "ویندوز می‌گوید %s." % ("درایو سالم است" if len(known) == 1 else "هر %d درایو سالم‌اند" % len(known))], None, None))
        worn = [d for d in known if d.get("life") is not None or d.get("used") is not None]
        if worn:
            w = min(worn, key=lambda d: d["life"] if d.get("life") is not None else 100 - d["used"])
            left = w["life"] if w.get("life") is not None else 100 - w["used"]
            g = "C" if left < 10 else "B" if left < 30 else "A"
            rules.append((g, ["The drive says %d%% of its life is used." % (100 - left), "خود درایو می‌گوید %d%% عمرش مصرف شده است." % (100 - left)],
                          ["a drive is wearing out", "یک درایو دارد فرسوده می‌شود"], None))
        temps = [d for d in known if d.get("temp") is not None]
        if temps:
            w = max(temps, key=lambda d: d["temp"])
            rules.append(("B" if w["temp"] >= 70 else "A", ["Temperature: %d °C now." % w["temp"], "دما: الان %d درجه." % w["temp"]],
                          ["a drive is hot", "یک درایو داغ است"], None))
        return cls.card("storage", rules, fig, trend, "%", chart=chart)

    # ---- fans
    @staticmethod
    def fans_now(rpm):
        """The speeds as every page writes them ("2500 / 2800 rpm", fmt.js fans()); fans at 0 stand still."""
        text = " / ".join(str(int(r)) for r in rpm) if len(rpm) <= 3 else "%d - %d" % (min(rpm), max(rpm))
        if not any(rpm):
            return ["The fans are standing still now. The PC is cool enough.", "فن‌ها الان ایستاده‌اند. کامپیوتر به اندازه‌ی کافی خنک است."]
        return ["Fan speed now: %s rpm." % text, "سرعت فن‌ها الان: %s rpm." % text]

    @classmethod
    def fans(cls, fans, cool, tests):
        """fans: [(name, rpm)] read now. The grade comes from the cooling over time (dust in the fans shows as a
        part running warmer at the same load); without it there is no grade."""
        rpm = [r for _, r in fans if r is not None]
        test_max = [t.get("fan_max") for t in tests if t.get("fan_max")]
        chart = ["Highest fan speed in the cooling tests", "بیشترین سرعت فن در آزمون‌های خنک‌کننده"]
        parts = [(n, (cool.get(k) or {})) for k, n in (("cpu", ("processor", "پردازنده")), ("gpu", ("graphics card", "کارت گرافیک")))]
        judged = [(n, p) for n, p in parts if p.get("status") in ("same", "cooler", "warmer") and p.get("diff") is not None]
        rules, fig = [], None
        if rpm:
            line = cls.fans_now(rpm)
            still = not any(rpm)
            top = ["up to %d rpm in the cooling tests" % max(test_max), "تا %d rpm در آزمون‌های خنک‌کننده" % max(test_max)] if test_max else None
            now = (["now, standing still", "الان، ایستاده"] if still else ["now", "الان"] if len(rpm) == 1 else
                   ["the fastest of %d fans now" % len(rpm), "تندترین فن از %d فن، الان" % len(rpm)])
            fig = {"v": "%d rpm" % max(rpm), "covers": [line],
                   "label": [now[0] + (", " + top[0] if top else ""), now[1] + ("، " + top[1] if top else "")]}
            rules.append((None, line, None, None))
        elif not test_max:
            return cls.card("fans", [], None, [], " rpm", ["Not enough data. This PC does not tell its fans' speed.",
                                                                    "داده‌ی کافی نیست. این کامپیوتر سرعت فن‌هایش را نمی‌گوید."])
        if test_max:
            rules.append((None, ["Highest speed in the cooling tests: %d rpm." % max(test_max), "بیشترین سرعت در آزمون‌های خنک‌کننده: %d rpm." % max(test_max)], None, None))
            if fig:
                fig["covers"].append(rules[-1][1])
        if not judged:
            rules.append((None, ["The grade comes after about 8 days of playing.", "نمره بعد از حدود 8 روز بازی می‌آید."], None, None))
            return cls.card("fans", rules, fig, test_max, " rpm", chart=chart)
        n, p = max(judged, key=lambda x: x[1]["diff"])
        d = p["diff"]
        if d >= 3:
            rules.append(("C" if d >= 6 else "B", ["The %s is %d° hotter than at first. There may be dust in the fans." % (n[0], round(d)),
                                                   "%s %d درجه داغ‌تر از اول است. شاید فن‌ها گرد و خاک گرفته باشند." % (n[1], round(d))],
                          ["the fans may be dusty", "شاید فن‌ها گرد و خاک گرفته باشند"], "cooling_test"))
        else:
            rules.append(("A", ["It stays as cool as in the first week.", "کامپیوتر به خنکی هفته‌ی اول است."], None, None))
        return cls.card("fans", rules, fig, test_max, " rpm", chart=chart)

    # ---- battery (laptops)
    @classmethod
    def battery(cls, health, history):
        trend = [round(h["batt"]) for h in history if h.get("batt") is not None]
        chart = ["Battery health, by day", "سلامت باتری، روزبه‌روز"]
        if health is None:
            return cls.card("battery", [], None, trend, "%", ["Not enough data. Windows did not say today how much the battery can hold.",
                                                                       "داده‌ی کافی نیست. ویندوز امروز نگفت باتری چقدر شارژ نگه می‌دارد."])
        line = ["It holds %d%% of the charge it held when new." % health, "%d%% شارژ روز اولش را نگه می‌دارد." % health]
        if health < 60:
            rules = [("C", line, ["the battery has worn a lot", "باتری خیلی فرسوده شده"], None),
                     (None, ["A new battery lasts much longer without the charger.", "باتری نو خیلی بیشتر بدون شارژر دوام می‌آورد."], None, None)]
        elif health < 80:
            rules = [("B", line, ["the battery is a little worn", "باتری کمی فرسوده شده"], None),
                     (None, ["Some wear is normal after a few years.", "کمی فرسودگی بعد از چند سال عادی است."], None, None)]
        else:
            rules = [("A", line, None, None)]
        fig = {"v": "%d%%" % health, "covers": [line], "label": ["of the charge it held when new", "از شارژ روز اولش مانده"],
               "fine": ["The battery is in good shape.", "حال باتری خوب است."]}
        return cls.card("battery", rules, fig, trend, "%", chart=chart)

    # ---- the one sentence on top
    @classmethod
    def verdict(cls, parts):
        c = [p for p in parts if p["grade"] == "C"]
        b = [p for p in parts if p["grade"] == "B"]
        def join(ps, fa=False):
            s = [(p["short"] or ["", ""])[1 if fa else 0] for p in ps[:2]]
            s = [x for x in s if x]
            return (" و " if fa else " and ").join(s)
        if c:
            if len(c) == 1:
                return ["One thing needs attention: %s." % join(c), "یک چیز را باید ببینی: %s." % join(c, True)]
            return ["%d things need attention: %s." % (len(c), join(c)), "%d چیز را باید ببینی: %s." % (len(c), join(c, True))]
        if b:
            return ["Mostly fine. Keep an eye on this: %s." % join(b), "بیشتر چیزها خوب است. حواست به این باشد: %s." % join(b, True)]
        if any(p["grade"] for p in parts):
            return ["Everything Lmonitor could check is fine.", "همه‌ی چیزهایی که Lmonitor بررسی کرد خوب است."]
        return ["Not enough data yet. Play a few games; the rest fills in by itself.",
                "هنوز داده‌ی کافی نیست. چند بار بازی کن؛ بقیه خودش پر می‌شود."]


class PartsHistory:
    """One point a day for the parts without a history of their own (PC check trends, 1.41.0): the battery's
    health and the fullest drive's free space. parts_history.json, the last 120 days."""
    KEEP = 120

    def __init__(self, path=None):
        self.path = path or os.path.join(Paths.CFG_DIR, "parts_history.json")

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                v = json.load(f)
            return [x for x in v if isinstance(x, dict) and "day" in x] if isinstance(v, list) else []
        except (OSError, ValueError):
            return []

    def add(self, batt, disk_free, now=None):
        """Today's point (one per day; later readings of the same day replace it)."""
        day = time.strftime("%Y-%m-%d", time.localtime(time.time() if now is None else now))
        old = self.load()
        pts = [p for p in old if p.get("day") != day]
        if batt is None and disk_free is None:
            return pts
        pts.append({"day": day, "batt": batt, "disk_free": disk_free})
        pts = sorted(pts, key=lambda p: p["day"])[-self.KEEP:]
        if pts == old:                          # nothing new: the drive is left alone
            return pts
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(pts, f)
            os.replace(tmp, self.path)
        except OSError:
            Logger.error("parts history")
        return pts
