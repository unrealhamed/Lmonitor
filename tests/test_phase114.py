"""The website in docs/ (tools/site/build_site.py, guides.py): written from one place, both languages, nothing loaded from elsewhere, every file there."""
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
PAGES = [(l, "%s%sindex.html" % ("fa/" if l == "fa" else "", "guides/%s/" % g["slug"] if g else ""), g) for g in [None] + B.GUIDES for l in ("en", "fa")]
IDS = {f: {dict(a).get("id") for t, a in (lambda p: (p.feed(rd(f)), p.tags)[1])(P())} for _, f, _ in PAGES}
seen = {}
for lang, f, g in PAGES:
    html = rd(f); name = lang if g is None else lang + " " + g["slug"]; p = P(); p.feed(html); T = p.tags; here = _os.path.dirname(_os.path.join(DOCS, f))
    root = next(a for t, a in T if t == "html")
    chk(name + ": language and direction", root == {"lang": lang, "dir": "rtl" if lang == "fa" else "ltr"})
    chk(name + ": one h1, no level skipped", [int(t[1]) for t, a in T if re.fullmatch("h[1-6]", t)].count(1) == 1
        and all(b - a <= 1 for a, b in zip(*(lambda h: (h, h[1:]))([int(t[1]) for t, a in T if re.fullmatch("h[1-6]", t)]))))
    urls = [a[k] for t, a in T for k in ("src", "poster") if a.get(k)] + [a["href"] for t, a in T if t == "link" and a["rel"] not in ("canonical", "alternate")]
    urls += [x.split()[0] for t, a in T if a.get("srcset") for x in a["srcset"].split(",")]
    chk(name + ": nothing comes from another site", not [u for u in urls if "//" in u])
    chk(name + ": every file is there", not [u for u in urls if not _os.path.isfile(_os.path.join(here, u))])
    chk(name + ": every picture has a text and a size", all("alt" in a and a.get("width") and a.get("height") for t, a in T if t == "img"))
    ids = {a.get("id") for t, a in T}
    chk(name + ": links inside the page lead somewhere", all(a["href"][1:] in ids for t, a in T if t == "a" and a["href"].startswith("#")))
    lead = []                                        # every link to a page of the site: the page exists, and the place in it
    for t, a in T:
        if t == "a" and not a["href"].startswith(("http", "mailto:", "#")):
            to, _, at = a["href"].partition("#"); to = _os.path.relpath(_os.path.join(here, to, "index.html"), DOCS).replace("\\", "/")
            if to not in IDS or at and at not in IDS[to]: lead.append(a["href"])
    chk(name + ": every link between the pages leads somewhere %s" % lead, not lead)
    other = next(x for l, x, y in PAGES if l != lang and y is g); at = {a.get("hreflang"): a["href"] for t, a in T if t == "link" and a["rel"] == "alternate"}
    url = lambda x: B.SITE + x[:-len("index.html")]
    chk(name + ": its own address, and the same page in the other language", next(a["href"] for t, a in T if a.get("rel") == "canonical") == url(f)
        and at == {lang: url(f), "fa" if lang == "en" else "en": url(other), "x-default": url(f if lang == "en" else other)} and "<loc>%s</loc>" % url(f) in rd("sitemap.xml"))
    d = json.loads(re.search(r'ld\+json">(.*?)</script>', html).group(1))["@graph"]
    if g is None:
        app = [x for x in d if x["@type"] == "SoftwareApplication"][0]
        chk(name + ": version for search engines, no invented rating", app["softwareVersion"] == AppInfo.VERSION and "aggregateRating" not in app)
        chk(name + ": leads to every guide", all('href="guides/%s/"' % x["slug"] in html for x in B.GUIDES))
    else:
        chk(name + ": an article with its date and its way home", [x["@type"] for x in d] == ["Article", "BreadcrumbList"] and d[0]["datePublished"] == g["day"] and d[0]["headline"] == g[lang]["h1"])
        chk(name + ": both languages have the same parts", [(x[0], len(x[1]) if isinstance(x[1], list) else 0) if isinstance(x, tuple) else "p" for x in g["en"]["body"]]
            == [(x[0], len(x[1]) if isinstance(x[1], list) else 0) if isinstance(x, tuple) else "p" for x in g["fa"]["body"]])
        chk(name + ": no mark is left in the text", not re.search(r"\*\*|\]\(", html.split("</script>")[-1]))
    title, desc = (g[lang] if g else B.META[lang])["title"], (g[lang] if g else B.META[lang])["desc"]; seen.setdefault(title, []).append(f); seen.setdefault(desc, []).append(f)
    chk(name + ": title and description fit a search result", len(title) <= 62 and 100 <= len(desc) <= 160)
chk("no two pages have the same title or description", all(len(x) == 1 for x in seen.values()))
print("%d ok, %d bad" % (ok, bad))
sys.exit(1 if bad else 0)
