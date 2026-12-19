"""Lmonitor engine - Report building and the saved reports.

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import os
import re
import threading
import time
from lmonitor.engine.base import Logger, Paths
from lmonitor.engine.appinfo import AppInfo
from lmonitor.engine.diag import DiagAnalyzer


class ReportBuilder:
    """Builds one report from what was measured: the last Diagnostics scans,
    the game sessions and the Optimizer / Storage change log.

    The score is explainable: it starts at 100 and every deduction is listed
    with its reason. A check that could not be done is NEVER counted as
    healthy - it is listed as 'not counted', and with too little data there is
    no score at all. The point values are Lmonitor's own choice."""
    AREAS = ["Startup", "Power", "Storage", "Event Log", "Drivers", "Memory",
             "Services", "Settings"]
    WARN_PTS, NOTICE_PTS, AREA_CAP = 15, 5, 25
    MIN_COVERAGE = 0.5            # fewer answered areas than this: no score
    SESSIONS_SHOWN = 10

    @classmethod
    def score(cls, issues):
        """-> {'value': int|None, 'covered', 'total', 'deductions', 'unknown',
               'text'}"""
        if not issues:
            return {"value": None, "covered": 0, "total": len(cls.AREAS),
                    "deductions": [], "unknown": [],
                    "text": "No scan yet - press Scan PC first."}
        answered = {i["area"] for i in issues if i["sev"] != "unknown"}
        covered = len([a for a in cls.AREAS if a in answered])
        unknown = [{"area": i["area"], "title": i["title"]}
                   for i in issues if i["sev"] == "unknown"]
        per_area, deductions = {}, []
        for i in issues:
            pts = {"warn": cls.WARN_PTS, "notice": cls.NOTICE_PTS}.get(i["sev"], 0)
            if not pts:
                continue
            room = cls.AREA_CAP - per_area.get(i["area"], 0)
            take = min(pts, max(0, room))
            per_area[i["area"]] = per_area.get(i["area"], 0) + take
            deductions.append({"area": i["area"], "title": i["title"],
                               "sev": i["sev"], "points": take,
                               "why": (i.get("evidence") or [""])[0]})
        total = len(cls.AREAS)
        if covered / total < cls.MIN_COVERAGE:
            return {"value": None, "covered": covered, "total": total,
                    "deductions": deductions, "unknown": unknown,
                    "text": f"Only {covered} of {total} areas could be checked - "
                            "not enough data for a score."}
        value = max(0, 100 - sum(d["points"] for d in deductions))
        text = f"{value} / 100 - based on {covered} of {total} areas"
        if covered < total:
            text += f" ({total - covered} could not be checked and are not counted as healthy)"
        return {"value": value, "covered": covered, "total": total,
                "deductions": deductions, "unknown": unknown, "text": text}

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
                ("1% low FPS", "low1", None, "", "up"),
                ("0.1% low FPS", "low01", None, "", "up"),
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
               "score": cls.score(issues),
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
                "game": s["game"], "start": s["start"], "duration": s["duration"],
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
        return re.sub(r"(?i)([A-Z]:[\\/]+Users[\\/]+)[^\\/\s\"']+", r"\1<user>", text)

    @classmethod
    def to_json(cls, rep):
        return cls.redact(json.dumps(rep, indent=2, ensure_ascii=False))

    @classmethod
    def to_html(cls, rep):
        import html
        e = lambda x: html.escape(str(x if x is not None else "-"))
        tm = lambda t: time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "-"
        f1 = lambda v: "-" if v is None else f"{v:.0f}"
        sc = rep["score"]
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
<h2>Health score</h2><div class="card">"""]
        parts.append(f'<div class="big">{e(sc["value"]) if sc["value"] is not None else "No score"}</div>'
                     f'<div>{e(sc["text"])}</div>'
                     '<div class="dim">How: start at 100; a warning costs '
                     f'{cls.WARN_PTS}, a notice {cls.NOTICE_PTS} (at most {cls.AREA_CAP} per area). '
                     'These point values are Lmonitor\'s own choice, not a standard. '
                     'A check that could not be done is never counted as healthy.</div>')
        if sc["deductions"]:
            parts.append("<table><tr><th>Area</th><th>Item</th><th>Points</th><th>Evidence</th></tr>")
            for d in sc["deductions"]:
                parts.append(f'<tr><td>{e(d["area"])}</td><td class="{e(d["sev"])}">{e(d["title"])}</td>'
                             f'<td>-{e(d["points"])}</td><td>{e(d["why"])}</td></tr>')
            parts.append("</table>")
        if sc["unknown"]:
            parts.append('<p class="dim">Not counted (no answer from Windows): '
                         + e(", ".join(u["title"] for u in sc["unknown"])) + "</p>")
        parts.append("</div>")
        sy = rep.get("system")
        if sy:
            parts.append("<h2>This PC</h2><div class=\"card\"><table>")
            for k, v in (("Processor", sy.get("cpu")), ("Graphics card", sy.get("gpu")),
                         ("Graphics driver", sy.get("gpu_driver")),
                         ("Memory (RAM)", "%s GB" % sy["ram_gb"] if sy.get("ram_gb") else None),
                         ("Graphics memory", "%s GB" % sy["vram_gb"] if sy.get("vram_gb") else None),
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
            parts.append("<table><tr><th>Game</th><th>Date</th><th>Length</th><th>Avg FPS</th><th>1% low</th><th>0.1% low</th></tr>")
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
                             "message": "The report could not be made - see error.log."}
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
