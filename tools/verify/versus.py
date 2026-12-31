"""The window in C++ (LMONITOR_WINDOW) against the Python window of the same source, by turns, on the same data, beside the same core.
    versus.py cost [rounds]      time to open, processor, memory        versus.py ui [rounds]      the longest time without a new picture, page by page
    versus.py game [rounds]      the stand-in game (native/core/sim_game.cpp) with nothing beside it, and with the recording, the overlay and each window open behind it"""
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(os.path.dirname(HERE)), "native", "core"))
import flows                                                                  # noqa: E402
import perf                                                                   # noqa: E402
import smooth                                                                 # noqa: E402
EXE = os.environ["LMONITOR_WINDOW"]


def one(cpp, f):
    if cpp:
        os.environ["LMONITOR_WINDOW"] = EXE
    else:
        os.environ.pop("LMONITOR_WINDOW", None)
    return f()


def main():
    what, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2
    if what == "cost":
        d = [flows.data("vs%d" % i, on=False) for i in (0, 1)]; r = [[], []]
        for k in range(n + 1):
            for i in ((0, 1), (1, 0))[k % 2]:
                x = one(i, lambda: perf.cost(perf.ROOT, True, d[i])); k and r[i].append(x)      # (the first only fills what is kept)
        for j, name in enumerate(("opens, s", "processor to open, s", "processor of the first 14 s, s", "Home open, % of a core (with the core)", "memory, MB (with the core)")):
            print("%-40s Python %8.2f   C++ %8.2f   (%s | %s)" % (name, *[st.median(x[j] for x in v) for v in r], *[" ".join("%.2f" % x[j] for x in v) for v in r]), flush=True)
    elif what == "game":
        import shutil
        import psutil
        import sim_test as S
        os.makedirs(S.OUT, exist_ok=True); shutil.copy2(flows.CORE, S.CORE); os.environ["APPDATA"] = os.path.join(flows.V, "profile")
        gpu, dwm, r = S.card(), next(p for p in psutil.process_iter(["name"]) if p.info["name"] == "dwm.exe"), {}
        for k in range(n):
            for i in ((None, 0, 1), (1, 0, None))[k % 2]:
                x = one(i, lambda: S.one("nothing" if i is None else "window", 90 + k * 3 + (i or 0), gpu, dwm, None if i is None else (S.BAR, [S.WINDOW])))
                if x is None:
                    print("stopped: somebody is back at the PC"); continue
                r.setdefault(i, []).append(x); print({None: "nothing", 0: "Python", 1: "C++"}[i], " ".join("%s %.1f" % (a, x[a]) for a in ("fps", "low", "late_calm", "late_change", "clock", "use", "own", "MB", "dwm")), flush=True)
    else:
        r = [{}, {}]
        for k in range(n):
            for i in ((0, 1), (1, 0))[k % 2]:
                for p, v in one(i, lambda: smooth.opened(smooth.ROOT, True, "vsui%d" % i)).items():
                    r[i].setdefault(p, []).extend(v)
        mid = [{p: st.median(v) for p, v in x.items()} for x in r]
        for p in flows.PAGES:
            print("%-16s Python %6.1f ms   C++ %6.1f ms" % (p, mid[0][p], mid[1][p]))
        print("%-16s Python %6.1f ms   C++ %6.1f ms" % ("all together", sum(mid[0].values()), sum(mid[1].values())))


if __name__ == "__main__":
    main()
