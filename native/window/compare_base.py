"""The settings, colours and keys of the C++ window against the Python code: the same input, the same answer.
    python native/window/compare_base.py TEST_BASE.exe [rounds]"""
import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from lmonitor.engine import base as B  # noqa: E402
from lmonitor.engine.hotkey import Hotkey as K  # noqa: E402
from lmonitor.backend import Backend  # noqa: E402

S, P, D = B.Settings, B.OverlayPresets, B.Settings.DEFAULTS
ODD = [None, True, False, 0, 1, 2, -1, 5, 57, 63, 100, 101, 250, 0.5, 12.5, 3.0, 1e20, "", "x", "F9", "Ctrl+F9", "custom", "left", "tr", "\u062d\u0627\u0645\u062f", "a" * 70, " a \n b ", [], ["on"], ["fps", "ft", "fps"],
       ["cpu", "gpu"], {}, {"fps": True}, {"a.exe": "Game"}, {"B.exe": {"on": True, "pos": "br", "hud2_on": True}}, "12", " 77 ", "reduced", "python"]
WORDS = {"pos": S.POS, "hud_pos": B.Hud.POS, "ov_design": S.DESIGNS, "ov_preset": ["minimal", "custom", "card", "graph", "full", ""], "ui_accent": [a[0] for a in B.Theme.UI_ACCENTS] + ["auto", "teal"], "ui_mode": B.Theme.UI_MODES,
         "ui_scale": [90, 100, 110, 120, 130], "on": [True, False], "hud_on": [True, False], "x": [None, 5, -20], "y": [None, 5, 900], "language": ["fa", "en"], "overlay_key": ["F9", "Ctrl+M", "Alt+Tab", "Num 1", "Shift+K"],
         "hud_items": [["fps"], ["c_temp", "g_temp", "zz"]], "ov_places": [{"card": {"pos": "tr", "x": 1, "y": 2}, "minimal": {"pos": "custom", "x": 3, "y": 4, "ov_side": "left", "monitor": "x"}}],
         "ov_custom": [{"fps": True, "g_temp": True, "c_use": False}], "ov_last": [["on"], ["hud_on", "on"]], "alerts_off": [["gpu", "cpu", "zz"]], "graph_lines": [["c_temp", "fan:a", "net_up"]],
         "game_titles": [{"Fort.exe": " Fort\0nite ", "x.exe": "Python", "python.exe": "Python"}], "game_names": [{"FORT.exe": "  My  Game ", "b.exe": 5, "c.exe": None, "d.exe": 1.5}],
         "game_profiles": [{"A.exe": {"on": False, "hud_on": True, "pos": "br", "zz": 1}, "x.exe": {"on": True}}, {"c.exe": 5}]}
OLD = {"ui_theme": ["day", "paper", "night"], "graph_off": [["c_temp"], 5], "alert_v": [1, 2], "hud2_on": [True, False], "hud2_items": [["fps", "r_use"]], "hud2_pos": ["bl"], "show_graph": [False, True], "f9_on": [True], "view3d": [1],
       "show": [{"fps": True, "graph": 0, "c_use": False}, 5], "order": [{"groups": ["CPU", "FPS", "x"], "items": {"GPU": ["g_mem", "g_use"], "CPU": 5}}, 7]}


def raw(r, n):
    out = {}
    for _ in range(n):
        k = r.choice(list(D) + list(OLD))
        good = OLD.get(k) or WORDS.get(k)
        out[k] = r.choice(good) if good and r.random() < .8 else r.choice(ODD if k not in ('game_names', 'game_titles') else ODD[:-6])
    return out


def py_raw(x):
    s = object.__new__(S)
    try:
        return s._from_raw(json.loads(json.dumps(x)))
    except Exception:
        return s._clean(json.loads(json.dumps(D)))


class Back:                 # Backend's own methods about the settings, without the rest of it
    set_setting, set_many, set_show, _take, set_order = Backend.set_setting, Backend.set_many, Backend.set_show, Backend._take, Backend.set_order
    game = None

    def overlay_changed(self):
        pass


def step(b, a):
    s, n = b.settings, a[0]
    if n == "set":
        return b.set_setting(a[1], a[2])
    if n == "many":
        return b.set_many(a[1])
    if n == "show":
        return b.set_show(a[1], a[2])
    if n in ("begin", "end", "forget"):
        return {"begin": s.begin_game, "end": s.end_game, "forget": s.forget_game}[n](*a[1:])
    if n == "preset":
        v = P.values(a[1], s.data)
        return v is not None and b.set_many(v)
    if n == "on":
        return b.set_many(P.switch(s.data, a[1]))
    if n == "part":
        v = P.part(s.data, a[1], a[2])
        return bool(v) and b.set_many(v)
    if n == "after":
        return P.after(s.data)
    return b.set_order(a[1]) if n == "order" else s.reset_overlay() and None if n != "reset" else s.note_change(s.reset_overlay())


def story(x):
    b = Back()
    b.settings = object.__new__(S)
    b.settings.data, b.settings.game, b.settings.base = py_raw(x[0]), "", {}
    out = []
    for a in x[1]:
        said = step(b, a)
        s = b.settings
        saved = {**s.data, **s.base} if s.game else s.data
        out.append([said, s.game, json.loads(json.dumps(saved)), P.current(s.data), P.parts(s.data)])
    return out


def steps(r, n):
    out = []
    for _ in range(n):
        k = r.choice(["set", "set", "many", "show", "begin", "end", "forget", "preset", "preset", "on", "part", "after", "order", "reset"])
        some = r.choice([q for q in D if q in WORDS] or list(D))
        out.append({"set": lambda: [k, some, r.choice(list(WORDS.get(some, [])) + ODD[:12])], "many": lambda: [k, {"pos": "custom", "x": r.randrange(900), "y": r.randrange(500), "monitor": "primary"}], "show": lambda: [k, r.choice(B.Metrics.KEYS), r.random() < .5],
                    "begin": lambda: [k, r.choice(["A.exe", "b.exe"])], "end": lambda: [k], "forget": lambda: [k, r.choice(["A.exe", "b.exe"])], "preset": lambda: [k, r.choice(["minimal", "custom", "card", "graph", "zz"])],
                    "on": lambda: [k, r.random() < .5], "part": lambda: [k, r.choice(["bar", "dash", "graph"]), r.random() < .5], "after": lambda: [k], "order": lambda: [k, r.choice(OLD["order"])], "reset": lambda: [k]}[k]())
    return out


def main():
    r, n = random.Random(46), int(sys.argv[2]) if len(sys.argv) > 2 else 400
    ask, want = [], []

    def add(q, a):
        ask.append(q)
        want.append(json.loads(json.dumps(a)))
    add(["raw", {}], py_raw({}))
    plain = lambda k, v: not (k in ('game_names', 'game_titles') and isinstance(v, dict) and any(isinstance(q, dict) for q in v.values()))      # (a dict as a name: Python's own spelling of it, never in a real file)
    for k in list(D) + list(OLD):
        for v in ODD + list(WORDS.get(k, [])) + OLD.get(k, []):
            plain(k, v) and add(["raw", {k: v}], py_raw({k: v}))
    for _ in range(n):
        x = raw(r, r.randrange(2, 30))
        add(["raw", x], py_raw(x))
    for _ in range(n // 4):
        x = [raw(r, r.randrange(0, 12)), steps(r, 25)]
        add(["story", x], story(x))
    for m in ("dark", "light", "zz"):
        for a in [q[0] for q in B.Theme.UI_ACCENTS] + ["zz"]:
            for solid in (True, False):
                add(["colors", [m, a, solid]], B.Theme.ui_colors(m, a, solid))
    keys = [m + v for v in K.VK for m in ("", "Ctrl+", "Alt+", "Shift+", "Shift+Ctrl+", "Ctrl+Alt+Shift+")] + ["", "x", None, 5, "Ctrl+", "Ctrl+Ctrl+F1", "a" * 50]
    for t in keys:
        no = lambda mods, vk: False
        add(["key", t], [K.clean(t), K.look(t), K.clean_mark(t, "F9"), K.check(t, no, "Ctrl+O"), K.check(t, no, "", True)])
    T = B.Thresholds
    for v in [None, 0, 54.5, 55.5, 64.5, 69.5, 69.6, 70, 74.9, 85, 89.5, 90, 90.5, 94.9, 95, 105, 200]:
        add(["limits", v], [T.temp(v), T.temp(v, "gpu"), T.temp(v, "xx"), T.use(v, "gpu"), T.mem(v), T.vram(v)])
    for _ in range(300):
        v = r.choice([r.uniform(-1e3, 1e3), r.randrange(-40, 40) / 8, r.random() * 10 ** r.randrange(-8, 20)])
        add(["round", v], [float(round(v)), round(v, 1), round(v, 2)])
    odd = [1e16, 1e15, 123456789012345680.0, 1e-4, 1e-5, 0.1, 5e-324, 1.7976931348623157e308, -0.0, "\u062d\u200c\U0001F600\n\"\\\x01", [1, {"b": 1, "a": 2}]]
    text = [json.dumps(x) for x in odd]
    out = subprocess.run([os.path.abspath(sys.argv[1])], input="\n".join([json.dumps(q) for q in ask] + ['["echo", %s]' % t for t in text]) + "\n", capture_output=True, encoding="utf-8")
    got = out.stdout.splitlines()
    bad = 0
    for q, a, g in zip(ask, want, got):
        g = json.loads(g)
        if g != a:
            bad += 1
            if bad <= 14:
                print("NOT THE SAME", json.dumps(q)[:300])
                diff = [(k, a.get(k), g.get(k)) for k in {**a, **g} if a.get(k) != g.get(k)] if isinstance(a, dict) and isinstance(g, dict) else [(i, x[:2] + x[3:], y[:2] + y[3:], [(k, x[2].get(k), y[2].get(k)) for k in {**x[2], **y[2]} if x[2].get(k) != y[2].get(k)][:4]) for i, (x, y) in enumerate(zip(a, g)) if x != y][:1] if q[0] == "story" else [(a, g)]
                print("   python / C++:", str(diff[:5])[:900])
    for t, g in zip(text, got[len(ask):]):
        if t != g:
            bad += 1
            print("NOT THE SAME", t, g)
    print("%d questions, %d answers, %d not the same%s" % (len(ask) + len(text), len(got), bad, "" if not out.returncode else ", the program ended with %d" % out.returncode))
    return bool(bad or len(got) != len(ask) + len(text) or out.returncode)


if __name__ == "__main__":
    sys.exit(main())
