"""The desktop PC half of the 3D intro / live Home view (qml/intro3d/PcScene.qml): the meshes, the
QPainter textures and the light sprites of docs/intro3d/Lmonitor-intro-3D-PC.html ("DESKTOP PC
SCENE"), ported with the prototype's numbers. The mesh builder, the texture cache and the sprite
batch are intro3d.py's: this module only adds the PC pieces to them."""
import math
import random

from lmonitor.qt import intro3d as I

# the prototype's case / board numbers (1 unit = 100 mm)
CW, CH, CD, FT = 2.3, 4.8, 4.6, .12
X0, X1, Z0, Z1 = -CW / 2, CW / 2, -CD / 2, CD / 2
MBX = X0 + .24
MB = {"z0": -1.95, "z1": .49, "y0": 1.5, "y1": 4.55}
SOCK = (-1.05, 3.75)
GC = (-.2, 2.38, -.55)
GY0 = 2.06


# ================================================================ meshes
def quad_x():
    """a unit quad in the x = 0 plane facing +x: u left -> right, v top -> bottom as seen from +x"""
    m = I._M()
    for p, t in (((0, -.5, -.5), (1, 1)), ((0, -.5, .5), (0, 1)), ((0, .5, .5), (0, 0)), ((0, .5, -.5), (1, 0))):
        m.v(p, (1, 0, 0), t)
    m.I += [(0, 2, 1), (0, 3, 2)]                 # counter-clockwise seen from +x (front-facing: lit from +x)
    return m


def quad_z():
    m = I._M()
    for p, t in (((-.5, -.5, 0), (0, 1)), ((.5, -.5, 0), (1, 1)), ((.5, .5, 0), (1, 0)), ((-.5, .5, 0), (0, 0))):
        m.v(p, (0, 0, 1), t)
    m.I += [(0, 1, 2), (0, 2, 3)]
    return m


def sq_ring(r=.94, th=.25):
    """a case fan's square frame with its round opening (the prototype's sqRing)"""
    m = I._M()
    n = 64
    def sq(a):
        c, s = math.cos(a), math.sin(a)
        k = max(abs(c), abs(s))
        return c / k, s / k
    for f, z in enumerate((th / 2, -th / 2)):
        b = len(m.P)
        for i in range(n + 1):
            a = i / n * math.pi * 2
            sx, sy = sq(a)
            nz = -1 if f else 1
            m.v((sx, sy, z), (0, 0, nz), (0, 0)); m.v((math.cos(a) * r, math.sin(a) * r, z), (0, 0, nz), (0, 0))
        for i in range(n):
            a = b + i * 2
            m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    b = len(m.P)
    for i in range(n + 1):
        a = i / n * math.pi * 2
        c, s = math.cos(a), math.sin(a)
        m.v((c * r, s * r, th / 2), (-c, -s, 0), (0, 0)); m.v((c * r, s * r, -th / 2), (-c, -s, 0), (0, 0))
    for i in range(n):
        a = b + i * 2
        m.I += [(a, a + 2, a + 1), (a + 2, a + 3, a + 1)]
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        b = len(m.P)
        tx, ty = -ny, nx
        for s, z in ((-1, th / 2), (1, th / 2), (1, -th / 2), (-1, -th / 2)):
            m.v((nx + tx * s, ny + ty * s, z), (nx, ny, 0), (0, 0))
        m.I += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return m


def axial(nb, r0, r1, th):
    """curved fan blades in the xy plane (the prototype's axialMesh)"""
    m = I._M()
    K, S = 6, 3
    for b in range(nb):
        ph = b / nb * math.pi * 2
        wA = (2 * math.pi / nb) * .8
        base = len(m.P)
        def pos(k, s):
            r = r0 + (r1 - r0) * k
            a = ph + .5 * k * k + (s - .5) * wA * (.75 + .25 * k)
            return (math.cos(a) * r, math.sin(a) * r, -(s - .5) * th * (1 - .3 * k))
        for i in range(K + 1):
            for j in range(S + 1):
                k, s = i / K, j / S
                dk = I._sub(pos(min(1, k + .01), s), pos(max(0, k - .01), s))
                ds = I._sub(pos(k, min(1, s + .01)), pos(k, max(0, s - .01)))
                m.v(pos(k, s), I._nz(I._cr(dk, ds)), (k, s))
        for i in range(K):
            for j in range(S):
                a = base + i * (S + 1) + j
                b2 = a + S + 1
                m.I += [(a, b2, a + 1), (b2, b2 + 1, a + 1)]
    return m


# the three cables (case coordinates): 24-pin, EPS, GPU power
CABLES = {
    "c24": ([[MBX + .18, 3.68, .43], [MBX + .3, 3.68, .58], [MBX + .12, 3.68, .72], [X0 + .04, 3.68, .72]], 6, .07, .45, 10),
    "eps": ([[MBX + .16, 4.49, -1.5], [MBX + .25, 4.62, -1.5], [MBX + .1, 4.66, -1.2], [X0 + .04, 4.62, -1.0]], 6, .035, 1, 8),
    "gpu": ([[MBX + 1.2, 2.77, .2], [MBX + 1.25, 2.9, .5], [MBX + .6, 2.4, 1.45], [MBX + .3, 1.5, 1.4], [X0 + .06, 1.45, .9]], 8, .05, .5, 10),
}


def build(spec):
    """the PC kinds for intro3d.build (None: not a PC kind)"""
    k = spec.get("kind")
    if k == "qx": return quad_x()
    if k == "qz": return quad_z()
    if k == "sqring": return sq_ring(spec.get("r", .94), spec.get("th", .25))
    if k == "axial": return axial(spec["nb"], spec["r0"], spec["r1"], spec["th"])
    if k == "cable":
        pts, n, r, flat, sides = CABLES[spec["name"]]
        return I.tube(I.spline(pts, n), r, flat, sides)
    return None


# ================================================================ light sprites
FLOWS_CP = [
    [[.1, 1.98, 2.3], [.15, 2.4, 1.0], [.2, 3.3, -.3], [.25, 3.75, -1.05], [.1, 3.9, -2.1], [.1, 3.95, -3.4]],
    [[.1, 3.1, 2.3], [.2, 3.3, 1.0], [.25, 3.7, -.4], [.3, 3.8, -1.05], [.1, 3.85, -2.1], [.1, 3.9, -3.4]],
    [[.1, 4.22, 2.3], [.2, 4.1, 1.0], [.25, 3.95, -.3], [.3, 3.8, -1.05], [.1, 3.95, -2.1], [.1, 4.0, -3.4]]]
_FLOWS = []


def _flows():
    if not _FLOWS:
        for cp in FLOWS_CP:
            path = I.spline(cp, 8)
            L = [0.0]
            for i in range(1, len(path)):
                L.append(L[-1] + math.sqrt(sum(x * x for x in I._sub(path[i], path[i - 1]))))
            _FLOWS.append((path, L))
    return _FLOWS


def _along(fl, f):
    path, L = fl
    d = f * L[-1]
    i = 1
    while i < len(L) - 1 and L[i] < d:
        i += 1
    k = (d - L[i - 1]) / ((L[i] - L[i - 1]) or 1)
    return tuple(path[i - 1][j] + (path[i][j] - path[i - 1][j]) * k for j in range(3))


def _gpu_xf(p, gx):
    """a point of the graphics card -> case coordinates at its explode amount gx (Lg of the prototype)"""
    a = gx * math.pi / 2
    x, y, z = p[0] - GC[0], p[1] - GC[1], p[2] - GC[2]
    c, s = math.cos(a), math.sin(a)
    x, y = x * c - y * s, x * s + y * c
    return (x + GC[0] + gx * 2.2, y + GC[1] - gx * .25, z + GC[2])


def pc_sprites(t, pw, X, gx, kc, kg):
    """airflow (blue in at the front -> orange past the cooler -> out at the back) and the GPU's heat:
    [x, y, z, size, r, g, b] x opacity, in case coordinates. kc / kg: CPU / GPU heat (0.2 .. 1)."""
    out = []
    if pw <= 0:
        return out
    def sm(k): k = max(0, min(1, k)); return k * k * (3 - 2 * k)
    for i, fl in enumerate(_flows()):
        for j in range(11):
            f = (t * .22 + j / 11 + i * .09) % 1
            p = _along(fl, f)
            hot = sm((f - .5) / .22)
            a = .6 * pw * math.sin(f * math.pi) * (1 - X * .7) * (.5 + .5 * kc)
            if a > .002:
                c = (.35 + .85 * hot, .75 - .25 * hot, 1.3 - 1.12 * hot)
                out.append((p[0], p[1], p[2], .26, c[0] * a, c[1] * a, c[2] * a))
    for j in range(10):
        f = (t * .5 + j / 10) % 1
        p = _gpu_xf((MBX + .3 + ((j * .37) % 1) * 1.0, GY0 - .1 - f * .6, -1.8 + ((j * .61) % 1) * 2.8), gx)
        a = .3 * pw * (1 - f) * kg
        if a > .002:
            out.append((p[0], p[1], p[2], .18 + f * .2, 1 * a, .5 * a, .18 * a))
    return out


# ================================================================ textures (QPainter ports of the canvases)
PC_TEX = ("pc_front", "pc_top", "pc_mb", "pc_io", "pc_gpuS", "pc_gpuB", "pc_cool", "pc_shrS", "pc_shrT", "pc_glass", "pc_hub", "pc_sink")


def tex_image(name, brand="MSI"):
    """the PC textures (None: not a PC texture)"""
    if name not in PC_TEX:
        return None
    QImage, QPainter, QColor, QFont, QLinearGradient, QRadialGradient, QPen, QBrush, QPainterPath, Qt, QRectF, QPointF = I._qt()
    rnd = random.Random(hash(name) & 0xFFFF)
    def begin(w, h):
        im = I._img(w, h)
        g = QPainter(im)
        g.setRenderHint(QPainter.RenderHint.Antialiasing)
        g.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        return im, g
    def holes(g, w, h, step, r, pad):
        g.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor(0, 0, 0))
        y = pad
        while y < h - pad:
            x = pad + ((round(y / (step * .87)) % 2) * step / 2)
            while x < w - pad:
                g.drawEllipse(QPointF(x, y), r, r); x += step
            y += step * .87
        g.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    def stroke(g, col, wdt):
        p = QPen(_c(col), wdt); g.setPen(p); g.setBrush(Qt.BrushStyle.NoBrush)
    def _c(s): return I._rgba(s)
    def rotated_text(g, txt, cx, cy, ang, col, font, align="center"):
        g.save(); g.translate(cx, cy); g.rotate(ang); g.setPen(_c(col)); g.setFont(font); I._text(g, txt, 0, 0, align); g.restore()

    if name == "pc_front":
        im, g = begin(1024, 2048); w, h = 1024, 2048
        g.fillRect(0, 0, w, h, QColor("#15181D")); I._noise(g, w, h, 4000, .04, rnd=rnd); holes(g, w, h, 22, 8, 70)
        g.fillRect(0, 0, w, 64, QColor("#1E2228")); g.fillRect(0, h - 120, w, 120, QColor("#1E2228"))
        g.setPen(QColor("#6F7886")); g.setFont(I._font(34, 700)); I._spaced(g, brand, w / 2, h - 52 - 12, 14)
    elif name == "pc_top":
        im, g = begin(1024, 2048); w, h = 1024, 2048
        g.fillRect(0, 0, w, h, QColor("#14171B")); holes(g, w, h, 24, 8, 60)
    elif name == "pc_mb":
        im, g = begin(1024, 1280); w, h = 1024, 1280
        zx = lambda z: (MB["z1"] - z) / (MB["z1"] - MB["z0"]) * w
        yy = lambda y: (MB["y1"] - y) / (MB["y1"] - MB["y0"]) * h
        g.fillRect(0, 0, w, h, QColor("#1A1E24")); I._noise(g, w, h, 9000, .045, rnd=rnd)
        stroke(g, "rgba(130,145,165,.22)", 2)
        for _ in range(260):
            x, y = rnd.random() * w, rnd.random() * h
            path = QPainterPath(QPointF(x, y))
            for _s in range(3):
                L = 30 + rnd.random() * 120; d = int(rnd.random() * 3)
                if d == 0: x += L
                elif d == 1: y += L
                else: x += L * .7; y += L * .7
                path.lineTo(x, y)
            g.drawPath(path)
        stroke(g, "rgba(170,180,195,.22)", 3)
        for pts in (((w * .55, h), (w * .75, h * .62), (w, h * .62)), ((0, h * .8), (w * .2, h * .72), (w * .45, h * .72))):
            path = QPainterPath(QPointF(*pts[0]))
            for p in pts[1:]: path.lineTo(*p)
            g.drawPath(path)
        g.setPen(_c("rgba(225,230,238,.55)")); g.setFont(I._font(18, 700))
        for s, z, y in (("CPU_FAN1", -.9, 4.45), ("DIMM_A1", -.32, 4.5), ("DIMM_B1", -.1, 4.5), ("PCI_E1", -1.6, 2.62), ("M2_1", -1.5, 3.08),
                        ("PCI_E2", -1.6, 2.02), ("JAUD1", -1.85, 1.6), ("ATX_PWR1", .3, 4.05), ("SATA", .3, 2.3), ("CPU_PWR1", -1.75, 4.5)):
            I._text(g, s, zx(z), yy(y))
        g.setFont(I._font(34, 700)); g.setPen(_c("rgba(225,230,238,.35)")); I._text(g, "Z790  GAMING", zx(-.25), yy(2.42))
        stroke(g, "rgba(210,215,225,.55)", 3)
        g.drawRect(QRectF(zx(SOCK[0] + .3), yy(SOCK[1] + .3), .6 / (MB["z1"] - MB["z0"]) * w, .6 / (MB["y1"] - MB["y0"]) * h))
        stroke(g, "rgba(200,170,90,.8)", 5)
        for _ in range(9):
            g.drawEllipse(QPointF(rnd.random() * w, rnd.random() * h), 12, 12)
    elif name == "pc_io":
        im, g = begin(256, 1024); w, h = 256, 1024
        g.fillRect(0, 0, w, h, QColor("#22262D")); I._noise(g, w, h, 1500, .05, rnd=rnd)
        stroke(g, "rgba(190,198,210,.35)", 4)
        for i in range(6):
            path = QPainterPath(QPointF(30 + i * 14, 80)); path.lineTo(30 + i * 14, h - 300); path.lineTo(w - 30, h - 200 + i * 10); g.drawPath(path)
        rotated_text(g, "GAMING", w / 2 + 20, h - 90, -90, "rgba(220,225,235,.75)", I._font(44, 800))
    elif name == "pc_gpuS":
        im, g = begin(2048, 384); w, h = 2048, 384
        gr = QLinearGradient(0, 0, 0, h); gr.setColorAt(0, QColor("#2A2F37")); gr.setColorAt(1, QColor("#16191E")); g.fillRect(0, 0, w, h, QBrush(gr))
        I._noise(g, w, h, 5000, .04, rnd=rnd)
        stroke(g, "rgba(200,208,220,.28)", 5)
        path = QPainterPath(QPointF(0, h * .7))
        for p in ((w * .18, h * .7), (w * .24, h * .3), (w * .7, h * .3), (w * .76, h * .7), (w, h * .7)): path.lineTo(*p)
        g.drawPath(path)
        g.setPen(QColor("#C9D0DA")); g.setFont(I._font(92, 800)); I._spaced(g, "RTX 4080", w * .47, h * .52, 10)
        g.setFont(I._font(30, 600)); g.setPen(_c("rgba(200,208,220,.6)")); I._text(g, "16GB GDDR6X", w * .47, h * .82, "center", "middle")
    elif name == "pc_gpuB":
        im, g = begin(1024, 2048); w, h = 1024, 2048
        g.fillRect(0, 0, w, h, QColor("#1B1E23")); I._noise(g, w, h, 6000, .04, rnd=rnd)
        for i in range(14): g.fillRect(QRectF(w * .58, h * .08 + i * 34, w * .32, 16), QColor("#0D0F12"))
        rotated_text(g, "RTX 4080", w * .3, h * .55, 90, "rgba(200,208,220,.55)", I._font(80, 800))
    elif name == "pc_cool":
        im, g = begin(512, 1024); w, h = 512, 1024
        g.fillRect(0, 0, w, h, QColor("#16191E"))
        for _ in range(3000):
            c = QColor(255, 255, 255); c.setAlphaF(rnd.random() * .04); g.fillRect(0, int(rnd.random() * h), w, 1, c)
        stroke(g, "rgba(200,208,220,.35)", 6); g.drawEllipse(QPointF(w / 2, h / 2), 150, 150)
        stroke(g, "rgba(58,176,255,.55)", 10)
        g.drawArc(QRectF(w / 2 - 182, h / 2 - 182, 364, 364), int(-.8 * 180 / math.pi * 16), int(1.6 * 180 / math.pi * 16))
        g.setPen(_c("rgba(220,225,235,.75)")); g.setFont(I._font(40, 800)); I._text(g, "TOWER · 6HP", w / 2, h / 2 + 14, "center")
    elif name == "pc_shrS":
        im, g = begin(2048, 560); w, h = 2048, 560
        g.fillRect(0, 0, w, h, QColor("#191C21")); I._noise(g, w, h, 5000, .035, rnd=rnd)
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor("#0C0E11")); I._rr(g, w * .05, h * .25, w * .32, h * .5, 24)
        g.setPen(_c("rgba(200,208,220,.55)")); g.setFont(I._font(50, 700)); I._text(g, "850W · 80 PLUS GOLD", w * .08, h * .55)
        for i in range(22): g.fillRect(QRectF(w * .55 + i * 38, h * .3, 14, h * .4), QColor("#0E1013"))
    elif name == "pc_shrT":
        im, g = begin(512, 1024); w, h = 512, 1024
        g.fillRect(0, 0, w, h, QColor("#1A1D22"))
        for i in range(16): g.fillRect(QRectF(w * .25, h * .08 + i * 22, w * .5, 9), QColor("#0C0E10"))
        I._noise(g, w, h, 2000, .03, rnd=rnd)
    elif name == "pc_glass":
        im, g = begin(512, 1024); w, h = 512, 1024
        g.fillRect(0, 0, w, h, _c("rgba(8,11,16,.30)"))
        b = 22
        for r in ((0, 0, w, b), (0, h - b, w, b), (0, 0, b, h), (w - b, 0, b, h)): g.fillRect(QRectF(*r), QColor(6, 8, 11))
    elif name == "pc_hub":
        im, g = begin(256, 256); w = h = 256
        clip = QPainterPath(); clip.addEllipse(QPointF(w / 2, h / 2), w / 2 - 2, h / 2 - 2); g.setClipPath(clip)
        g.fillRect(0, 0, w, h, QColor("#14181E"))
        stroke(g, "#3A4350", 6); g.drawEllipse(QPointF(w / 2, h / 2), 96, 96)
        g.setPen(QColor("#9AA3B2")); g.setFont(I._font(26, 700)); I._text(g, "DC 12V", w / 2, h / 2 + 2, "center")
        g.setFont(I._font(16)); I._text(g, "0.30A", w / 2, h / 2 + 26, "center")
        g.setPen(Qt.PenStyle.NoPen); g.setBrush(QColor("#C9CFD7")); g.drawEllipse(QPointF(w / 2, h / 2 - 62), 7, 7)
    elif name == "pc_sink":
        im, g = begin(512, 128); w, h = 512, 128
        g.fillRect(0, 0, w, h, QColor("#2A2F37"))
        for x in range(8, w, 22): g.fillRect(x, 0, 8, h, _c("rgba(0,0,0,.45)"))
        for x in range(16, w, 22): g.fillRect(x, 0, 2, h, _c("rgba(255,255,255,.08)"))
    g.end()
    return im
