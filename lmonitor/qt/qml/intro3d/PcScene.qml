import QtQuick
import QtQuick3D
import LmonitorIntro 1.0
import "Timeline.mjs" as TL
import "PcTimeline.mjs" as PT

// The desktop PC of the 3D intro and of Home: a port of the "DESKTOP PC SCENE" of
// docs/intro3d/Lmonitor-intro-3D-PC.html. Everything is a binding to the clock t (seconds); sizes
// are the prototype's (1 = 100 mm; the node is scaled by 100). Same interface as LaptopScene.qml
// (anchors, corners, click boxes, focus / hover) so Intro3D.qml drives both the same way.
// Live data comes in as cpuHeat / gpuHeat (0.2 .. 1 from the temperatures) and fanAngle /
// fanRateK (the fans' turn and speed). The RGB colours are decorative (no RGB hardware is read).
Node {
    id: sc
    scale: Qt.vector3d(100, 100, 100)
    property real t: 0
    property string brand: "MSI"
    property real cpuHeat: 1
    property real gpuHeat: 1
    property real fanAngle: PT.fanAng(t)           // radians
    property real fanRateK: PT.pcRate(t)           // 0..1
    property real camYaw: 0
    property real camPitch: 0
    property bool keep: false
    property bool low: false                       // "low" quality: no particles, fewer blur copies
    readonly property alias aCpu: aCpu
    readonly property alias aGpu: aGpu
    readonly property alias aFan: aFan
    readonly property alias aRam: aRam
    readonly property alias aSsd: aSsd
    readonly property Node aBat: null
    readonly property alias aPsu: hPsu
    readonly property var corners: [k0, k1, k2, k3, k4, k5, k6, k7]

    // ---- the clock and what follows from it
    readonly property real tL: Math.min(t, 9.6)
    readonly property real vis: t >= 2.36 || keep ? 1 : 0
    readonly property real floorA: TL.sm(TL.seg(t, 2.7, 3.6)) * (1 - TL.sm(TL.seg(t, 9.1, 9.6)))
    readonly property var cx: PT.caseXf(tL)
    readonly property real fly: 1 - TL.eo(TL.seg(tL, 2.35, 3.33))
    readonly property real pw: TL.sm(TL.seg(t, 3.6, 4.4))
    readonly property real innB: TL.lerp(.32, 1, TL.sm(TL.seg(t, 3.6, 4.8)))
    readonly property real hue: t * .18
    readonly property real rgbA: TL.sm(TL.seg(t, 3.7, 4.3))
    readonly property real ang: fanAngle
    readonly property real span: fanRateK * Math.PI * 2 * PT.KF / 30 * .32
    readonly property real xp: PT.XP(tL)
    readonly property real doorA: PT.doorAng(tL)
    readonly property real glassA: 1 - TL.sm(TL.seg(tL, 5.75, 6.25))
    readonly property real pl: TL.sm(TL.seg(t, 3.55, 3.75))
    function rgb(h, k) { var c = TL.hsl(h); var m = rgbA * (k === undefined ? 1 : k); return Qt.rgba(c[0] * m, c[1] * m, c[2] * m, 1) }
    function sc3(c, k) { return Qt.rgba(c.r * k, c.g * k, c.b * k, 1) }

    // ---- a part opened on Home (focus) / under the pointer (hover): its group lit and moved out
    // (the same moves as the exploded view), the rest dims. Keys = Home's part names.
    property string focus: ""
    property real focusK: 0
    property string hover: ""
    property real hoverK: 0
    readonly property var lit: ({cpu: ["cool"], gpu: ["gpu"], ram: ["ram"], nvme: ["m2"], fans: ["fans", "cool"], psu: ["psu"]})
    function level(p, g, rest) { return lit[p] && lit[p].indexOf(g) >= 0 ? 1 : g === "board" && (p === "ram" || p === "nvme") ? .55 : rest }
    function dimK(g) {
        if (focus !== "" && focusK > 0) return 1 - (1 - level(focus, g, .25)) * focusK
        if (hover !== "" && hoverK > 0) return 1 - (1 - level(hover, g, .6)) * hoverK
        return 1
    }
    function fl(k) { return focus === k ? focusK : 0 }
    function out(k) { return Math.max(xp, fl(k)) }
    readonly property real coolX: out("cpu")
    readonly property real gx: Math.max(PT.XP(tL, .05), fl("gpu"))
    readonly property real m2X: out("nvme")
    readonly property real fanX: out("fans")
    readonly property var hits: vis > 0 ? [["cpu", hCpu], ["gpu", hGpu], ["ram", hRam], ["nvme", hM2], ["fans", hFans], ["fans", hRear], ["psu", hPsu]] : []

    // ---------------------------------------------------------------- pieces
    // a box between [x0, x1] x [y0, y1] x [z0, z1] (the prototype's BX), on the built-in unit cube
    component Bx: Model {
        property var xs: [0, 0]
        property var ys: [0, 0]
        property var zs: [0, 0]
        source: "#Cube"; pickable: false; castsShadows: false; receivesShadows: false
        position: Qt.vector3d((xs[0] + xs[1]) / 2, (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2)
        scale: Qt.vector3d((xs[1] - xs[0]) / 100, (ys[1] - ys[0]) / 100, (zs[1] - zs[0]) / 100)
    }
    // a cylinder along +x from x0 (the prototype's CX)
    component Cx: Model {
        property real x0: 0
        property real len: 1
        property real py: 0
        property real pz: 0
        property real r: .1
        source: "#Cylinder"; pickable: false; castsShadows: false; receivesShadows: false
        position: Qt.vector3d(x0 + len / 2, py, pz)
        eulerRotation.z: -90
        scale: Qt.vector3d(r / 50, len / 100, r / 50)
    }
    // flat pictures: facing +x at x (DX), facing up at y (DY), facing +z at z (DZ)
    component Dx: Model {
        property real at: 0
        property var ys: [0, 0]
        property var zs: [0, 0]
        pickable: false; castsShadows: false; receivesShadows: false
        position: Qt.vector3d(at, (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2)
        scale: Qt.vector3d(1, ys[1] - ys[0], zs[1] - zs[0])
    }
    component Dy: Model {
        property real at: 0
        property var xs: [0, 0]
        property var zs: [0, 0]
        pickable: false; castsShadows: false; receivesShadows: false
        position: Qt.vector3d((xs[0] + xs[1]) / 2, at, (zs[0] + zs[1]) / 2)
        scale: Qt.vector3d(xs[1] - xs[0], 1, zs[1] - zs[0])
    }
    component Dz: Model {
        property real at: 0
        property var xs: [0, 0]
        property var ys: [0, 0]
        pickable: false; castsShadows: false; receivesShadows: false
        position: Qt.vector3d((xs[0] + xs[1]) / 2, (ys[0] + ys[1]) / 2, at)
        scale: Qt.vector3d(xs[1] - xs[0], ys[1] - ys[0], 1)
    }
    component Tx: Texture { generateMipmaps: true; mipFilter: Texture.Linear }

    IntroMesh { id: gQx; spec: '{"kind":"qx"}' }
    IntroMesh { id: gQz; spec: '{"kind":"qz"}' }
    IntroMesh { id: gSq; spec: '{"kind":"plane","w":1,"d":1}' }
    IntroMesh { id: gFloor; spec: '{"kind":"plane","w":40,"d":40}' }
    IntroMesh { id: gRb; spec: '{"kind":"slab","w":1,"d":1,"h":1,"r":0.1,"bev":0.06,"sg":5}' }
    IntroMesh { id: gAnn; spec: '{"kind":"annulus","r0":0.9,"r1":1,"sg":48}' }
    Tx { id: tGlow; textureData: IntroTex { name: "glow" } }
    Tx { id: tSoft; textureData: IntroTex { name: "soft" } }
    Tx { id: tSink; textureData: IntroTex { name: "pc_sink" } }

    // shared materials (one object each, many parts)
    Mat { id: mMetal; col: "#2A2F38"; spec: .6; shin: 50; metal: .35 }
    Mat { id: mMetalIn; col: "#2A2F38"; spec: .6; shin: 50; metal: .35; bright: sc.innB * sc.dimK("case") }
    Mat { id: mSink; col: "#2B3038"; metal: .7; spec: .7; shin: 50; bright: sc.innB * sc.dimK("board") }
    Mat { id: mSinkM2; col: "#2B3038"; metal: .7; spec: .7; shin: 50; bright: sc.innB * sc.dimK("m2") }
    Mat { id: mConn; col: "#0D0E10"; bright: sc.innB * sc.dimK("board") }
    Mat { id: mCable; col: "#121316"; spec: .4; shin: 20; bright: sc.innB * sc.dimK("board") }
    Mat { id: mFin; col: "#B8C0CA"; metal: 1; spec: .8; shin: 50; bright: sc.innB * sc.dimK("cool") }
    Mat { id: mScrew; col: "#C2C8D0"; metal: 1; spec: 1; shin: 80; bright: sc.innB * sc.dimK("board") }
    Mat { id: mCap; col: "#C9A447"; metal: 1; spec: .9; shin: 70; bright: sc.innB * sc.dimK("board") }
    Mat { id: mRamBody; col: "#1E2228"; metal: .6; spec: .8; shin: 60; bright: sc.innB * sc.dimK("ram") }
    Mat { id: mRamIn; col: "#2B3038"; metal: .8; spec: .9; shin: 70; bright: sc.innB * sc.dimK("ram") }

    // ================================================================ floor, rings, shadow (world)
    Model { visible: sc.floorA > 0; geometry: gFloor; y: -.002; pickable: false
            materials: GlowMat { col: "#5AB8FF"; alpha: sc.floorA * .32; map: Tx { textureData: IntroTex { name: "grid" } } } }
    Model { visible: sc.vis > 0; geometry: gSq; y: .002; scale: Qt.vector3d(PT.CW * 2.6, 1, PT.CD * 1.5); pickable: false
            materials: UnlitMat { col: "black"; map: Tx { textureData: IntroTex { name: "shadow" } }
                                  alpha: (1 - sc.fly) * .95 * (1 - TL.sm(TL.seg(sc.t, 9.2, 9.7))) } }
    Repeater3D {
        model: [[3.28, "#5AB8FF"], [3.42, "#B18CFF"]]
        Model {
            id: ringN
            readonly property real k: TL.seg(sc.t, modelData[0], modelData[0] + 1.15)
            readonly property real s: TL.lerp(3, 26, TL.eo(k))
            visible: k > 0 && k < 1
            geometry: gSq; y: .004; scale: Qt.vector3d(s, 1, s); pickable: false
            materials: GlowMat { col: modelData[1]; alpha: (1 - ringN.k) * .95; map: Tx { textureData: IntroTex { name: "ring" } } }
        }
    }

    // ================================================================ the case (flies in: T, then RY, RZ, RX about y = 2.4)
    Node {
        id: caseN
        visible: sc.vis > 0
        position: Qt.vector3d(sc.cx.x, sc.cx.y + 2.4, sc.cx.z)
        eulerRotation.y: sc.cx.ry / TL.D2R
        Node { eulerRotation.z: sc.cx.rz / TL.D2R
        Node { eulerRotation.x: sc.cx.rx / TL.D2R
        Node { id: caseIn; y: -2.4

            Node { id: k0; position: Qt.vector3d(PT.X0, 0, PT.Z0) } Node { id: k1; position: Qt.vector3d(PT.X1, 0, PT.Z0) }
            Node { id: k2; position: Qt.vector3d(PT.X0, 0, PT.Z1) } Node { id: k3; position: Qt.vector3d(PT.X1, 0, PT.Z1) }
            Node { id: k4; position: Qt.vector3d(PT.X0, PT.CH, PT.Z0) } Node { id: k5; position: Qt.vector3d(PT.X1, PT.CH, PT.Z0) }
            Node { id: k6; position: Qt.vector3d(PT.X0, PT.CH, PT.Z1) } Node { id: k7; position: Qt.vector3d(PT.X1, PT.CH, PT.Z1) }
            // the app pose's glow under the case
            Model { visible: sc.t > 9.3; geometry: gSq; y: -.004; scale: Qt.vector3d(PT.CW * 2.4, 1, PT.CD * 1.4); pickable: false
                    materials: GlowMat { col: "#1E6FB8"; alpha: .22 * TL.sm(TL.seg(sc.t, 9.3, 9.95)); map: tSoft } }

            // ---- chassis: feet, base, left / back walls, rear slot covers, the pillars under the glass
            Repeater3D { model: [[-1, -1], [1, -1], [-1, 1], [1, 1]]
                Model { source: "#Cylinder"; pickable: false; position: Qt.vector3d(modelData[0] * (PT.CW / 2 - .2), PT.FT / 2, modelData[1] * (PT.CD / 2 - .3))
                        scale: Qt.vector3d(.13 / 50, PT.FT / 100, .13 / 50); materials: Mat { col: "#0C0D10"; spec: .2 } } }
            Bx { xs: [PT.X0, PT.X1]; ys: [PT.FT, PT.FT + .06]; zs: [PT.Z0, PT.Z1]; materials: mMetal }
            Bx { xs: [PT.X0, PT.X0 + .06]; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z1]
                 materials: Mat { col: "#15181D"; spec: .6; shin: 50; metal: .35; bright: sc.innB * sc.dimK("case") } }
            Bx { xs: [PT.X0, PT.X1]; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z0 + .06]; materials: mMetalIn }
            Repeater3D { model: 7
                Bx { xs: [PT.X0 + .3, PT.X0 + .62]; ys: [1.45 + index * .21, 1.6 + index * .21]; zs: [PT.Z0 - .012, PT.Z0]
                     materials: Mat { col: "#2A2F37"; metal: .8; spec: .7 } } }
            Bx { xs: [PT.X1 - .06, PT.X1]; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z0 + .07]; materials: mMetal }
            Bx { xs: [PT.X1 - .06, PT.X1]; ys: [PT.FT, PT.CH]; zs: [PT.Z1 - .16, PT.Z1 - .09]; materials: mMetal }
            Bx { xs: [PT.X1 - .06, PT.X1]; ys: [PT.FT, PT.FT + .12]; zs: [PT.Z0, PT.Z1]; materials: mMetal }
            Bx { xs: [PT.X1 - .06, PT.X1]; ys: [PT.CH - .07, PT.CH]; zs: [PT.Z0, PT.Z1]; materials: mMetal }

            // ---- top panel (lifts in the exploded view): mesh, edges, power button with its blue LED ring
            Node { y: sc.xp * .9
                Dy { geometry: gSq; at: PT.CH; xs: [PT.X0, PT.X1]; zs: [PT.Z0, PT.Z1]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_top" } } spec: .4; shin: 40; bright: .9; cutout: true } }
                Bx { xs: [PT.X0, PT.X1]; ys: [PT.CH - .03, PT.CH]; zs: [PT.Z0, PT.Z0 + .08]; materials: mMetal }
                Bx { xs: [PT.X0, PT.X0 + .06]; ys: [PT.CH - .03, PT.CH]; zs: [PT.Z0, PT.Z1]; materials: mMetal }
                Repeater3D { model: [-.15, -.35]
                    Bx { xs: [modelData - .07, modelData + .07]; ys: [PT.CH, PT.CH + .008]; zs: [PT.Z1 - .36, PT.Z1 - .3]; materials: Mat { col: "#0A0B0D" } } }
                Node { position: Qt.vector3d(.55, 0, PT.Z1 - .32)
                    Model { source: "#Cylinder"; pickable: false; y: PT.CH + .006; scale: Qt.vector3d(.11 / 50, .012 / 100, .11 / 50)
                            materials: Mat { col: "#1A1D22"; spec: .8; shin: 80; metal: .5 } }
                    Model { geometry: gAnn; y: PT.CH + .013; scale: Qt.vector3d(.12, 1, .12); pickable: false
                            materials: UnlitMat { col: Qt.rgba(.1, .2, .3, 1); emi: Qt.rgba(.227 * 2 * sc.pl, .69 * 2 * sc.pl, 2 * sc.pl, 1) } }
                    Billboard { visible: sc.pl > 0; geom: gSq; yaw: sc.camYaw; pitch: sc.camPitch; pos: Qt.vector3d(0, PT.CH + .05, 0); size: .6
                                mat: GlowMat { col: "#3AB0FF"; alpha: .8 * sc.pl; map: tGlow } }
                }
            }
            // ---- front panel (mesh, see-through) with two vertical ARGB strips; comes forward exploded
            Node { z: sc.xp * 1.1
                Bx { xs: [PT.X0, PT.X1]; ys: [PT.FT, PT.FT + .1]; zs: [PT.Z1 - .08, PT.Z1]; materials: mMetal }
                Bx { xs: [PT.X0, PT.X1]; ys: [PT.CH - .07, PT.CH]; zs: [PT.Z1 - .08, PT.Z1]; materials: mMetal }
                Bx { xs: [PT.X0, PT.X0 + .07]; ys: [PT.FT, PT.CH]; zs: [PT.Z1 - .08, PT.Z1]; materials: mMetal }
                Bx { xs: [PT.X1 - .07, PT.X1]; ys: [PT.FT, PT.CH]; zs: [PT.Z1 - .08, PT.Z1]; materials: mMetal }
                Dz { geometry: gQz; at: PT.Z1; xs: [PT.X0, PT.X1]; ys: [PT.FT, PT.CH]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_front"; brand: sc.brand } } spec: .5; shin: 40; cutout: true } }
                Repeater3D { model: 36
                    Bx { readonly property int j: Math.floor(index / 18)
                         readonly property int i: index % 18
                         readonly property color c: sc.rgb(sc.hue + i * .04 + j * .2)
                         readonly property real px: j ? PT.X1 - .035 : PT.X0 + .035
                         xs: [px - .02, px + .02]; ys: [PT.FT + .15 + i * .25, PT.FT + .37 + i * .25]; zs: [PT.Z1 + .002, PT.Z1 + .012]
                         materials: UnlitMat { col: sc.sc3(parent.c, .5); emi: sc.sc3(parent.c, 1.5) } } }
            }
            // ---- PSU shroud with its side label and vents
            Node {
                Bx { xs: [PT.X0 + .06, PT.X1 - .03]; ys: [PT.FT + .06, 1.38]; zs: [PT.Z0 + .06, PT.Z1 - .1]
                     materials: Mat { col: "#1A1D22"; spec: .45; shin: 40; bright: sc.innB * sc.dimK("psu") } }
                Dx { geometry: gQx; at: PT.X1 - .029; ys: [PT.FT + .07, 1.37]; zs: [PT.Z0 + .08, PT.Z1 - .12]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_shrS" } } spec: .4; bright: sc.innB * sc.dimK("psu") } }
                Dy { geometry: gSq; at: 1.381; xs: [PT.X0 + .08, PT.X1 - .05]; zs: [PT.Z0 + .1, PT.Z1 - .14]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_shrT" } } spec: .3; bright: sc.innB * sc.dimK("psu") } }
            }
            // ---- the motherboard: PCB, grommets, standoffs
            Bx { xs: [PT.MBX - .025, PT.MBX]; ys: [PT.MB.y0, PT.MB.y1]; zs: [PT.MB.z0, PT.MB.z1]; materials: Mat { col: "#101215"; bright: sc.innB * sc.dimK("board") } }
            Dx { geometry: gQx; at: PT.MBX + .001; ys: [PT.MB.y0, PT.MB.y1]; zs: [PT.MB.z0, PT.MB.z1]
                 materials: Mat { map: Tx { textureData: IntroTex { name: "pc_mb" } } spec: .55; shin: 60; bright: sc.innB * sc.dimK("board") } }
            Bx { xs: [PT.X0 + .06, PT.X0 + .1]; ys: [1.6, 4.4]; zs: [.64, .8]; materials: Mat { col: "#0B0C0E"; spec: .2; bright: sc.innB } }
            Repeater3D { model: [[.4, 4.45], [-.6, 4.45], [-1.85, 4.45], [.4, 2.6], [-.6, 2.6], [-1.85, 2.6], [.4, 1.6], [-.6, 1.6], [-1.85, 1.6]]
                Cx { x0: PT.MBX; len: .012; py: modelData[1]; pz: modelData[0]; r: .03; materials: mScrew } }
            // VRM heatsinks, the I/O shroud with its RGB edge, the chipset heatsink (out a little, exploded)
            Node { x: sc.xp * .4
                Bx { xs: [PT.MBX, PT.MBX + .28]; ys: [4.2, 4.46]; zs: [-1.6, -.6]; materials: mSink }
                Dx { geometry: gQx; at: PT.MBX + .281; ys: [4.2, 4.46]; zs: [-1.6, -.6]; materials: Mat { map: tSink; metal: .6; spec: .6; bright: sc.innB * sc.dimK("board") } }
                Bx { xs: [PT.MBX, PT.MBX + .28]; ys: [3.0, 4.2]; zs: [-1.6, -1.38]; materials: mSink }
                Bx { xs: [PT.MBX, PT.MBX + .36]; ys: [2.95, 4.4]; zs: [-1.95, -1.61]
                     materials: Mat { col: "#22262D"; metal: .5; spec: .6; shin: 50; bright: sc.innB * sc.dimK("board") } }
                Dx { geometry: gQx; at: PT.MBX + .361; ys: [2.95, 4.4]; zs: [-1.95, -1.61]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_io" } } spec: .5; bright: sc.innB * sc.dimK("board") } }
                Bx { readonly property color c: sc.rgb(sc.hue + .5)
                     xs: [PT.MBX + .361, PT.MBX + .37]; ys: [3.0, 4.35]; zs: [-1.64, -1.61]
                     materials: UnlitMat { col: sc.sc3(parent.c, .4); emi: sc.sc3(parent.c, 1.6) } }
                Bx { xs: [PT.MBX, PT.MBX + .1]; ys: [1.6, 1.98]; zs: [-.45, .25]; materials: mSink }
                Bx { readonly property color c: sc.rgb(sc.hue + .25, .8)
                     xs: [PT.MBX + .1, PT.MBX + .106]; ys: [1.62, 1.66]; zs: [-.43, .23]
                     materials: UnlitMat { col: sc.sc3(parent.c, .4); emi: sc.sc3(parent.c, 1.5) } }
            }
            // EPS, 24-pin, SATA connectors; the cables
            Bx { xs: [PT.MBX, PT.MBX + .16]; ys: [4.44, 4.53]; zs: [-1.6, -1.38]; materials: mConn }
            Bx { xs: [PT.MBX, PT.MBX + .18]; ys: [3.35, 4.0]; zs: [.39, .47]; materials: mConn }
            Repeater3D { model: 4
                Bx { xs: [PT.MBX, PT.MBX + .1]; ys: [1.62 + index * .12, 1.72 + index * .12]; zs: [.4, .47]; materials: Mat { col: "#1A1D22"; bright: sc.innB * sc.dimK("board") } } }
            Model { geometry: IntroMesh { spec: '{"kind":"cable","name":"c24"}' } pickable: false; materials: mCable }
            Model { geometry: IntroMesh { spec: '{"kind":"cable","name":"eps"}' } pickable: false; materials: mCable }
            Model { geometry: IntroMesh { spec: '{"kind":"cable","name":"gpu"}' } pickable: false; materials: mCable }
            // audio caps, CMOS battery, PCIe slots (the top one reinforced)
            Repeater3D { model: 5
                Cx { x0: PT.MBX; len: .09; py: 1.65 + (index % 2) * .11; pz: -1.8 + index * .07; r: .03; materials: mCap } }
            Cx { x0: PT.MBX; len: .02; py: 1.7; pz: -.8; r: .1; materials: Mat { col: "#C4CAD3"; metal: 1; spec: 1; shin: 90; bright: sc.innB * sc.dimK("board") } }
            Repeater3D { model: [[2.72, 1], [2.12, 0], [1.78, 0]]
                Bx { xs: [PT.MBX, PT.MBX + .1]; ys: [modelData[0] - .04, modelData[0] + .04]; zs: [-1.15, -.25]
                     materials: Mat { col: modelData[1] ? "#AEB6C1" : "#0D0E10"; metal: modelData[1]; spec: .7; bright: sc.innB * sc.dimK("board") } } }
            // M.2 heatsink and the SSD under it
            Node { id: lm; x: sc.m2X * .6
                Bx { xs: [PT.MBX + .02, PT.MBX + .09]; ys: [2.85, 3.02]; zs: [-1.55, -.45]; materials: mSinkM2 }
                Dx { geometry: gQx; at: PT.MBX + .091; ys: [2.85, 3.02]; zs: [-1.55, -.45]; materials: Mat { map: tSink; metal: .6; spec: .7; bright: sc.innB * sc.dimK("m2") } }
                Node { id: aSsd; position: Qt.vector3d(PT.MBX + .09, 2.93, -1.0) }
                Node { id: hM2; readonly property vector3d half: Qt.vector3d(.08, .12, .58); position: Qt.vector3d(PT.MBX + .05, 2.93, -1.0) }
            }
            Node { x: sc.m2X * .3
                Bx { xs: [PT.MBX, PT.MBX + .015]; ys: [2.87, 3.0]; zs: [-1.53, -.48]; materials: Mat { col: "#14181D"; spec: .5; bright: sc.innB * sc.dimK("m2") } } }

            // ---- four DIMM slots and four DDR5 sticks with 6-segment ARGB bars (staggered when exploded)
            Repeater3D { model: [-.36, -.25, -.14, -.03]
                Node {
                    id: ramN
                    readonly property real z0: modelData
                    readonly property real k: Math.max(PT.XP(sc.tL, index * .06), sc.fl("ram"))
                    Bx { xs: [PT.MBX, PT.MBX + .07]; ys: [3.06, 4.46]; zs: [ramN.z0 - .03, ramN.z0 + .03]; materials: mConn }
                    Node { x: ramN.k * (.95 + index * .12)
                        Bx { xs: [PT.MBX + .02, PT.MBX + .42]; ys: [3.1, 4.42]; zs: [ramN.z0 - .035, ramN.z0 + .035]; materials: mRamBody }
                        Bx { xs: [PT.MBX + .03, PT.MBX + .33]; ys: [3.15, 4.37]; zs: [ramN.z0 - .04, ramN.z0 + .04]; materials: mRamIn }
                        Repeater3D { model: 6
                            Bx { readonly property color c: sc.rgb(sc.hue + index * .05 + ramN.index * .08)
                                 xs: [PT.MBX + .42, PT.MBX + .47]; ys: [3.12 + index * .215, 3.33 + index * .215]; zs: [ramN.z0 - .03, ramN.z0 + .03]
                                 materials: UnlitMat { col: Qt.rgba(parent.c.r * .45 + .05, parent.c.g * .45 + .05, parent.c.b * .45 + .05, 1); emi: sc.sc3(parent.c, 1.6) } } }
                    }
                    readonly property int index: modelData === -.36 ? 0 : modelData === -.25 ? 1 : modelData === -.14 ? 2 : 3
                }
            }
            Node { x: Math.max(PT.XP(sc.tL, .18), sc.fl("ram")) * 1.31
                Node { id: aRam; position: Qt.vector3d(PT.MBX + .47, 4.2, -.2) }
                Node { id: hRam; readonly property vector3d half: Qt.vector3d(.26, .7, .24); position: Qt.vector3d(PT.MBX + .25, 3.76, -.2) }
            }

            // ---- the tower CPU cooler: copper base, 6 heat pipes, 44 fins, top cover, 120 mm ARGB fan
            Bx { xs: [PT.MBX, PT.MBX + .03]; ys: [PT.SOCK[1] - .23, PT.SOCK[1] + .23]; zs: [PT.SOCK[0] - .23, PT.SOCK[0] + .23]
                 materials: Mat { col: "#AEB6C1"; metal: 1; spec: .9; bright: sc.innB * sc.dimK("board") } }
            Node { id: lc; x: sc.coolX * 1.35
                readonly property real cy: PT.SOCK[1]
                readonly property real cz: PT.SOCK[0]
                Bx { xs: [PT.MBX + .03, PT.MBX + .14]; ys: [lc.cy - .2, lc.cy + .2]; zs: [lc.cz - .2, lc.cz + .2]
                     materials: Mat { col: "#C27A45"; metal: 1; spec: .9; shin: 70; bright: sc.innB * sc.dimK("cool"); emi: "#FF7A2A"; emiK: .15 * sc.pw * sc.cpuHeat } }
                Bx { xs: [PT.MBX + .1, PT.MBX + .13]; ys: [lc.cy - .45, lc.cy + .45]; zs: [lc.cz - .05, lc.cz + .05]
                     materials: Mat { col: "#8E97A3"; metal: 1; spec: .7; bright: sc.innB * sc.dimK("cool") } }
                Repeater3D { model: [-.42, -.25, -.08, .08, .25, .42]
                    Node {
                        Cx { x0: PT.MBX + .12; len: PT.FX1 - PT.MBX - .06; py: lc.cy + modelData; pz: lc.cz + (index % 2 ? .09 : -.09); r: .034
                             materials: Mat { col: "#C9824A"; metal: 1; spec: 1; shin: 80; bright: sc.innB * sc.dimK("cool"); emi: "#FF6A1A"
                                              emiK: .12 * sc.pw * sc.cpuHeat * (.6 + .4 * Math.sin(sc.t * 3 - index)) } }
                        Cx { x0: PT.FX1 + .04; len: .025; py: lc.cy + modelData; pz: lc.cz + (index % 2 ? .09 : -.09); r: .034
                             materials: Mat { col: "#D9DEE5"; metal: 1; spec: 1; shin: 90; bright: sc.innB * sc.dimK("cool") } }
                    } }
                Model { pickable: false; materials: mFin
                        geometry: IntroMesh { spec: JSON.stringify({kind: "boxes", items: Array.from({length: 44}, function (_, i) {
                            var x = TL.lerp(PT.FX0, PT.FX1, i / 43); return [x + .004, PT.SOCK[1], PT.SOCK[0], .008, 1.26, .54] })}) } }
                Bx { xs: [PT.FX1, PT.FX1 + .04]; ys: [lc.cy - .64, lc.cy + .64]; zs: [lc.cz - .28, lc.cz + .28]
                     materials: Mat { col: "#16191E"; metal: .5; spec: .7; shin: 60; bright: sc.innB * sc.dimK("cool") } }
                Dx { geometry: gQx; at: PT.FX1 + .041; ys: [lc.cy - .64, lc.cy + .64]; zs: [lc.cz - .28, lc.cz + .28]
                     materials: Mat { map: Tx { textureData: IntroTex { name: "pc_cool" } } spec: .6; shin: 60; bright: sc.innB * sc.dimK("cool") } }
                AxialFan { position: Qt.vector3d((PT.FX0 + PT.FX1) / 2, lc.cy, lc.cz + .27 + .13 + sc.coolX * .5); half: .62
                           rgbOn: true; rgb: sc.rgb(sc.hue + .6); ang: sc.ang * 1.1; span: sc.span; bright: sc.innB * sc.dimK("cool"); maxCopies: sc.low ? 2 : 5 }
                Billboard { visible: sc.pw > 0 && !sc.low; geom: gSq; yaw: sc.camYaw; pitch: sc.camPitch; pos: Qt.vector3d(PT.MBX + .16, lc.cy, lc.cz); size: .9
                            mat: GlowMat { col: "#FF9A3D"; alpha: .45 * sc.pw * sc.cpuHeat; map: tGlow } }
                Node { id: aCpu; position: Qt.vector3d(PT.FX1 + .04, lc.cy + .4, lc.cz) }
                Node { id: hCpu; readonly property vector3d half: Qt.vector3d(.68, .6, .3); position: Qt.vector3d((PT.MBX + PT.FX1) / 2 + .05, lc.cy, lc.cz) }
            }

            // ---- the graphics card: slides out and turns 90 degrees about its long axis (fans to the camera)
            Node { position: Qt.vector3d(sc.gx * 2.2 + PT.GC[0], -sc.gx * .25 + PT.GC[1], PT.GC[2])
                   eulerRotation.z: sc.gx * 90
                Node { position: Qt.vector3d(-PT.GC[0], -PT.GC[1], -PT.GC[2])
                    Model { geometry: gRb; pickable: false
                            position: Qt.vector3d((PT.GX[0] + PT.GX[1]) / 2, PT.GY[0], (PT.GZ[0] + PT.GZ[1]) / 2)
                            scale: Qt.vector3d(PT.GX[1] - PT.GX[0], PT.GY[1] - PT.GY[0], PT.GZ[1] - PT.GZ[0])
                            materials: Mat { col: "#1E2228"; metal: .5; spec: .7; shin: 60; bright: sc.innB * sc.dimK("gpu") } }
                    Dx { geometry: gQx; at: PT.GX[1] + .001; ys: [PT.GY[0] + .04, PT.GY[1] - .04]; zs: [PT.GZ[0] + .1, PT.GZ[1] - .1]
                         materials: Mat { map: Tx { textureData: IntroTex { name: "pc_gpuS" } } spec: .6; shin: 60; bright: sc.innB * sc.dimK("gpu") } }
                    Bx { xs: [PT.GX[0], PT.GX[1] - .05]; ys: [2.68, 2.7]; zs: [PT.GZ[0] + .05, PT.GZ[1] - .05]; materials: Mat { col: "#0E3A26"; spec: .5; bright: sc.innB * sc.dimK("gpu") } }
                    Bx { xs: [PT.GX[0], PT.GX[1] - .02]; ys: [2.7, 2.73]; zs: [PT.GZ[0] + .03, PT.GZ[1] - .03]; materials: Mat { col: "#191C21"; metal: .7; spec: .7; shin: 60; bright: sc.innB * sc.dimK("gpu") } }
                    Dy { geometry: gSq; at: 2.731; xs: [PT.GX[0], PT.GX[1] - .02]; zs: [PT.GZ[0] + .03, PT.GZ[1] - .03]
                         materials: Mat { map: Tx { textureData: IntroTex { name: "pc_gpuB" } } spec: .6; bright: sc.innB * sc.dimK("gpu") } }
                    Bx { readonly property color c: sc.rgb(sc.hue + .35)
                         xs: [PT.GX[1] - .005, PT.GX[1] + .006]; ys: [PT.GY[1] - .07, PT.GY[1] - .04]; zs: [PT.GZ[0] + .15, PT.GZ[1] - .15]
                         materials: UnlitMat { col: sc.sc3(parent.c, .4); emi: sc.sc3(parent.c, 1.7) } }
                    Bx { xs: [PT.MBX - .02, PT.MBX + .02]; ys: [1.95, 2.75]; zs: [-2.3, -2.18]; materials: Mat { col: "#AEB6C1"; metal: 1; spec: .9; bright: sc.innB * sc.dimK("gpu") } }
                    Bx { xs: [PT.GX[1] - .3, PT.GX[1] - .1]; ys: [2.73, 2.8]; zs: [.05, .35]; materials: Mat { col: "#0D0E10"; bright: sc.innB * sc.dimK("gpu") } }
                    Repeater3D { model: [-1.45, -.53, .39]
                        Node {
                            Model { source: "#Cylinder"; pickable: false; position: Qt.vector3d(PT.MBX + .72, PT.GY[0] - .002, modelData)
                                    scale: Qt.vector3d(.47 / 50, .004 / 100, .47 / 50); materials: Mat { col: "#07080A"; bright: sc.innB } }
                            AxialFan { position: Qt.vector3d(PT.MBX + .72, PT.GY[0] - .003, modelData); eulerRotation.x: 90
                                       half: .44; frame: false; bc: "#2A2F37"; ang: -sc.ang * .8 * (index % 2 ? 1 : -1) + index
                                       span: sc.span * .8; bright: sc.innB * sc.dimK("gpu"); maxCopies: sc.low ? 2 : 5 }
                        } }
                    Node { id: aGpu; position: Qt.vector3d(PT.GX[1], 2.38, -.2) }
                    Node { id: hGpu; readonly property vector3d half: Qt.vector3d(.72, .36, 1.68); position: Qt.vector3d((PT.GX[0] + PT.GX[1]) / 2, 2.4, (PT.GZ[0] + PT.GZ[1]) / 2) }
                }
            }

            // ---- case fans: three front intake, one rear exhaust
            Node { z: sc.fanX * .5
                Repeater3D { model: [1.98, 3.1, 4.22]
                    AxialFan { position: Qt.vector3d(0, modelData, PT.Z1 - .26); half: .54; rgbOn: true; rgb: sc.rgb(sc.hue + index * .12)
                               ang: sc.ang + index * .7; span: sc.span; bright: sc.innB * sc.dimK("fans"); maxCopies: sc.low ? 2 : 5 } }
                Node { id: aFan; position: Qt.vector3d(0, 3.1, PT.Z1 - .13) }
                Node { id: hFans; readonly property vector3d half: Qt.vector3d(.6, 1.72, .16); position: Qt.vector3d(0, 3.1, PT.Z1 - .26) }
            }
            AxialFan { position: Qt.vector3d(-.12, 3.9, PT.Z0 + .2 - sc.fanX * .55); half: .6; rgbOn: true; rgb: sc.rgb(sc.hue + .45)
                       ang: -sc.ang; span: sc.span; bright: sc.innB * sc.dimK("fans"); maxCopies: sc.low ? 2 : 5 }
            Node { id: hRear; readonly property vector3d half: Qt.vector3d(.62, .62, .16); position: Qt.vector3d(-.12, 3.9, PT.Z0 + .2 - sc.fanX * .55) }
            Node { id: hPsu; readonly property vector3d half: Qt.vector3d(1.1, .62, 2.2); position: Qt.vector3d(0, .75, 0) }

            // ---- light: airflow (blue in -> orange past the cooler -> out at the back), the GPU's heat: one batch
            Model {
                visible: sc.pw > 0 && !sc.low
                pickable: false; castsShadows: false; receivesShadows: false
                geometry: SpriteBatch { sprites: [2, sc.t, sc.pw, sc.xp, sc.gx, sc.cpuHeat, sc.gpuHeat, sc.camYaw, sc.camPitch] }
                materials: BatchMat { map: tGlow }
            }
            // ---- the scan sweep down the motherboard (5.55 .. 6.45 s)
            Node {
                id: scanN
                readonly property real sk: TL.seg(sc.t, 5.55, 6.45)
                readonly property real yy: TL.lerp(PT.CH - .1, PT.FT + .1, TL.eio(sk))
                visible: sk > 0 && sk < 1
                Dy { geometry: gSq; at: scanN.yy; xs: [PT.MBX, PT.X1 - .1]; zs: [PT.Z0 + .1, PT.Z1 - .1]
                     materials: GlowMat { col: "#BFE6FF"; alpha: Math.sin(scanN.sk * Math.PI) * .25; map: tSoft } }
                Model { geometry: gSq; pickable: false; position: Qt.vector3d(PT.MBX + .02, scanN.yy, 0); eulerRotation.z: -90
                        scale: Qt.vector3d(.5, 1, PT.CD - .2)
                        materials: GlowMat { col: "#3AB0FF"; alpha: .7 * Math.sin(scanN.sk * Math.PI); map: tSoft } }
            }

            // ---- the tempered-glass door, hinged at the rear edge (+x side); its light sweep; fades once open
            Node {
                visible: sc.glassA > 0
                position: Qt.vector3d(PT.X1 + .005, 0, PT.Z0)
                eulerRotation.y: sc.doorA
                Node { z: -PT.Z0
                    Dx { geometry: gQx; at: 0; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z1]
                         materials: Mat { map: Tx { textureData: IntroTex { name: "pc_glass" } } spec: 1; shin: 160; alpha: sc.glassA * .99 } }
                    // its reflection: stronger the more edge-on the door is to the camera (fresnel)
                    Dx { geometry: gQx; at: .001; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z1]
                         readonly property real f: Math.pow(1 - Math.abs(Math.cos((90 + sc.doorA - sc.camYaw) * TL.D2R)), 2)
                         materials: CustomMaterial {
                             property color col: Qt.rgba(.62, .76, 1, 1)
                             property real alpha: .3 * parent.f * sc.glassA
                             shadingMode: CustomMaterial.Unshaded
                             sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.One
                             cullMode: Material.NoCulling; depthDrawMode: Material.NeverDepthDraw
                             vertexShader: "shaders/sprite.vert"; fragmentShader: "shaders/sheen.frag" } }
                    // the light band along the glass (the prototype's sweep: x + .35 z = s, gaussian):
                    // resting on the rear edge from 2.9 s, it runs to the front 4.55 .. 5.1 s
                    Dx { id: sweepN
                         readonly property real s: TL.lerp(.2, 2.2, TL.eio(TL.seg(sc.t, 4.55, 5.1)))
                         visible: sc.t > 2.9 && sc.t < 5.2
                         geometry: gQx; at: .002; ys: [PT.FT, PT.CH]; zs: [PT.Z0, PT.Z1]
                         materials: CustomMaterial {
                             property real alpha: sc.glassA
                             property real s: sweepN.s
                             property real x1: PT.X1
                             property real z1: PT.Z1
                             property real cd: PT.CD
                             shadingMode: CustomMaterial.Unshaded
                             sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.One
                             cullMode: Material.NoCulling; depthDrawMode: Material.NeverDepthDraw
                             vertexShader: "shaders/sprite.vert"; fragmentShader: "shaders/band.frag" } }
                }
            }
        } } } }
}
