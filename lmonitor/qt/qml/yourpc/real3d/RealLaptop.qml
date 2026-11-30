import QtQuick
import QtQuick3D
import QtQuick3D.Helpers
import QtQuick3D.Particles3D
import Lmonitor
import "../../components"
import "../parts" as P2
import "../fmt.js" as F
import "../draw.js" as D
import "layout.js" as Lay

// Personalize > 3D view, laptop: the inside in real 3D (Qt Quick 3D, lit like a product photo),
// shaped from this laptop's family layout (lmonitor/data/chassis.json) and the parts Windows
// reports: fans, fin stacks and heat pipes, CPU / GPU with its memory, RAM sticks in their slots,
// NVMe drives, a 2.5" drive, the battery. Fans turn at their real speed, the copper warms with the
// chips' temperature, air goes in through the fans and out through the fins. Click a part: the
// camera flies to it and the part opens in 3D (the cooler lifts, RAM sticks pop up, the SSD tilts,
// the battery shows its cells). Drag to turn, wheel to zoom, "Take apart" lifts every layer.
Item {
    id: sc
    readonly property bool is3d: true
    readonly property bool ownDetail: true            // parts open here (no 2D detail picture)
    property var hw: ({})
    property var live: null
    property var cards: ({})
    property string hoverPart: ""
    property string openPart: ""
    signal picked(string part, real x, real y)
    signal hovered(string part)
    readonly property var bounds: [0, 0, width, height]
    readonly property var boxes: ({})

    // ---- live numbers
    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property var batL: lv.battery || null
    readonly property var bat: hw.battery || null
    readonly property var fansL: lv.fans || []
    readonly property real fanAvg: F.avg(fansL) || 0
    function rps(i) {                                   // a turn speed the eye can follow
        var v = fansL.length ? (i < fansL.length ? fansL[i] : fanAvg) : null
        return v === null ? 0.55 : v <= 0 ? 0 : Math.max(0.5, Math.min(2.2, v / 2400 * 1.6))
    }
    function heat(t) { return F.known(t) ? Math.max(0, Math.min(1, (t - 42) / 50)) : 0 }
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }

    // ---- the plan (millimetres) for this laptop
    readonly property var lp: Lay.laptop(hw)
    readonly property var sticks: hw.ram ? hw.ram.sticks || [] : []

    // ---- camera
    property real yaw: -10
    property real pitch: 52
    property real zoom: 1
    property real userYaw: 0
    property real userPitch: 0
    property real userZoom: 1
    property real fx: 0
    property real fy: 0
    property real fz: -4
    property bool dragging: false
    readonly property real sway: Motion.reduced || dragging || openPart !== "" ? 0 : 4 * Motion.wave(24)
    readonly property real yawNow: yaw + userYaw + sway
    readonly property real pitchNow: Math.max(12, Math.min(84, pitch + userPitch))
    readonly property real fitDist: {
        var a = Math.max(0.5, (view.width - 170) / Math.max(1, view.height))
        return Math.max(lp.W * 1.06 / (0.536 * a), lp.D * 0.92 / 0.536)
    }
    readonly property real dist: fitDist * zoom / userZoom
    // the label column takes the right 170 px: the camera looks a little to the right of the laptop
    readonly property real padX: (1 - focusK) * 85 * (0.536 * dist / Math.max(1, view.height))

    // ---- open a part: the camera flies there, then the part opens (focusK)
    property string focusKey: ""
    property real focusK: 0
    function target(k) {
        var f = lp.fans.length ? lp.fans[lp.fans.length - 1] : {x: 0, z: 0}
        return k === "cpu" ? [lp.cpu.x, 6, lp.cpu.z, 0.40] : k === "gpu" && lp.gpu ? [lp.gpu.x, 6, lp.gpu.z, 0.40]
             : k === "ram" && lp.ram.length ? [lp.ram[0].x, 10, lp.ram[0].z + 14, 0.44]
             : k === "nvme" && lp.m2.length ? [lp.m2[0].x, 8, lp.m2[0].z, 0.40]
             : k === "battery" ? [lp.battery.x, 8, lp.battery.z, 0.62]
             : k === "fans" ? [f.x, 12, f.z, 0.40] : [0, 0, -4, 1]
    }
    function focusPart(k) {
        var t = target(k)
        if (k !== "") focusKey = k
        flyX.to = t[0]; flyY.to = t[1]; flyZ.to = t[2]; flyZoom.to = t[3]
        flyPitch.to = k === "" ? 52 : 40; flyYaw.to = k === "" ? -10 : -22
        openK.to = k === "" ? 0 : 1
        openK.duration = Motion.reduced ? 1 : (k === "" ? 520 : 900)
        fly.restart()
        if (k === "") { userYaw = 0; userPitch = 0; userZoom = 1 }
    }
    ParallelAnimation {
        id: fly
        NumberAnimation { id: flyX; target: sc; property: "fx"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyY; target: sc; property: "fy"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyZ; target: sc; property: "fz"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyZoom; target: sc; property: "zoom"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyPitch; target: sc; property: "pitch"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyYaw; target: sc; property: "yaw"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        SequentialAnimation {
            PauseAnimation { duration: Motion.reduced ? 0 : 250 }
            NumberAnimation { id: openK; target: sc; property: "focusK"; easing.type: Easing.OutCubic }
            ScriptAction { script: if (sc.focusK < 0.01) sc.focusKey = "" }
        }
    }
    function open(k) { return focusKey === k ? focusK : 0 }

    // ---- take apart, intro
    property real apart: 0
    Behavior on apart { NumberAnimation { duration: Motion.reduced ? 0 : 900; easing.type: Easing.OutBack; easing.overshoot: 1.1 } }
    property real cover: 1
    property real scan: -1
    property real labelReveal: 1
    property real flowReveal: 1
    function introAll() {
        if (Motion.reduced) { cover = 1; return }
        introAnim.restart()
    }
    function delayedLabels() { if (Motion.reduced) { labelReveal = 1; flowReveal = 1 } }
    SequentialAnimation {
        id: introAnim
        ScriptAction { script: { sc.pitch = 84; sc.yaw = 0; sc.zoom = 1.25; sc.cover = 0; sc.labelReveal = 0; sc.flowReveal = 0; sc.scan = -1 } }
        ParallelAnimation {
            NumberAnimation { target: sc; property: "pitch"; to: 52; duration: 1500; easing.type: Easing.InOutCubic }
            NumberAnimation { target: sc; property: "yaw"; to: -10; duration: 1700; easing.type: Easing.InOutCubic }
            NumberAnimation { target: sc; property: "zoom"; to: 1; duration: 1700; easing.type: Easing.OutCubic }
            SequentialAnimation {
                PauseAnimation { duration: 600 }
                NumberAnimation { target: sc; property: "cover"; to: 1; duration: 1000; easing.type: Easing.InCubic }
            }
        }
        NumberAnimation { target: sc; property: "scan"; from: 0; to: 1; duration: 800; easing.type: Easing.InOutQuad }
        ScriptAction { script: sc.scan = -1 }
        ParallelAnimation {
            NumberAnimation { target: sc; property: "labelReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
            NumberAnimation { target: sc; property: "flowReveal"; to: 1; duration: 700 }
        }
    }

    // how far each layer is lifted (take apart / an opened part)
    readonly property real moduleLift: 62 * apart + 70 * Math.max(open("cpu"), open("gpu"))
    readonly property real ramLift: 26 * apart
    readonly property real driveLift: 26 * apart
    readonly property real batLift: 18 * apart + 22 * open("battery")
    readonly property real spin: Motion.t * 360

    // ================================================================ the 3D scene
    View3D {
        id: view
        anchors.fill: parent
        camera: cam
        environment: ExtendedSceneEnvironment {
            clearColor: "transparent"
            backgroundMode: SceneEnvironment.Transparent
            lightProbe: Texture { source: "tex/studio.hdr" }
            probeExposure: 0.85
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
            specularAAEnabled: true
            aoEnabled: true; aoStrength: 85; aoDistance: 4.5; aoSoftness: 45; aoSampleRate: 3
            tonemapMode: SceneEnvironment.TonemapModeAces
            exposure: 1.2
            glowEnabled: true; glowHDRMinimumValue: 1.1; glowStrength: 0.9; glowIntensity: 0.6; glowBloom: 0.08
        }
        Mats { id: mt }

        Node {
            position: Qt.vector3d(sc.fx + sc.padX * Math.cos(sc.yawNow * Math.PI / 180), sc.fy, sc.fz - sc.padX * Math.sin(sc.yawNow * Math.PI / 180))
            eulerRotation: Qt.vector3d(-sc.pitchNow, sc.yawNow, 0)
            PerspectiveCamera { id: cam; z: sc.dist; fieldOfView: 30; clipNear: 5; clipFar: 6000 }
        }
        DirectionalLight { eulerRotation: Qt.vector3d(-62, -30, 0); brightness: 2.6; color: "#FFF6EC"; castsShadow: true
                           shadowMapQuality: Light.ShadowMapQualityHigh; shadowFactor: 70; shadowBias: 0.6; shadowMapFar: 2500 }
        DirectionalLight { eulerRotation: Qt.vector3d(-28, 150, 0); brightness: 0.28; color: "#A9C8FF" }
        // the chips' heat as light on what is around them
        PointLight { position: Qt.vector3d(sc.lp.cpu.x, 20 + sc.moduleLift * 0.5, sc.lp.cpu.z); color: "#FF8A3D"; brightness: 0.9 * sc.heat(sc.cpuL.temp); quadraticFade: 0.004 }
        PointLight { visible: sc.lp.gpu !== null; position: Qt.vector3d(sc.lp.gpu ? sc.lp.gpu.x : 0, 20 + sc.moduleLift * 0.5, sc.lp.gpu ? sc.lp.gpu.z : 0)
                     color: "#FF8A3D"; brightness: 0.9 * sc.heat(sc.gpuL.temp); quadraticFade: 0.004 }

        Decal { y: -0.3; w: sc.lp.W * 2.6; d: sc.lp.D * 3.2; tex: "tex/floor.png"; rough: 0.85; pickable: false }

        // ================================================================ shell, cover
        Part { s: ({kind: "tray", w: sc.lp.W, d: sc.lp.D, h: sc.lp.H, r: sc.lp.R, t: 2.0, f: 1.5}); materials: mt.plastic }
        Repeater3D {
            model: [[-0.48, -0.47], [-0.2, -0.485], [0.2, -0.485], [0.48, -0.47], [-0.488, 0.0], [0.488, 0.0], [-0.48, 0.47], [-0.17, 0.485], [0.17, 0.485], [0.48, 0.47]]
            Node { position: Qt.vector3d(modelData[0] * sc.lp.W, 1.5, modelData[1] * sc.lp.D)
                Part { s: ({kind: "lathe", prof: [[0, 0], [3.4, 0], [3.4, 0], [3.4, 4.2], [3.4, 4.2], [1.4, 4.2], [1.4, 4.2], [1.4, 2], [0, 2]], seg: 28}); materials: mt.plastic } }
        }
        Node {                                          // the bottom cover: lifts off in the intro
            visible: sc.cover < 0.999
            y: sc.lp.H + 1 + 220 * sc.cover * sc.cover
            eulerRotation.x: -18 * sc.cover
            opacity: 1 - sc.cover
            Part { s: ({kind: "roundbox", w: sc.lp.W, h: 1.8, d: sc.lp.D, r: sc.lp.R, bv: 0.8}); materials: mt.plastic }
            Repeater3D { model: sc.lp.fans
                Part { position: Qt.vector3d(modelData.x, 1.0, modelData.z)
                       s: ({kind: "boxes", items: Array.from({length: 13}, function (_, i) { return [-30 + i * 5, 0, 0, 2.2, 0.4, 56, 0.03, 0.03, 0.035] })})
                       materials: mt.smd } }
        }

        // ================================================================ board
        Part { position: Qt.vector3d(0, 3.6, sc.lp.board.z); s: ({kind: "roundbox", w: sc.lp.board.w, h: 1.2, d: sc.lp.board.d, r: 5, bv: 0.3}); materials: mt.pcb }
        Decal { position: Qt.vector3d(0, 4.22, sc.lp.board.z); w: sc.lp.board.w - 2; d: sc.lp.board.d - 2; tex: "tex/pcb.png"; rough: 0.62 }
        Part { materials: mt.smd; pickable: false
               s: ({kind: "smd", y: 4.2, seed: 3,
                    regions: [[-sc.lp.board.w / 2 + 4, sc.lp.board.z0 + 4, sc.lp.board.w / 2 - 4, sc.lp.board.z1 - 4, 380],
                              [sc.lp.cpu.x - 34, sc.lp.cpu.z - 22, sc.lp.cpu.x + 34, sc.lp.cpu.z + 22, 90]],
                    avoid: sc.avoidRects}) }
        readonly property var avoidRects: {
            var a = [[lp.cpu.x - 26, lp.cpu.z - 14, lp.cpu.x + 26, lp.cpu.z + 14]]
            if (lp.gpu) a.push([lp.gpu.x - 22, lp.gpu.z - 38, lp.gpu.x + 38, lp.gpu.z + 18])
            lp.ram.forEach(function (r) { a.push([r.x - 38, r.z - 4, r.x + 38, r.z + 33]) })
            lp.m2.forEach(function (m) { a.push([m.x - 44, m.z - 12, m.x + 44, m.z + 12]) })
            lp.fans.forEach(function (f) { a.push([f.x - f.R, f.z - f.R, f.x + f.R, f.z + f.R]) })
            a.push([lp.wifi.x - 12, lp.wifi.z - 16, lp.wifi.x + 12, lp.wifi.z + 16])
            return a
        }
        Part { materials: mt.choke
               s: ({kind: "boxes", items: [0, 1, 2, 3, 4, 5].map(function (i) { return [sc.lp.cpu.x - 36, 6.4, sc.lp.cpu.z - 22 + i * 8, 6.5, 4.4, 6.5] })
                           .concat(sc.lp.gpu ? [0, 1, 2, 3].map(function (i) { return [sc.lp.gpu.x + 48, 6.4, sc.lp.gpu.z - 26 + i * 8, 6.5, 4.4, 6.5] }) : [])}) }

        // ---- CPU and GPU packages
        Node {
            property string partKey: "cpu"
            position: Qt.vector3d(sc.lp.cpu.x, 4.2, sc.lp.cpu.z)
            Part { y: 0.55; s: ({kind: "roundbox", w: 50, h: 1.1, d: 25, r: 1, bv: 0.2}); materials: mt.pcbGreen }
            Decal { y: 1.11; w: 50; d: 25; tex: "tex/cpu.png"; rough: 0.35 }
            Part { position: Qt.vector3d(-6, 1.45, 0); s: ({kind: "roundbox", w: 21, h: 0.7, d: 10.5, r: 0.4, bv: 0.15}); materials: mt.die }
            Halo { mats: mt; y: 2.2 + sc.moduleLift * 0; w: 50; d: 25; on: sc.hoverPart === "cpu" || sc.openPart === "cpu" }
        }
        Node {
            visible: sc.lp.gpu !== null
            property string partKey: "gpu"
            position: Qt.vector3d(sc.lp.gpu ? sc.lp.gpu.x : 0, 4.2, sc.lp.gpu ? sc.lp.gpu.z : 0)
            Part { y: 0.55; s: ({kind: "roundbox", w: 37.5, h: 1.1, d: 37.5, r: 1, bv: 0.2}); materials: mt.pcbGreen }
            Decal { y: 1.11; w: 37.5; d: 37.5; tex: "tex/gpu.png"; rough: 0.35 }
            Part { y: 1.45; s: ({kind: "roundbox", w: 14.2, h: 0.7, d: 13.6, r: 0.4, bv: 0.15}); materials: mt.die }
            Part { s: ({kind: "smd", y: 1.1, seed: 9, regions: [[-17, -17, 17, 17, 70]], avoid: [[-8.5, -8, 8.5, 8]]}); materials: mt.smd; pickable: false }
            Repeater3D { model: sc.lp.gpu ? sc.lp.gpu.vram : []
                Node { position: Qt.vector3d(modelData[0], 0, modelData[1])
                    Part { y: 0.6; s: ({kind: "roundbox", w: 14, h: 1.2, d: 12, r: 0.5, bv: 0.2}); materials: mt.black }
                    Decal { y: 1.21; w: 14; d: 12; tex: "tex/vram.png"; rough: 0.45 } } }
            Halo { mats: mt; y: 2.2; w: 44; d: 44; on: sc.hoverPart === "gpu" || sc.openPart === "gpu" }
        }

        // ================================================================ cooling module (lifts off)
        Node {
            id: module
            y: sc.moduleLift
            property string partKey: ""
            PrincipledMaterial { id: cpuPlateM; baseColor: "#C9804A"; metalness: 0.55; roughness: 0.3; clearcoatAmount: 0.3; cullMode: Material.NoCulling
                                 emissiveFactor: Qt.vector3d(0.28 * sc.heat(sc.cpuL.temp), 0.06 * sc.heat(sc.cpuL.temp), 0) }
            PrincipledMaterial { id: gpuPlateM; baseColor: "#C9804A"; metalness: 0.55; roughness: 0.3; clearcoatAmount: 0.3; cullMode: Material.NoCulling
                                 emissiveFactor: Qt.vector3d(0.28 * sc.heat(sc.gpuL.temp), 0.06 * sc.heat(sc.gpuL.temp), 0) }
            Node { property string partKey: "cpu"
                Part { position: Qt.vector3d(sc.lp.cpu.plate.x, 7.2, sc.lp.cpu.plate.z); s: ({kind: "roundbox", w: sc.lp.cpu.plate.w, h: 2.4, d: sc.lp.cpu.plate.d, r: 3, bv: 0.4}); materials: cpuPlateM } }
            Node { property string partKey: "gpu"; visible: sc.lp.gpu !== null
                Part { position: Qt.vector3d(sc.lp.gpu ? sc.lp.gpu.plate.x : 0, 7.2, sc.lp.gpu ? sc.lp.gpu.plate.z : 0)
                       s: ({kind: "roundbox", w: 64, h: 2.4, d: 52, r: 4, bv: 0.4}); materials: gpuPlateM } }
            Node { property string partKey: "fans"
                Repeater3D { model: sc.lp.pipes
                    Part { s: ({kind: "tube", a: 4, bb: 1.25, e: 4, fillet: 14, path: modelData}); materials: mt.copper } }
                Repeater3D { model: sc.lp.fins
                    Part { position: Qt.vector3d(modelData.x, 8.8, modelData.z)
                           s: ({kind: "fins", n: modelData.n, pitch: 1.3, th: 0.22, h: 8.6, d: modelData.dep, axis: modelData.axis}); materials: mt.alu } }
            }
            // spring brackets: an X over each plate, four screws
            Repeater3D {
                model: [sc.lp.cpu.plate].concat(sc.lp.gpu ? [sc.lp.gpu.plate] : [])
                Node {
                    readonly property var pl: modelData
                    property string partKey: index === 0 ? "cpu" : "gpu"
                    Repeater3D { model: [[-1, -1], [1, -1], [-1, 1], [1, 1]]
                        Node {
                            readonly property real sx: pl.x + modelData[0] * (pl.w / 2 + 6)
                            readonly property real sz: pl.z + modelData[1] * (pl.d / 2 + 6)
                            readonly property real dx: sx - pl.x
                            readonly property real dz: sz - pl.z
                            Part { position: Qt.vector3d(pl.x + dx / 2, 12.1, pl.z + dz / 2); eulerRotation.y: -Math.atan2(dz, dx) * 180 / Math.PI
                                   s: ({kind: "roundbox", w: Math.hypot(dx, dz), h: 0.8, d: 6, r: 2.5, bv: 0.25}); materials: mt.steel }
                            Screw { position: Qt.vector3d(sx, 12.5, sz); mats: mt }
                        } }
                }
            }
            Repeater3D {
                model: sc.lp.fans
                Node {
                    property string partKey: "fans"
                    BlowerFan { position: Qt.vector3d(modelData.x, 0, modelData.z); mats: mt; rr: modelData.R; a0: modelData.a0; a1: modelData.a1
                                angle: sc.spin * sc.rps(index); topLift: 26 * sc.open("fans") }
                    Halo { mats: mt; position: Qt.vector3d(modelData.x, 13.6, modelData.z); w: modelData.R * 2; d: modelData.R * 2; r: modelData.R * 0.5
                           on: sc.hoverPart === "fans" || sc.openPart === "fans" }
                }
            }
        }

        // ================================================================ RAM sticks (they pop up when opened)
        Repeater3D {
            model: sc.lp.ram
            Node {
                id: slotN
                property string partKey: "ram"
                readonly property var st: modelData.stick
                readonly property real lift: sc.ramLift + 8 * modelData.level * sc.apart
                position: Qt.vector3d(modelData.x, 4.2 + modelData.level * 4.6, modelData.z)
                Part { position: Qt.vector3d(0, 2.6, 1.5); s: ({kind: "roundbox", w: 74, h: 5.2, d: 5, r: 0.6, bv: 0.3}); materials: mt.black }
                Part { position: Qt.vector3d(-38.5, 3, 16); s: ({kind: "roundbox", w: 3, h: 3, d: 28, r: 0.4, bv: 0.3}); materials: mt.steel }
                Part { position: Qt.vector3d(38.5, 3, 16); s: ({kind: "roundbox", w: 3, h: 3, d: 28, r: 0.4, bv: 0.3}); materials: mt.steel }
                Node {                                   // the stick: hinged at the slot, pops up to ~25 degrees
                    visible: slotN.st !== null
                    position: Qt.vector3d(0, 3.6 + slotN.lift, 1.5)
                    eulerRotation.x: -24 * sc.open("ram") * (1 - 0.25 * modelData.level)
                    Part { position: Qt.vector3d(0, 0, 15); s: ({kind: "roundbox", w: 69.6, h: 1, d: 30, r: 1.2, bv: 0.2}); materials: mt.pcbGreen }
                    Part { s: ({kind: "boxes", items: [[-23, 1.1, 13, 10, 1.1, 8], [-8, 1.1, 13, 10, 1.1, 8], [8, 1.1, 13, 10, 1.1, 8], [23, 1.1, 13, 10, 1.1, 8]]}); materials: mt.black }
                    Part { s: ({kind: "boxes", items: [[0, 0, 1.0, 66, 1.04, 2.0, 0.89, 0.71, 0.33]]}); materials: mt.smd }
                    Decal { position: Qt.vector3d(0, 1.68, 14); w: 56; d: 19; rough: 0.55
                            item: Rectangle {
                                width: 640; height: 218; color: "#ECECE8"
                                Column { x: 26; y: 18; spacing: 6
                                    Text { text: slotN.st ? F.join([(slotN.st.gb || "?") + "GB", slotN.st.type ? slotN.st.type + (slotN.st.speed ? "-" + slotN.st.speed : "") : ""]) : ""
                                           font.pixelSize: 46; font.bold: true; color: "#141416" }
                                    Text { text: slotN.st ? F.join([slotN.st.maker, slotN.st.form || "SO-DIMM", slotN.st.slot]) : ""; font.pixelSize: 26; color: "#333" }
                                    Row { spacing: 2; Repeater { model: 46; Rectangle { width: index % 3 ? 3 : 6; height: 40; color: index % 5 === 2 ? "transparent" : "#141416" } } }
                                } } }
                }
                Halo { mats: mt; position: Qt.vector3d(0, 6 + slotN.lift, 16); w: 74; d: 32; on: index === 0 && (sc.hoverPart === "ram" || sc.openPart === "ram") }
            }
        }

        // ================================================================ M.2 drives (tilt up when opened, label lifts off)
        Repeater3D {
            model: sc.lp.m2
            Node {
                id: m2N
                property string partKey: "nvme"
                readonly property var dv: modelData.drive
                position: Qt.vector3d(modelData.x, 4.2, modelData.z)
                Part { position: Qt.vector3d(-42, 2.4, 0); s: ({kind: "roundbox", w: 6, h: 4.8, d: 24, r: 0.6, bv: 0.3}); materials: mt.black }
                Node {
                    visible: m2N.dv !== null
                    position: Qt.vector3d(-40, 3.6 + sc.driveLift, 0)
                    eulerRotation.z: 18 * (index === 0 ? sc.open("nvme") : 0)
                    Part { position: Qt.vector3d(40, 0, 0); s: ({kind: "roundbox", w: 80, h: 0.8, d: 22, r: 1, bv: 0.15}); materials: mt.pcb }
                    Part { s: ({kind: "boxes", items: [[14, 1, 0, 12, 1.2, 12], [32, 1, 0, 16, 1.2, 13], [52, 1, 0, 16, 1.2, 13]]}); materials: mt.black }
                    Decal { position: Qt.vector3d(14, 1.61, 0); w: 12; d: 12; tex: "tex/ctrl.png"; rough: 0.45 }
                    Decal { position: Qt.vector3d(32, 1.61, 0); w: 16; d: 13; tex: "tex/nand.png"; rough: 0.45 }
                    Decal { position: Qt.vector3d(52, 1.61, 0); w: 16; d: 13; tex: "tex/nand.png"; rough: 0.45 }
                    Decal {                              // the label: peels up when the drive is opened
                        position: Qt.vector3d(38, 1.66 + 9 * (index === 0 ? sc.open("nvme") : 0), 0)
                        eulerRotation.z: -8 * (index === 0 ? sc.open("nvme") : 0)
                        alpha: 1 - 0.7 * (index === 0 ? sc.open("nvme") : 0)
                        w: 66; d: 18.5; rough: 0.5
                        item: Rectangle {
                            width: 880; height: 246; color: "#141518"
                            Column { x: 30; y: 22; spacing: 8
                                Text { text: m2N.dv ? (m2N.dv.model || "NVMe SSD") : ""; font.pixelSize: 44; font.bold: true; color: "#E6E8EC"; width: 640; elide: Text.ElideRight }
                                Text { text: m2N.dv ? F.join([F.size(m2N.dv.size_gb), "NVMe", (m2N.dv.letters || []).join(" ")]) : ""; font.pixelSize: 30; color: "#AEB4BC" }
                                Row { spacing: 2; Repeater { model: 60; Rectangle { width: index % 3 ? 3 : 6; height: 44; color: index % 7 === 3 ? "transparent" : "#E6E8EC" } } }
                            }
                            Grid { x: 700; y: 40; columns: 9; Repeater { model: 81; Rectangle { width: 16; height: 16; color: (index * 7 + index % 5) % 3 ? "#E6E8EC" : "transparent" } } }
                        } }
                }
                Screw { visible: m2N.dv !== null; position: Qt.vector3d(43, 3.6, 0); mats: mt; r: 2.2 }
                Halo { mats: mt; position: Qt.vector3d(0, 6 + sc.driveLift, 0); w: 86; d: 24; on: index === 0 && (sc.hoverPart === "nvme" || sc.openPart === "nvme") }
            }
        }
        // a 2.5" drive (SATA SSD / hard drive) in the front bay
        Node {
            visible: sc.lp.sata !== null
            property string partKey: "nvme"
            readonly property var dv: sc.lp.sata ? sc.lp.sata.drive : null
            position: Qt.vector3d(sc.lp.sata ? sc.lp.sata.x : 0, 1.5 + sc.driveLift, sc.lp.sata ? sc.lp.sata.z : 0)
            Part { y: 3.6; s: ({kind: "roundbox", w: 100, h: 7, d: 69.8, r: 2, bv: 0.6}); materials: mt.darkMetal }
            Decal { y: 7.12; w: 92; d: 60; rough: 0.5
                    item: Rectangle { width: 900; height: 586; color: "#E9EAEC"
                        Column { x: 40; y: 40; spacing: 14
                            Text { text: sc.lp.sata ? (sc.lp.sata.drive.model || "") : ""; font.pixelSize: 54; font.bold: true; color: "#15161A"; width: 820; elide: Text.ElideRight }
                            Text { text: sc.lp.sata ? F.join([F.size(sc.lp.sata.drive.size_gb), sc.lp.sata.drive.kind === "hdd" ? "HDD" : "SATA SSD"]) : ""; font.pixelSize: 40; color: "#3A3C42" }
                            Row { spacing: 3; Repeater { model: 70; Rectangle { width: index % 3 ? 4 : 8; height: 70; color: index % 6 === 2 ? "transparent" : "#15161A" } } }
                        } } }
        }

        // ================================================================ Wi-Fi, cables
        Node { position: Qt.vector3d(sc.lp.wifi.x, 4.2, sc.lp.wifi.z)
            Part { position: Qt.vector3d(0, 0.6, 0); s: ({kind: "roundbox", w: 22, h: 0.8, d: 30, r: 1, bv: 0.15}); materials: mt.pcb }
            Part { position: Qt.vector3d(0, 1.6, 2); s: ({kind: "roundbox", w: 20, h: 1.4, d: 22, r: 0.8, bv: 0.2}); materials: mt.steel }
            Decal { position: Qt.vector3d(0, 2.32, 2); w: 18; d: 20; tex: "tex/wifi.png"; rough: 0.55 }
            Screw { position: Qt.vector3d(0, 1, -13); mats: mt; r: 2 }
        }
        Part { materials: mt.cableBlack
               s: ({kind: "tube", a: 0.75, bb: 0.75, e: 2, seg: 12, fillet: 8,
                    path: [[sc.lp.wifi.x - 4, 7, sc.lp.wifi.z + 12], [sc.lp.wifi.x - 14, 7.5, sc.lp.wifi.z + 16], [-sc.lp.W / 2 + 6, 7.5, sc.lp.wifi.z], [-sc.lp.W / 2 + 5, 7.5, sc.lp.wifi.z - 24]]}) }
        Part { materials: mt.cableGrey
               s: ({kind: "tube", a: 0.75, bb: 0.75, e: 2, seg: 12, fillet: 8,
                    path: [[sc.lp.wifi.x + 4, 7, sc.lp.wifi.z + 12], [sc.lp.wifi.x - 6, 8, sc.lp.wifi.z + 20], [-sc.lp.W / 2 + 9, 8.5, sc.lp.wifi.z + 4], [-sc.lp.W / 2 + 8, 8.5, sc.lp.wifi.z - 24]]}) }

        // ================================================================ battery (its cells show when opened)
        Node {
            id: batN
            property string partKey: "battery"
            visible: sc.bat !== null
            position: Qt.vector3d(sc.lp.battery.x, sc.batLift, sc.lp.battery.z)
            readonly property real wrap: 1 - 0.88 * sc.open("battery")
            readonly property real charge: sc.batL && F.known(sc.batL.pct) ? sc.batL.pct / 100 : 0.6
            PrincipledMaterial { id: wrapM; baseColor: "#0A0A0B"; roughness: 0.6; opacity: batN.wrap; alphaMode: PrincipledMaterial.Blend; cullMode: Material.NoCulling }
            Part { y: 5.3; s: ({kind: "roundbox", w: sc.lp.battery.w, h: 7.4, d: sc.lp.battery.d, r: 4, bv: 1.2}); materials: wrapM }
            Decal { y: 9.02; w: sc.lp.battery.w - 4; d: sc.lp.battery.d - 3; tex: "tex/battery.png"; rough: 0.5; alpha: Math.pow(batN.wrap, 3) }
            Decal { position: Qt.vector3d(-sc.lp.battery.w * 0.2, 9.06, 0); w: sc.lp.battery.w * 0.42; d: sc.lp.battery.d * 0.6; rough: 0.55; alpha: Math.pow(batN.wrap, 3)
                    item: Rectangle { width: 900; height: 380; color: "#E8E8E4"
                        Column { x: 34; y: 26; spacing: 8
                            Text { text: Tr.t("Li-ion battery"); font.pixelSize: 44; font.bold: true; color: "#141416" }
                            Text { text: sc.bat ? F.join([sc.bat.design_wh ? sc.bat.design_wh + " Wh" : "", sc.lp.battery.cells + Tr.t(" cells")]) : ""; font.pixelSize: 32; color: "#333" }
                            Text { text: sc.bat ? F.join([sc.bat.health ? Tr.t("Health ") + sc.bat.health + "%" : "", sc.bat.cycles ? sc.bat.cycles + " " + Tr.t("cycles") : ""]) : ""; font.pixelSize: 28; color: "#555" }
                            Row { spacing: 3; Repeater { model: 60; Rectangle { width: index % 3 ? 4 : 7; height: 60; color: index % 6 === 2 ? "transparent" : "#141416" } } }
                        } } }
            Repeater3D {                                 // the cells, glowing with the charge
                model: sc.lp.battery.cells
                Node {
                    readonly property real cw: (sc.lp.battery.w - 8) / sc.lp.battery.cells - 3
                    position: Qt.vector3d(-sc.lp.battery.w / 2 + 4 + (index + 0.5) * (cw + 3), 5.2, 0)
                    Part { s: ({kind: "roundbox", w: cw, h: 6, d: sc.lp.battery.d - 8, r: 2.5, bv: 1.4}); materials: mt.cell }
                    Model { source: "#Rectangle"; eulerRotation.x: -90; y: 3.1; z: (sc.lp.battery.d - 14) / 2 * (1 - batN.charge)
                            scale: Qt.vector3d((cw - 6) / 100, (sc.lp.battery.d - 14) * batN.charge / 100, 1); opacity: sc.open("battery")
                            materials: PrincipledMaterial { baseColor: "#2DD4A0"; emissiveFactor: Qt.vector3d(0.05, 0.28, 0.19); roughness: 0.4; opacity: 0.55; alphaMode: PrincipledMaterial.Blend; cullMode: Material.NoCulling } }
                }
            }
            Halo { mats: mt; y: 9.4; w: sc.lp.battery.w; d: sc.lp.battery.d; r: 5; on: sc.hoverPart === "battery" || sc.openPart === "battery" }
        }
        Repeater3D { model: sc.lp.speakers
            Node { position: Qt.vector3d(modelData.x, 0, modelData.z)
                Part { y: 5.4; s: ({kind: "roundbox", w: modelData.w * 0.85, h: 7.6, d: modelData.d * 0.9, r: 4, bv: 1.5}); materials: mt.plasticDark }
                Part { y: 9.25; s: ({kind: "roundbox", w: modelData.w * 0.5, h: 0.3, d: modelData.d * 0.65, r: 3, bv: 0.1}); materials: mt.foam } } }

        // ================================================================ air: in through the fans, out through the fins
        ParticleSystem3D {
            id: air
            // stepped by the page's clock (Motion), not by the screen's refresh: running on its own it
            // drew the window at the full rate (144 Hz) for the whole time the 3D view was shown
            running: Motion.active && !Motion.reduced
            paused: true
            time: Math.round(Motion.t * 1000)
            visible: sc.flowReveal > 0.5 && sc.apart < 0.2 && sc.openPart === ""
            SpriteParticle3D { id: cool; sprite: Texture { source: "tex/dot.png" }
                               maxAmount: 600; color: "#5FB8FF"; colorVariation: Qt.vector4d(0.1, 0.1, 0.1, 0.3)
                               fadeInDuration: 300; fadeOutDuration: 400; blendMode: SpriteParticle3D.Screen; billboard: true; particleScale: 2.6 }
            SpriteParticle3D { id: warm; sprite: Texture { source: "tex/dot.png" }
                               maxAmount: 700; color: Qt.rgba(1, 0.55, 0.24, 0.35 + 0.4 * Math.max(sc.heat(sc.cpuL.temp), sc.heat(sc.gpuL.temp)))
                               colorVariation: Qt.vector4d(0.1, 0.1, 0.05, 0.2)
                               fadeInDuration: 200; fadeOutDuration: 500; blendMode: SpriteParticle3D.Screen; billboard: true; particleScale: 2.4 }
        }
        Repeater3D { model: sc.lp.fans
            ParticleEmitter3D { system: air; particle: cool; position: Qt.vector3d(modelData.x, 70, modelData.z); emitRate: 16 * sc.rps(index); lifeSpan: 900
                shape: ParticleShape3D { type: ParticleShape3D.Cylinder; extents: Qt.vector3d(modelData.R * 0.8, 2, modelData.R * 0.8) }
                velocity: TargetDirection3D { position: Qt.vector3d(modelData.x, 8, modelData.z); normalized: true; magnitude: 70; magnitudeVariation: 15 }
                particleScaleVariation: 0.4 } }
        Repeater3D { model: sc.lp.fins
            ParticleEmitter3D { system: air; particle: warm; position: Qt.vector3d(modelData.x, 11, modelData.z); emitRate: 20 * sc.rps(0) * (modelData.n / 60); lifeSpan: 1000
                shape: ParticleShape3D { type: ParticleShape3D.Cube
                                         extents: modelData.axis === "x" ? Qt.vector3d(modelData.len / 2, 3, 3) : Qt.vector3d(3, 3, modelData.len / 2) }
                velocity: VectorDirection3D { direction: modelData.axis === "x" ? Qt.vector3d(0, 2, -110) : Qt.vector3d(modelData.x < 0 ? -110 : 110, 2, 0)
                                              directionVariation: Qt.vector3d(8, 6, 15) }
                particleScaleVariation: 0.4; particleEndScale: 1.8 } }

        // the light scan of the intro
        Model { visible: sc.scan >= 0; source: "#Rectangle"; eulerRotation.x: -90; pickable: false
                position: Qt.vector3d(0, sc.lp.H + 0.5, -sc.lp.D / 2 + sc.lp.D * sc.scan); scale: Qt.vector3d(sc.lp.W / 100, 0.14, 1)
                materials: mt.halo }
    }

    // ================================================================ labels (on the screen)
    property bool viewReady: false
    Component.onCompleted: Qt.callLater(function () { sc.viewReady = true })
    function at(x, y, z) {
        if (!viewReady) return [0, 0]
        var dep = sc.fx + sc.fy + sc.fz + sc.pitchNow + sc.yawNow + sc.dist + view.width + view.height + sc.moduleLift + sc.batLift
        var p = view.mapFrom3DScene(Qt.vector3d(x, y, z))
        return [p.x, p.y]
    }
    readonly property var anchorsAt: {
        var f = lp.fans.length ? lp.fans[lp.fans.length - 1] : {x: 0, z: 0, R: 0}
        var g = lp.gpu || lp.cpu
        var out = {
            fans: at(f.x + f.R * 0.7, 13.5 + moduleLift, f.z),
            cpu: at(lp.cpu.x + 22, 9 + moduleLift, lp.cpu.z),
            gpu: at(g.x + 28, 9 + moduleLift, g.z),
            nvme: lp.m2.length ? at(lp.m2[0].x + 38, 6 + driveLift, lp.m2[0].z) : at(0, 0, 0),
            ram: lp.ram.length ? at(lp.ram[0].x + 34, 7 + ramLift, lp.ram[0].z + 16) : at(0, 0, 0),
            battery: at(lp.battery.x + lp.battery.w / 2 - 10, 9 + batLift, lp.battery.z)
        }
        return out
    }
    readonly property real lx: width - 176
    readonly property var want: ["fans", "cpu", "gpu", "nvme", "ram", "battery"].map(function (k) { return sc.anchorsAt[k][1] })
    readonly property var ly: D.spread(want, 64, 40, height - 70)
    readonly property real overK: labelReveal * (1 - focusK)
    readonly property var drives: (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    P2.LeaderLabel { px: sc.anchorsAt.fans[0]; py: sc.anchorsAt.fans[1]; ly: sc.ly[0]; lx: sc.lx; ex: sc.lx - 36; name: "Fans"; reveal: sc.overK
                  visible: sc.lp.fans.length > 0; hover: sc.hoverPart === "fans" ? 1 : 0
                  value: sc.fansL.length ? F.rpm(sc.fanAvg) : F.DASH
                  sub: sc.fansL.length ? (sc.fanAvg <= 0 ? Tr.t("stopped: the laptop is cool") : Tr.line(sc.fansL.map(function (v) { return Math.round(v) }).join(" / ") + " rpm"))
                                       : Tr.t("Speed not reported") }
    P2.LeaderLabel { px: sc.anchorsAt.cpu[0]; py: sc.anchorsAt.cpu[1]; ly: sc.ly[1]; lx: sc.lx; ex: sc.lx - 36; name: "CPU"; reveal: sc.overK; hover: sc.hoverPart === "cpu" ? 1 : 0
                  valueColor: Tokens.ypHeat; value: F.temp(sc.cpuL.temp); sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""]) }
    P2.LeaderLabel { visible: sc.lp.gpu !== null; px: sc.anchorsAt.gpu[0]; py: sc.anchorsAt.gpu[1]; ly: sc.ly[2]; lx: sc.lx; ex: sc.lx - 36; name: "GPU"; reveal: sc.overK
                  hover: sc.hoverPart === "gpu" ? 1 : 0
                  valueColor: Tokens.ypWarm; value: F.temp(sc.gpuL.temp); sub: F.join([F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : ""]) }
    P2.LeaderLabel { visible: sc.drives.length > 0; px: sc.anchorsAt.nvme[0]; py: sc.anchorsAt.nvme[1]; ly: sc.ly[3]; lx: sc.lx; ex: sc.lx - 36; reveal: sc.overK
                  hover: sc.hoverPart === "nvme" ? 1 : 0
                  readonly property var dd: sc.drives.length ? sc.drives[0] : ({})
                  readonly property var dl: sc.driveLive(dd)
                  name: (dd.kind === "nvme" ? "NVMe" : "SSD") + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
                  value: F.temp(dl.temp); sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb) }
    P2.LeaderLabel { visible: sc.lp.ram.length > 0; px: sc.anchorsAt.ram[0]; py: sc.anchorsAt.ram[1]; ly: sc.ly[4]; lx: sc.lx; ex: sc.lx - 36; name: "Memory"; reveal: sc.overK
                  hover: sc.hoverPart === "ram" ? 1 : 0
                  value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
                  sub: sc.sticks.length ? F.join([sc.sticks.length + " × " + sc.sticks[0].gb + " GB", sc.sticks[0].form || ""]) : "" }
    P2.LeaderLabel { visible: sc.bat !== null; px: sc.anchorsAt.battery[0]; py: sc.anchorsAt.battery[1]; ly: sc.ly[5]; lx: sc.lx; ex: sc.lx - 36; name: "Battery"; reveal: sc.overK
                  hover: sc.hoverPart === "battery" ? 1 : 0
                  valueColor: Tokens.accent; value: sc.batL ? F.pct(sc.batL.pct) : F.DASH
                  sub: !sc.batL ? "" : sc.batL.plugged ? Tr.t("Plugged in") : Tr.t("On battery") }

    // ---- an opened part: its numbers right next to it
    readonly property var tags: {
        var k = focusKey, out = []
        if (k === "cpu") {
            out.push({p: [lp.cpu.x - 6, 6, lp.cpu.z], t: F.cpuModel(cpuD), v: F.join([F.temp(cpuL.temp), F.known(cpuL.use) ? F.pct(cpuL.use) : ""]), c: Tokens.ypHeat})
            out.push({p: [lp.cpu.plate.x + 20, 8.4 + moduleLift, lp.cpu.plate.z], t: Tr.t("Heatsink"), v: "≈ " + F.temp(F.heatsink(cpuL.temp, cpuL.power, gpuL.temp, gpuL.power)), c: "#FFB070"})
            if (cpuD.cores) out.push({p: [lp.cpu.x + 20, 5.5, lp.cpu.z + 10], t: Tr.t("Cores"), v: cpuD.cores + (cpuD.threads ? " / " + cpuD.threads : ""), c: Tokens.ypText})
        } else if (k === "gpu" && lp.gpu) {
            var vr = gpuL.vram
            out.push({p: [lp.gpu.x, 6, lp.gpu.z], t: F.shortGpu(gpuD.name), v: F.join([F.temp(gpuL.temp), F.known(gpuL.use) ? F.pct(gpuL.use) : ""]), c: Tokens.ypWarm})
            out.push({p: [lp.gpu.x + 29, 5.8, lp.gpu.z - 9], t: Tr.t("Video memory"), v: vr && vr.length > 1 && vr[1] > 0 ? vr[0].toFixed(1) + " / " + Math.round(vr[1]) + " GB" : F.DASH, c: Tokens.ypText})
            out.push({p: [lp.gpu.plate.x + 26, 8.4 + moduleLift, lp.gpu.plate.z], t: Tr.t("Heatsink"), v: "≈ " + F.temp(F.heatsink(cpuL.temp, cpuL.power, gpuL.temp, gpuL.power)), c: "#FFB070"})
        } else if (k === "ram") {
            lp.ram.forEach(function (r, i) {
                if (r.stick) out.push({p: [r.x + 30, 8 + r.level * 4.6 + ramLift + 8 * focusK, r.z + 22], t: Tr.t("Slot ") + (i + 1),
                                       v: F.join([(r.stick.gb || "?") + " GB", r.stick.type, r.stick.speed ? r.stick.speed + " MT/s" : ""]), c: Tokens.ypText})
            })
            if (lv.ram) out.push({p: [lp.ram[0].x - 30, 8, lp.ram[0].z + 30], t: Tr.t("In use"), v: lv.ram.used.toFixed(1) + " / " + Math.round(lv.ram.total) + " GB", c: Tokens.accent})
        } else if (k === "nvme" && lp.m2.length && lp.m2[0].drive) {
            var dv = lp.m2[0].drive, dl = driveLive(dv)
            out.push({p: [lp.m2[0].x - 26, 8, lp.m2[0].z], t: dv.model || "NVMe", v: F.temp(dl.temp), c: Tokens.ypHeat})
            out.push({p: [lp.m2[0].x + 12, 13, lp.m2[0].z], t: Tr.t("Free"), v: F.known(dl.free_gb) ? F.size(dl.free_gb) : F.size(dv.size_gb), c: Tokens.ypText})
            out.push({p: [lp.m2[0].x + 30, 9, lp.m2[0].z + 6], t: Tr.t("Read / write"), v: F.mbs(dl.read) + " · " + F.mbs(dl.write), c: Tokens.accent})
        } else if (k === "battery" && bat) {
            out.push({p: [lp.battery.x - lp.battery.w / 4, 12 + batLift, lp.battery.z], t: Tr.t("Charge"), v: batL ? F.pct(batL.pct) : F.DASH, c: Tokens.accent})
            if (bat.health) out.push({p: [lp.battery.x + lp.battery.w / 4, 12 + batLift, lp.battery.z], t: Tr.t("Health"), v: bat.health + "%", c: Tokens.ypText})
            if (bat.cycles) out.push({p: [lp.battery.x + lp.battery.w / 2 - 20, 10 + batLift, lp.battery.z + 14], t: Tr.t("Cycles"), v: String(bat.cycles), c: Tokens.ypText})
        } else if (k === "fans") {
            lp.fans.forEach(function (f, i) {
                out.push({p: [f.x, 15 + moduleLift + 26 * focusK, f.z - f.R * 0.4], t: Tr.t("Fan ") + (i + 1), v: fansL.length ? F.rpm(i < fansL.length ? fansL[i] : fanAvg) : F.DASH, c: "#7FC8FF"})
            })
        }
        return out
    }
    Repeater {
        model: sc.tags
        Item {
            readonly property var p: sc.at(modelData.p[0], modelData.p[1], modelData.p[2])
            readonly property real dx: index % 2 ? -150 : 150
            x: p[0]; y: p[1]; z: 5
            opacity: sc.focusK
            visible: opacity > 0.01
            Rectangle { width: 8; height: 8; radius: 4; x: -4; y: -4; color: modelData.c }
            Rectangle { x: Math.min(0, parent.dx) + (parent.dx < 0 ? 6 : 0); y: -0.5; width: Math.abs(parent.dx) - 6; height: 1; color: Qt.rgba(1, 1, 1, 0.4) }
            Column { x: parent.dx > 0 ? parent.dx + 4 : parent.dx - width - 4; y: -22; spacing: 1
                Text { text: modelData.t; color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 1 }
                Text { text: modelData.v; color: modelData.c; font.family: Tokens.font; font.pixelSize: 19; font.weight: Font.Bold } }
        }
    }

    // ================================================================ pointer: hover, click, drag, wheel
    property string hoverHint: ""
    function partAt(x, y) {
        if (openPart === "" && x > width - 170) return ""
        var r = view.pick(x, y)
        var n = r.objectHit
        while (n) {
            if (n.partKey !== undefined && n.partKey !== "") return n.partKey
            n = n.parent
        }
        return ""
    }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton
        property real sx: 0; property real sy: 0; property real y0: 0; property real p0: 0
        cursorShape: sc.dragging ? Qt.ClosedHandCursor : sc.hoverPart !== "" ? Qt.PointingHandCursor : Qt.OpenHandCursor
        onPressed: function (m) { sx = m.x; sy = m.y; y0 = sc.userYaw; p0 = sc.userPitch }
        onPositionChanged: function (m) {
            if (pressed) {
                if (!sc.dragging && Math.abs(m.x - sx) + Math.abs(m.y - sy) > 5) sc.dragging = true
                if (sc.dragging) {
                    sc.userYaw = Math.max(-80, Math.min(80, y0 - (m.x - sx) * 0.35))
                    sc.userPitch = Math.max(-40, Math.min(30, p0 + (m.y - sy) * 0.25))
                }
                return
            }
            var k = sc.partAt(m.x, m.y)
            if (k !== sc.hoverPart) sc.hovered(k)
        }
        onReleased: function (m) {
            if (sc.dragging) { sc.dragging = false; return }
            var k = sc.partAt(m.x, m.y)
            if (k !== "") sc.picked(k, m.x, m.y)
        }
        onExited: sc.hovered("")
        onDoubleClicked: resetCam.restart()
        onWheel: function (w) { sc.userZoom = Math.max(0.7, Math.min(2.2, sc.userZoom * (w.angleDelta.y > 0 ? 1.08 : 1 / 1.08))) }
    }
    ParallelAnimation {
        id: resetCam
        NumberAnimation { target: sc; property: "userYaw"; to: 0; duration: 600; easing.type: Easing.InOutCubic }
        NumberAnimation { target: sc; property: "userPitch"; to: 0; duration: 600; easing.type: Easing.InOutCubic }
        NumberAnimation { target: sc; property: "userZoom"; to: 1; duration: 600; easing.type: Easing.InOutCubic }
    }

    // take apart / put together, the layout's name, the hint
    Rectangle {
        x: 0; y: 0; height: 32; width: tapRow.width + 22; radius: 9
        color: tapMouse.containsMouse ? Tokens.raised : Tokens.card; border.width: 1; border.color: sc.apart > 0.5 ? Tokens.accentA(0.6) : Tokens.lineStrong
        opacity: sc.labelReveal; visible: sc.openPart === ""
        Row { id: tapRow; anchors.centerIn: parent; spacing: 8
              Text { text: sc.apart > 0.5 ? "" : ""; color: Tokens.text; font.family: Tokens.iconFont; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
              Text { text: Tr.t(sc.apart > 0.5 ? "Put together" : "Take apart"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.DemiBold
                     anchors.verticalCenter: parent.verticalCenter } }
        MouseArea { id: tapMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: sc.apart = sc.apart > 0.5 ? 0 : 1 }
    }
    Text {
        x: 0; y: 40; visible: sc.openPart === ""; opacity: sc.labelReveal * 0.9
        text: Tr.line(Tr.t("Layout: ") + Tr.t(sc.lp.name || "Two fans, rear vents") + Tr.t(" (the usual layout of this model family)"))
        color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; visible: sc.openPart === ""
        text: Tr.t("Drag to turn · wheel to zoom · double-click to reset"); color: Tokens.dim; opacity: sc.labelReveal
        font.family: Tokens.font; font.pixelSize: 11
    }
}
