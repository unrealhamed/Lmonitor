"""The website in docs/ (tools/site/build_site.py): written from one place, both languages, nothing loaded from elsewhere, every file there."""
import json, os as _os, re, sys
from html.parser import HTMLParser
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path[:0] = [ROOT, _os.path.join(ROOT, "tools", "site")]
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
DOCS = _os.path.join(ROOT, "docs")
rd = lambda p: open(_os.path.join(DOCS, p), encoding="utf-8").read()
import build_site as B
from lmonitor.engine.appinfo import AppInfo

day = lambda s: re.sub(r"<lastmod>[^<]*", "<lastmod>", s)
old = [n for n, t in B.pages().items() if day(rd(n)) != day(t)]
chk("the pages are what the builder writes, with the version of the app %s" % old, not old and B.VERSION == AppInfo.VERSION)

class P(HTMLParser):
    def __init__(s): super().__init__(); s.tags = []
    def handle_starttag(s, t, a): s.tags.append((t, dict(a)))
for lang, f in (("en", "index.html"), ("fa", "fa/index.html")):
    html = rd(f); p = P(); p.feed(html); T = p.tags; here = _os.path.dirname(_os.path.join(DOCS, f))
    root = next(a for t, a in T if t == "html")
    chk(lang + ": language and direction", root == {"lang": lang, "dir": "rtl" if lang == "fa" else "ltr"})
    chk(lang + ": one h1, no level skipped", [int(t[1]) for t, a in T if re.fullmatch("h[1-6]", t)].count(1) == 1
        and all(b - a <= 1 for a, b in zip(*(lambda h: (h, h[1:]))([int(t[1]) for t, a in T if re.fullmatch("h[1-6]", t)]))))
    urls = [a[k] for t, a in T for k in ("src", "poster") if a.get(k)] + [a["href"] for t, a in T if t == "link" and a["rel"] not in ("canonical", "alternate")]
    urls += [x.split()[0] for t, a in T if a.get("srcset") for x in a["srcset"].split(",")]
    chk(lang + ": nothing comes from another site", not [u for u in urls if "//" in u])
    chk(lang + ": every file is there", not [u for u in urls if not _os.path.isfile(_os.path.join(here, u))])
    chk(lang + ": every picture has a text and a size", all("alt" in a and a.get("width") and a.get("height") for t, a in T if t == "img"))
    ids = {a.get("id") for t, a in T}
    chk(lang + ": links inside the page lead somewhere", all(a["href"][1:] in ids for t, a in T if t == "a" and a["href"].startswith("#")))
    d = json.loads(re.search(r'ld\+json">(.*?)</script>', html).group(1)); app = [x for x in d["@graph"] if x["@type"] == "SoftwareApplication"][0]
    chk(lang + ": version for search engines, no invented rating", app["softwareVersion"] == AppInfo.VERSION and "aggregateRating" not in app)
    title, desc = B.META[lang]["title"], B.META[lang]["desc"]
    chk(lang + ": title and description fit a search result", len(title) <= 62 and 100 <= len(desc) <= 160)
print("%d ok, %d bad" % (ok, bad))
sys.exit(1 if bad else 0)
