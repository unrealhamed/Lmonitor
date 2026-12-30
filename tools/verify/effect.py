"""Zero effect on the game (the user's gate, 2026-12-29; never made softer): with Lmonitor the game's average FPS, 1 % low and pacing stay inside what they
differ by from run to run WITHOUT Lmonitor. Every look, the dashboard and the graphs together, the recording on and off, the window open behind the game.
   effect.py [free|60] [ROUNDS=3]
Two scenes of the stand-in game (native/core/sim_game.cpp, scene changes in both): "60" = held at 60 FPS, the card has room; "free" = no limit, the card is full: there
every bit of work costs frames. Each round has every state once and "nothing" twice, shuffled.
The limit for a number = 3 standard errors of (state - nothing), the spread taken from the pieces WITHOUT Lmonitor; never under FLOOR (what a piece of 24 s can tell apart).
A spread so big that the limit passes CAP proves nothing: that is measured further, and fails if it stays so. A state over a limit is measured further too (4 more
pieces of it and of "nothing"), and all pieces together decide. The way known to be bad (a picture with every beat) has to be seen, else the test does not count."""
import collections
import json
import os
import random
import shutil
import statistics as st
import sys

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); V = os.path.join(ROOT, "_verify"); sys.path[:0] = [os.path.join(ROOT, "native", "core"), HERE]
import sim_test as S                                                          # noqa: E402

OFF = dict(S.BAR, on=False)
LOOKS = collections.OrderedDict([
    ("no overlay", OFF), ("simple", dict(S.BAR, ov_preset="minimal")), ("custom", S.BAR), ("dashboard", dict(S.BAR, ov_preset="card", ov_design="card")),
    ("graph", dict(OFF, ov_preset="graph", hud_on=True)), ("dashboard + graph", dict(S.BAR, ov_preset="card", ov_design="card", hud_on=True))])
STATES = collections.OrderedDict([("%s, recording" % k, (v, [])) for k, v in LOOKS.items()] + [("%s, no recording" % k, (v, ["/norec"])) for k, v in LOOKS.items() if v["on"] or v["hud_on"]])
STATES["custom, recording, window open behind the game"] = (S.BAR, [S.WINDOW])
BAD = "known bad: a picture with every beat"
SCENES = {"60": [], "free": ["9.5", "4000", "1000"]}
#         number: (what is worse, FLOOR, CAP); % of "nothing" for the first three and the clock, else the number's own unit
RULES = {"fps": (-1, .5, 1.0), "low": (-1, 2.0, 5.0), "p99": (1, 2.0, 5.0), "late": (1, 3.0, 8.0), "uneven": (1, 1.0, 2.0), "clock": (-1, 1.0, 2.0), "use": (1, 1.0, 2.0), "dwm": (1, S.DWM, S.DWM)}
WORDS = {"fps": "average FPS", "low": "1% low", "p99": "99th percentile of the frame time", "late": "late frames a minute", "uneven": "% of frames uneven on the screen", "clock": "clock of the card", "use": "% use of the card", "dwm": "% of a core for Windows' picture"}
HIT = 5.0          # % of the overlay's pictures that may disturb a frame of the game held at 60, above what happens anyway (sent at any moment: 14, right after a refresh: 1 - 2; 2026-12-30)
PART = ("fps", "low", "p99", "clock")


def numbers(x, rows, scene):
    ms = [r[1] for r in rows]; mid = st.median(ms); s = sorted(ms)
    out = dict(fps=x["fps"], low=x["low"], p99=s[int(len(s) * .99)], late=sum(q > 1.5 * mid for q in ms) / sum(ms) * 60000, clock=x["clock"], whole=x, dwm=x["dwm"], own=x["own"], MB=x["MB"])
    if scene == "60":                                                         # (without a limit the card is always full and frames are never even)
        out.update(uneven=x["uneven"], use=x["use"])
    return out


def judge(state, nothing):
    """-> ([numbers that are worse than the limit], [numbers whose spread is too big to say], words)"""
    bad, wild, words = [], [], []
    for q, (sign, floor, cap) in RULES.items():
        if q not in state[0]:
            continue
        a, b = [x[q] for x in state], [x[q] for x in nothing]; scale = 100 / st.mean(b) if q in PART else 1
        err = 3 * st.stdev(b) * scale * (1 / len(a) + 1 / len(b)) ** .5; limit = max(floor, err); d = (st.mean(a) - st.mean(b)) * scale
        if q != "dwm" and limit > cap:
            wild.append("%s: spread too big (%.1f)" % (WORDS[q], limit))
        if d * sign > min(limit, cap):
            bad.append("%s %+.2f%s (limit %.2f)" % (WORDS[q], d, " %" if q in PART else "", min(limit, cap)))
        words.append("%s %+.2f/%.2f" % (q, d, min(limit, cap)))
    return bad, wild, " ".join(words)


def run(scene, rounds=3, say=print):
    os.makedirs(S.OUT, exist_ok=True); shutil.copy2(os.path.join(S.HERE, "LmonitorCore.exe"), S.CORE); S.k.SetThreadExecutionState(0x80000003); S.u.SetProcessDpiAwarenessContext(S.ctypes.c_void_p(-4))
    if S.names() & {"lmonitor.exe", "lmonitorcore.exe"}:
        return [("the game with Lmonitor, scene " + scene, None, "Lmonitor is open: not tested", [])]
    states = collections.OrderedDict(STATES); states[BAD] = (S.BAR, ["/stream"])
    if scene == "60":
        states["1.44.0 bar"] = (S.BAR, None)                                  # the budgets come from the best Lmonitor there was: judged below, not here
        states = collections.OrderedDict((k, v) for k, v in states.items() if "no recording" not in k)       # (what recording costs shows where the card is full)
    gpu, dwm = S.card(), next(p for p in psutil.process_iter(["name"]) if p.info["name"] == "dwm.exe"); res = collections.OrderedDict((k, []) for k in ["nothing", *states]); n = [100]

    def piece(name):
        n[0] += 1; rows = []; x = S.undisturbed(lambda: S.one("nothing", 100 + n[0] % 30, gpu, dwm, states.get(name), SCENES[scene], rows), say)
        res[name].append(numbers(x, rows, scene)); say("%-26s" % name + " ".join("%s %.2f" % z for z in res[name][-1].items() if z[0] != "whole"), flush=True)
        if states.get(name) and x["rec"] is not None and (x["rec"] >= 0) != ("no recording" not in name):
            raise RuntimeError("%s: the recording was %s" % (name, x["rec"]))
    for r in range(rounds):
        order = ["nothing", "nothing", *states]; random.shuffle(order)
        for name in order:
            piece(name)
    for _ in range(2):                                                        # not sure yet: more of the same, everything counts
        more = [k for k in states if k not in (BAD, "1.44.0 bar") and any(judge(res[k], res["nothing"])[:2])]
        if not more:
            break
        say("measured further: " + ", ".join(more)); order = (more + ["nothing"]) * 4 if len(more) < 4 else (more + ["nothing"] * 2) * 2; random.shuffle(order)
        for name in order:
            piece(name)
    out = []; b = judge(res[BAD], res["nothing"]); out.append(("scene %s: the test sees the known bad way" % scene, bool(b[0]), "; ".join(b[0]) or b[2], []))
    for k in states:
        if k not in (BAD, "1.44.0 bar"):
            bad, wild, words = judge(res[k], res["nothing"]); out.append(("scene %s, no effect on the game: %s" % (scene, k), not bad and not wild, "; ".join(bad + wild) or "%d pieces: %s; own %.2f %%, %.0f MB" % (len(res[k]), words, st.mean(x["own"] for x in res[k]), st.mean(x["MB"] for x in res[k])), []))
    if scene == "60":
        h = [x["whole"]["hits"] for k in states if k not in (BAD, "1.44.0 bar") and "window" not in k for x in res[k]]; n, near, else_ = (sum(z[i] for z in h) for i in range(3)); part = 100 * (near - else_) / max(1, n)
        out.append(("scene 60: the overlay's pictures do not disturb the game's frames", n >= 150 and part <= HIT, "%d of %d pictures, %d anyway: %.1f %% (limit %.0f)" % (near, n, else_, part, HIT), []))
    if scene == "60":                                                         # and the budgets against 1.44.0
        mid = {k: {q: st.median(x["whole"][q] for x in v) for q in v[0]["whole"] if q not in ("pics", "rec", "hits")} for k, v in res.items()}
        for k, name in (("no overlay", "nothing shown"), ("simple", "simple"), ("custom", "bar"), ("dashboard", "dashboard"), ("graph", "graph"), ("dashboard + graph", "both")):
            m = mid[k + ", recording"]; bad = S.wrong(m, mid["nothing"], mid["1.44.0 bar"]); out.append(("beside a game: 1.45 " + name, not bad, ", ".join(bad) or "dwm %.1f, own %.2f %%, %.0f MB; 1.44.0 %.2f %%, %.0f MB" % (m["dwm"], m["own"], m["MB"], mid["1.44.0 bar"]["own"], mid["1.44.0 bar"]["MB"]), []))
    json.dump(res, open(os.path.join(V, "effect_%s.json" % scene), "w"), indent=1); return out


if __name__ == "__main__":
    a = sys.argv[1:]
    for name, ok, words, _ in run(a[0] if a else "free", int(a[1]) if len(a) > 1 else 3):
        print("ok  " if ok else "FAIL", name, "|", words, flush=True)
