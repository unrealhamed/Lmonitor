"""The 3D startup intro and the live laptop on Home (qml/intro3d/): a native Qt Quick 3D port of
docs/intro3d/Lmonitor-intro-3D-v3.html (its last <script> is the spec; numbers are copied as they
are, in its world units: the laptop is W 3.36 x D 2.28; the QML scales the whole scene by 100).

Registered for QML (import LmonitorIntro 1.0):
  IntroMesh { spec: JSON.stringify({kind: "slab", w: .., d: .., h: .., r: .., bev: ..}) }  - geometry
  IntroTex  { name: "lid"; brand: "ASUS" }                                                  - texture
and the context property `introData` (keyboard layout with the prototype's seeded randoms).
Pure Python + QPainter; nothing is downloaded, no files are written."""
import json
import math
import os
import random
import struct

LEGENDS = [['esc', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'F12', 'prt', 'ins', 'del'],
           ['`', '1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '-', '=', '⌫'],
           ['tab', 'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '[', ']', '\\'],
           ['caps', 'A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', ';', "'", 'enter'],
           ['shift', 'Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '.', '/', 'shift'],
           ['ctrl', 'fn', '❖', 'alt', '', 'alt', 'ctrl', '◀', '▶']]
ROWS = [[.62, [15 / 16] * 16], [1, [1] * 13 + [2]], [1, [1.5] + [1] * 12 + [1.5]], [1, [1.75] + [1] * 11 + [2.25]],
        [1, [2.25] + [1] * 10 + [2.75]], [1, [1.25] * 4 + [4.75] + [1.25] * 4]]
W, DP = 3.36, 2.28
NC = 10                                     # legend atlas: 10 keys per row, 128 px cells


def keyboard():
    """The keys exactly as the prototype builds them (its R() seeded at 11 is used only here)."""
    rs = [11]

    def R():
        rs[0] = (rs[0] * 16807) % 2147483647
        return rs[0] / 2147483647
    KW, KD, GAP = 2.95, .17, .024
    U1 = KW / 15
    kz = -DP / 2 + .24
    keys = []
    for ri, (hm, ws) in enumerate(ROWS):
        x = -KW / 2
        d = KD * hm
        for ci, wu in enumerate(ws):
            w = wu * U1
            k = {"x": x + w / 2, "z": kz + d / 2, "w": w - GAP, "d": d - GAP, "row": ri, "lg": LEGENDS[ri][ci]}
            k["vx"] = (x + w / 2) * (.6 + R() * 1.2)
            k["vy"] = 3 + R() * 3.5
            k["vz"] = -(.6 + R() * 1.8) + (R() - .5)
            k["rx"] = (R() - .5) * 7
            k["ry"] = (R() - .5) * 7
            k["rz"] = (R() - .5) * 7
            keys.append(k)
            x += w
        kz += d + .02
    nr = math.ceil(len(keys) / NC)
    for i, k in enumerate(keys):
        k["i"] = i
        k["uvr"] = [(i % NC) / NC, (i // NC) / nr, 1 / NC, 1 / nr]
    pad = {"x": 0, "z": kz + .36, "w": 1.02, "d": .62}
    return keys, pad


# ================================================================ meshes (ports of the prototype)
class _M:
    def __init__(self):
        self.P, self.N, self.T, self.I = [], [], [], []

    def v(self, p, n, t):
        self.P.append(p); self.N.append(n); self.T.append(t)
        return len(self.P) - 1


def _rrect(w, d, r, sg=8):
    pts = []
    r = min(r, w / 2 - 1e-4, d / 2 - 1e-4)
    for cx, cz, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):
        for i in range(sg + 1):
            a = math.radians(a0 + i * 90 / sg)
            pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
    return pts


def _nrm(pts, i):
    n = len(pts)
    px, pz = pts[(i + n - 1) % n]
    nx, nz = pts[(i + 1) % n]
    ex, ez = nz - pz, -(nx - px)
    L = math.hypot(ex, ez) or 1
    return ex / L, ez / L


def slab(w, d, h, r, bev=0, sg=8):
    pts = _rrect(w, d, r, sg)
    m = _M()
    n = len(pts)

    def cap(y, ny, inset):
        b = m.v((0, y, 0), (0, ny, 0), (.5, .5))
        sx, sz = (w - 2 * inset) / w, (d - 2 * inset) / d
        for x, z in pts:
            m.v((x * sx, y, z * sz), (0, ny, 0), (x * sx / w + .5, z * sz / d + .5))
        for i in range(n):
            m.I.append((b, b + 1 + i, b + 1 + (i + 1) % n))

    def wall(y0, y1, in0, in1, ny):
        b = len(m.P)
        k = math.hypot(1, ny)
        for i, (x, z) in enumerate(pts):
            ex, ez = _nrm(pts, i)
            s0 = ((w - 2 * in0) / w, (d - 2 * in0) / d)
            s1 = ((w - 2 * in1) / w, (d - 2 * in1) / d)
            nn = (ex / k, ny / k, ez / k)
            m.v((x * s0[0], y0, z * s0[1]), nn, (i / n, 0))
            m.v((x * s1[0], y1, z * s1[1]), nn, (i / n, 1))
        for i in range(n):
            a, c = b + i * 2, b + ((i + 1) % n) * 2
            m.I += [(a, c, a + 1), (c, c + 1, a + 1)]
    cap(0, -1, 0)
    wall(0, h - bev, 0, 0, 0)
    if bev > 0:
        wall(h - bev, h, 0, bev, 1.3)
    cap(h, 1, bev)
    return m


def ring_wall(w, d, r, t, h):
    o, inn = _rrect(w, d, r), _rrect(w - 2 * t, d - 2 * t, max(.02, r - t))
    m = _M()
    n = len(o)

    def wall(pts, sgn):
        b = len(m.P)
        for i, (x, z) in enumerate(pts):
            ex, ez = _nrm(pts, i)
            m.v((x, 0, z), (ex * sgn, 0, ez * sgn), (i / n, 0))
            m.v((x, h, z), (ex * sgn, 0, ez * sgn), (i / n, 1))
        for i in range(n):
            a, c = b + i * 2, b + ((i + 1) % n) * 2
            m.I += [(a, c, a + 1), (c, c + 1, a + 1)]
    wall(o, 1)
    wall(inn, -1)
    b = len(m.P)
    for i in range(n):
        m.v((o[i][0], h, o[i][1]), (0, 1, 0), (i / n, 0))
        m.v((inn[i][0], h, inn[i][1]), (0, 1, 0), (i / n, 1))
    for i in range(n):
        a, c = b + i * 2, b + ((i + 1) % n) * 2
        m.I += [(a, c, a + 1), (c, c + 1, a + 1)]
    return m


def plane(w, d):
    m = _M()
    for p, t in (((-w / 2, 0, -d / 2), (0, 0)), ((w / 2, 0, -d / 2), (1, 0)), ((w / 2, 0, d / 2), (1, 1)), ((-w / 2, 0, d / 2), (0, 1))):
        m.v(p, (0, 1, 0), t)
    m.I += [(0, 2, 1), (0, 3, 2)]
    return m


def box(w, h, d):
    x, y, z = w / 2, h / 2, d / 2
    m = _M()
    for n, u, v in (((1, 0, 0), (0, 0, -1), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
                    ((0, -1, 0), (1, 0, 0), (0, 0, -1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0))):
        b = len(m.P)
        for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            m.v((n[0] * x + u[0] * a * x + v[0] * c * x, n[1] * y + u[1] * a * y + v[1] * c * y, n[2] * z + u[2] * a * z + v[2] * c * z),
                n, ((a + 1) / 2, (c + 1) / 2))
        m.I += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return m


def cyl(r, h, sg=28, open_=False):
    m = _M()
    for i in range(sg + 1):
        a = i / sg * math.pi * 2
        c, s = math.cos(a), math.sin(a)
        m.v((c * r, 0, s * r), (c, 0, s), (i / sg, 0))
        m.v((c * r, h, s * r), (c, 0, s), (i / sg, 1))
    for i in range(sg):
        a = i * 2
        m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    for y in ([0] if open_ else [0, h]):
        up = y > 0
        b = m.v((0, y, 0), (0, 1 if up else -1, 0), (.5, .5))
        for i in range(sg + 1):
            a = i / sg * math.pi * 2
            m.v((math.cos(a) * r, y, math.sin(a) * r), (0, 1 if up else -1, 0), (.5 + math.cos(a) / 2, .5 + math.sin(a) / 2))
        for i in range(sg):
            m.I.append((b, b + 1 + i, b + 2 + i))
    return m


def annulus(r0, r1, sg=40):
    m = _M()
    for i in range(sg + 1):
        a = i / sg * math.pi * 2
        c, s = math.cos(a), math.sin(a)
        m.v((c * r0, 0, s * r0), (0, 1, 0), (i / sg, 0))
        m.v((c * r1, 0, s * r1), (0, 1, 0), (i / sg, 1))
    for i in range(sg):
        a = i * 2
        m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    return m


def _sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def _nz(v):
    L = math.sqrt(sum(x * x for x in v)) or 1
    return tuple(x / L for x in v)
def _cr(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def spline(cp, n=8):
    o = []
    def g(i): return cp[max(0, min(len(cp) - 1, i))]
    for i in range(len(cp) - 1):
        p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
        for s in range(n):
            t = s / n
            t2, t3 = t * t, t * t * t
            o.append(tuple(.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in range(3)))
    o.append(tuple(cp[-1]))
    return o


def tube(path, r, flat=1, sides=12):
    """uv.x = arc length (0..1) along the pipe: the travelling glow runs along it."""
    m = _M()
    L = [0]
    for i in range(1, len(path)):
        L.append(L[i - 1] + math.sqrt(sum(x * x for x in _sub(path[i], path[i - 1]))))
    tot = L[-1] or 1
    for i, p in enumerate(path):
        t = _nz(_sub(path[min(i + 1, len(path) - 1)], path[max(i - 1, 0)]))
        s = _cr(t, (0, 1, 0))
        s = _nz(s) if math.sqrt(sum(x * x for x in s)) > 1e-9 else (1, 0, 0)
        u = _cr(s, t)
        for j in range(sides + 1):
            a = j / sides * math.pi * 2
            c, sn = math.cos(a), math.sin(a)
            m.v(tuple(p[k] + s[k] * c * r + u[k] * sn * r * flat for k in range(3)),
                _nz(tuple(s[k] * c + u[k] * sn / flat for k in range(3))), (L[i] / tot, j / sides))
    for i in range(len(path) - 1):
        for j in range(sides):
            a = i * (sides + 1) + j
            b = a + sides + 1
            m.I += [(a, b, a + 1), (b, b + 1, a + 1)]
    return m


FR = .355


def _fan_parts():
    R, y0, H, ZB = FR, 0, .062, -.45
    rR, rL = R + .075, R + .02
    def lerp(a, b, k): return a + (b - a) * k
    fp = [(rR, lerp(ZB, 0, k / 10)) for k in range(11)]
    for k in range(1, 41):
        th = k / 40 * math.pi
        r = lerp(rR, rL, k / 40)
        fp.append((math.cos(th) * r, math.sin(th) * r))
    for k in range(1, 11):
        fp.append((-rL, lerp(0, ZB, k / 10)))
    return R, y0, H, ZB, rR, rL, fp, lerp


def fan_wall():
    R, y0, H, ZB, rR, rL, fp, lerp = _fan_parts()
    m = _M()
    for i, (x, z) in enumerate(fp):
        px, pz = fp[max(0, i - 1)]
        nx, nz = fp[min(len(fp) - 1, i + 1)]
        ex, ez = nz - pz, -(nx - px)
        l = math.hypot(ex, ez) or 1
        m.v((x, y0, z), (-ex / l, 0, -ez / l), (i / len(fp), 0))
        m.v((x, H, z), (-ex / l, 0, -ez / l), (i / len(fp), 1))
    for i in range(len(fp) - 1):
        a = i * 2
        m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    return m


def _fan_ring():
    R, y0, H, ZB, rR, rL, fp, lerp = _fan_parts()
    ring = fp + [(lerp(-rL, rR, (k + 1) / 10), ZB) for k in range(9)]
    bx, bz = (-rL, rR), (ZB, rR)
    def uv(x, z): return ((x - bx[0]) / (bx[1] - bx[0]), (z - bz[0]) / (bz[1] - bz[0]))
    return R, ring, uv


def fan_floor():
    R, ring, uv = _fan_ring()
    m = _M()
    m.v((0, 0, 0), (0, 1, 0), uv(0, 0))
    for x, z in ring:
        m.v((x, 0, z), (0, 1, 0), uv(x, z))
    for i in range(len(ring)):
        m.I.append((0, 1 + i, 1 + (i + 1) % len(ring)))
    return m


def fan_cover():
    R, ring, uv = _fan_ring()
    rh = R * .745
    m = _M()
    for x, z in ring:
        a = math.atan2(z, x)
        hx, hz = math.cos(a) * rh, math.sin(a) * rh
        m.v((x, 0, z), (0, 1, 0), uv(x, z))
        m.v((hx, 0, hz), (0, 1, 0), uv(hx, hz))
    n = len(ring)
    for i in range(n):
        a, b = i * 2, ((i + 1) % n) * 2
        m.I += [(a, b, a + 1), (b, b + 1, a + 1)]
    return m


def impeller():
    """49 backward-curved blades, rising toward the tip (normalized radius)."""
    m = _M()
    NB, SG = 49, 6
    def lerp(a, b, k): return a + (b - a) * k
    for bi in range(NB):
        ph = bi / NB * math.pi * 2
        base = len(m.P)
        for s in range(SG + 1):
            k = s / SG
            r = lerp(.38, .965, k)
            a = ph + .62 * k * k + .25 * k
            x, z = math.cos(a) * r, math.sin(a) * r
            k2 = min(1, k + .02)
            r2 = lerp(.38, .965, k2)
            a2 = ph + .62 * k2 * k2 + .25 * k2
            tx, tz = math.cos(a2) * r2 - x, math.sin(a2) * r2 - z
            l = math.hypot(tx, tz) or 1
            top = lerp(.034, .044, k)
            m.v((x, .012, z), (tz / l, 0, -tx / l), (k, 0))
            m.v((x, .012 + top, z), (tz / l, 0, -tx / l), (k, 1))
        for s in range(SG):
            a = base + s * 2
            m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    return m


PT = .03 + .008 + .012
PIPE_Y = PT + .008 + .006 + .02 + .012


def pipe_defs():
    def P3(x, z, y=PIPE_Y): return (x, y, z)
    return [
        [P3(-.24, -.52), P3(-.40, -.56), P3(-.58, -.74), P3(-.76, -.89), P3(-1.1, -.89), P3(-1.47, -.89)],
        [P3(-.24, -.40), P3(-.47, -.44), P3(-.66, -.68), P3(-.8, -.97), P3(-1.1, -.97), P3(-1.47, -.97)],
        [P3(.22, -.53), P3(.42, -.58), P3(.6, -.76), P3(.79, -.89), P3(1.1, -.89), P3(1.47, -.89)],
        [P3(.20, -.40), P3(.48, -.42), P3(.68, -.7), P3(.82, -.97), P3(1.1, -.97), P3(1.47, -.97)],
        [P3(-.6, -.28), P3(-.38, -.30), P3(0, -.26), P3(.36, -.30), P3(.62, -.36), P3(.73, -.6), P3(.8, -.93), P3(1.1, -.93), P3(1.47, -.93)]]


def antenna(which):
    p = PT
    if which == 0:
        return spline([[1.0, p + .02, .22], [.95, p + .03, -.1], [1.05, p + .03, -.5], [1.4, p + .03, -.75], [1.52, p + .03, -1.0]], 7)
    return spline([[1.12, p + .02, .22], [1.12, p + .03, -.1], [1.25, p + .03, -.45], [1.47, p + .03, -.72], [1.56, p + .03, -.98]], 7)


def pipe_points(i, n=48):
    """Points along heat pipe i (0..1) - for the heat particles that travel along it."""
    path = spline(pipe_defs()[i], 9)
    L = [0]
    for k in range(1, len(path)):
        L.append(L[k - 1] + math.sqrt(sum(x * x for x in _sub(path[k], path[k - 1]))))
    tot = L[-1]
    out = []
    for s in range(n + 1):
        d = s / n * tot
        k = 1
        while k < len(L) - 1 and L[k] < d:
            k += 1
        f = (d - L[k - 1]) / ((L[k] - L[k - 1]) or 1)
        out.append([path[k - 1][j] + (path[k][j] - path[k - 1][j]) * f for j in range(3)])
    return out


def _merge(parts):
    """several meshes (each already placed) -> one"""
    m = _M()
    for pm in parts:
        base = len(m.P)
        m.P += pm.P; m.N += pm.N; m.T += pm.T
        m.I += [(a + base, b + base, c + base) for a, b, c in pm.I]
    return m


def _placed(src, cx, cy, cz, sx, sy, sz, ry=0):
    """a unit mesh scaled, turned about y (radians) and moved"""
    m = _M()
    c, s = math.cos(ry), math.sin(ry)
    for p, n, t in zip(src.P, src.N, src.T):
        x, y, z = p[0] * sx, p[1] * sy, p[2] * sz
        nx, ny, nz = n[0] / sx if sx else 0, n[1] / sy if sy else 0, n[2] / sz if sz else 0
        m.P.append((cx + x * c + z * s, cy + y, cz - x * s + z * c))
        m.N.append(_nz((nx * c + nz * s, ny, -nx * s + nz * c)))
        m.T.append(t)
    m.I = list(src.I)
    return m


FINS = [[-1.49, -.77], [.77, 1.49]]
FZ, FD, FY0, FH = -.93, .16, .03 + .006, .074
FANS = [[-1.11, -.4], [1.11, -.4]]
Y_PLATE = PT + .008 + .006
_PIPE_PTS = []


def _hsl(h):
    h = ((h % 1) + 1) % 1
    def f(n):
        k = (n + h * 12) % 12
        return .5 - .5 * max(-1, min(k - 3, 9 - k, 1))
    return f(0), f(8), f(4)


def cool_sprites(t, pw, ch, gh, heat):
    """die glow, heat along the pipes, warm air out of the fins: [x, y, z, size, r, g, b] x opacity"""
    out = []
    if pw <= 0:
        return out
    if not _PIPE_PTS:
        _PIPE_PTS.extend(pipe_points(i) for i in range(5))
    def add(x, y, z, s, c, a):
        if a > .002:
            out.append((x, y, z, s, c[0] * a, c[1] * a, c[2] * a))
    add(-.38, Y_PLATE + .02 + .02, -.45, .55 + .08 * heat, (1, .604, .239), .5 * pw * ch * 2.1)
    add(.36, Y_PLATE + .02 + .02, -.45, .55 + .08 * heat, (1, .761, .302), .42 * pw * gh * 2.1)
    for i in range(5):
        pts, hk = _PIPE_PTS[i], (ch if i < 2 else gh)
        for j in range(7):
            f = (t * .32 + j / 7 + i * .13) % 1
            p = pts[min(len(pts) - 1, round(f * (len(pts) - 1)))]
            hc = _hsl(.03 + f * .05)
            add(p[0], p[1], p[2], .07, tuple(min(1, x * 1.3 + .1) for x in hc), .55 * pw * math.sin(f * math.pi) * hk * 1.35)
    hm = max(ch, gh)
    for k in range(32):
        fr, jj = FINS[0 if k < 16 else 1], k % 16
        ff = (t * .7 + jj / 16) % 1
        add(fr[0] + (fr[1] - fr[0]) * ((jj * .618) % 1), FY0 + FH * .5 + ff * .05, FZ - FD / 2 - ff * .55, .09 + ff * .12, (1, .45, .15), .35 * pw * (1 - ff) * hm * 1.35)
    return out


def swirl_sprites(t, pw):
    out = []
    if pw <= 0:
        return out
    for i in range(2):
        d = 1 if i else -1
        for j in range(12):
            f = (t * .6 + j / 12) % 1
            a = j * 2.4 + d * f * 5
            r = FR * .85 * (1 - f * .8)
            al = .45 * pw * math.sin(f * math.pi) * 1.35
            if al > .002:
                out.append((FANS[i][0] + d * math.cos(a) * r, PT + .001 + .2 - f * .15, FANS[i][1] + math.sin(a) * r, .045, .486 * al, .796 * al, al))
    return out


def build(spec):
    k = spec.get("kind")
    a = spec
    # many copies in one mesh (one draw instead of dozens): items [cx, cy, cz, sx, sy, sz, (ry)]
    if k == "boxes":
        u = box(1, 1, 1)
        return _merge([_placed(u, *(it[:6] + ([it[6]] if len(it) > 6 else []))) for it in a["items"]])
    if k == "cyls":
        u = cyl(1, 1, a.get("sg", 10))
        return _merge([_placed(u, *(it[:6] + ([it[6]] if len(it) > 6 else []))) for it in a["items"]])
    if k == "slab": return slab(a["w"], a["d"], a["h"], a["r"], a.get("bev", 0), a.get("sg", 8))
    if k == "ringWall": return ring_wall(a["w"], a["d"], a["r"], a["t"], a["h"])
    if k == "plane": return plane(a["w"], a["d"])
    if k == "box": return box(1, 1, 1)
    if k == "cyl": return cyl(1, 1, a.get("sg", 28), a.get("open", False))
    if k == "annulus": return annulus(a["r0"], a["r1"], a.get("sg", 40))
    if k == "pipe": return tube(spline(pipe_defs()[a["i"]], 9), .021, .62, 12)
    if k == "antenna": return tube(antenna(a["i"]), .009, 1, 8)
    if k == "fanWall": return fan_wall()
    if k == "fanFloor": return fan_floor()
    if k == "fanCover": return fan_cover()
    if k == "impeller": return impeller()
    from lmonitor.qt import intro3d_pc            # the desktop PC's pieces (PcScene.qml)
    m = intro3d_pc.build(spec)
    if m is not None:
        return m
    raise ValueError(k)


_MESH = {}


def packed(spec_text):
    if spec_text in _MESH:
        return _MESH[spec_text]
    m = build(json.loads(spec_text))
    flat = []
    for p, n, t in zip(m.P, m.N, m.T):
        flat += [p[0], p[1], p[2], n[0], n[1], n[2], t[0], t[1]]
    vb = struct.pack("<%df" % len(flat), *flat)
    ib = struct.pack("<%dI" % (3 * len(m.I)), *[i for tri in m.I for i in tri])
    xs = [p[0] for p in m.P]; ys = [p[1] for p in m.P]; zs = [p[2] for p in m.P]
    got = (vb, ib, (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))
    _MESH[spec_text] = got
    return got


# ================================================================ textures (ports of the canvas drawings)
FONT = "Segoe UI"


def _qt():
    from PySide6.QtGui import QImage, QPainter, QColor, QFont, QLinearGradient, QRadialGradient, QPen, QBrush, QPainterPath
    from PySide6.QtCore import Qt, QRectF, QPointF
    return QImage, QPainter, QColor, QFont, QLinearGradient, QRadialGradient, QPen, QBrush, QPainterPath, Qt, QRectF, QPointF


def _img(w, h):
    QImage = _qt()[0]
    im = QImage(w, h, QImage.Format.Format_RGBA8888_Premultiplied)
    im.fill(0)
    return im


def _rgba(s):
    """'rgba(r,g,b,a)' / '#rrggbb' -> QColor"""
    QColor = _qt()[2]
    if s.startswith("#"):
        return QColor(s)
    v = s[s.index("(") + 1:-1].split(",")
    c = QColor(int(float(v[0])), int(float(v[1])), int(float(v[2])))
    c.setAlphaF(float(v[3]) if len(v) > 3 else 1)
    return c


def _noise(g, w, h, n, a, sz=2, rnd=None):
    rnd = rnd or random.Random(5)
    QColor = _qt()[2]
    for _ in range(n):
        c = QColor(255, 255, 255)
        c.setAlphaF(rnd.random() * a)
        g.fillRect(int(rnd.random() * w), int(rnd.random() * h), sz, sz, c)


def _font(px, weight=400, family=FONT):
    QFont = _qt()[3]
    f = QFont(family)
    f.setPixelSize(int(px))
    f.setWeight(QFont.Weight(min(900, max(100, int(weight)))))
    return f


def _text(g, txt, x, y, align="left", base="alphabetic"):
    """canvas fillText at (x, y) with its textAlign / textBaseline"""
    fm = g.fontMetrics()
    w = fm.horizontalAdvance(txt)
    if align == "center": x -= w / 2
    elif align == "right": x -= w
    if base == "middle": y += (fm.ascent() - fm.descent()) / 2
    from PySide6.QtCore import QPointF
    g.drawText(QPointF(x, y), txt)


def _spaced(g, txt, x, y, tr):
    fm = g.fontMetrics()
    tw = sum(fm.horizontalAdvance(c) + tr for c in txt) - tr
    p = x - tw / 2
    for c in txt:
        cw = fm.horizontalAdvance(c)
        _text(g, c, p + cw / 2, y, "center", "middle")
        p += cw + tr


def _rr(g, x, y, w, h, r):
    from PySide6.QtCore import QRectF
    g.drawRoundedRect(QRectF(x, y, w, h), r, r)


def tex_image(name, brand="ASUS"):
    if name.startswith("pc_"):                    # the desktop PC's textures (intro3d_pc.py)
        from lmonitor.qt import intro3d_pc
        return intro3d_pc.tex_image(name, brand)
    QImage, QPainter, QColor, QFont, QLinearGradient, QRadialGradient, QPen, QBrush, QPainterPath, Qt, QRectF, QPointF = _qt()
    rnd = random.Random(hash(name) & 0xFFFF)
    def begin(w, h):
        im = _img(w, h)
        g = QPainter(im)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        return im, g
    if name == "lid":
        im, g = begin(1024, 1024); w = h = 1024
        g.fillRect(0, 0, w, h, QColor("#2A3038"))
        for _ in range(6000):
            c = QColor(255, 255, 255); c.setAlphaF(rnd.random() * .035); g.fillRect(0, int(rnd.random() * h), w, 1, c)
        gr = QLinearGradient(0, 0, w, h); gr.setColorAt(0, _rgba("rgba(255,255,255,.07)")); gr.setColorAt(.5, _rgba("rgba(0,0,0,.12)")); gr.setColorAt(1, _rgba("rgba(255,255,255,.05)"))
        g.fillRect(0, 0, w, h, QBrush(gr))
        g.setPen(QColor("#9AA4B4")); g.setFont(_font(88, 800)); _spaced(g, brand, w / 2, h / 2, 24)
    elif name == "deck":
        im, g = begin(1024, 1024); w = h = 1024
        g.fillRect(0, 0, w, h, QColor("#20252C")); _noise(g, w, h, 3000, .025, rnd=rnd)
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor("#14181D")); _rr(g, 60, 40, w - 120, 500, 22)
        for x0, y0 in ((18, 60), (w - 58, 60)):
            for yy in range(46):
                for xx in range(4):
                    g.fillRect(x0 + xx * 10, y0 + yy * 10 + (xx % 2) * 5, 5, 5, QColor("#0E1115"))
        g.setBrush(QColor("#1A1E24")); g.setPen(QPen(QColor("#2E353F"), 3)); _rr(g, w / 2 - 170, 640, 340, 210, 16)
        g.setPen(QColor("#4A5260")); g.setFont(_font(22, 600)); _text(g, brand, w - 70, 980, "right")
    elif name == "grid":
        im, g = begin(1024, 1024); w = h = 1024
        g.setPen(QPen(QColor(90, 184, 255), 1.4))
        for i in range(0, w + 1, 32):
            g.drawLine(QPointF(i, 0), QPointF(i, h)); g.drawLine(QPointF(0, i), QPointF(w, i))
        rg = QRadialGradient(w / 2, h / 2, w / 2)
        rg.setColorAt(0, _rgba("rgba(0,0,0,.55)")); rg.setColorAt(.35, _rgba("rgba(0,0,0,.22)")); rg.setColorAt(1, _rgba("rgba(0,0,0,0)"))
        g.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn); g.fillRect(0, 0, w, h, QBrush(rg))
    elif name in ("glow", "soft", "shadow"):
        im, g = begin(256, 256)
        rg = QRadialGradient(128, 128, 128)
        if name == "glow":
            rg.setColorAt(0, _rgba("rgba(255,255,255,1)")); rg.setColorAt(.25, _rgba("rgba(255,255,255,.45)")); rg.setColorAt(1, _rgba("rgba(255,255,255,0)"))
        elif name == "soft":
            rg.setColorAt(0, _rgba("rgba(255,255,255,1)")); rg.setColorAt(1, _rgba("rgba(255,255,255,0)"))
        else:
            rg.setColorAt(0, _rgba("rgba(0,0,0,.9)")); rg.setColorAt(.55, _rgba("rgba(0,0,0,.6)")); rg.setColorAt(1, _rgba("rgba(0,0,0,0)"))
        g.fillRect(0, 0, 256, 256, QBrush(rg))
    elif name == "ring":
        im, g = begin(512, 512)
        for wdt, a in ((28, .08), (18, .18), (11, .4), (7, 1)):            # the canvas shadowBlur glow
            c = QColor(255, 255, 255); c.setAlphaF(a)
            g.setPen(QPen(c, wdt)); g.setBrush(Qt.BrushStyle.NoBrush); g.drawEllipse(QPointF(256, 256), 256 - 40, 256 - 40)
    elif name == "boot":
        im, g = begin(512, 320); w, h = 512, 320
        g.fillRect(0, 0, w, h, QColor("#0B0E13"))
        for r, a in ((70, .10), (58, .2), (48, .35)):
            c = QColor("#3AB0FF"); c.setAlphaF(a); g.setPen(Qt.PenStyle.NoPen); g.setBrush(c); _rr(g, w / 2 - r, h / 2 - r, 2 * r, 2 * r, 22 + r - 40)
        g.setBrush(QColor("#3AB0FF")); _rr(g, w / 2 - 40, h / 2 - 40, 80, 80, 22)
        pen = QPen(QColor("#06121D"), 8); pen.setCapStyle(Qt.PenCapStyle.RoundCap); pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin); g.setPen(pen); g.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        for i, (x, y) in enumerate(((-27, 0), (-12, 0), (-3, -22), (9, 22), (18, 0), (27, 0))):
            (path.lineTo if i else path.moveTo)(w / 2 + x, h / 2 + y)
        g.drawPath(path)
    elif name == "tray":
        im, g = begin(1024, 1024); w = h = 1024
        g.fillRect(0, 0, w, h, QColor("#181C22")); _noise(g, w, h, 6000, .03, rnd=rnd)
        g.setPen(QPen(_rgba("rgba(255,255,255,.035)"), 3)); g.setBrush(Qt.BrushStyle.NoBrush)
        for y in range(0, h, 56):
            x = (y // 56 % 2) * 32
            while x < w:
                path = QPainterPath()
                for k in range(6):
                    a = k * math.pi / 3
                    (path.lineTo if k else path.moveTo)(x + math.cos(a) * 28, y + math.sin(a) * 28)
                path.closeSubpath(); g.drawPath(path); x += 64
        g.setPen(_rgba("rgba(255,255,255,.08)")); g.setFont(_font(20, 600)); _text(g, "PC+ABS  ·  >PC-FR<", w / 2, h - 60, "center")
    elif name == "pcb":
        im, g = begin(2048, 1024); w, h = 2048, 1024
        BX0, BX1, BZ0, BZ1 = -1.52, 1.52, -1.04, .5
        def tx(x): return (x - BX0) / (BX1 - BX0) * w
        def tz(z): return (z - BZ0) / (BZ1 - BZ0) * h
        g.fillRect(0, 0, w, h, QColor("#0D1820")); _noise(g, w, h, 12000, .04, rnd=rnd)
        for _ in range(520):
            x, y = rnd.random() * w, rnd.random() * h
            c = QColor(int(70 + rnd.random() * 40), int(150 + rnd.random() * 50), int(170 + rnd.random() * 40)); c.setAlphaF(.10 + rnd.random() * .16)
            g.setPen(QPen(c, 1 + rnd.random() * 3)); path = QPainterPath(); path.moveTo(x, y)
            for _s in range(4):
                L = 20 + rnd.random() * 160; dd = int(rnd.random() * 4)
                if dd == 0: x += L
                elif dd == 1: x -= L
                elif dd == 2: x += L * .7; y += L * .7
                else: y += L * (1 if rnd.random() < .5 else -1)
                path.lineTo(x, y)
            g.drawPath(path)
        g.setPen(Qt.PenStyle.NoPen)
        for _ in range(900):
            x, y = rnd.random() * w, rnd.random() * h
            g.setBrush(_rgba("rgba(200,170,90,.55)")); g.drawEllipse(QPointF(x, y), 2.6, 2.6)
            g.setBrush(QColor("#0D1820")); g.drawEllipse(QPointF(x, y), 1.2, 1.2)
        g.setBrush(Qt.BrushStyle.NoBrush); g.setPen(QPen(_rgba("rgba(230,235,240,.5)"), 2)); g.setFont(_font(15, 700))
        def out(x, z, ww, dd, lab):
            g.setPen(QPen(_rgba("rgba(230,235,240,.5)"), 2)); g.drawRect(QRectF(tx(x - ww / 2), tz(z - dd / 2), ww / (BX1 - BX0) * w, dd / (BZ1 - BZ0) * h))
            if lab: g.setPen(_rgba("rgba(230,235,240,.55)")); _text(g, lab, tx(x - ww / 2), tz(z - dd / 2) - 6)
        out(-.38, -.45, .4, .4, 'U1 CPU'); out(.36, -.45, .52, .52, 'U2 GPU'); out(-.48, .32, .74, .3, 'J1 DIMM'); out(.52, .32, .66, .21, 'M.2 2280'); out(0, -.02, .16, .16, 'U5')
        for i in range(60):
            x, y = rnd.random() * w, rnd.random() * h
            g.setPen(QPen(_rgba("rgba(230,235,240,.5)"), 2)); g.drawRect(QRectF(x, y, 14 + rnd.random() * 30, 8 + rnd.random() * 16))
            if rnd.random() < .5: g.setPen(_rgba("rgba(230,235,240,.55)")); _text(g, ['C', 'R', 'L', 'Q', 'U'][i % 5] + str(100 + i * 7), x, y - 4)
        for x, z in ((BX0 + .06, BZ0 + .06), (BX1 - .06, BZ0 + .06), (BX0 + .06, BZ1 - .06), (BX1 - .06, BZ1 - .06), (-.82, -.1), (.82, -.1), (0, .42)):
            g.setPen(QPen(_rgba("rgba(215,180,90,.8)"), 6)); g.drawEllipse(QPointF(tx(x), tz(z)), 16, 16)
        g.setPen(_rgba("rgba(230,235,240,.4)")); g.setFont(_font(22, 700)); _text(g, 'MB  REV 2.0', tx(-.1), tz(.12)); _text(g, 'E0 ROHS  94V-0', tx(.9), tz(.4))
    elif name == "chip":
        im, g = begin(256, 256); w = h = 256
        g.fillRect(0, 0, w, h, QColor("#111317")); _noise(g, w, h, 800, .05, rnd=rnd)
        g.setPen(_rgba("rgba(200,205,215,.55)")); g.setFont(_font(30, 700)); _text(g, 'D8BZC', w / 2, 110, "center")
        g.setFont(_font(22)); _text(g, 'MT61K512', w / 2, 148, "center")
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(_rgba("rgba(200,205,215,.55)")); g.drawEllipse(QPointF(36, 36), 10, 10)
    elif name in ("bat", "ssd"):
        im, g = begin(1024, 320); w, h = 1024, 320
        if name == "bat":
            lines, bg, fg = ([('Li-ion Polymer Battery Pack', 58, 90, 1), ('15.48V ⎓ 5800mAh / 90Wh', 40, 160, 0),
                              ('4S1P · Rechargeable · Do not disassemble', 28, 214, 0), ('Model C41N-2205', 28, 262, 0)], '#121418', '#B8C0CC')
        else:
            lines, bg, fg = ([('NVMe SSD 1TB', 80, 110, 1), ('PCIe Gen4 x4 · M.2 2280', 40, 180, 0), ('S/N 2412E9A07731', 30, 240, 0)], '#D9DEE5', '#20252D')
        g.fillRect(0, 0, w, h, QColor(bg)); _noise(g, w, h, 1500, .05, rnd=rnd)
        g.setPen(QColor(fg))
        for t_, s_, y_, b_ in lines:
            g.setFont(_font(s_, 800 if b_ else 500)); _text(g, t_, 40, y_)
        for i in range(70):
            bw = 3 if rnd.random() < .5 else 7
            g.fillRect(QRectF(w - 330 + i * 4.3, h - 110, bw * .5, 70), QColor(fg))
        g.setPen(QPen(QColor(fg), 4)); g.setBrush(Qt.BrushStyle.NoBrush)
        for x, y in ((w - 130, 48), (w - 60, 48)):
            path = QPainterPath(); path.moveTo(x, y - 28); path.lineTo(x + 28, y + 22); path.lineTo(x - 28, y + 22); path.closeSubpath(); g.drawPath(path)
    elif name == "grille":
        im, g = begin(512, 256); w, h = 512, 256
        g.fillRect(0, 0, w, h, QColor("#14171C")); g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor("#07080A"))
        for y in range(14, h - 10, 14):
            x = 14 + (y // 14 % 2) * 7
            while x < w - 10:
                g.drawEllipse(QPointF(x, y), 4, 4); x += 14
    elif name == "cover":
        im, g = begin(512, 512); w = h = 512
        g.fillRect(0, 0, w, h, QColor("#121519")); _noise(g, w, h, 5000, .045, rnd=rnd)
        g.setPen(_rgba("rgba(200,206,215,.42)")); g.setFont(_font(18, 700)); _text(g, 'DC 5V ⎓ 0.50A', 20, 60)
        g.setFont(_font(14)); _text(g, 'BLOWER  ND55C02', 20, 84)
        g.setPen(QPen(_rgba("rgba(200,206,215,.42)"), 3)); g.drawLine(QPointF(w - 90, 70), QPointF(w - 90, 20))
        path = QPainterPath(); path.moveTo(w - 100, 34); path.lineTo(w - 90, 18); path.lineTo(w - 80, 34); g.drawPath(path)
        for i in range(5): g.fillRect(30 + i * 90, h - 38, 60, 10, _rgba("rgba(255,255,255,.05)"))
    elif name == "hub":
        im, g = begin(256, 256); w = h = 256
        clip = QPainterPath(); clip.addEllipse(QPointF(w / 2, h / 2), w / 2 - 2, h / 2 - 2); g.setClipPath(clip)
        g.fillRect(0, 0, w, h, QColor("#14181E"))
        gr = QLinearGradient(0, 0, w, h); gr.setColorAt(0, _rgba("rgba(255,255,255,.14)")); gr.setColorAt(.5, _rgba("rgba(255,255,255,0)")); gr.setColorAt(1, _rgba("rgba(255,255,255,.08)"))
        g.fillRect(0, 0, w, h, QBrush(gr)); g.setBrush(Qt.BrushStyle.NoBrush)
        g.setPen(QPen(QColor("#3A4350"), 5)); g.drawEllipse(QPointF(w / 2, h / 2), 100, 100)
        pen = QPen(QColor("#3AB0FF"), 7); g.setPen(pen)
        g.drawArc(QRectF(w / 2 - 112, h / 2 - 112, 224, 224), int(math.degrees(.4) * 16), int(-math.degrees(1.3) * 16))
        g.setPen(QColor("#9AA3B2")); g.setFont(_font(24, 700)); _text(g, 'DC 5V', w / 2, h / 2 - 6, "center")
        g.setFont(_font(16)); _text(g, '0.50A  · 4-PIN', w / 2, h / 2 + 20, "center")
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor("#C9CFD7")); g.drawEllipse(QPointF(w / 2, h / 2 - 70), 7, 7)
    elif name == "legend":
        keys, _pad = keyboard()
        nr = math.ceil(len(keys) / NC)
        im, g = begin(NC * 128, nr * 128)
        g.fillRect(0, 0, NC * 128, nr * 128, QColor("#000")); g.setPen(QColor("#fff"))
        for i, k in enumerate(keys):
            cx, cy = (i % NC) * 128 + 64, (i // NC) * 128 + 64
            s = 30 if len(k["lg"]) > 1 else 48
            g.save(); g.translate(cx, cy); g.scale(k["d"] / k["w"], 1); g.setFont(_font(s, 600, "Segoe UI Symbol" if k["lg"] in ("❖", "◀", "▶", "⌫") else FONT))
            _text(g, k["lg"], 0, 0, "center", "middle"); g.restore()
    elif name == "screen":
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "intro3d", "screen.png")
        im = QImage(p).convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
        return im
    else:
        raise ValueError(name)
    g.end()
    return im


def _env_color(x, y, z):
    """the prototype's env(): sky gradient, a warm softbox above, a cool one at the side"""
    base = (.09, .12, .17)
    def mix(a, b, k): return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))
    def smooth(e0, e1, v):
        k = max(0, min(1, (v - e0) / (e1 - e0))); return k * k * (3 - 2 * k)
    c = mix(base, (.30, .42, .62), y ** .7) if y > 0 else mix(base, (.02, .025, .03), (-y) ** .5)
    n1 = _nz((-.35, .85, .45)); n2 = _nz((.8, .25, -.5))
    s1 = smooth(.90, .985, x * n1[0] + y * n1[1] + z * n1[2]); s2 = smooth(.93, .99, x * n2[0] + y * n2[1] + z * n2[2])
    return (c[0] + 1.6 * s1 + .5 * s2, c[1] + 1.55 * s1 + .8 * s2, c[2] + 1.5 * s1 + 1.3 * s2)


def env_floats(w=256, h=128):
    """equirect RGBA32F light probe (HDR: the softboxes go above 1)"""
    out = []
    for j in range(h):
        th = math.pi * (j + .5) / h
        for i in range(w):
            ph = 2 * math.pi * (i + .5) / w
            x, y, z = math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)
            r, g, b = _env_color(x, y, z)                 # the prototype's values are display (sRGB) values
            out += [max(0, r) ** 2.2, max(0, g) ** 2.2, max(0, b) ** 2.2, 1.0]
    return struct.pack("<%df" % len(out), *out)


_TEX = {}
_TEX_NAMES = ("glow", "soft", "shadow", "ring", "grid", "boot", "tray", "pcb", "chip", "bat", "ssd", "grille", "cover", "hub", "legend", "screen")


def _tex_entry(name, brand):
    if name == "env":
        from PySide6.QtCore import QSize
        return (QSize(256, 128), env_floats(), "f")
    from PySide6.QtCore import QSize
    im = tex_image(name, brand)
    im = im.convertToFormat(im.Format.Format_RGBA8888)
    return (QSize(im.width(), im.height()), bytes(im.constBits()), "b")


def prewarm(brand, pc=False):
    """Draw every texture on a worker thread while the logo plays (QPainter on QImage is fine
    there); the 3D view finds them ready (about 1.2 s of drawing kept off the startup).
    pc: the desktop PC's textures (PcScene) instead of the laptop's own ones."""
    import threading
    def work():
        if pc:
            from lmonitor.qt.intro3d_pc import PC_TEX
            names = ("env", "glow", "soft", "shadow", "ring", "grid") + PC_TEX
        else:
            names = ("env",) + _TEX_NAMES + ("lid", "deck")
        for n in names:
            key = n + ("|" + brand if n in ("lid", "deck", "pc_front") else "")
            if key not in _TEX:
                try:
                    _TEX[key] = _tex_entry(n, brand)
                except Exception:
                    pass
    th = threading.Thread(target=work, name="intro3d textures", daemon=True)
    th.start()
    prewarm.thread = th
    return th


def release():
    """The 3D view was turned off: drop the meshes and textures kept in Python (the GPU copies
    went with the scene). The next time they are made again (prewarm)."""
    th = getattr(prewarm, "thread", None)
    if th is not None and th.is_alive():
        return False                      # still drawing: try again later
    _MESH.clear()
    _TEX.clear()
    del _PIPE_PTS[:]
    return True


def register(engine=None):
    """QML types + the keyboard data. False when Qt Quick 3D is missing."""
    try:
        from PySide6.QtCore import Property, Signal, QByteArray, QSize, QObject, Slot
        from PySide6.QtGui import QVector3D
        from PySide6.QtQml import qmlRegisterType
        from PySide6.QtQuick3D import QQuick3DGeometry, QQuick3DTextureData
    except ImportError:
        return False

    class IntroMesh(QQuick3DGeometry):
        specChanged = Signal()

        def __init__(self, parent=None):
            super().__init__(parent)
            self._spec = ""

        def _g(self): return self._spec

        def _s(self, v):
            if v == self._spec: return
            self._spec = v
            try:
                vb, ib, lo, hi = packed(v)
            except Exception:
                from lmonitor.engine import Logger
                Logger.error("intro3d mesh " + v[:60])
                return
            A = QQuick3DGeometry.Attribute
            self.clear()
            self.setStride(32)
            self.setVertexData(QByteArray(vb))
            self.setIndexData(QByteArray(ib))
            self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
            self.addAttribute(A.Semantic.PositionSemantic, 0, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.NormalSemantic, 12, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.TexCoord0Semantic, 24, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.IndexSemantic, 0, A.ComponentType.U32Type)
            self.setBounds(QVector3D(*lo), QVector3D(*hi))
            self.update()
            self.specChanged.emit()
        spec = Property(str, _g, _s, notify=specChanged)

    class SpriteBatch(QQuick3DGeometry):
        """Many camera-facing light sprites in one draw: sprites = [x, y, z, size, r, g, b, a, ...]
        (in the parent's units, colour in display values, a = opacity x gain), yaw / pitch = the
        camera's (degrees). Rebuilt when they change (30 times a second on Home)."""
        changed = Signal()

        def __init__(self, parent=None):
            super().__init__(parent)
            self._s, self._yaw, self._pitch = [], 0.0, 0.0
            A = QQuick3DGeometry.Attribute
            self.setStride(36)
            self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
            self.addAttribute(A.Semantic.PositionSemantic, 0, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.TexCoord0Semantic, 12, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.ColorSemantic, 20, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.IndexSemantic, 0, A.ComponentType.U32Type)

        def _rebuild(self):
            # state = [which (0 cooling, 1 fan swirl), t, pw, cpuHeat, gpuHeat, heat, camera yaw, pitch]
            #   or the desktop PC's [2, t, pw, explode, gpu explode, cpuHeat, gpuHeat, camera yaw, pitch]
            st = self._s or []
            if len(st) < 8:
                return
            if st[0] >= 1.5:
                if len(st) < 9:
                    return
                from lmonitor.qt import intro3d_pc
                _w, t, pw, X, gx, kc, kg, self._yaw, self._pitch = st[:9]
                sp = intro3d_pc.pc_sprites(t, pw, X, gx, kc, kg)
            else:
                which, t, pw, ch, gh, heat, self._yaw, self._pitch = st[:8]
                sp = cool_sprites(t, pw, ch, gh, heat) if which < .5 else swirl_sprites(t, pw)
            s = [v for q in sp for v in (q + (1.0,))]
            n = len(s) // 8
            yr, er = math.radians(self._yaw), math.radians(self._pitch)
            rx, rz = math.cos(yr), -math.sin(yr)
            ux, uy, uz = -math.sin(er) * math.sin(yr), math.cos(er), -math.sin(er) * math.cos(yr)
            flat, idx = [], []
            lo, hi = [1e9] * 3, [-1e9] * 3
            for i in range(n):
                x, y, z, sz, r, g, b, a = s[i * 8:i * 8 + 8]
                if a <= 0.002:
                    continue
                h = sz / 2
                base = len(flat) // 9
                for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    px, py, pz = x + (rx * du + ux * dv) * h, y + uy * dv * h, z + (rz * du + uz * dv) * h
                    flat += [px, py, pz, (du + 1) / 2, (dv + 1) / 2, r * a, g * a, b * a, 1.0]
                    lo = [min(lo[0], px), min(lo[1], py), min(lo[2], pz)]; hi = [max(hi[0], px), max(hi[1], py), max(hi[2], pz)]
                idx += [base, base + 1, base + 2, base, base + 2, base + 3]
            if not idx:
                flat, idx, lo, hi = [0.0] * 9 * 3, [0, 0, 0], [0, 0, 0], [0, 0, 0]
            self.setVertexData(QByteArray(struct.pack("<%df" % len(flat), *flat)))
            self.setIndexData(QByteArray(struct.pack("<%dI" % len(idx), *idx)))
            self.setBounds(QVector3D(*lo), QVector3D(*hi))
            self.update()

        def _gs(self): return self._s
        def _ss(self, v):
            self._s = list(v or []); self._rebuild(); self.changed.emit()
        sprites = Property("QVariantList", _gs, _ss, notify=changed)
        def _gy(self): return self._yaw
        def _sy(self, v):
            self._yaw = v
        yaw = Property(float, _gy, _sy, notify=changed)
        def _gp(self): return self._pitch
        def _sp(self, v):
            self._pitch = v
        pitch = Property(float, _gp, _sp, notify=changed)

    class IntroTex(QQuick3DTextureData):
        nameChanged = Signal()

        def __init__(self, parent=None):
            super().__init__(parent)
            self._name, self._brand = "", "ASUS"

        def _load(self):
            if not self._name: return
            try:
                key = self._name + ("|" + self._brand if self._name in ("lid", "deck", "pc_front") else "")
                if key not in _TEX:
                    th = getattr(prewarm, "thread", None)
                    if th is not None and th.is_alive():
                        th.join(3)                  # it is drawing them right now
                if key not in _TEX:
                    _TEX[key] = _tex_entry(self._name, self._brand)
                size, data, kind = _TEX[key]
            except Exception:
                from lmonitor.engine import Logger
                Logger.error("intro3d texture " + self._name)
                return
            self.setSize(size)
            self.setFormat(QQuick3DTextureData.Format.RGBA32F if kind == "f" else QQuick3DTextureData.Format.RGBA8)
            self.setHasTransparency(kind == "b")
            self.setTextureData(QByteArray(data))
            if self._name not in ("cover", "hub"):     # Qt keeps its own copy: free ours (two users of these two)
                _TEX.pop(key, None)

        def _gn(self): return self._name
        def _sn(self, v):
            if v != self._name: self._name = v; self._load(); self.nameChanged.emit()
        name = Property(str, _gn, _sn, notify=nameChanged)
        def _gb(self): return self._brand
        def _sb(self, v):
            v = v or "ASUS"
            if v != self._brand:
                self._brand = v
                if self._name in ("lid", "deck", "pc_front"): self._load()
                self.nameChanged.emit()
        brand = Property(str, _gb, _sb, notify=nameChanged)

    class IntroData(QObject):
        def __init__(self):
            super().__init__()
            k, p = keyboard()
            self._keys, self._pad = k, p
            self._pipes = [pipe_points(i) for i in range(5)]

        @Property("QVariantList", constant=True)
        def keys(self): return self._keys

        @Property("QVariantMap", constant=True)
        def pad(self): return self._pad

        @Property("QVariantList", constant=True)
        def pipes(self): return self._pipes

    register.types = (IntroMesh, IntroTex, IntroData, SpriteBatch)
    qmlRegisterType(SpriteBatch, "LmonitorIntro", 1, 0, "SpriteBatch")
    qmlRegisterType(IntroMesh, "LmonitorIntro", 1, 0, "IntroMesh")
    qmlRegisterType(IntroTex, "LmonitorIntro", 1, 0, "IntroTex")
    register.data = IntroData()
    if engine is not None:
        engine.rootContext().setContextProperty("introData", register.data)
    return True
