"""1.42.0: the graphics settings of an offline game, read from its own settings file (engine/gameoptions.py)."""
import os
import sys
import tempfile
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lmonitor.engine as E

G, ok, bad = E.GameOptions, 0, 0


def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    if not cond:
        print("    FAIL", name)


def put(path, text, enc="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=enc) as f:
        f.write(text)
    return path


read = lambda t: G.understand(G.pairs(t))
T = tempfile.mkdtemp()
base, games = os.path.join(T, "home"), os.path.join(T, "games")
os.makedirs(base)

# ---- the kinds of file (samples in the form these games write)
GOW = """[Settings]
WindowSize=1920 x 1080
Vsync=Off                         ; Values: Off, 1, 1/2
ScalerMethod=NVIDA_DLSS           ; Values: SMS_TAA, AMD_FSR3, INTEL_XESS, NVIDA_DLSS
ScalerQuality=Quality             ; Values: DLAA, Quality, Balanced
FrameRateLimit=60                 ; Range: 0 - 120
FrameGen=Off                      ; Values: Off, AMD_FSR_FG, NV_DLSS_FG
PresetQuality=Ultra               ; Values: Low, Medium, High, Ultra, Custom
ShadowQuality=Medium              ; Values: Low, Medium, High, Ultra
"""
g = read(GOW)
chk("ini with comments", g["res"] == "1920×1080" and g["ups"] == "DLSS" and g["ups_q"] == "quality" and g["cap"] == 60 and g["fg"] == "off" and g["vsync"] == "off")
chk("a named preset wins over the single lines under it", g["preset"] == "ultra" and "shadow" not in g
    and read(GOW.replace("PresetQuality=Ultra", "PresetQuality=Custom"))["shadow"] == "medium")
amd = read(GOW.replace("NVIDA_DLSS           ;", "AMD_FSR3             ;").replace("FrameGen=Off", "FrameGen=AMD_FSR_FG"))
chk("the same file on an AMD card", amd["ups"] == "FSR" and amd["fg"] == "on")
ue = read("[ScalabilityGroups]\nsg.ShadowQuality=1\nsg.TextureQuality=3\n[/Script/Engine.GameUserSettings]\nbUseVSync=True\nResolutionSizeX=2560\nResolutionSizeY=1440\nFrameRateLimit=0.000000\n")
chk("Unreal", (ue["shadow"], ue["texture"], ue["vsync"], ue["res"], ue["cap"]) == ("medium", "epic", "on", "2560×1440", "off"))
js = read('{"data":[{"options":[{"name":"ResolutionScaling","value":"DLSS"},{"name":"DLSS","value":"Balanced"},{"name":"DLSSFrameGen","value":true},{"name":"RayTracing","value":false}]}]}')
chk("json with name / value", js["ups"] == "DLSS" and js["ups_q"] == "balanced" and js["fg"] == "on" and js["rt"] == "off")
xm = read('<?xml version="1.0"?><s><shadowQuality>kSettingLevel_High</shadowQuality><screenWidth value="1920"/><screenHeight value="1080"/><vSync>kVSync_Off</vSync></s>')
chk("xml", xm["shadow"] == "high" and xm["res"] == "1920×1080" and xm["vsync"] == "off")
sc = read('!Shadows(s)  // Low, High\nResolution(1920,1080)\nMaxFPS(120)\nTextureQuality("High")\nVSync(0)\n')
chk("script lines", sc == {"res": "1920×1080", "cap": 120, "texture": "high", "vsync": "off"})
chk("a number nobody explained is never shown", "?" in read("DLSSQuality=5\nShadowQuality=2\n")["shadow"] and G.word("shadow", read("ShadowQuality=2\n")) is None
    and G.line(read("DLSSQuality=5\nShadowQuality=2\n")) is None)
chk("broken files", read("{not json") == {} and read("<a><b>") == {} and read("") == {} and G.pairs(G.text(b"\x00\x01\x02\x03" * 50)) == [])

# ---- finding the file by the game's own name, with no list of games
exe = put(os.path.join(games, "Some Story", "SomeStory.exe"), "x" * 30)
cfg = put(os.path.join(base, "Maker", "Some Story", "profile", "graphics.ini"), "Shadows=High\nTextures=Low\nVSync=On\n")
put(os.path.join(base, "Some Story 2", "graphics.ini"), "Shadows=Low\nTextures=Low\nVSync=Off\n")
s = G(exe, "", [base])
chk("<maker>/<game>, not the folder of another part of the series", s.path == cfg and s.now["shadow"] == "high")
ux = put(os.path.join(games, "Tale", "Proj", "Binaries", "Win64", "Proj-Win64-Shipping.exe"), "x" * 30)
uc = put(os.path.join(base, "Proj", "Saved", "Config", "WindowsNoEditor", "GameUserSettings.ini"), "ResolutionSizeX=1920\nResolutionSizeY=1080\nbUseVSync=False\n", "utf-16")
chk("Unreal by its project folder, UTF-16", G(ux, "", [base]).path == uc)
no = put(os.path.join(games, "Unknown", "Unknown.exe"), "x" * 30)
put(os.path.join(games, "Unknown", "settings.ini"), "Language=en\nVolume=5\n" + "a" * 20)
u = G(no, "", [base])
chk("not understood = nothing at all", u.now is None and u.session(time.time() - 100) is None and G.line(None) is None and G.changes(None, g) == [])
on = put(os.path.join(games, "Net", "Net.exe"), "x" * 30)
put(os.path.join(games, "Net", "settings.ini"), GOW)
chk("read without an anti-cheat beside it", G(on, "", [base]).now is not None)
os.makedirs(os.path.join(games, "Net", "EasyAntiCheat"))
chk("a game with an anti-cheat, or an online one, is left alone", G(on, "", [base]).now is None and G.online("C:/x/RobloxPlayerBeta.exe"))

# ---- a change while playing
t0 = s.states[0][0]
chk("same all along", s.session(t0, t0 + 600)["shadow"] == "high")
put(cfg, "Shadows=Low\nTextures=Low\nVSync=On\n")
os.utime(cfg, (t0 + 50, t0 + 50))
chk("changed in the menu at the start = the settings of the session", s.session(t0, t0 + 20)["texture"] == "low" and s.session(t0, t0 + 600)["shadow"] == "low")
put(cfg, "Shadows=High\nTextures=Low\nVSync=On\n")
os.utime(cfg, (t0 + 700, t0 + 700))
late = s.session(t0, t0 + 700)
chk("changed late: that one is not said, the others stay", "shadow" not in late and late["texture"] == "low")

# ---- advice: one, only what the game has and the card can use
s60 = {"play_avg": 45, "hz": 144, "share": {"gpu": 0.8}}
s70 = dict(s60, play_avg=70)
off = dict(g, ups="off")
nv, nv30, am, old = "NVIDIA GeForce RTX 4070 Laptop GPU", "NVIDIA GeForce RTX 3060", "AMD Radeon RX 7800 XT", "NVIDIA GeForce GTX 1660"
chk("DLSS only on RTX, FSR on AMD", "DLSS" in G.advice(off, s60, nv)[0] and "FSR" in G.advice(off, s60, am)[0] and "DLSS" not in G.advice(off, s60, am)[0]
    and "FSR" in G.advice(off, s60, old)[0])
chk("frame generation only from 60 real frames", "Frame generation" in G.advice(g, s70, nv)[0] and "Frame generation" not in G.advice(g, s60, nv)[0])
only = dict(g, can=["DLSS", "DLSS FG"])
chk("DLSS frame generation is not offered to an RTX 30 or an AMD card", all("Frame generation" not in G.advice(only, s70, c)[0] for c in (nv30, am)))
chk("... nor when it is on, at a lock, or on a screen that shows no more", all("Frame generation" not in G.advice(*x, nv)[0] for x in
    ((dict(g, fg="on"), s70), (g, dict(s70, fgen=True)), (g, dict(s70, hz=75)), (g, dict(s70, share={"cap": 0.5})))))
chk("an unknown option is never suggested", G.advice({"res": "1920×1080", "cap": 60}, s60, nv) is None)
gt, vt = E.SessionSmart.TIPS["gpu"], E.SessionSmart.TIPS["vram"]
chk("the usual tip stays without settings, a followed one goes", G.tips([list(gt)], None, s60, nv, gt, vt) == [list(gt)]
    and G.tips([list(vt)], {"texture": "low"}, s60, nv, gt, vt) == [] and "DLSS" in G.tips([list(gt)], off, s60, nv, gt, vt)[0][0])

# ---- two sessions
free = {"main": "gpu", "cap": None, "fgen": False, "batt": False, "play_fps": 80}
one = lambda t, fps, o: {"game": "a.exe", "start": t, "duration": 600, "avg_fps": fps, "low1": fps - 10, "gpu_name": nv, "smart": dict(free), "opts": o}
r = E.SessionReport.compare(one(1, 60, off), one(2, 80, g))
chk("compare: the one difference, and what it did", r["opts"] == [["DLSS was turned on (Quality)", "DLSS روشن شد (Quality)"]] and "because" in r and r["seen"])
r = E.SessionReport.compare(one(1, 60, off), one(2, 80, dict(g, preset="high")))
chk("two differences: no cause is named", len(r["opts"]) == 2 and "because" not in r)
r = E.SessionReport.compare(one(1, 60, g), one(2, 110, dict(g, fg="on")))
chk("frame generation on in one of them = not a fair comparison", len(r["unfair"]) == 1 and "because" not in r and r["rows"][0]["better"] is None)
r = E.SessionReport.compare(one(1, 60, None), one(2, 80, g))
chk("not known on one side = nothing said", r["opts"] == [] and not r["seen"] and r["unfair"] == [])
chk("trend: other settings are not alike, unknown ones stay as before", not E.SessionReport.alike(one(1, 60, off), one(2, 80, g))
    and E.SessionReport.alike(one(1, 60, off), one(2, 80, g), strict=False) and E.SessionReport.alike(one(1, 60, None), one(2, 80, g)))
src = open(os.path.join(os.path.dirname(E.__file__), "gameoptions.py"), encoding="utf-8").read()
chk("it only reads", not any(x in src for x in ('"w"', '"wb"', "SetValue", "CreateKey", "DeleteKey", "os.remove", "ReadProcessMemory", "urlopen")))
print("%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
