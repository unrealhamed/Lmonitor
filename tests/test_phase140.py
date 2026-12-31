"""1.47.0, Sessions: the pointer over a pause, a drop or a time the game was closed says when it was by the clock (from - to). The width of the chart
leaves out the time that was not recorded, the clock did not. And Home moves while its window is in front beside a game that waits behind it.
Run on another desktop (tools/desk.py). LMONITOR_WINDOW = the C++ window; SHOTS = a folder for pictures."""
import json
import math
import os
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_phase139 as P139
from test_phase138 import CORE, hidden
from lmonitor.engine.sessions import SessionStore

GAP_AT, GAP = 700, 500                                  # s of play before the game was closed, and how long it was closed
PAUSE = (300, 360)                                      # another window was in front
DROP = (500, 512)
START = time.mktime((2026, 12, 30, 22, 0, 0, 0, 0, -1))
at = lambda s: time.strftime("%H:%M:%S", time.localtime(START + s))


def session():
    n = 600
    t = [START + 2 * i for i in range(n)]
    keys = ("t fps c_use c_temp c_clk c_pow g_use g_temp g_clk g_pow vram vram_total ram avail g_plim g_therm core fg ac io ft_med hitch frames sync bg rfps gen lat jit g_hot").split()
    c = {k: [] for k in keys}
    for i in range(n):
        s = 2 * i
        away, slow = PAUSE[0] <= s < PAUSE[1], DROP[0] <= s < DROP[1]
        f = 5.0 if away else 30.0 if slow else 100 + math.sin(i / 5)
        row = dict(t=t[i], fps=f, c_use=30, c_temp=70, c_clk=3500, c_pow=40, g_use=96, g_temp=65, g_clk=2200, g_pow=100, vram=4, vram_total=8, ram=60, avail=6, g_plim=False, g_therm=False,
                   core=60, fg=not away, ac=True, io=0.0, ft_med=1000 / f, hitch=0, frames=int(2 * f), sync=0, bg=None, rfps=None, gen=0, lat=None, jit=.01, g_hot=70)
        for k in keys:
            c[k].append(row[k])
    pair = lambda a, b: [a, b]
    sm = {"game": "test_game.exe", "start": START, "end": START + 2 * n + GAP, "duration": 2.0 * n, "samples": n, "cpu_name": "intel core i7-12700h", "gpu_name": "nvidia geforce rtx 4070 laptop gpu",
          "avg_fps": 100.0, "low1": 60.0, "low01": 30.0, "frames": 110000, "ft": [10.0, 16.7, 33.3], "c_use": pair(30, 40), "g_use": pair(96, 99), "ram": pair(60, 61), "c_temp": pair(70, 72), "g_temp": pair(65, 66),
          "g_hot": pair(70, 71), "c_clk": pair(3500, 3600), "g_clk": pair(2200, 2300), "c_pow": pair(40, 45), "g_pow": pair(100, 105), "vram_peak": 4, "vram_total": 8, "c_approx": False, "gpu_status": "cool",
          "cpu_status": "ok", "mem_status": "ok", "findings": [], "drops": [], "apps": [], "gaps": [{"at": GAP_AT, "secs": GAP, "who": "game"}], "live": False}
    return sm, c


@unittest.skipUnless(hidden() and os.path.exists(CORE), "shows a window: tools/desk.py")
class Clock(P139.Page):
    test_remove = test_public = None

    def put(self, name, d):
        super().put(name, d)
        if name == "settings.json":                     # the first file of the new folder: the session comes with it
            SessionStore(os.path.join(self.f, "sessions.db")).save(*session())

    def tip(self, s):
        """What stands under the pointer s seconds after the start."""
        x, y = self.w.js("(function(){%s;var c=f(contentItem,'sessionChart').children;for(var i=0;i<c.length;++i)if(c[i].began!==undefined){var m=ma(c[i]),p=m.mapToItem(null,%f*c[i].plotW/c[i].span,40);return [p.x,p.y]}})()" % (self.FIND, s))
        self.w.send("move %d %d" % (x, y))
        time.sleep(.5)
        return self.w.js("(function(){%s;var r=[];function g(i){if(!i||!i.visible)return;if(/^chart(Time|Part|Event)$/.test(i.objectName))r.push(i.text);var c=i.children||[];for(var k=0;k<c.length;++k)g(c[k])}"
                         "g(f(contentItem,'sessionChart'));return r.join('\\n')})()" % self.FIND).translate({0x2066: None, 0x2067: None, 0x2068: None, 0x2069: None, 0x200f: None})

    FIND = "function f(i,n){if(!i||!i.visible)return null;if(i.objectName===n)return i;var c=i.children||[];for(var k=0;k<c.length;++k){var r=f(c[k],n);if(r)return r}return null}function ma(i){if(i.first!==undefined&&i.px!==undefined)return i;var c=i.children||[];for(var k=0;k<c.length;++k){var r=ma(c[k]);if(r)return r}return null}"     # (drawn from left to right in a mirrored window)

    def test_times(self):
        for lang, mode in (("en", "dark"), ("fa", "light")):
            self.open(phones=0, language=lang, ui_mode=mode)
            self.w.send("page Sessions")
            time.sleep(5)
            between = (lambda a, b: "%s to %s" % (a, b)) if lang == "en" else (lambda a, b: "از %s تا %s" % (a, b))
            seen = {}
            for name, s in (("before", 100), ("pause", sum(PAUSE) / 2), ("drop", DROP[0]), ("gap", GAP_AT), ("after", 1000)):
                seen[name] = self.tip(s)
                print(lang, name, "|", seen[name].replace("\n", " / "))
                self.shot("%s_%s" % (name, lang))
                time.sleep(.4)
            near = lambda text, s, off=6: any(at(s + d) in text for d in range(-off, off + 1))
            self.assertTrue(near(seen["before"], 100))
            self.assertTrue(near(seen["after"], 1000 + GAP), "the time the game was closed counts for the clock")
            self.assertFalse(near(seen["after"], 1000))
            self.assertTrue(any(between(at(PAUSE[0] + a), at(PAUSE[1] + b)) in seen["pause"] for a in range(-4, 5) for b in range(-4, 5)), seen["pause"])
            self.assertIn(between(at(GAP_AT), at(GAP_AT + GAP)), seen["gap"])
            self.assertTrue(any(between(at(DROP[0] + a), at(DROP[1] + b)) in seen["drop"] for a in range(-4, 5) for b in range(-6, 7)), seen["drop"])
            self.assertEqual(self.w.errors(), "")
            self.doCleanups()

    def test_home_beside_a_game(self):
        self.open(phones=0)
        self.w.send("page Your PC")
        time.sleep(3)
        look = ("(function(){Clock.dash=Object.assign({},Clock.dash,{ready:true,now:Object.assign({},Clock.dash.now,{recording:true,game:null})});"       # a game waits behind the window
                "var a=[active,beside,Clock.away];%sreturn JSON.stringify(a)})()")
        shot = "contentItem.grabToImage(function(r){r.saveToFile('%s')});" % os.path.join(os.environ["SHOTS"], "home_behind.png").replace("\\", "/") if os.environ.get("SHOTS") else ""
        self.w.js("requestActivate()")
        time.sleep(2.5)
        self.assertEqual(json.loads(self.w.js(look % "settled=false;a.push(Clock.away);")), [True, True, False, True], "in front it moves; the moment it is not in front (settled goes out), it rests")
        time.sleep(2.5)
        self.w.js(look % shot)
        time.sleep(1)
        self.assertEqual(self.w.errors(), "")

    def test_dots_of_a_drive_at_rest(self):
        """A drive is opened while another window is in front (nothing moves then): the dots of its data lie on their way, not in the corner of the map."""
        self.open(phones=0)
        self.w.send("page Your PC")
        time.sleep(4)
        on, p = [True], os.path.join(self.d, "w.bin")

        def write():
            while on[0]:
                with open(p, "wb") as f:
                    f.write(os.urandom(8 << 20)); f.flush(); os.fsync(f.fileno())
                time.sleep(.3)
        t = threading.Thread(target=write)
        t.start()
        try:
            self.w.js("Motion.resting=true; content.item.testOpen='nvme'; 1")
            time.sleep(5)
            dots = json.loads(self.w.js("(function(){var o=[];function f(i){if(!i||!i.visible)return;if(i.way!==undefined&&(i.cuts||i.run!==undefined)&&i.way.length>1){var k=i.children;"
                                        "for(var a=0;a<k.length;++a)if(k[a].children&&k[a].children.length===2)o.push([k[a].x,k[a].y])}var c=i.children||[];for(var j=0;j<c.length;++j)f(c[j])}"
                                        "f(contentItem);return JSON.stringify([Motion.resting,o])})()"))
            self.shot("drive_at_rest")
        finally:
            on[0] = False
            t.join()
        self.assertTrue(dots[0], "nothing moves")
        self.assertGreater(len(dots[1]), 2)
        self.assertNotIn([0, 0], dots[1])
        self.assertEqual(self.w.errors(), "")


del P139.Page                                           # (its own tests run in their own file)
if __name__ == "__main__":
    unittest.main(verbosity=2)
