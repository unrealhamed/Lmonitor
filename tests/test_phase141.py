"""1.47.0: the pointer goes over everything on every page, as a person's does, and nothing may fail. The other tests change pages by a command, so an error that
only comes with the pointer (the menu, 2026-12-31) was never seen. Run on another desktop (tools/desk.py). LMONITOR_WINDOW = the C++ window."""
import json
import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_phase140 as P140
from test_phase138 import CORE, hidden

# the middle of everything that knows about the pointer, and what can be scrolled goes to its end for the second round
SPOTS = """(function(){var o=[];function f(i){if(!i||!i.visible)return;if(i.containsMouse!==undefined&&i.hoverEnabled){var p=i.mapToItem(null,i.width/2,i.height/2);
if(p.x>0&&p.y>0&&p.x<width&&p.y<height)o.push([Math.round(p.x),Math.round(p.y)])}var c=i.children||[];for(var k=0;k<c.length;++k)f(c[k])}
f(contentItem);return JSON.stringify([width,height,o])})()""".replace("\n", "")
DOWN = """(function(){var n=0;function f(i){if(!i||!i.visible)return;if(i.contentY!==undefined&&i.contentHeight>i.height+20&&i.height>200){i.contentY=i.contentHeight-i.height;++n}
var c=i.children||[];for(var k=0;k<c.length;++k)f(c[k])}f(contentItem);return n})()""".replace("\n", "")


@unittest.skipUnless(hidden() and os.path.exists(CORE), "shows a window: tools/desk.py")
class Pointer(P140.Clock):
    test_times = test_home_beside_a_game = test_dots_of_a_drive_at_rest = None

    def over(self):
        w, h, spots = json.loads(self.w.js(SPOTS))
        way = spots + [[x, y] for y in range(20, h, 60) for x in range(15, w, 60)]
        self.w.send(*["move %d %d" % (x, y) for x, y in way])
        return len(spots)

    def test_everywhere(self):
        self.open(phones=1)
        pages = json.loads(self.w.js("JSON.stringify(pages.map(function(p){return p.name||p.label}))"))
        self.assertGreater(len(pages), 10)
        for p in pages:
            self.w.send("page " + p)
            time.sleep(1.2)
            n = [self.over()]
            if self.w.js(DOWN):
                time.sleep(.3)
                n.append(self.over())
            print(p, n, flush=True)
            self.assertGreater(n[0], 5, p)
            self.assertEqual(self.w.errors(), "", p)


del P140.Clock                                          # (its own tests run in their own file)
if __name__ == "__main__":
    unittest.main(verbosity=2)
