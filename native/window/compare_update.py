"""Updates: signatures, manifests, what a list of releases means, a whole download from a small server on this PC; the C++ window against lmonitor/updater.py.
    python native/window/compare_update.py _build/window/test_update.exe"""
import base64
import hashlib
import http.server
import json
import os
import random
import sys
import tempfile
import threading
import urllib.request

from same import Same

from lmonitor import ed25519, updater

FILES = {}                      # path -> (code, bytes, how many of them are really sent)


class Web(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        who, _, path = self.path[1:].partition("/")
        code, data, sent = FILES.get("/" + path, (404, b"", None))
        if who == "c":                       # the C++ side asks this server where Python asks github.com
            data = data.replace(b"https://github.com", BASE.encode()) if not path.endswith(".exe") else data
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data if sent is None else data[:sent])

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOST = "http://127.0.0.1:%d" % srv.server_port
BASE = HOST + "/c"


def opener(req, timeout=15):
    url = req.full_url.replace("https://github.com", HOST + "/p").replace("https://api.github.com", HOST + "/p")
    return urllib.request.urlopen(url, timeout=timeout)


def here(x):
    return json.loads(json.dumps(x, ensure_ascii=False).replace("https://github.com", BASE))


def main():
    s, r = Same(), random.Random(5)
    sk = bytes(range(32))
    pk = ed25519.public_key(sk)
    updater.PUBLIC_KEY = pk.hex()
    s.add("key", pk.hex(), True)
    s.add("web", [BASE, BASE], True)
    for n in range(40):                      # right ones, and one bit wrong in the key, the text or the signature
        key = r.randbytes(32)
        msg, pub = r.randbytes(n * 7), ed25519.public_key(key)
        sig = ed25519.sign(key, msg)
        bad = [pub, msg or b"x", sig]
        i = n % 4
        if i < 3:
            b = bytearray(bad[i])
            b[r.randrange(len(b))] ^= 1 << r.randrange(8)
            bad[i] = bytes(b)
        s.add("sig", [x.hex() for x in (pub, msg, sig)], ed25519.verify(pub, msg, sig))
        s.add("sig", [x.hex() for x in bad], ed25519.verify(*bad))
    q = ed25519._q
    for x in (0, 1, q - 1, q, q + 5, 2 ** 255 - 20, 2 ** 255 - 19, 2 ** 256 - 1):      # numbers at the edge
        e = x.to_bytes(32, "little")
        s.add("sig", [pk.hex(), "", (e + e).hex()], ed25519.verify(pk, b"", e + e))
        s.add("sig", [e.hex(), "", (e + b"\0" * 32).hex()], ed25519.verify(e, b"", e + b"\0" * 32))
    for t in ("v1.15.3", "1.15.3-dev", "x", "", "1", "v2.0.0.1", None, " 1.2 "):
        got = updater.parse_version(t)
        s.add("ver", t, list(got or []))
    for t in ("# Hi\n\n- **one** [link](http://x)\n+ two ![p](q.png)\n\n__three__ `x`", "", None, "\r\n".join("- line %d %s" % (i, "y" * 200) for i in range(20)), "* فارسی\n## سلام"):
        s.add("notes", t, updater.clean_notes(t))

    def signed(m, wrong=False):
        raw = m if isinstance(m, bytes) else json.dumps(m).encode()
        sig = ed25519.sign(sk, raw)
        return {"payload": base64.b64encode(raw + (b" " if wrong else b"")).decode(), "signature": base64.b64encode(sig).decode()}
    exe = r.randbytes(300000)
    good = {"product": "Lmonitor", "version": "1.50.0", "installer": "Lmonitor_Setup_1.50.0.exe", "size": len(exe), "sha256": hashlib.sha256(exe).hexdigest(), "mandatory": True, "min_version": "1.40.0", "reason_en": "Why", "reason_fa": "چرا"}
    docs = [signed(good), signed(good, True), signed(b"not json"), signed([1]), {}, {"payload": 5}, {"payload": "%%%", "signature": "x"}, "text", None]
    docs += [signed(dict(good, **c)) for c in ({"product": "X"}, {"version": "x"}, {"installer": "a.exe"}, {"installer": "Lmonitor_Setup_1.exe\n"}, {"size": 0}, {"size": "5"}, {"size": 1.5}, {"sha256": "ab"}, {"sha256": good["sha256"].upper()}, {"mandatory": False}, {"extra": 1})]
    for d in docs:
        s.add("doc", d, updater.verify_manifest(d))
    for c in ({}, {"mandatory": False}, {"mandatory": 1}, {"mandatory": False, "min_version": None}, {"mandatory": False, "min_version": "1.46.1"}, {"version": "1.46.0"}):
        for cur in ("1.46.0", "1.50.0", "2.0", "1.39"):
            s.add("must", [dict(good, **c), cur], updater.is_mandatory(dict(good, **c), cur))
    for tag in (None, "1.50.0"):
        s.add("info", [good, tag], here(updater.manifest_info(good, tag)))
    first = s.run(sys.argv[1])              # (before PySide6 is loaded: it puts its own Qt first in PATH)
    # what is asked must be true when the C++ side asks: one path of files for each question, so each has versions of its own
    rel = "/%s/releases" % updater.REPO

    def release(v, tag=None, manifest=None, asset=True, digest=True, **more):
        tag = tag or "v" + v
        name = "Lmonitor_Setup_%s.exe" % v
        if manifest:
            FILES["%s/download/%s/lmonitor-update.json" % (rel, tag)] = (200, json.dumps(manifest).encode(), None)
        return dict({"tag_name": tag, "html_url": updater.PAGE + "/tag/" + tag, "body": "## New\n- **x** " + v, "assets": [{"name": name, "size": len(exe), "browser_download_url": "%s/download/%s/%s" % (updater.PAGE, tag, name), **({"digest": "sha256:" + good["sha256"]} if digest else {})}] if asset else []}, **more)
    m = lambda v, **c: signed(dict(good, version=v, installer="Lmonitor_Setup_%s.exe" % v, **c))
    lists = [[release("1.60.0", manifest=m("1.60.0")), release("1.45.0")], [release("1.61.0", manifest=m("1.61.0", mandatory=False, min_version=""))], [release("1.62.0", tag="1.62.0", manifest=m("1.62.0"))], [release("1.63.0")], [release("1.64.0", digest=False)], [release("1.65.0", asset=False)],
             [release("1.66.0", manifest=m("1.60.0"))], [release("1.67.0", draft=True), release("1.44.0")], [release("1.46.0")], [], [release("1.68.0", prerelease=True, manifest=m("1.68.0", min_version="1.46.5", mandatory=False))], [release("1.9.0"), release("1.70.0", body=None)], {"message": "x"}]
    api = "/repos/%s/releases?per_page=20" % updater.REPO
    from same import plain
    import subprocess                        # these change the server between two questions: asked one at a time
    bad = asked = 0
    p = subprocess.Popen([os.path.abspath(sys.argv[1])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")

    def ask(what, given, want):
        nonlocal bad, asked
        p.stdin.write(json.dumps([what, given]) + "\n")
        p.stdin.flush()
        got, asked = json.loads(p.stdout.readline()), asked + 1
        if got != plain(want):
            bad += 1
            print("NOT THE SAME", what, "\n   python:", str(want)[:500], "\n   C++:   ", str(got)[:500])
    ask("key", pk.hex(), True)
    ask("web", [BASE, BASE], True)
    old = updater.latest.__defaults__

    def py(cur):
        from lmonitor.qt.bridge import Bridge
        try:
            return here(updater.latest(cur, opener))
        except Exception as e:
            return ["error", Bridge._plain_error(e)]
    for x in lists:
        FILES[api] = (200, json.dumps(x).encode(), None)
        ask("latest", "1.46.0", py("1.46.0") if isinstance(x, list) else ["error", "GitHub did not answer. Try again later."])
    for code in (500, 404):
        FILES[api] = (code, b"", None)
        ask("latest", "1.46.0", py("1.46.0"))
    FILES[api] = (403, b"", None)
    for tags in (["v1.60.0", "v1.45.0"], ["v1.63.0"], ["v1.40.0"], ["nothing"]):
        FILES[rel + ".atom"] = (200, "".join('<link href="%s/tag/%s"/>' % (updater.PAGE, t) for t in tags).encode(), None)
        ask("latest", "1.46.0", py("1.46.0"))
    tmp = tempfile.mkdtemp()
    url = "%s/download/v1/%s" % (updater.PAGE, good["installer"])
    path = rel + "/download/v1/" + good["installer"]
    info = dict(updater.manifest_info(good), url=url, mandatory=True, signed=True)
    for how, change in (((200, exe, None), {}), ((200, exe, 1000), {}), ((200, exe + b"x", None), {}), ((200, exe[:-1] + b"y", None), {}), ((200, exe[:-5], None), {}), ((404, b"", None), {}), ((503, b"", None), {}), ((200, exe, None), {"sha256": None}), ((200, exe, None), {"sha256": None, "mandatory": False}), ((200, exe, None), {"signed": False})):
        FILES[path] = how
        i = dict(info, **change)
        seen = []
        from lmonitor.qt.bridge import Bridge
        try:
            f = updater.download(i, os.path.join(tmp, "p"), opener, lambda d, t: seen.append([d, t]))
            want = [os.path.basename(f), seen[-1], True]
            os.remove(f)
        except Exception as e:
            want = ["error", isinstance(e, updater.BadFile), Bridge._plain_error(e), 0]
        folder = os.path.join(tmp, "c")
        ask("download", [here(i), folder], want)
        for f in os.listdir(folder) if os.path.isdir(folder) else ():
            os.remove(os.path.join(folder, f))
    for setup, prog, folder in (("C:\\a b\\100%.exe", "D:\\App\\Lmonitor\\Lmonitor.exe", os.path.join(tmp, "s")), ("C:\\کاربر\\x.exe", "C:\\کاربر\\Lmonitor.exe", os.path.join(tmp, "فارسی"))):
        with open(updater.write_install_script(setup, prog, 4711, "1.50.0", folder), encoding="utf-8", newline="") as f:
            ask("script", [setup, prog, 4711, "1.50.0", folder], f.read())
    for t in ("0 1.50.0\n", "5\n", "x y", "", None, "-1073741515 1.5"):
        want = []
        for _ in range(2):                   # read once: the second time it is gone
            f = os.path.join(tmp, "install_result.txt")
            if t is not None and not want:
                open(f, "w").write(t)
                res = updater.read_install_result(tmp)
                open(f, "w").write(t)
            else:
                res = updater.read_install_result(tmp) if t is None else None
            want.append(res)
            ask("result", tmp, res)
    p.stdin.close()
    print("%d questions with the server, %d not the same" % (asked, bad))
    updater.latest.__defaults__ = old
    return first or int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
