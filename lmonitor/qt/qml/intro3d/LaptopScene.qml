import QtQuick
import QtQuick3D
import LmonitorIntro 1.0
import "Timeline.mjs" as TL

// The laptop of the 3D intro and of Home: a port of scene(t) of docs/intro3d/
// Lmonitor-intro-3D-v3.html. Everything is a binding to the clock t (seconds); sizes are the
// prototype's world units (the node is scaled by 100). Live data comes in as cpuHeat / gpuHeat
// (0.2 .. 1 from the temperatures) and fanAngle / fanRateK (the fans' turn and speed).
Node {
    id: sc
    scale: Qt.vector3d(100, 100, 100)
    property real t: 0
    property string brand: "ASUS"
    property real cpuHeat: 1
    property real gpuHeat: 1
    property real fanAngle: TL.fanAng(t)          // radians
    property real fanRateK: TL.fanRate(t)          // 0..1 how fast (motion blur)
    property real camYaw: 0                        // degrees (for the sprites)
    property real camPitch: 0
    // anchors for the labels (scene positions)
    readonly property alias aCpu: aCpu
    readonly property alias aGpu: aGpu
    readonly property alias aFan: aFan
    readonly property alias aRam: aRam
    readonly property alias aSsd: aSsd
    readonly property alias aBat: aBat
    readonly property var corners: [c0, c1, c2, c3]

    readonly property real lw: TL.W
    readonly property real ld: TL.DP
    readonly property real sh: TL.SH
    readonly property real f0: TL.F
    readonly property real pt: TL.PT
    readonly property real kt: TL.KT
    // the parts that stop changing are fed a frozen clock (nothing to recompute on Home)
    readonly property real tK: Math.min(t, 6.4)
    readonly property real tL: Math.min(t, 9.6)
    // keep: drawn although not seen yet (Qt Quick 3D frees the meshes / textures of parts it did not
    // draw in a frame and uploads them again when they show: a 0.1 s freeze as the laptop flies in)
    property bool keep: false
    readonly property real vis: t >= 2.36 || keep ? 1 : 0
    readonly property var lp: TL.lap(tL)
    readonly property real fly: 1 - TL.eo(TL.seg(tL, 2.35, 3.33))
    readonly property real ex: TL.explode(tL)
    readonly property bool inner: t > 5.2
    readonly property real innB: TL.lerp(.25, 1, TL.sm(TL.seg(t, 5.35, 6.25)))
    readonly property real pw: TL.sm(TL.seg(t, 5.4, 6.4))
    readonly property real heat: .6 + .4 * Math.sin(t * 3.1)
    // the light sprites are computed in Python (intro3d.py: cool_sprites / swirl_sprites) and drawn in two batches
    function lift(k) { return TL.LIFT[k] * ex }

    // ---- a part opened on Home (focus): its group stays lit and lifts out, the rest dims; the part
    // under the pointer (hover) gets the same, lighter. Keys = Home's part names.
    property string focus: ""
    property real focusK: 0
    property string hover: ""
    property real hoverK: 0
    readonly property var lit: ({cpu: ["cool", "chip"], gpu: ["cool", "chip"], fans: ["fan", "cool"], ram: ["ram"], nvme: ["ssd"], battery: ["bat"]})
    function level(p, g, rest) { return lit[p] && lit[p].indexOf(g) >= 0 ? 1 : g === "board" && (p === "ram" || p === "nvme") ? .5 : rest }
    function dimK(g) {
        var k = 1
        if (focus !== "" && focusK > 0) k = 1 - (1 - level(focus, g, .22)) * focusK
        else if (hover !== "" && hoverK > 0) k = 1 - (1 - level(hover, g, .55)) * hoverK
        return k
    }
    function fl(k) { return focus === k ? focusK : 0 }
    readonly property real hingeX: focus === "cpu" ? 1.5 : focus === "gpu" ? -1.5 : 0
    readonly property real chipPulse: .55 + .45 * Math.sin(t * 3.2)
    // the click targets: a box around each part (half sizes in the part's units), moving with it.
    // Intro3D casts the pointer's ray through them (the nearest box hit wins).
    readonly property var hits: inner ? [["cpu", hCpu], ["gpu", hGpu], ["fans", hFan0], ["fans", hFan1], ["ram", hRam], ["nvme", hSsd], ["battery", hBat]] : []
    function hslc(h, k, add) { const c = TL.hsl(h); return Qt.rgba(c[0] * k + (add || 0), c[1] * k + (add || 0), c[2] * k + (add || 0), 1) }

    // ---------------------------------------------------------------- shared meshes and textures
    IntroMesh { id: gBox; spec: '{"kind":"box"}' }
    IntroMesh { id: gCyl; spec: '{"kind":"cyl","sg":24}' }
    IntroMesh { id: gCyl8; spec: '{"kind":"cyl","sg":10}' }
    IntroMesh { id: gSq; spec: '{"kind":"plane","w":1,"d":1}' }
    IntroMesh { id: gFloor; spec: '{"kind":"plane","w":40,"d":40}' }
    IntroMesh { id: gRbox; spec: '{"kind":"slab","w":1,"d":1,"h":1,"r":0.12,"bev":0.08,"sg":4}' }
    IntroMesh { id: gKey; spec: '{"kind":"slab","w":1,"d":1,"h":1,"r":0.07,"bev":0.25,"sg":4}' }
    IntroMesh { id: gAnn; spec: '{"kind":"annulus","r0":0.93,"r1":1,"sg":48}' }
    Texture { id: tGlow; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "glow" } }
    Texture { id: tSoft; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "soft" } }
    Texture { id: tChip; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "chip" } }
    Texture { id: tCover; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "cover" } }
    Texture { id: tCoverM; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "cover" }
        scaleU: -1; tilingModeHorizontal: Texture.Repeat }
    Texture { id: tHub; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "hub" } }
    Texture { id: tHubM; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "hub" }
        scaleU: -1; tilingModeHorizontal: Texture.Repeat }
    Texture { id: tLeg; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "legend" } }
    Mat { id: mChip; map: tChip; spec: .6; shin: 70; bright: sc.innB }
    Mat { id: mFin; col: "#AEB7C2"; metal: 1; spec: .8; shin: 50; bright: sc.innB * sc.dimK("cool"); emi: "#FF5A1A"; emiK: .05 * sc.pw * sc.heat }   // all 72 fins share it

    // ---------------------------------------------------------------- floor grid, rings, shadow (world)
    readonly property real floorA: TL.sm(TL.seg(t, 2.7, 3.6)) * (1 - TL.sm(TL.seg(t, 9.1, 9.6)))
    Model { visible: sc.floorA > 0; geometry: gFloor; y: -.002; pickable: false
            materials: GlowMat { col: "#5AB8FF"; alpha: sc.floorA * .32; map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "grid" } } } }
    Repeater3D {
        model: [[3.28, "#5AB8FF"], [3.42, "#B18CFF"]]
        Model {
            id: ringM
            readonly property real k: TL.seg(sc.tL, modelData[0], modelData[0] + 1.15)
            readonly property real s: TL.lerp(1.6, 15, TL.eo(k))
            visible: k > 0 && k < 1
            geometry: gSq; y: .004; scale: Qt.vector3d(s, 1, s); pickable: false
            materials: GlowMat { col: modelData[1]; alpha: (1 - ringM.k) * .95; map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "ring" } } }
        }
    }
    Model { visible: sc.vis > 0 && opacity > .001; geometry: gSq; y: .001; scale: Qt.vector3d(sc.lw * 1.6, 1, sc.ld * 1.7); pickable: false
            materials: UnlitMat { col: "black"; alpha: (1 - sc.fly) * .95 * (1 - TL.sm(TL.seg(sc.tL, 9.2, 9.7))); map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "shadow" } } } }

    // ---------------------------------------------------------------- the laptop (T, then RY, RZ, RX)
    Node {
        id: lap
        visible: sc.vis > 0
        position: Qt.vector3d(sc.lp.x, sc.lp.y, sc.lp.z)
        eulerRotation.y: sc.lp.ry / TL.D2R
        Node { eulerRotation.z: sc.lp.rz / TL.D2R
        Node { id: lapIn; eulerRotation.x: sc.lp.rx / TL.D2R

            Node { id: c0; position: Qt.vector3d(-sc.lw / 2, sc.sh * .5, -sc.ld / 2) }
            Node { id: c1; position: Qt.vector3d(sc.lw / 2, sc.sh * .5, -sc.ld / 2) }
            Node { id: c2; position: Qt.vector3d(-sc.lw / 2, sc.sh * .5, sc.ld / 2) }
            Node { id: c3; position: Qt.vector3d(sc.lw / 2, sc.sh * .5, sc.ld / 2) }
            Model { visible: sc.t > 9.3; geometry: gSq; y: -.004; scale: Qt.vector3d(sc.lw * 1.5, 1, sc.ld * 1.5); pickable: false
                    materials: GlowMat { col: "#1E6FB8"; alpha: .25 * TL.sm(TL.seg(sc.t, 9.3, 9.95)); map: tSoft } }

            // ================================================================ tray
            Node {
                id: lt
                y: sc.lift("tray")
                Model { geometry: IntroMesh { spec: JSON.stringify({kind: "slab", w: TL.W, d: TL.DP, h: TL.F, r: .16, bev: .012}) }
                        materials: Mat { col: "#1D2128"; spec: .4; shin: 45; metal: .2 } }
                Model { y: sc.f0; geometry: IntroMesh { spec: JSON.stringify({kind: "ringWall", w: TL.W, d: TL.DP, r: .16, t: .05, h: TL.SH - TL.F}) }
                        materials: Mat { col: "#1F242B"; spec: .45; shin: 45; metal: .2 } }
                Model { visible: sc.inner; geometry: gSq; y: sc.f0 + .0005; scale: Qt.vector3d(sc.lw - .1, 1, sc.ld - .1)
                        materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "tray" } }
 spec: .12; bright: sc.innB } }
                Model {            // rear vents on the outer back wall (one mesh)
                    geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: Array.from({length: 28}, function (_, i) {
                        var f = TL.FINS[i < 14 ? 0 : 1]; return [TL.lerp(f[0], f[1], (i % 14 + .5) / 14), TL.F + .045, -TL.DP / 2 - .001, .03, .05, .006] })}) }
                    materials: Mat { col: "#07090B"; spec: .1 } }
                Model {            // side ports
                    geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: [[-1, -.35, 0], [-1, -.1, 1], [-1, .12, 2], [-1, .32, 3], [1, -.3, 0], [1, -.05, 1], [1, .15, 2], [1, .35, 3]].map(function (q) {
                        return [q[0] * (TL.W / 2 + .001), TL.F + .045, q[1], .006, q[2] % 2 ? .03 : .045, q[2] % 2 ? .08 : .12] })}) }
                    materials: Mat { col: "#07090B" } }
                Repeater3D {       // hinges
                    model: [-1, 1]
                    Node {
                        Model { geometry: gBox; position: Qt.vector3d(modelData * 1.56, sc.sh - .02, -sc.ld / 2 + .13); scale: Qt.vector3d(.11, .03, .2)
                                materials: Mat { col: "#5B636F"; metal: .9; spec: .8; shin: 60 } }
                        Model { geometry: gCyl; position: Qt.vector3d(modelData > 0 ? 1.42 : -1.66, sc.kt, -sc.ld / 2 + .03); eulerRotation.z: -90; scale: Qt.vector3d(.04, .24, .04)
                                materials: Mat { col: "#2A3039"; metal: .6; spec: .7; shin: 60 } }
                    }
                }
            }

            // ================================================================ internals (from 5.2 s)
            Node {
                visible: sc.inner
                // ---- speakers
                Node { y: sc.lift("spk")
                    Repeater3D { model: [-1, 1]
                        Node {
                            Model { geometry: gRbox; position: Qt.vector3d(modelData * 1.36, sc.f0, .74); scale: Qt.vector3d(.42, .045, .3)
                                    materials: Mat { col: "#15181D"; spec: .3; bright: sc.innB * sc.dimK("spk") } }
                            Model { geometry: gSq; position: Qt.vector3d(modelData * 1.36, sc.f0 + .0455, .74); scale: Qt.vector3d(.34, 1, .22)
                                    materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "grille" } }
 spec: .1; bright: sc.innB * sc.dimK("spk") } }
                        } } }
                // ---- battery
                Node { id: lb; y: sc.lift("bat") + .16 * sc.fl("battery")
                    Node { id: hBat; readonly property vector3d half: Qt.vector3d(1.13, .08, .26); position: Qt.vector3d(0, sc.f0 + .03, .82) }
                    Repeater3D { model: 4
                        Model { geometry: gRbox; position: Qt.vector3d(-.84 + index * .56 + (index - 1.5) * .09 * sc.fl("battery"), sc.f0 + .04 * sc.fl("battery") * (index % 2), .82); scale: Qt.vector3d(.55, .058, .44)
                                materials: Mat { col: "#0E1013"; spec: .9; shin: 90; metal: .1; bright: sc.innB * sc.dimK("bat") } } }
                    Model { geometry: gSq; position: Qt.vector3d(0, sc.f0 + .0585, .82); scale: Qt.vector3d(1.3, 1, .4)
                            materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "bat" } }
 spec: .35; shin: 50; bright: sc.innB * sc.dimK("bat") } }
                    Model { geometry: gBox; position: Qt.vector3d(0, sc.f0 + .02, .57); scale: Qt.vector3d(.22, .03, .06); materials: Mat { col: "#E7E9EC"; spec: .3; bright: sc.innB * sc.dimK("bat") } }
                    Repeater3D { model: [[-.05, "#C0392B"], [0, "#1A1A1A"], [.05, "#C0392B"]]
                        Model { geometry: gBox; position: Qt.vector3d(modelData[0], sc.f0 + .03, .53); scale: Qt.vector3d(.025, .014, .08); materials: Mat { col: modelData[1]; spec: .4; bright: sc.innB * sc.dimK("bat") } } }
                    Model { geometry: gBox; position: Qt.vector3d(-.84 + .56 * 1.5, sc.f0 + .06, 1.03); scale: Qt.vector3d(1.4, .006, .012)
                            materials: UnlitMat { col: Qt.rgba(.05, .25, .4, 1); emi: Qt.rgba(.23 * 1.2 * sc.pw, .69 * 1.2 * sc.pw, 1.2 * sc.pw, 1) } }
                    Node { id: aBat; position: Qt.vector3d(-.5, sc.f0 + .06, .82) }
                }
                // ---- the board
                Node { id: lbd; y: sc.lift("board")
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "slab", w: TL.BX1 - TL.BX0, d: TL.BZ1 - TL.BZ0, h: TL.PCBT, r: .08}) }
                            position: Qt.vector3d((TL.BX0 + TL.BX1) / 2, TL.PCBY, (TL.BZ0 + TL.BZ1) / 2)
                            materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "pcb" } }
 spec: .55; shin: 70; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "cyls", sg: 24, items: [[TL.BX0 + .06, TL.BZ0 + .06], [TL.BX1 - .06, TL.BZ0 + .06], [TL.BX0 + .06, TL.BZ1 - .06], [TL.BX1 - .06, TL.BZ1 - .06], [-.82, -.1], [.82, -.1], [0, .42]].map(function (q) {
                                return [q[0], TL.PT, q[1], .024, .01, .024] })}) }
                            materials: Mat { col: "#B9C0CA"; metal: 1; spec: .9; shin: 80; bright: sc.innB * sc.dimK("board") } }
                    // CPU and GPU packages
                    Repeater3D { model: [[TL.CPU, .34, .2, .12, "#1F3A2C"], [TL.GPU, .46, .24, .2, "#1C2A22"]]
                        Node {
                            Model { geometry: gBox; position: Qt.vector3d(modelData[0][0], sc.pt + .004, modelData[0][1]); scale: Qt.vector3d(modelData[1], .008, modelData[1])
                                    materials: Mat { col: modelData[4]; spec: .4; bright: sc.innB * sc.dimK("chip") } }
                            Model { geometry: gBox; position: Qt.vector3d(modelData[0][0], sc.pt + .0105, modelData[0][1]); scale: Qt.vector3d(modelData[2], .005, modelData[3])
                                    materials: Mat { col: "#2B3340"; metal: .7; spec: .9; shin: 90; bright: sc.innB * sc.dimK("board")
                                                     emi: index ? "#FFB347" : "#FF7A2A"; emiK: 1.6 * sc.chipPulse * sc.fl(index ? "gpu" : "cpu") } }
                        } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: [[-.21, 0], [.21, 0], [0, -.21], [0, .21], [-.21, -.14], [.21, -.14], [-.21, .14], [.21, .14]].map(function (q) {
                                return [TL.GPU[0] + q[0] + (q[0] !== 0 ? Math.sign(q[0]) * .02 : 0), TL.PT + .006, TL.GPU[1] + q[1], .085, .012, .065] })}) }
                            materials: mChip }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: Array.from({length: 13}, function (_, i) {
                                return i < 6 ? [-.66 + i * .068, TL.PT + .018, -.16, .058, .036, .058] : [.08 + (i - 6) * .068, TL.PT + .018, -.12, .058, .036, .058] })}) }
                            materials: Mat { col: "#3A3F47"; metal: .6; spec: .5; shin: 40; bright: sc.innB * sc.dimK("board") } }
                    readonly property var capPos: Array.from({length: 26}, function (_, i) {
                        return i < 16 ? [-.68 + (i % 8) * .06, -.06 - Math.floor(i / 8) * .05] : [.66 + ((i - 16) % 5) * .055, -.2 - Math.floor((i - 16) / 5) * .055] })
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "cyls", items: lbd.capPos.map(function (q) { return [q[0], TL.PT, q[1], .02, .03, .02] })}) }
                            materials: Mat { col: "#2A2E35"; spec: .6; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "cyls", items: lbd.capPos.map(function (q) { return [q[0], TL.PT + .0301, q[1], .017, .001, .017] })}) }
                            materials: Mat { col: "#C8CDD4"; metal: 1; spec: .9; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: [[0, -.02, .16, .16, .012], [-.95, -.05, .12, .1, .01], [.98, .0, .1, .1, .01], [.18, .16, .08, .08, .008], [-1.3, .25, .14, .1, .01], [1.32, .3, .12, .08, .01], [-.08, -.86, .12, .08, .01], [.12, -.86, .1, .08, .01], [1.2, .08, .08, .06, .008]].map(function (q) {
                                return [q[0], TL.PT + q[4] / 2, q[1], q[2], q[4], q[3]] })}) }
                            materials: mChip }
                    Model { geometry: gCyl; position: Qt.vector3d(.98, sc.pt, -.22); scale: Qt.vector3d(.07, .012, .07); materials: Mat { col: "#C4CAD3"; metal: 1; spec: 1; shin: 90; bright: sc.innB * sc.dimK("board") } }
                    // RAM: slot + two stacked SO-DIMMs
                    Model { geometry: gBox; position: Qt.vector3d(-.48, sc.pt + .02, .19); scale: Qt.vector3d(.74, .04, .06); materials: Mat { col: "#0F1114"; spec: .3; bright: sc.innB * sc.dimK("ram") } }
                    Repeater3D { model: 2
                        Node { readonly property real k: sc.fl("ram")
                               readonly property real tilt: TL.sm(TL.seg(k, 0, .55))         // first it tilts up (the latch lets go)
                               readonly property real pull: TL.sm(TL.seg(k, .45, 1))         // then it slides out
                               position: Qt.vector3d(-.48 + (index - .5) * .12 * pull, sc.pt + .028 + index * .026 + .11 * tilt + (.12 + index * .1) * pull, .33 + .1 * tilt + .18 * pull)
                               eulerRotation.x: -.06 / TL.D2R - 30 * tilt
                            Model { geometry: gBox; scale: Qt.vector3d(.7, .006, .27); materials: Mat { col: "#0E4A30"; spec: .6; shin: 60; bright: sc.innB * sc.dimK("ram") } }
                            Model { geometry: gBox; position: Qt.vector3d(0, .0005, -.125); scale: Qt.vector3d(.68, .0065, .022); materials: Mat { col: "#D7B25A"; metal: 1; spec: 1; shin: 90; bright: sc.innB * sc.dimK("ram") } }
                            Repeater3D { model: 4; Model { geometry: gBox; position: Qt.vector3d(-.24 + index * .16, .006, .02); scale: Qt.vector3d(.11, .007, .13); materials: mChip } }
                            Model { geometry: gBox; position: Qt.vector3d(.27, .004, .08); scale: Qt.vector3d(.07, .004, .05); materials: Mat { col: "#E1E4E8"; spec: .2; bright: sc.innB * sc.dimK("ram") } }
                        } }
                    Node { id: aRam; position: Qt.vector3d(-.48, sc.pt + .06 + .25 * sc.fl("ram"), .33) }
                    Node { id: hRam; readonly property vector3d half: Qt.vector3d(.4, .07 + .15 * sc.fl("ram"), .2); position: Qt.vector3d(-.48, sc.pt + .05 + .15 * sc.fl("ram"), .3) }
                    // M.2 NVMe SSD
                    Model { geometry: gBox; position: Qt.vector3d(.17, sc.pt + .012, .32); scale: Qt.vector3d(.05, .024, .2); materials: Mat { col: "#0F1114"; bright: sc.innB * sc.dimK("ssd") } }
                    Node { readonly property real k: sc.fl("nvme")
                           readonly property real up: TL.sm(TL.seg(k, 0, .5))
                           readonly property real out: TL.sm(TL.seg(k, .4, 1))
                           position: Qt.vector3d(.52 + .2 * out, sc.pt + .012 + .06 * up + .14 * out, .32)
                           eulerRotation.z: 22 * up * (1 - .6 * out)
                        Model { geometry: gBox; scale: Qt.vector3d(.66, .006, .19); materials: Mat { col: "#101418"; spec: .6; bright: sc.innB * sc.dimK("ssd") } }
                        Model { geometry: gBox; position: Qt.vector3d(.02, .009, 0); scale: Qt.vector3d(.56, .012, .15)
                                materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "ssd" } }
 spec: .5; shin: 60; bright: sc.innB * sc.dimK("ssd") } }
                        Model { geometry: gCyl; position: Qt.vector3d(.34, 0, 0); scale: Qt.vector3d(.022, .014, .022); materials: Mat { col: "#B9C0CA"; metal: 1; spec: .9; bright: sc.innB * sc.dimK("ssd") } }
                    }
                    Node { id: aSsd; position: Qt.vector3d(.52, sc.pt + .03 + .18 * sc.fl("nvme"), .32) }
                    Node { id: hSsd; readonly property vector3d half: Qt.vector3d(.42, .05, .13); position: Qt.vector3d(.47, sc.pt + .02 + .18 * sc.fl("nvme"), .32) }
                    // Wi-Fi card and its antenna cables
                    Model { geometry: gBox; position: Qt.vector3d(1.08, sc.pt + .006, .3); scale: Qt.vector3d(.22, .01, .3); materials: Mat { col: "#123B28"; spec: .5; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: gBox; position: Qt.vector3d(1.08, sc.pt + .016, .3); scale: Qt.vector3d(.18, .014, .22); materials: Mat { col: "#AEB6C1"; metal: 1; spec: .9; shin: 70; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: IntroMesh { spec: '{"kind":"antenna","i":0}' }
                 materials: Mat { col: "#111215"; spec: .5; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: IntroMesh { spec: '{"kind":"antenna","i":1}' }
                 materials: Mat { col: "#C9CDD3"; spec: .5; bright: sc.innB * sc.dimK("board") } }
                    // ribbons, connectors, LEDs
                    Model { geometry: gBox; position: Qt.vector3d(-.05, sc.pt + .002, .15); scale: Qt.vector3d(.36, .003, .07); materials: Mat { col: "#C77A1E"; spec: .6; shin: 60; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: gBox; position: Qt.vector3d(0, sc.pt + .003, -.95); scale: Qt.vector3d(.3, .004, .16); materials: Mat { col: "#15171B"; spec: .4; bright: sc.innB * sc.dimK("board") } }
                    Model { geometry: gBox; position: Qt.vector3d(0, sc.pt + .006, -.87); scale: Qt.vector3d(.2, .008, .04); materials: Mat { col: "#AEB6C1"; metal: 1; spec: .9; bright: sc.innB * sc.dimK("board") } }
                    Repeater3D { model: [[-1.47, .05], [-1.47, .3], [1.47, .12], [1.47, .38]]
                        Model { geometry: gRbox; position: Qt.vector3d(modelData[0], sc.pt, modelData[1]); scale: Qt.vector3d(.09, .032, .13); materials: Mat { col: "#C8CED6"; metal: 1; spec: 1; shin: 80; bright: sc.innB * sc.dimK("board") } } }
                    Repeater3D { model: [[.2, .42, "#2DD4A0"], [.26, .42, "#3AB0FF"]]
                        Model { id: ledM
                                readonly property real on: TL.sm(TL.seg(sc.t, 5.5 + index * .12, 5.6 + index * .12)) * (.7 + .3 * Math.sin(sc.t * 6 + index))
                                readonly property color c: modelData[2]
                                geometry: gBox; position: Qt.vector3d(modelData[0], sc.pt + .004, modelData[1]); scale: Qt.vector3d(.03, .008, .018)
                                materials: UnlitMat { col: Qt.rgba(ledM.c.r * .3, ledM.c.g * .3, ledM.c.b * .3, 1); emi: Qt.rgba(ledM.c.r * 1.6 * ledM.on, ledM.c.g * 1.6 * ledM.on, ledM.c.b * 1.6 * ledM.on, 1) } } }
                }
                // ---- cooling: plates, brackets, heat pipes, fins, heat
                // CPU / GPU opened: the cooling module lifts off that chip first - it turns on a hinge at the
                // far end (the GPU side for the CPU, the CPU side for the GPU), like a cooler taken off a board
                Node { id: lcHinge; y: sc.lift("cool") + .12 * Math.max(sc.fl("cpu"), sc.fl("gpu"))
                    x: sc.hingeX; eulerRotation.z: -16 * sc.fl("cpu") + 16 * sc.fl("gpu")
                Node { id: lc; x: -sc.hingeX
                    Repeater3D { model: [[TL.CPU, .3, 0], [TL.GPU, .34, 1]]
                        Node {
                            id: plateN
                            readonly property var c: modelData[0]
                            readonly property real s: modelData[1]
                            readonly property real hk: modelData[2] ? sc.gpuHeat : sc.cpuHeat
                            Model { geometry: gBox; position: Qt.vector3d(parent.c[0], TL.yPlate + TL.PH / 2, parent.c[1]); scale: Qt.vector3d(parent.s, TL.PH, parent.s)
                                    materials: Mat { col: "#C27A45"; metal: 1; spec: .9; shin: 70; bright: sc.innB * sc.dimK("cool"); emi: "#FF7A2A"; emiK: .18 * sc.pw * sc.heat * plateN.hk } }
                            Repeater3D { model: [[-1, -1], [1, -1], [-1, 1], [1, 1]]
                                Node {
                                    readonly property var cc: plateN.c
                                    readonly property real px: cc[0] + modelData[0] * plateN.s * .72
                                    readonly property real pz: cc[1] + modelData[1] * plateN.s * .72
                                    Model { geometry: gBox; position: Qt.vector3d((parent.cc[0] + parent.px) / 2, TL.yPlate + TL.PH + .003, (parent.cc[1] + parent.pz) / 2)
                                            eulerRotation.y: Math.atan2(-(parent.pz - parent.cc[1]), parent.px - parent.cc[0]) / TL.D2R
                                            scale: Qt.vector3d(Math.hypot(parent.px - parent.cc[0], parent.pz - parent.cc[1]), .004, .05)
                                            materials: Mat { col: "#9AA2AE"; metal: 1; spec: .8; shin: 60; bright: sc.innB * sc.dimK("cool") } }
                                    Model { geometry: gCyl; position: Qt.vector3d(parent.px, TL.yPlate + TL.PH - .01, parent.pz); scale: Qt.vector3d(.03, .026, .03)
                                            materials: Mat { col: "#C9CFD7"; metal: 1; spec: 1; shin: 90; bright: sc.innB * sc.dimK("cool") } }
                                    Model { geometry: gCyl8; position: Qt.vector3d(parent.px, TL.yPlate, parent.pz); scale: Qt.vector3d(.022, .02, .022)
                                            materials: Mat { col: "#5D6672"; metal: 1; spec: .6; bright: sc.innB * sc.dimK("cool") } }
                                } }
                        } }
                    Repeater3D { model: 5
                        Model { id: pipeM; geometry: IntroMesh { spec: JSON.stringify({kind: "pipe", i: index}) }
                                readonly property real hk: index === 0 || index === 1 ? sc.cpuHeat : index === 4 ? (sc.cpuHeat + sc.gpuHeat) / 2 : sc.gpuHeat
                                materials: CustomMaterial {
                                    property color col: Qt.rgba(.788 * sc.innB, .51 * sc.innB, .29 * sc.innB, 1)
                                    property real bright: 1
                                    property color emi: Qt.rgba(1 * .06 * sc.pw, .416 * .06 * sc.pw, .1 * .06 * sc.pw, 1)
                                    property vector4d wave: Qt.vector4d(sc.pw > 0 ? 1 : 0, sc.t * 1.25 + index * .21, 2.2, 1.3 * sc.pw * pipeM.hk)
                                    property color waveCol: Qt.rgba(1, .42, .12, 1)
                                    shadingMode: CustomMaterial.Shaded
                                    cullMode: Material.NoCulling
                                    fragmentShader: "shaders/pipe.frag"
                                } } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: Array.from({length: 72}, function (_, i) {
                                var f = TL.FINS[i < 36 ? 0 : 1]; return [TL.lerp(f[0], f[1], (i % 36 + .5) / 36), TL.FY0 + TL.FH / 2, TL.FZ, .006, TL.FH, TL.FD] })}) }
                            materials: mFin }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: TL.FINS.map(function (f) { return [(f[0] + f[1]) / 2, TL.FY0 + TL.FH + .002, TL.FZ, f[1] - f[0], .004, TL.FD] })}) }
                            materials: Mat { col: "#8E97A3"; metal: 1; spec: .7; bright: sc.innB * sc.dimK("cool") } }
                    Node { id: aCpu; position: Qt.vector3d(TL.CPU[0], TL.yPlate + TL.PH, TL.CPU[1]) }
                    Node { id: hCpu; readonly property vector3d half: Qt.vector3d(.24, .1, .24); position: Qt.vector3d(TL.CPU[0], TL.yPlate, TL.CPU[1]) }
                    Node { id: hGpu; readonly property vector3d half: Qt.vector3d(.27, .1, .27); position: Qt.vector3d(TL.GPU[0], TL.yPlate, TL.GPU[1]) }
                    Node { id: aGpu; position: Qt.vector3d(TL.GPU[0], TL.yPlate + TL.PH, TL.GPU[1]) }
                    // die heat glow, heat along the pipes, warm air out of the fins
                    // die heat glow, heat travelling along the pipes, warm air out of the fins: one batch
                    Model {
                        visible: sc.pw > 0
                        pickable: false; castsShadows: false; receivesShadows: false
                        geometry: SpriteBatch { sprites: [0, sc.t, sc.pw, sc.cpuHeat, sc.gpuHeat, sc.heat, sc.camYaw, sc.camPitch] }
                        materials: BatchMat { map: tGlow }
                    }
                }
                }
                // ---- the fans: volute, cover with the intake (lifts higher when exploded), impeller with motion blur
                Node { id: lf; y: sc.lift("fan") + .06 * sc.fl("fans")
                    Node { id: hFan0; readonly property vector3d half: Qt.vector3d(TL.FR * 1.05, .12, TL.FR * 1.05); position: Qt.vector3d(TL.FANS[0][0], sc.f0 + .06, TL.FANS[0][1]) }
                    Node { id: hFan1; readonly property vector3d half: Qt.vector3d(TL.FR * 1.05, .12, TL.FR * 1.05); position: Qt.vector3d(TL.FANS[1][0], sc.f0 + .06, TL.FANS[1][1]) }
                    readonly property real om: sc.fanRateK * Math.PI * 2 * TL.KF
                    readonly property real span: om / 30 * .32
                    readonly property int ns: span < .03 ? 1 : 5
                    Node { id: aFan; position: Qt.vector3d(TL.FANS[0][0], sc.f0 + .08, TL.FANS[0][1]) }
                    Model {                                   // the intake swirl of both fans: one batch
                        visible: sc.pw > 0
                        pickable: false; castsShadows: false; receivesShadows: false
                        geometry: SpriteBatch { sprites: [1, sc.t, sc.pw, sc.cpuHeat, sc.gpuHeat, sc.heat, sc.camYaw, sc.camPitch] }
                        materials: BatchMat { map: tGlow }
                    }
                    Repeater3D {
                        model: 2
                        Node {
                            id: fanN
                            readonly property real dir: index ? 1 : -1
                            readonly property real ang: sc.fanAngle * dir + index * 1.7
                            Node {
                                position: Qt.vector3d(TL.FANS[index][0], sc.pt + .001, TL.FANS[index][1])
                                scale: Qt.vector3d(fanN.dir, 1, 1)
                                Model { geometry: IntroMesh { spec: '{"kind":"fanFloor"}' }
                 materials: Mat { col: "#1B1F26"; spec: .25; bright: sc.innB * sc.dimK("fan") } }
                                Model { geometry: IntroMesh { spec: '{"kind":"fanWall"}' }
                 materials: Mat { col: "#16191E"; spec: .45; shin: 40; bright: sc.innB * sc.dimK("fan") } }
                                Model { geometry: gCyl; scale: Qt.vector3d(TL.FR * .98, .004, TL.FR * .98); materials: Mat { col: "#1A1E24"; spec: .5; bright: sc.innB * sc.dimK("fan") } }
                                Model { geometry: gCyl; y: .008; scale: Qt.vector3d(TL.FR * .34, .05, TL.FR * .34); materials: Mat { col: "#1A1E24"; spec: .3; shin: 40; bright: sc.innB * sc.dimK("fan") } }
                                Node { y: .062 + sc.ex * .26 + .3 * sc.fl("fans")
                                    Model { geometry: IntroMesh { spec: '{"kind":"fanCover"}' }
                                            materials: Mat { map: fanN.dir < 0 ? tCoverM : tCover; spec: .5; shin: 50; bright: sc.innB * sc.dimK("fan") } }
                                    Model { geometry: gAnn; y: .0005; scale: Qt.vector3d(TL.FR * .745, 1, TL.FR * .745); materials: Mat { col: "#3A424E"; metal: .8; spec: .9; shin: 70; bright: sc.innB * sc.dimK("fan") } }
                                }
                                Repeater3D {
                                    model: 5                       // made once; the speed only shows / hides copies
                                    Node {
                                        id: copyN
                                        visible: index < lf.ns
                                        readonly property bool bl: lf.ns > 1
                                        readonly property real al: bl ? Math.min(1, 1.9 / lf.ns) : 1
                                        readonly property real a: fanN.ang - fanN.dir * lf.span * (index / Math.max(1, lf.ns - 1))
                                        Node { scale: Qt.vector3d(TL.FR, 1, TL.FR); eulerRotation.y: parent.a / TL.D2R
                                            Model { geometry: IntroMesh { spec: '{"kind":"impeller"}' }
                 materials: Mat { col: "#6A7482"; metal: .35; spec: .8; shin: 50; bright: sc.innB * sc.dimK("fan"); alpha: copyN.al } }
                                            Model { geometry: gAnn; y: .056; materials: Mat { col: "#4A5361"; spec: .6; shin: 50; bright: sc.innB * sc.dimK("fan"); alpha: copyN.al } }
                                        }
                                        Model { geometry: gSq; y: .0585; eulerRotation.y: parent.a / TL.D2R; scale: Qt.vector3d(TL.FR * .68, 1, TL.FR * .68)
                                                materials: Mat { map: fanN.dir < 0 ? tHubM : tHub; spec: .5; shin: 60; bright: sc.innB * sc.dimK("fan"); alpha: copyN.bl ? copyN.al * .9 : .999 } }
                                    }
                                }
                            }
                            readonly property int idx: index
                        }
                    }
                }
            }
            // ---- the scan sweep (top-down reveal)
            Node {
                id: scanN
                readonly property real sk: TL.seg(sc.tK, 5.35, 6.35)
                readonly property real z: TL.lerp(-sc.ld / 2, sc.ld / 2, TL.eio(sk))
                visible: sk > 0 && sk < 1
                Model { geometry: gSq; position: Qt.vector3d(0, sc.sh + .02, parent.z); scale: Qt.vector3d(sc.lw * 1.04, 1, .03)
                        materials: GlowMat { col: "#BFE6FF"; alpha: Math.sin(scanN.sk * Math.PI) } }
                Model { geometry: gSq; position: Qt.vector3d(0, sc.sh + .018, parent.z); scale: Qt.vector3d(sc.lw * 1.1, 1, .45)
                        materials: GlowMat { col: "#3AB0FF"; alpha: .55 * Math.sin(scanN.sk * Math.PI); map: tSoft } }
            }

            // ================================================================ deck, keys, lid
            readonly property real deckA: 1 - TL.sm(TL.seg(sc.tK, 5.25, 5.95))
            Model { visible: parent.deckA > 0; y: sc.sh
                    geometry: IntroMesh { spec: JSON.stringify({kind: "slab", w: TL.W - .02, d: TL.DP - .02, h: TL.DK, r: .15, bev: .012}) }
                    materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "deck"; brand: sc.brand } }
 spec: .3; shin: 40; alpha: lapIn.deckA } }
            readonly property real ledOn: TL.sm(TL.seg(sc.tK, 3.6, 3.7)) * deckA
            Model { visible: parent.ledOn > 0; geometry: gBox; position: Qt.vector3d(sc.lw / 2 - .28, sc.kt + .004, -sc.ld / 2 + .16); scale: Qt.vector3d(.05, .012, .02)
                    materials: UnlitMat { col: "#2DD4A0"; alpha: lapIn.ledOn } }
            Billboard { visible: lapIn.ledOn > 0; geom: gSq; yaw: sc.camYaw; pitch: sc.camPitch; pos: Qt.vector3d(sc.lw / 2 - .28, sc.kt + .02, -sc.ld / 2 + .16); size: .18
                     mat: GlowMat { col: "#2DD4A0"; alpha: .8 * lapIn.ledOn; map: tGlow } }
            readonly property real rgbOn: TL.sm(TL.seg(sc.tK, 4.0, 4.4))
            Node {
                visible: sc.tK < 6.35
                Repeater3D {
                    model: introData.keys
                    Node {
                        id: keyN
                        readonly property var k: modelData
                        readonly property real t0: TL.keyT0(k, index, false)
                        readonly property real f: TL.eio(TL.seg(sc.tK, t0, t0 + .9))
                        readonly property var c: TL.hsl(sc.tK * .35 - k.x * .12)
                        readonly property real glow: lapIn.rgbOn * (.55 + .45 * Math.sin(sc.tK * 2 - k.x * 1.5))
                        readonly property real a: 1 - TL.sm(TL.seg(f, .55, 1))
                        visible: f < 1
                        position: Qt.vector3d(k.x + k.vx * f * f, sc.kt + .004 + k.vy * f * f, k.z + k.vz * f * f)
                        Node { eulerRotation.x: keyN.k.rx * keyN.f / TL.D2R
                        Node { eulerRotation.y: keyN.k.ry * keyN.f / TL.D2R
                        Node { eulerRotation.z: keyN.k.rz * keyN.f / TL.D2R
                            Model {
                                id: keyM
                                readonly property var kk: keyN
                                geometry: gKey; scale: Qt.vector3d(kk.k.w, .034, kk.k.d)
                                materials: CustomMaterial {
                                    property color col: "#15191E"
                                    property real alpha: keyN.a
                                    property color emi: Qt.rgba(keyN.c[0] * keyN.glow * .55, keyN.c[1] * keyN.glow * .55, keyN.c[2] * keyN.glow * .55, 1)
                                    property vector4d uvr: Qt.vector4d(keyN.k.uvr[0], keyN.k.uvr[1], keyN.k.uvr[2], keyN.k.uvr[3])
                                    property TextureInput leg: TextureInput { texture: tLeg }
                                    shadingMode: CustomMaterial.Shaded
                                    cullMode: Material.NoCulling
                                    sourceBlend: keyN.f > 0 ? CustomMaterial.SrcAlpha : CustomMaterial.NoBlend
                                    destinationBlend: keyN.f > 0 ? CustomMaterial.OneMinusSrcAlpha : CustomMaterial.NoBlend
                                    fragmentShader: "shaders/key.frag"
                                }
                            }
                        } } }
                        Model { visible: parent.glow > 0 && parent.f < .05; geometry: gSq; y: -.002; scale: Qt.vector3d(parent.k.w * 1.5, 1, parent.k.d * 1.9)
                                materials: GlowMat { col: Qt.rgba(keyN.c[0], keyN.c[1], keyN.c[2], 1); alpha: .5 * keyN.glow * lapIn.deckA; map: tSoft } }
                    }
                }
                Node {                                     // the touchpad flies off too
                    id: padN
                    readonly property var k: introData.pad
                    readonly property real f: TL.eio(TL.seg(sc.tK, 5.3, 6.2))
                    visible: f < 1
                    position: Qt.vector3d(k.x, sc.kt + .004 + 5 * f * f, k.z - 1.5 * f * f)
                    Node { eulerRotation.x: 2.2 * padN.f / TL.D2R
                    Node { eulerRotation.y: .4 * padN.f / TL.D2R
                    Node { eulerRotation.z: -.8 * padN.f / TL.D2R
                        Model { geometry: IntroMesh { spec: JSON.stringify({kind: "slab", w: 1.02, d: .62, h: .012, r: .06}) }
                                materials: Mat { col: "#1A1E24"; spec: .5; shin: 50; alpha: 1 - TL.sm(TL.seg(padN.f, .55, 1)) } }
                    } } }
                }
            }
            readonly property real spill: TL.sm(TL.seg(sc.tK, 4.05, 4.5)) * (1 - TL.sm(TL.seg(sc.tK, 5.1, 5.4)))
            Model { visible: parent.spill > 0; geometry: gSq; position: Qt.vector3d(0, sc.kt + .04, -sc.ld * .18); scale: Qt.vector3d(sc.lw * 1.1, 1, sc.ld * .9)
                    materials: GlowMat { col: "#3AB0FF"; alpha: .3 * lapIn.spill; map: tSoft } }

            // the lid: hinged at the back edge of the deck
            readonly property real lidA: 1 - TL.sm(TL.seg(sc.tL, 8.9, 9.5))
            readonly property real la: TL.lidAng(sc.tL)
            Node {
                visible: lapIn.lidA > 0
                position: Qt.vector3d(0, sc.kt, -sc.ld / 2)
                eulerRotation.x: -lapIn.la / TL.D2R
                Node { z: sc.ld / 2
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "slab", w: TL.W, d: TL.DP, h: TL.LT, r: .16, bev: .018}) }
                            materials: CustomMaterial {
                                property real alpha: lapIn.lidA
                                property real sweep: sc.tL > 2.95 && sc.tL < 3.95 ? TL.lerp(-3.2, 3.2, TL.eio(TL.seg(sc.tL, 2.95, 3.9))) : -99
                                property TextureInput tex: TextureInput { texture: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "lid"; brand: sc.brand } } }
                                shadingMode: CustomMaterial.Shaded
                                cullMode: Material.NoCulling
                                sourceBlend: lapIn.lidA < 1 ? CustomMaterial.SrcAlpha : CustomMaterial.NoBlend
                                destinationBlend: lapIn.lidA < 1 ? CustomMaterial.OneMinusSrcAlpha : CustomMaterial.NoBlend
                                fragmentShader: "shaders/lid.frag"
                            } }
                    Model { geometry: IntroMesh { spec: JSON.stringify({kind: "plane", w: TL.W - .06, d: TL.DP - .06}) }
                    y: -.002
                            materials: Mat { col: "#07090C"; spec: .6; shin: 80; alpha: lapIn.lidA } }
                    Node {
                        id: scrN
                        readonly property real on: TL.seg(sc.tL, 3.95, 4.55)
                        readonly property bool boot: sc.tL < 4.55
                        readonly property real flash: Math.max(0, 1 - Math.abs(sc.tL - 4.05) / .18)
                        readonly property real dim: TL.lerp(1, .4, TL.sm(TL.seg(sc.tL, 5.2, 5.8)))
                        visible: sc.tL > 3.95
                        Model { geometry: IntroMesh { spec: JSON.stringify({kind: "plane", w: TL.W * .93, d: TL.DP * .86}) }
                                position: Qt.vector3d(0, -.004, .035); eulerRotation.z: 180
                                materials: UnlitMat { map: scrN.boot ? tBoot : tScreen; alpha: lapIn.lidA
                                                      bright: ((scrN.boot ? TL.sm(scrN.on * 3) : 1) * scrN.dim + scrN.flash * 1.4) * 1.35 } }
                    }
                }
            }
            // the screen's light on the keyboard (a sprite at the lid: computed in this frame)
            Billboard {
                id: lidGlow
                readonly property real on: TL.seg(sc.tL, 3.95, 4.55)
                readonly property real dim: TL.lerp(1, .4, TL.sm(TL.seg(sc.tL, 5.2, 5.8)))
                readonly property real yy: -.25 * Math.cos(lapIn.la) + (.05 + sc.ld / 2) * Math.sin(lapIn.la)
                readonly property real zz: .25 * Math.sin(lapIn.la) + (.05 + sc.ld / 2) * Math.cos(lapIn.la)
                visible: sc.tL > 3.95 && lapIn.lidA > 0
                geom: gSq; yaw: sc.camYaw; pitch: sc.camPitch; size: 3.3
                pos: Qt.vector3d(0, sc.kt + yy, -sc.ld / 2 + zz)
                mat: GlowMat { col: "#3AB0FF"; alpha: .2 * TL.sm(lidGlow.on * 2) * lidGlow.dim * (1 - TL.sm(TL.seg(sc.tL, 5.2, 5.6))) * lapIn.lidA; map: tSoft }
            }
        } }
    }
    Texture { id: tBoot; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "boot" } }
    Texture { id: tScreen; generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "screen" } }
}
