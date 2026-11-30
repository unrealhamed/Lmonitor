"""Builds the 3D view's pictures (dev tool; the results ship in lmonitor/qt/qml/yourpc/real3d/tex):
board traces and silkscreen, chip markings, the battery wrap, the fan sticker and a small studio
light (studio.hdr) for the metal. Drawn here, no photos. Labels with this PC's own numbers
(RAM, SSD, battery) are drawn live in QML.

usage:  python tools/make_3d_assets.py      (needs Pillow + numpy, only on the dev PC)"""
import os, random, string
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor", "qt", "qml", "yourpc", "real3d", "tex")
os.makedirs(OUT, exist_ok=True)
F = r"C:\Windows\Fonts"
def font(name, size):
    try:
        return ImageFont.truetype(os.path.join(F, name), size)
    except OSError:
        return ImageFont.load_default()
R = random.Random(7)


def pcb(w=3000, h=1320, name="pcb.png"):
    """Black solder mask: faint traces (45 degree routing), vias, pads, white silkscreen."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(520):                                    # traces
        x, y = R.randrange(w), R.randrange(h)
        pts = [(x, y)]
        for _ in range(R.randint(2, 5)):
            L = R.randint(30, 260)
            dx, dy = R.choice([(1, 0), (0, 1), (1, 1), (1, -1), (-1, 0), (0, -1)])
            x, y = x + dx * L, y + dy * L
            pts.append((x, y))
        width = R.choice([2, 2, 3, 4, 6])
        d.line(pts, fill=(27, 31, 30, 255), width=width, joint="curve")
    for _ in range(60):                                     # wide power planes
        x, y = R.randrange(w), R.randrange(h)
        d.rectangle([x, y, x + R.randint(60, 200), y + R.randint(30, 120)], fill=(24, 28, 27, 255))
    for _ in range(700):                                    # vias
        x, y = R.randrange(w), R.randrange(h)
        r = R.choice([3, 3, 4, 5])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(95, 82, 52, 255))
        d.ellipse([x - 1, y - 1, x + 1, y + 1], fill=(10, 10, 10, 255))
    fnt = font("consola.ttf", 15)
    for _ in range(110):                                    # silkscreen designators
        x, y = R.randrange(w - 60), R.randrange(h - 20)
        t = R.choice("CRLUQDJT") + str(R.randint(1, 9999))
        d.text((x, y), t, fill=(150, 155, 160, 130), font=fnt)
    for _ in range(40):                                     # silkscreen outlines
        x, y = R.randrange(w - 120), R.randrange(h - 120)
        d.rectangle([x, y, x + R.randint(30, 110), y + R.randint(20, 90)], outline=(140, 145, 150, 110), width=2)
    for _ in range(8):                                      # mounting hole rings
        x, y = R.randrange(60, w - 60), R.randrange(60, h - 60)
        d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(120, 104, 66, 255))
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(0, 0, 0, 0))
    d.text((80, h - 80), "60NR0BG0-MB1D11   REV 1.0   E312345  94V-0", fill=(205, 210, 215, 220), font=font("consola.ttf", 28))
    im.save(os.path.join(OUT, name))


def label(name, w, h, bg, fg, lines, barcode=True, qr=False, icons=False):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    y = int(h * 0.08)
    for text, size, bold in lines:
        f = font("arialbd.ttf" if bold else "arial.ttf", size)
        d.text((int(w * 0.05), y), text, fill=fg, font=f)
        y += int(size * 1.35)
    if barcode:
        x = int(w * 0.05); yb = int(h * 0.72)
        while x < w * 0.6:
            bw = R.choice([2, 2, 3, 5])
            if R.random() < 0.6:
                d.rectangle([x, yb, x + bw, yb + int(h * 0.16)], fill=fg)
            x += bw + R.choice([1, 2, 3])
    if qr:
        s = int(h * 0.5); x0, y0 = int(w * 0.72), int(h * 0.12); cell = s // 21
        for i in range(21):
            for j in range(21):
                if R.random() < 0.5 or (i < 7 and j < 7) or (i < 7 and j > 13) or (i > 13 and j < 7):
                    d.rectangle([x0 + i * cell, y0 + j * cell, x0 + (i + 1) * cell - 1, y0 + (j + 1) * cell - 1], fill=fg)
    if icons:
        for k in range(5):
            cx, cy, r = int(w * (0.68 + k * 0.06)), int(h * 0.8), int(h * 0.05)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fg, width=3)
            d.line([cx - r * 0.7, cy + r * 0.7, cx + r * 0.7, cy - r * 0.7], fill=fg, width=3)
    im.save(os.path.join(OUT, name))


def chip(name, w, h, lines, bg=(16, 17, 19, 255), dot=True, scale=0.13, x0=0.1, y0=0.2, ink=(112, 116, 122, 255)):
    im = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(im)
    y = int(h * y0)
    for t in lines:
        f = font("consola.ttf", int(h * scale))
        d.text((int(w * x0), y), t, fill=ink, font=f)
        y += int(h * scale * 1.3)
    if dot:
        d.ellipse([int(w * 0.06), int(h * 0.06), int(w * 0.06) + 14, int(h * 0.06) + 14], fill=(40, 42, 46, 255))
    im.save(os.path.join(OUT, name))


def battery():
    im = Image.new("RGBA", (2048, 640), (16, 17, 19, 255))
    d = ImageDraw.Draw(im)
    # subtle wrap creases
    for _ in range(40):
        x = R.randrange(2048)
        d.line([x, 0, x + R.randint(-30, 30), 640], fill=(20, 21, 24, 255), width=R.randint(2, 6))
    f = font("arialbd.ttf", 34)
    d.text((1200, 160), "WARNING", fill=(235, 235, 235, 255), font=f)
    fs = font("arial.ttf", 22)
    for k in range(7):
        d.text((1200, 215 + k * 32), "".join(R.choice(string.ascii_lowercase + "     ") for _ in range(58)), fill=(170, 170, 175, 255), font=fs)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im.save(os.path.join(OUT, "battery.png"))


pcb()
battery()
label("wifi.png", 500, 600, (225, 227, 230, 255), (25, 25, 28, 255),
      [("Wi-Fi 6", 54, True), ("802.11ax", 36, False), ("2x2 + BT 5.2", 36, False), ("FCC ID: PD9AX201", 26, False)], barcode=True)
chip("vram.png", 512, 420, ["D8BZC", "MT61K256M32", "JE-14:A"])
chip("cpu.png", 1000, 500, ["V211A462  Q1RP"], bg=(22, 44, 30, 255), dot=False, scale=0.045, x0=0.66, y0=0.78, ink=(150, 160, 150, 255))
chip("gpu.png", 800, 800, ["2211A1  TAIWAN"], bg=(20, 38, 28, 255), dot=False, scale=0.032, x0=0.06, y0=0.88, ink=(150, 160, 150, 255))
chip("nand.png", 600, 500, ["BiCS5  512GB", "TH58LJT2T24", "2241  KOREA"])
chip("ctrl.png", 500, 500, ["20-82-01043", "2240"])
fan = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
d = ImageDraw.Draw(fan)
d.ellipse([0, 0, 511, 511], fill=(22, 23, 26, 255))
d.ellipse([20, 20, 491, 491], outline=(60, 62, 68, 255), width=3)
f = font("arialbd.ttf", 44)
d.text((150, 170), "DC 12V", fill=(150, 154, 160, 255), font=f)
d.text((150, 230), "0.50A", fill=(150, 154, 160, 255), font=f)
d.text((110, 300), "FG8V-21Y", fill=(110, 114, 120, 255), font=font("arial.ttf", 36))
fan.save(os.path.join(OUT, "fan.png"))
pcb(2400, 2400, "pcb_square.png")

# the studio light: dark room, a big soft light above, a cool strip and a warm strip

W, H = 512, 256
u = (np.arange(W) + 0.5) / W              # longitude 0..1
v = (np.arange(H) + 0.5) / H              # 0 = up, 1 = down
U, V = np.meshgrid(u, v)
img = np.zeros((H, W, 3), np.float32)
img += np.array([0.020, 0.024, 0.032]) * (1.2 - V[..., None])            # dim room, lighter above
def soft(cx, cy, w, h, col, k):
    du = np.minimum(abs(U - cx), 1 - abs(U - cx))
    m = np.clip(1 - np.maximum(du / w, abs(V - cy) / h), 0, 1) ** 1.5
    return m[..., None] * np.array(col) * k
img += soft(0.5, 0.08, 0.22, 0.10, [1.0, 0.97, 0.92], 6.0)     # the big box above
img += soft(0.15, 0.40, 0.04, 0.22, [0.55, 0.75, 1.0], 3.0)    # cool strip
img += soft(0.80, 0.42, 0.05, 0.18, [1.0, 0.80, 0.60], 2.0)    # warm strip
img += soft(0.5, 0.95, 0.5, 0.08, [0.05, 0.06, 0.08], 1.0)     # floor bounce

def write_hdr(path, a):
    m = a.max(axis=2)
    e = np.ceil(np.log2(np.maximum(m, 1e-32)))
    sc = np.where(m > 1e-32, 256.0 / np.exp2(e), 0)
    rgbe = np.zeros(a.shape[:2] + (4,), np.uint8)
    rgbe[..., :3] = np.clip(a * sc[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(m > 1e-32, e + 128, 0).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % (a.shape[0], a.shape[1]))
        f.write(rgbe.tobytes())
write_hdr(os.path.join(OUT, "studio.hdr"), img)
print("ok", sorted(os.listdir(OUT)))

# a soft dot for the air particles
dot = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
ImageDraw.Draw(dot).ellipse((8, 8, 56, 56), fill=(255, 255, 255, 255))
dot.filter(ImageFilter.GaussianBlur(9)).save(os.path.join(OUT, "dot.png"))

# the floor under the laptop / PC: dark in the middle, fading out (it catches the shadow)
g = 512
yy, xx = np.mgrid[0:g, 0:g]
rr = np.hypot(xx - g / 2, yy - g / 2) / (g / 2)
alpha = np.clip(1 - rr, 0, 1) ** 1.6
floor = np.zeros((g, g, 4), np.uint8)
floor[..., :3] = (8, 10, 13)
floor[..., 3] = (alpha * 235).astype(np.uint8)
Image.fromarray(floor, "RGBA").save(os.path.join(OUT, "floor.png"))
