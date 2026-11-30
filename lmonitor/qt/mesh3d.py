"""Procedural meshes for the 3D view (Personalize > 3D view): Qt Quick 3D custom geometry built
from a small JSON spec, so the laptop / PC is shaped from what Windows reports.

QML:  import LmonitorMesh 1.0
      Model { geometry: Mesh { spec: JSON.stringify({kind: "roundbox", w: 40, h: 2, d: 30, r: 3, bv: 0.5}) } }

Every vertex: position, normal, colour (vertex colours; white unless given), uv (planar from
above). Normals are given explicitly, so the winding does not matter (materials draw both sides).
Units are millimetres, y is up. Pure Python (no numpy in the build); results are cached."""
import json
import math
import struct

WHITE = (1.0, 1.0, 1.0, 1.0)


def _norm(x, y, z):
    L = math.sqrt(x * x + y * y + z * z) or 1.0
    return x / L, y / L, z / L


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


class Builder:
    def __init__(self):
        self.pos, self.nrm, self.col, self.idx = [], [], [], []

    def _v(self, p, n, c):
        self.pos.append(p); self.nrm.append(_norm(*n)); self.col.append(c)
        return len(self.pos) - 1

    def grid(self, P, N, closed_u=True, col=WHITE):
        """P, N: rows of points / normals (equal lengths); quads between neighbours."""
        R, M = len(P), len(P[0])
        base = len(self.pos)
        for i in range(R):
            for j in range(M):
                self._v(P[i][j], N[i][j], col)
        cols = M if closed_u else M - 1
        for i in range(R - 1):
            for j in range(cols):
                a, b = base + i * M + j, base + i * M + (j + 1) % M
                c, d = base + (i + 1) * M + j, base + (i + 1) * M + (j + 1) % M
                self.idx += [(a, c, b), (b, c, d)]

    def fan(self, ring, center, normal, col=WHITE):
        base = len(self.pos)
        for p in ring:
            self._v(p, normal, col)
        cidx = self._v(center, normal, col)
        M = len(ring)
        for j in range(M):
            self.idx.append((cidx, base + j, base + (j + 1) % M))

    def quad(self, a, b, c, d, n, col=WHITE):
        i = [self._v(p, n, col) for p in (a, b, c, d)]
        self.idx += [(i[0], i[1], i[2]), (i[0], i[2], i[3])]

    def box(self, cx, cy, cz, sx, sy, sz, col=WHITE):
        x0, x1, y0, y1, z0, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2
        self.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0), col)
        self.quad((x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (x0, y0, z0), (-1, 0, 0), col)
        self.quad((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (0, 1, 0), col)
        self.quad((x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (0, -1, 0), col)
        self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1), col)
        self.quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0, 0, -1), col)

    def pack(self):
        """(vertex bytes, index bytes, bounds) - 12 floats per vertex."""
        if not self.pos:
            return None
        xs = [p[0] for p in self.pos]; ys = [p[1] for p in self.pos]; zs = [p[2] for p in self.pos]
        lo = (min(xs), min(ys), min(zs)); hi = (max(xs), max(ys), max(zs))
        sx = (hi[0] - lo[0]) or 1.0; sz = (hi[2] - lo[2]) or 1.0
        flat = []
        for p, n, c in zip(self.pos, self.nrm, self.col):
            flat += [p[0], p[1], p[2], n[0], n[1], n[2], c[0], c[1], c[2], c[3], (p[0] - lo[0]) / sx, (p[2] - lo[2]) / sz]
        vb = struct.pack("<%df" % len(flat), *flat)
        ib = struct.pack("<%dI" % (3 * len(self.idx)), *[i for t in self.idx for i in t])
        return vb, ib, lo, hi


# ---------------------------------------------------------------- outlines
def rrect(hw, hd, r, seg=8):
    """Rounded rectangle outline from above: [(x, z, nx, nz)], counter-clockwise."""
    r = max(0.01, min(r, hw, hd))
    pts = []
    for cx, cz, a0 in ((hw - r, hd - r, 0), (-hw + r, hd - r, 90), (-hw + r, -hd + r, 180), (hw - r, -hd + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a), math.cos(a), math.sin(a)))
    return pts


def g_roundbox(b, w, h, d, r=2, bv=0.6, seg=8, bseg=4, x=0, y=0, z=0, col=WHITE):
    """A box with rounded corners (r, from above) and rounded top / bottom edges (bv)."""
    bv = max(0.05, min(bv, h / 2 - 0.01, r))
    prof = []
    for k in range(bseg, -1, -1):
        a = math.pi / 2 * k / bseg
        prof.append((bv - bv * math.sin(a), bv - bv * math.cos(a), -math.sin(a), math.cos(a)))
    for k in range(bseg + 1):
        a = math.pi / 2 * k / bseg
        prof.append((h - bv + bv * math.sin(a), bv - bv * math.cos(a), math.sin(a), math.cos(a)))
    P, N = [], []
    for yy, ins, ny, nh in prof:
        o = rrect(w / 2 - ins, d / 2 - ins, r - ins, seg)
        P.append([(p[0] + x, yy - h / 2 + y, p[1] + z) for p in o])
        N.append([(p[2] * nh, ny, p[3] * nh) for p in o])
    b.grid(P, N, True, col)
    b.fan(P[-1], (x, y + h / 2, z), (0, 1, 0), col)
    b.fan(P[0], (x, y - h / 2, z), (0, -1, 0), col)


def g_tray(b, w, d, h, r, t, f, seg=10, col=WHITE):
    """The bottom shell (laptop) / an open box: outer walls, inner walls, rim, floor. Base y = 0."""
    o, i = rrect(w / 2, d / 2, r, seg), rrect(w / 2 - t, d / 2 - t, r - t, seg)
    def ring(ol, yy): return [(p[0], yy, p[1]) for p in ol]
    def nrm(ol, s): return [(p[2] * s, 0, p[3] * s) for p in ol]
    b.grid([ring(o, 0), ring(o, h)], [nrm(o, 1), nrm(o, 1)], True, col)
    b.grid([ring(i, f), ring(i, h)], [nrm(i, -1), nrm(i, -1)], True, col)
    up = [(0, 1, 0)] * len(o)
    b.grid([ring(o, h), ring(i, h)], [up, up], True, col)
    b.fan(ring(i, f), (0, f, 0), (0, 1, 0), col)
    b.fan(ring(o, 0), (0, 0, 0), (0, -1, 0), col)


def g_lathe(b, prof, seg=32, x=0, y=0, z=0, col=WHITE, a0=0, a1=360):
    """Revolve a profile [(r, y), ...] (bottom centre -> out -> up -> top centre) about y.
    A repeated point makes a sharp edge there. a0..a1: only part of the circle."""
    prof = [tuple(p) for p in prof]
    n = len(prof)
    segn = []
    for k in range(n - 1):
        dr, dy = prof[k + 1][0] - prof[k][0], prof[k + 1][1] - prof[k][1]
        L = math.hypot(dr, dy)
        segn.append(None if L < 1e-9 else (dy / L, -dr / L))
    vn = []
    for k in range(n):
        prev = segn[k - 1] if k > 0 else None
        nxt = segn[k] if k < n - 1 else None
        if k > 0 and prev is None and nxt is not None:
            cand = [nxt]
        elif k < n - 1 and nxt is None and prev is not None:
            cand = [prev]
        else:
            cand = [c for c in (prev, nxt) if c is not None]
        nr = sum(c[0] for c in cand); ny = sum(c[1] for c in cand)
        L = math.hypot(nr, ny) or 1
        vn.append((nr / L, ny / L))
    full = (a1 - a0) >= 360
    M = seg if full else seg + 1
    angs = [math.radians(a0 + (a1 - a0) * j / seg) for j in range(M)]
    cs = [(math.cos(a), math.sin(a)) for a in angs]
    P = [[(x + rr * c, y + yy, z + rr * s) for c, s in cs] for rr, yy in prof]
    N = [[(vn[k][0] * c, vn[k][1], vn[k][0] * s) for c, s in cs] for k in range(n)]
    b.grid(P, N, full, col)


def g_cyl(b, r, h, x=0, y=0, z=0, seg=32, bv=0.0, col=WHITE):
    if bv > 0:
        prof = [(0, 0), (r - bv, 0), (r, bv), (r, h - bv), (r - bv, h), (0, h)]
    else:
        prof = [(0, 0), (r, 0), (r, 0), (r, h), (r, h), (0, h)]
    g_lathe(b, prof, seg, x, y - h / 2, z, col)


def _fillet(pts, rad, steps=8):
    """Round the corners of a polyline (quadratic Bezier arcs), then add points on long runs."""
    pts = [tuple(map(float, p)) for p in pts]
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        A, P, B = pts[k - 1], pts[k], pts[k + 1]
        da, db = _sub(A, P), _sub(B, P)
        la, lb = math.sqrt(sum(v * v for v in da)), math.sqrt(sum(v * v for v in db))
        if la < 1e-6 or lb < 1e-6:
            continue
        rr = min(rad, la * 0.45, lb * 0.45)
        p0 = tuple(P[i] + da[i] / la * rr for i in range(3))
        p2 = tuple(P[i] + db[i] / lb * rr for i in range(3))
        for s in range(steps + 1):
            t = s / steps
            out.append(tuple((1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * P[i] + t * t * p2[i] for i in range(3)))
    out.append(pts[-1])
    res = [out[0]]
    for q in out[1:]:
        last = res[-1]
        L = math.sqrt(sum((q[i] - last[i]) ** 2 for i in range(3)))
        if L < 1e-6:
            continue
        n = max(1, int(L / 6))
        for s in range(1, n + 1):
            res.append(tuple(last[i] + (q[i] - last[i]) * s / n for i in range(3)))
    return res


def g_tube(b, path, a=4, bb=1.3, e=4, seg=24, fillet=10, caps=True, col=WHITE):
    """A pipe along a path with a superellipse cross-section (a: half width, bb: half height;
    e = 2 round, 4+ flattened like a laptop heat pipe)."""
    C = _fillet(path, fillet)
    if len(C) < 2:
        return
    T = []
    for k in range(len(C)):
        p, q = C[max(0, k - 1)], C[min(len(C) - 1, k + 1)]
        T.append(_norm(*_sub(q, p)))
    sec = []
    for j in range(seg):
        t = 2 * math.pi * j / seg
        c, s = math.cos(t), math.sin(t)
        px = a * math.copysign(abs(c) ** (2 / e), c)
        py = bb * math.copysign(abs(s) ** (2 / e), s)
        gx = math.copysign(abs(px / a) ** (e - 1), px) / a
        gy = math.copysign(abs(py / bb) ** (e - 1), py) / bb
        sec.append((px, py, gx, gy))
    P, N = [], []
    for k, ct in enumerate(C):
        Tk = T[k]
        S = _cross(Tk, (0, 1, 0))
        S = _norm(*S) if math.sqrt(sum(v * v for v in S)) > 1e-6 else (1, 0, 0)
        U = _norm(*_cross(S, Tk))
        P.append([tuple(ct[i] + S[i] * px + U[i] * py for i in range(3)) for px, py, _, _ in sec])
        N.append([tuple(S[i] * gx + U[i] * gy for i in range(3)) for _, _, gx, gy in sec])
    b.grid(P, N, True, col)
    if caps:
        b.fan(P[0], C[0], tuple(-v for v in T[0]), col)
        b.fan(P[-1], C[-1], T[-1], col)


def g_shroud(b, R=42, hole=27, t=0.9, e=6, seg=96, hx=0, hz=0, col=WHITE):
    """A plate around a fan (rounded square, e = squareness) with a round hole; t = thickness.
    Also a case-fan frame (t = 25)."""
    O, I, ON, IN = [], [], [], []
    for j in range(seg):
        th = 2 * math.pi * j / seg
        c, s = math.cos(th), math.sin(th)
        rr = 1 / ((abs(c) / R) ** e + (abs(s) / R) ** e) ** (1 / e)
        O.append((rr * c, rr * s)); I.append((hx + hole * c, hz + hole * s))
        ON.append((math.copysign(abs(c) ** (e - 1), c), math.copysign(abs(s) ** (e - 1), s))); IN.append((-c, -s))
    def ring(pts, yy): return [(p[0], yy, p[1]) for p in pts]
    up, dn = [(0, 1, 0)] * seg, [(0, -1, 0)] * seg
    b.grid([ring(O, t / 2), ring(I, t / 2)], [up, up], True, col)
    b.grid([ring(O, -t / 2), ring(I, -t / 2)], [dn, dn], True, col)
    on = [(n[0], 0, n[1]) for n in ON]
    b.grid([ring(O, -t / 2), ring(O, t / 2)], [on, on], True, col)
    inn = [(n[0], 0, n[1]) for n in IN]
    b.grid([ring(I, -t / 2), ring(I, t / 2)], [inn, inn], True, col)


def g_blades(b, n=59, r0=14, r1=37.5, h=7.5, th=0.45, sweep=42, m=10, col=WHITE):
    """Laptop blower fan: n thin curved vertical blades from r0 to r1, centred on y = 0."""
    for k in range(n):
        base = 2 * math.pi * k / n
        C = []
        for i in range(m):
            r = r0 + (r1 - r0) * i / (m - 1)
            ph = base + math.radians(sweep) * ((r - r0) / (r1 - r0)) ** 1.3
            C.append((r * math.cos(ph), r * math.sin(ph)))
        L, Rr, PN = [], [], []
        for i in range(m):
            p, q = C[max(0, i - 1)], C[min(m - 1, i + 1)]
            tx, tz = q[0] - p[0], q[1] - p[1]
            ln = math.hypot(tx, tz) or 1
            px, pz = -tz / ln, tx / ln
            L.append((C[i][0] + px * th / 2, C[i][1] + pz * th / 2))
            Rr.append((C[i][0] - px * th / 2, C[i][1] - pz * th / 2))
            PN.append((px, 0, pz))
        def row(pts, yy): return [(p[0], yy, p[1]) for p in pts]
        up, dn = [(0, 1, 0)] * m, [(0, -1, 0)] * m
        b.grid([row(L, h / 2), row(Rr, h / 2)], [up, up], False, col)
        b.grid([row(L, -h / 2), row(Rr, -h / 2)], [dn, dn], False, col)
        b.grid([row(L, -h / 2), row(L, h / 2)], [PN, PN], False, col)
        neg = [(-v[0], 0, -v[2]) for v in PN]
        b.grid([row(Rr, -h / 2), row(Rr, h / 2)], [neg, neg], False, col)
        b.box(C[-1][0], 0, C[-1][1], th, h, th, col)


def g_axial(b, n=7, r0=19, r1=57, hspan=11, th=1.0, sweep=28, span=0.62, m=9, c=7, col=WHITE):
    """Axial fan blades (case / graphics card fans): n pitched, swept blades, centred on y = 0."""
    for k in range(n):
        base = 2 * math.pi * k / n
        P = []
        for i in range(m):
            r = r0 + (r1 - r0) * i / (m - 1)
            f = (r - r0) / (r1 - r0)
            row = []
            for j in range(c):
                s = -0.5 + j / (c - 1)
                ang = base + math.radians(sweep) * f ** 1.4 + s * (2 * math.pi / n) * span * (0.55 + 0.45 * f)
                row.append((r * math.cos(ang), -s * hspan * (1 - 0.35 * f), r * math.sin(ang)))
            P.append(row)
        N = []
        for i in range(m):
            nr = []
            for j in range(c):
                du = _sub(P[i][min(c - 1, j + 1)], P[i][max(0, j - 1)])
                dv = _sub(P[min(m - 1, i + 1)][j], P[max(0, i - 1)][j])
                v = _norm(*_cross(du, dv))
                nr.append(v if v[1] >= 0 else (-v[0], -v[1], -v[2]))
            N.append(nr)
        top = [[tuple(P[i][j][q] + N[i][j][q] * th / 2 for q in range(3)) for j in range(c)] for i in range(m)]
        bot = [[tuple(P[i][j][q] - N[i][j][q] * th / 2 for q in range(3)) for j in range(c)] for i in range(m)]
        b.grid(top, N, False, col)
        b.grid(bot, [[(-v[0], -v[1], -v[2]) for v in r] for r in N], False, col)
        tn = [_norm(p[0], 0, p[2]) for p in P[-1]]
        b.grid([top[-1], bot[-1]], [tn, tn], False, col)


def g_fins(b, n=60, pitch=1.3, th=0.22, h=9, d=10, axis="x", col=WHITE):
    """A fin stack of n thin plates across `axis` (x / z: upright plates; y: flat plates stacked
    up, h = their width), centred on the origin."""
    w = (n - 1) * pitch
    for k in range(n):
        o = -w / 2 + k * pitch
        if axis == "x":
            b.box(o, 0, 0, th, h, d, col)
        elif axis == "y":
            b.box(0, o, 0, h, th, d, col)
        else:
            b.box(0, 0, o, d, h, th, col)
    if axis == "x":
        b.box(0, h / 2 - 0.15, 0, w + th, 0.3, d * 0.96, col); b.box(0, -h / 2 + 0.15, 0, w + th, 0.3, d * 0.96, col)
    elif axis == "z":
        b.box(0, h / 2 - 0.15, 0, d * 0.96, 0.3, w + th, col); b.box(0, -h / 2 + 0.15, 0, d * 0.96, 0.3, w + th, col)


def g_frame(b, w, d, r=3, t=1.2, h=0.4, seg=8, col=WHITE):
    """A flat rounded-rectangle ring (the glow around a part under the pointer), centred, y = 0."""
    o, i = rrect(w / 2, d / 2, r, seg), rrect(w / 2 - t, d / 2 - t, max(0.2, r - t), seg)
    def ring(ol, yy): return [(p[0], yy, p[1]) for p in ol]
    up, dn = [(0, 1, 0)] * len(o), [(0, -1, 0)] * len(o)
    b.grid([ring(o, h / 2), ring(i, h / 2)], [up, up], True, col)
    b.grid([ring(o, -h / 2), ring(i, -h / 2)], [dn, dn], True, col)


def g_boxes(b, items):
    """[[x, y, z, sx, sy, sz, (r, g, b)], ...] - many small boxes in one mesh."""
    for it in items:
        col = (it[6], it[7], it[8], 1) if len(it) >= 9 else WHITE
        b.box(*it[:6], col=col)


SMD = {   # size (x, y, z), body colour, end colour
    "cap0402": ((1.0, 0.5, 0.5), (0.24, 0.18, 0.11), (0.22, 0.22, 0.24)),
    "cap0603": ((1.6, 0.8, 0.8), (0.23, 0.17, 0.10), (0.22, 0.22, 0.24)),
    "cap0805": ((2.0, 1.2, 1.25), (0.20, 0.15, 0.09), (0.22, 0.22, 0.24)),
    "res0402": ((1.0, 0.35, 0.5), (0.03, 0.03, 0.035), (0.24, 0.24, 0.26)),
    "res0603": ((1.6, 0.45, 0.8), (0.03, 0.03, 0.035), (0.24, 0.24, 0.26)),
    "tant": ((3.2, 1.6, 1.6), (0.05, 0.05, 0.055), (0.20, 0.20, 0.22)),
}
_SMD_W = (5, 4, 1.5, 4, 3, 0.4)


class _Rand:
    """Small seeded generator (the same board every time, no numpy)."""
    def __init__(self, seed):
        self.s = (seed * 2654435761 + 12345) & 0xFFFFFFFF or 1

    def random(self):
        self.s ^= (self.s << 13) & 0xFFFFFFFF; self.s ^= self.s >> 17; self.s ^= (self.s << 5) & 0xFFFFFFFF
        return (self.s & 0xFFFFFF) / float(0x1000000)

    def uniform(self, a, b):
        return a + (b - a) * self.random()


def g_smd(b, regions, avoid=(), y=0, seed=1, plane="xz"):
    """Tiny parts scattered on a board: regions [[u0, v0, u1, v1, count]], not inside `avoid`.
    plane "xz": a board lying flat (top at y); "xy": standing (desktop board, front at z = y)."""
    rng = _Rand(seed)
    kinds = list(SMD); tot = sum(_SMD_W)
    for u0, v0, u1, v1, cnt in regions:
        placed = tries = 0
        while placed < cnt and tries < cnt * 6:
            tries += 1
            u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
            if any(a[0] <= u <= a[2] and a[1] <= v <= a[3] for a in avoid):
                continue
            pick, acc = rng.random() * tot, 0
            for kk, wgt in zip(kinds, _SMD_W):
                acc += wgt
                if pick <= acc:
                    break
            (sx, sy, sz), body, end = SMD[kk]
            rot = rng.random() < 0.5
            if rot:
                sx, sz = sz, sx
            e = (sz if rot else sx) * 0.2
            parts = []
            if not rot:
                parts = [(0, sx - 2 * e, sz, body), (-sx / 2 + e / 2, e, sz * 1.02, end), (sx / 2 - e / 2, e, sz * 1.02, end)]
                for off, ws, ds, cc in parts:
                    _smd_box(b, plane, u + off, v, y, ws, sy, ds, cc)
            else:
                parts = [(0, sz - 2 * e, sx, body), (-sz / 2 + e / 2, e, sx * 1.02, end), (sz / 2 - e / 2, e, sx * 1.02, end)]
                for off, ds, ws, cc in parts:
                    _smd_box(b, plane, u, v + off, y, ws, sy, ds, cc)
            placed += 1


def _smd_box(b, plane, u, v, y, su, sh, sv, col):
    if plane == "xz":
        b.box(u, y + sh / 2, v, su, sh, sv, (*col, 1))
    else:                                   # standing board: u = x, v = y, height along z
        b.box(u, v, y + sh / 2, su, sv, sh, (*col, 1))


def g_screw(b, r=2.6, h=1.6, x=0, y=0, z=0, col=WHITE):
    """A pan-head screw sitting on y (its cross is the separate dark 'cross' mesh)."""
    prof = [(0, 0), (r, 0), (r, 0), (r, h * 0.45), (r * 0.82, h * 0.9), (r * 0.45, h), (0, h)]
    g_lathe(b, prof, 28, x, y, z, col)


def g_cross(b, r=2.6, h=1.6, x=0, y=0, z=0, col=WHITE):
    w = r * 0.28
    b.box(x, y + h + 0.01, z, r * 1.2, 0.05, w, col)
    b.box(x, y + h + 0.01, z, w, 0.05, r * 1.2, col)


def g_ribs(b, x0, z0, x1, z1, pitch=8, w=0.8, h=1.5, y=0, col=WHITE):
    """Moulded ribs on a plastic floor (a grid)."""
    x = x0
    while x <= x1 + 0.01:
        b.box(x, y + h / 2, (z0 + z1) / 2, w, h, z1 - z0, col); x += pitch
    z = z0
    while z <= z1 + 0.01:
        b.box((x0 + x1) / 2, y + h / 2, z, x1 - x0, h, w, col); z += pitch


GEN = {"roundbox": g_roundbox, "tray": g_tray, "lathe": g_lathe, "cyl": g_cyl, "tube": g_tube,
       "shroud": g_shroud, "blades": g_blades, "axial": g_axial, "fins": g_fins, "boxes": g_boxes,
       "smd": g_smd, "frame": g_frame, "screw": g_screw, "cross": g_cross, "ribs": g_ribs}

_CACHE = {}                 # the same spec twice (two fans, four RAM chips): built once


def build(spec):
    """spec (dict or JSON text) -> (vertex bytes, index bytes, lo, hi) or None."""
    key = spec if isinstance(spec, str) else json.dumps(spec, sort_keys=True)
    if key in _CACHE:
        return _CACHE[key]
    d = json.loads(key)
    kind = d.pop("kind")
    b = Builder()
    GEN[kind](b, **d)
    got = b.pack()
    if len(_CACHE) > 500:
        _CACHE.clear()
    _CACHE[key] = got
    return got


def register():
    """Make `import LmonitorMesh 1.0` available to QML. False when Qt Quick 3D is not installed."""
    try:
        from PySide6.QtCore import Property, Signal, QByteArray
        from PySide6.QtGui import QVector3D
        from PySide6.QtQml import qmlRegisterType
        from PySide6.QtQuick3D import QQuick3DGeometry
    except ImportError:
        return False

    class Mesh(QQuick3DGeometry):
        specChanged = Signal()

        def __init__(self, parent=None):
            super().__init__(parent)
            self._spec = ""

        def _get(self):
            return self._spec

        def _set(self, v):
            if v == self._spec:
                return
            self._spec = v
            self._build()
            self.specChanged.emit()

        spec = Property(str, _get, _set, notify=specChanged)

        def _build(self):
            if not self._spec:
                return
            try:
                got = build(self._spec)
            except Exception:
                from lmonitor.engine import Logger
                Logger.error("3d mesh " + self._spec[:80])
                got = None
            if got is None:
                return
            vb, ib, lo, hi = got
            A = QQuick3DGeometry.Attribute
            self.clear()
            self.setStride(48)
            self.setVertexData(QByteArray(vb))
            self.setIndexData(QByteArray(ib))
            self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
            self.addAttribute(A.Semantic.PositionSemantic, 0, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.NormalSemantic, 12, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.ColorSemantic, 24, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.TexCoord0Semantic, 40, A.ComponentType.F32Type)
            self.addAttribute(A.Semantic.IndexSemantic, 0, A.ComponentType.U32Type)
            self.setBounds(QVector3D(*lo), QVector3D(*hi))
            self.update()

    register.Mesh = Mesh            # keep the class alive
    qmlRegisterType(Mesh, "LmonitorMesh", 1, 0, "Mesh")
    return True
