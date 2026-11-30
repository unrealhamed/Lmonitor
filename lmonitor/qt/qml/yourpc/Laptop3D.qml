import QtQuick
import Lmonitor
import "../components"
import "parts"
import "parts3d"
import "m3d.js" as M
import "draw.js" as D
import "fmt.js" as F

// Personalize > 3D view: the laptop in real 3D (perspective, parts at their heights, walls
// with depth), laid out like this laptop's family (lmonitor/data/chassis.json, picked from the
// model name). It opens with a camera swing, the bottom cover lifting off and a light scan;
// then fans turn at their real speed, heat and air move, it sways gently. Drag to turn, wheel
// to zoom, "Take apart" lifts the layers; click a part to look inside (same as the 2D view).
// Needs the graphics card's renderer (not shown with the software renderer).
Item {
    id: sc
    readonly property bool is3d: true
    property var hw: ({})
    property var live: null
    property var cards: ({})
    property string hoverPart: ""
    property string openPart: ""
    signal picked(string part, real x, real y)
    signal hovered(string part)
    readonly property var bounds: [0, 0, width, height]
    readonly property var boxes: ({})

    // ---- what this laptop has (2D layout data, same names)
    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property var drives: (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    readonly property var bat: hw.battery || null
    readonly property var batL: lv.battery || null
    readonly property var fansL: lv.fans || []
    readonly property real fanAvg: F.avg(fansL) || 0
    function fanRps(rpm) { return rpm === undefined || rpm === null ? 0.55 : rpm <= 0 ? 0 : Math.max(0.5, Math.min(2, rpm / 2400 * 1.6)) }
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }

    // ---- the layout of this family (or the common two-fan one)
    readonly property var tpl: hw.chassis && hw.chassis.laptop ? hw.chassis.laptop : ({
        case: [20, 40, 560, 380, 26], thick: 22, fans: [[118, 140, 52], [482, 140, 52]], fins: [[66, 74, 104, 14], [430, 74, 104, 14]],
        cpu: [222, 122, 56, 62], gpu: [318, 118, 66, 70], ram: [[180, 212, 110, 20], [180, 236, 110, 20]],
        m2: [[320, 222, 100, 16], [320, 250, 100, 16]], battery: [100, 312, 400, 84], cells: 4, speakers: [[40, 320, 44, 70], [516, 320, 44, 70]]})
    readonly property var cs: tpl.case
    readonly property real thick: tpl.thick || 22
    readonly property int slots: hw.ram ? Math.min(tpl.ram.length, Math.max(hw.ram.slots, sticks.length)) : 0

    // ---- camera
    property real yaw: -24
    property real pitch: 48
    property real zoom: 1
    property real userYaw: 0
    property real userPitch: 0
    property real userZoom: 1
    readonly property real sway: Motion.reduced || dragging ? 0 : 5 * Motion.wave(22)
    readonly property real fit: 1.16 * Math.min((width - 190) * 0.86 / (cs[2] + 40), height * 0.95 / (cs[3] + 60))
    readonly property real camX: cs[0] + cs[2] / 2
    readonly property real camY: cs[1] + cs[3] / 2
    property real focusX: camX
    property real focusY: camY
    readonly property var camM: M.camera(focusX, focusY, 0, yaw + userYaw + sway, Math.max(8, Math.min(72, pitch + userPitch)),
                                         fit * zoom * userZoom, 1700, (width - 190) * 0.5, height * 0.50)
    function at(x, y, z) { return M.apply(camM, x, y, z) }
    // opening a part: the camera glides to it and comes closer; "" = back to the whole laptop
    function focusPart(k) {
        var t = tpl, r = k === "fans" ? [t.fans[0][0], t.fans[0][1]] : k === "cpu" ? [t.cpu[0] + t.cpu[2] / 2, t.cpu[1] + t.cpu[3] / 2]
              : k === "gpu" ? [t.gpu[0] + t.gpu[2] / 2, t.gpu[1] + t.gpu[3] / 2] : k === "ram" ? [t.ram[0][0] + t.ram[0][2] / 2, t.ram[0][1] + 12]
              : k === "nvme" ? [t.m2[0][0] + t.m2[0][2] / 2, t.m2[0][1] + 8] : k === "battery" ? [t.battery[0] + t.battery[2] / 2, t.battery[1] + t.battery[3] / 2]
              : [camX, camY]
        flyX.to = r[0]; flyY.to = r[1]; flyZ.to = k === "" ? 1 : 2.1; flyP.to = k === "" ? 48 : 30
        fly.restart()
    }
    ParallelAnimation {
        id: fly
        NumberAnimation { id: flyX; target: sc; property: "focusX"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyY; target: sc; property: "focusY"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyZ; target: sc; property: "zoom"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
        NumberAnimation { id: flyP; target: sc; property: "pitch"; duration: Motion.reduced ? 1 : 950; easing.type: Easing.InOutCubic }
    }

    // ---- taking apart: each layer rises by its own amount
    property real apart: 0
    Behavior on apart { NumberAnimation { duration: Motion.reduced ? 0 : 900; easing.type: Easing.OutBack; easing.overshoot: 1.1 } }
    property real cover: 0                       // the bottom cover: 0 on .. 1 lifted away
    property real scan: -1                       // the light scan across the board (-1 = off)
    property real labelReveal: 1
    property real flowReveal: 1

    // ---- intro: camera swing from straight above, the cover lifts off, a light scan
    function introAll() {
        if (Motion.reduced) { cover = 1; yaw = -24; pitch = 48; zoom = 1; return }
        introAnim.restart()
    }
    function delayedLabels() { if (Motion.reduced) { labelReveal = 1; flowReveal = 1 } }
    SequentialAnimation {
        id: introAnim
        ScriptAction { script: { sc.yaw = 0; sc.pitch = 0; sc.zoom = 0.86; sc.cover = 0; sc.labelReveal = 0; sc.flowReveal = 0; sc.scan = -1 } }
        ParallelAnimation {
            NumberAnimation { target: sc; property: "pitch"; to: 48; duration: 1300; easing.type: Easing.InOutCubic }
            NumberAnimation { target: sc; property: "yaw"; to: -24; duration: 1500; easing.type: Easing.InOutCubic }
            NumberAnimation { target: sc; property: "zoom"; to: 1; duration: 1500; easing.type: Easing.OutCubic }
            SequentialAnimation {
                PauseAnimation { duration: 700 }
                NumberAnimation { target: sc; property: "cover"; to: 1; duration: 900; easing.type: Easing.InCubic }
            }
        }
        NumberAnimation { target: sc; property: "scan"; from: 0; to: 1; duration: 750; easing.type: Easing.InOutQuad }
        ScriptAction { script: sc.scan = -1 }
        ParallelAnimation {
            NumberAnimation { target: sc; property: "labelReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
            NumberAnimation { target: sc; property: "flowReveal"; to: 1; duration: 600 }
        }
    }

    // ---- the parts (draw order = back to front)
    readonly property var parts: {
        var p = []
        var c = tpl
        p.push({key: "battery", r: c.battery, z: 1, d: 11, up: 30, show: bat !== null})
        ;(c.speakers || []).forEach(function (s) { p.push({key: "", r: s, z: 1, d: 9, up: 18, show: true}) })
        for (var i = 0; i < slots; ++i) p.push({key: "ram", r: c.ram[i], z: 4, d: 3, up: 50, show: true, filled: i < sticks.length})
        for (var j = 0; j < Math.min(c.m2.length, Math.max(1, drives.length)); ++j)
            p.push({key: "nvme", r: c.m2[j], z: 4, d: 3, up: 50, show: drives.length > j})
        p.push({key: "cpu", r: c.cpu, z: 4, d: 3, up: 0, show: true})
        if (hasGpu) p.push({key: "gpu", r: c.gpu, z: 4, d: 3, up: 0, show: true})
        return p
    }
    function partUp(k) { var u = 0; for (var i = 0; i < parts.length; ++i) if (parts[i].key === k) u = parts[i].up; return u }

    // ================================================================ the world
    Item {
        id: world
        transform: Matrix4x4 { matrix: M.toQt(sc.camM) }

        // floor of the case (the inside of the bottom), with ribs
        Box3 {
            bx: sc.cs[0]; by: sc.cs[1]; bw: sc.cs[2]; bh: sc.cs[3]; z0: -6; depth: 6; radius: sc.cs[4]
            faceColor: Tokens.ypCase; edge: Tokens.ypLine; edgeWidth: 1.6
            Sketch { d: { var s = ""; for (var i = 0; i < 12; ++i) s += D.rect(40 + i * 42, 16, 2, sc.cs[3] - 32); return s }
                     fill: Tokens.ypInner; opacity: 0.6 }
        }
        // soft shadows of the parts on the floor (light from the front left)
        Repeater {
            model: sc.parts.concat([{r: [sc.tpl.fans[0][0] - sc.tpl.fans[0][2], sc.tpl.fans[0][1] - sc.tpl.fans[0][2], sc.tpl.fans[0][2] * 2, sc.tpl.fans[0][2] * 2], z: 1, d: 16, up: 130, show: true}])
            Rectangle {
                visible: modelData.show
                readonly property real h: modelData.z + modelData.d + modelData.up * sc.apart
                width: modelData.r[2] + 8; height: modelData.r[3] + 8; radius: 10
                color: "black"; opacity: 0.32 * Math.max(0.2, 1 - h / 200)
                transform: Matrix4x4 { matrix: M.toQt(M.faceTop(modelData.r[0] - 4 + h * 0.12, modelData.r[1] - 4 + h * 0.16, 0, 0, 0.2)) }
            }
        }
        // the case walls (back and sides; the front one is drawn last)
        Box3 { bx: sc.cs[0]; by: sc.cs[1]; bw: sc.cs[2]; bh: sc.cs[3]; z0: 0; depth: sc.thick; radius: sc.cs[4]
               showTop: false; showFront: false; side: Tokens.light ? "#C9D0D8" : "#1C222B" }
        // the main board
        Box3 {
            id: boardBox
            bx: sc.cs[0] + 40; by: sc.cs[1] + 30; bw: sc.cs[2] - 80; bh: sc.tpl.battery[1] - sc.cs[1] - 40
            z0: 2; depth: 2; radius: 6; faceColor: Tokens.ypBoard; side: Tokens.ypPcb; edge: Tokens.ypLine
            Sketch { d: D.traces(0, 0, boardBox.bw, boardBox.bh, 24); stroke: Tokens.ypTrace }
            Glow { x: sc.tpl.cpu[0] + sc.tpl.cpu[2] / 2 - boardBox.bx - radius; y: sc.tpl.cpu[1] + sc.tpl.cpu[3] / 2 - boardBox.by - radius; radius: 90
                   color: Tokens.ypHeat; period: 3000; strength: F.known(sc.cpuL.temp) ? Math.max(0.3, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.35 }
            Glow { visible: sc.hasGpu; x: sc.tpl.gpu[0] + sc.tpl.gpu[2] / 2 - boardBox.bx - radius; y: sc.tpl.gpu[1] + sc.tpl.gpu[3] / 2 - boardBox.by - radius; radius: 90
                   color: Tokens.ypWarm; period: 4200; strength: F.known(sc.gpuL.temp) ? Math.max(0.25, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.3 }
        }
        // the parts on the board
        Repeater {
            model: sc.parts
            Box3 {
                visible: modelData.show
                readonly property bool hot: sc.hoverPart !== "" && sc.hoverPart === modelData.key
                bx: modelData.r[0]; by: modelData.r[1]; bw: modelData.r[2]; bh: modelData.r[3]
                z0: modelData.z; depth: modelData.d
                lift: modelData.up * sc.apart + (hot ? 6 : 0)
                Behavior on lift { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                radius: modelData.key === "battery" ? 12 : 3
                faceColor: modelData.key === "battery" ? (Tokens.light ? "#E6EAF0" : "#161B22")
                   : modelData.key === "" ? (Tokens.light ? "#D9DEE5" : "#181D25")
                   : modelData.filled === false ? "transparent" : Tokens.ypPartHi
                edge: hot ? Tokens.accent : Tokens.ypLineHi; edgeWidth: hot ? 2 : 1
                // what is printed / mounted on top
                Repeater {            // battery cells + charge line
                    model: modelData.key === "battery" ? sc.tpl.cells : 0
                    Rectangle { x: 12 + index * (parent.width - 24) / sc.tpl.cells; y: 10; width: (parent.width - 24) / sc.tpl.cells - 8; height: parent.height - 20
                                radius: 8; color: Tokens.light ? "#DDE2E9" : "#1C222B"; border.width: 1; border.color: Tokens.ypPartHi }
                }
                Rectangle { visible: modelData.key === "battery"; x: 12; y: parent.height - 12; height: 4; radius: 2; color: Tokens.accent
                            width: sc.batL && F.known(sc.batL.pct) ? (parent.width - 24) * sc.batL.pct / 100 : 0 }
                Repeater {            // memory chips
                    model: modelData.key === "ram" && modelData.filled ? 4 : 0
                    Rectangle { x: 6 + index * (parent.width - 12) / 4; y: 4; width: (parent.width - 12) / 4 - 6; height: parent.height - 8; radius: 1.5
                                color: Tokens.light ? "#C7CED8" : "#1A1F28" }
                }
                Rectangle { visible: modelData.key === "nvme"; x: 4; y: 4; width: 34; height: parent.height - 8; radius: 1; color: Tokens.light ? "#C7CED8" : "#1A1F28" }
                Rectangle { visible: modelData.key === "cpu" || modelData.key === "gpu"
                            anchors.centerIn: parent; width: parent.width * 0.56; height: parent.height * 0.56; radius: 3
                            color: Motion.mix(Qt.color(Tokens.ypChip), modelData.key === "cpu" ? Tokens.ypHeat : Tokens.ypWarm,
                                              0.25 + 0.35 * Motion.breathe(2.4, modelData.key === "gpu" ? 0.4 : 0)) }
                Text { visible: modelData.key === "cpu" || modelData.key === "gpu"; anchors.centerIn: parent
                       text: modelData.key.toUpperCase(); color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 9; font.weight: Font.Black }
                Repeater {            // speaker grille
                    model: modelData.key === "" ? 6 : 0
                    Rectangle { x: 6; y: 8 + index * (parent.height - 16) / 6; width: parent.width - 12; height: 2; radius: 1; color: Tokens.ypHole }
                }
            }
        }
        // copper plates on the chips and the heatpipes (one plane above the board)
        Item {
            id: pipes
            readonly property real pz: 10 + 90 * sc.apart
            transform: Matrix4x4 { matrix: M.toQt(M.faceTop(0, 0, 0, 0, pipes.pz)) }
            Rectangle { x: sc.tpl.cpu[0] + 4; y: sc.tpl.cpu[1] + 4; width: sc.tpl.cpu[2] - 8; height: sc.tpl.cpu[3] - 8; radius: 4; color: "#A86B42"; opacity: 0.92 }
            Rectangle { visible: sc.hasGpu; x: sc.tpl.gpu[0] + 4; y: sc.tpl.gpu[1] + 4; width: sc.tpl.gpu[2] - 8; height: sc.tpl.gpu[3] - 8; radius: 4; color: "#A86B42"; opacity: 0.92 }
            Repeater {
                model: {
                    var f = sc.tpl.fans, c = sc.tpl.cpu, g = sc.hasGpu ? sc.tpl.gpu : sc.tpl.cpu
                    var lx = f[0][0] + f[0][2] * 0.7, rx = f[f.length - 1][0] - f[f.length - 1][2] * 0.7
                    var cx = c[0] + c[2] / 2, gx = g[0] + g[2] / 2, y0 = c[1] + c[3] / 2
                    return ["M" + lx + "," + (y0 - 22) + " C" + (lx + 40) + "," + (y0 - 22) + " " + (cx - 40) + "," + (y0 - 4) + " " + cx + "," + (y0 - 4) + " L" + gx + "," + (y0 - 4) + " C" + (gx + 40) + "," + (y0 - 4) + " " + (rx - 40) + "," + (y0 - 22) + " " + rx + "," + (y0 - 22),
                            "M" + lx + "," + (y0 - 4) + " C" + (lx + 40) + "," + (y0 - 4) + " " + (cx - 40) + "," + (y0 + 14) + " " + cx + "," + (y0 + 14) + " L" + gx + "," + (y0 + 14) + " C" + (gx + 40) + "," + (y0 + 14) + " " + (rx - 40) + "," + (y0 - 4) + " " + rx + "," + (y0 - 4),
                            "M" + lx + "," + (y0 + 14) + " C" + (lx + 30) + "," + (y0 + 14) + " " + (cx - 30) + "," + (y0 + 34) + " " + cx + "," + (y0 + 34) + " C" + (cx + 60) + "," + (y0 + 34) + " " + (gx - 20) + "," + (y0 + 40) + " " + gx + "," + (y0 + 34)]
                }
                Item {
                    Sketch { d: modelData; stroke: Tokens.ypCopperB; sw: 7 }
                    Sketch { d: modelData; stroke: Tokens.ypCopperA; sw: 3.6; opacity: 0.85 }
                    HeatDash { d: modelData }
                }
            }
        }
        // fin stacks and fans (tallest)
        Repeater {
            model: sc.tpl.fins
            Box3 { bx: modelData[0]; by: modelData[1]; bw: modelData[2]; bh: modelData[3]; z0: 1; depth: 16; lift: 120 * sc.apart; radius: 2
                   faceColor: Tokens.ypPart; edge: Tokens.ypLine
                   Sketch { d: modelData[2] > modelData[3] ? D.fins(1, 1, modelData[2] - 2, modelData[3] - 2, 4, 1.4, true)
                                                           : D.fins(1, 1, modelData[2] - 2, modelData[3] - 2, 4, 1.4, false)
                            fill: Tokens.ypChip } }
        }
        Repeater {
            model: sc.tpl.fans
            Box3 {
                id: fanBox
                readonly property bool hot: sc.hoverPart === "fans"
                bx: modelData[0] - modelData[2] - 6; by: modelData[1] - modelData[2] - 6; bw: 2 * modelData[2] + 12; bh: 2 * modelData[2] + 12
                z0: 1; depth: 16; lift: 130 * sc.apart + (hot ? 6 : 0); radius: modelData[2] + 6
                Behavior on lift { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                faceColor: Tokens.ypCase; side: Tokens.light ? "#BFC7D1" : "#1A2028"; edge: hot ? Tokens.accent : Tokens.ypLineHi; edgeWidth: hot ? 2 : 1
                Fan { x: 6; y: 6; r: modelData[2]; blades: 13
                      rps: sc.fanRps(sc.fansL.length ? sc.fansL[Math.min(index, sc.fansL.length - 1)] : undefined) * (index ? 1.04 : 1) }
            }
        }
        // air: rises out of each fan and leaves through the back
        Repeater {
            model: Motion.reduced ? [] : sc.tpl.fans
            Item {
                id: air
                readonly property var f: modelData
                readonly property real spd: !sc.fansL.length ? 1 : sc.fanAvg <= 0 ? 0.3 : Math.max(0.6, Math.min(1.8, sc.fanAvg / 2400))
                property real ph: index * 0.37
                Connections { target: Motion; function onStepped(dt) { air.ph = (air.ph + dt * 0.45 * air.spd) % 1 } }
                Repeater {
                    model: 5
                    Rectangle {
                        readonly property real t: (air.ph + index / 5) % 1
                        readonly property real px: air.f[0] + Math.sin(t * 6.3 + index) * 10
                        readonly property real py: air.f[1] - t * (air.f[1] - sc.cs[1] + 40)
                        readonly property real pz: 18 + 130 * sc.apart + t * 46
                        width: 7; height: 7; radius: 3.5
                        color: Motion.mix(Tokens.ypRead, Tokens.ypHot, Math.min(1, t * 1.4))
                        opacity: sc.flowReveal * (t < 0.15 ? t / 0.15 : t > 0.8 ? (1 - t) / 0.2 : 1) * 0.9
                        transform: Matrix4x4 { matrix: M.toQt(M.faceTop(px - 3.5, py - 3.5, 0, 0, pz)) }
                    }
                }
            }
        }
        // the front wall of the case
        Box3 { bx: sc.cs[0]; by: sc.cs[1]; bw: sc.cs[2]; bh: sc.cs[3]; z0: 0; depth: sc.thick; radius: sc.cs[4]
               showTop: false; showBack: false; showLeft: false; showRight: false; side: Tokens.light ? "#C3CAD3" : "#202733" }
        // the bottom cover: closed at first, then lifts off and fades (intro)
        Box3 {
            visible: sc.cover < 0.999
            opacity: 1 - sc.cover
            bx: sc.cs[0]; by: sc.cs[1]; bw: sc.cs[2]; bh: sc.cs[3]; z0: sc.thick + 220 * sc.cover * sc.cover; depth: 3; radius: sc.cs[4]
            faceColor: Tokens.light ? "#E4E8EE" : "#151A21"; edge: Tokens.ypLineHi
            Sketch { d: { var s = ""; for (var i = 0; i < 26; ++i) s += D.rect(60 + i * 17, 40, 8, 120); return s } fill: Tokens.ypHole; opacity: 0.8 }
            Repeater { model: [[30, 30], [sc.cs[2] - 60, 30], [30, sc.cs[3] - 60], [sc.cs[2] - 60, sc.cs[3] - 60]]
                       Rectangle { x: modelData[0]; y: modelData[1]; width: 30; height: 30; radius: 15; color: Tokens.ypHole } }
            Text { anchors.centerIn: parent; anchors.verticalCenterOffset: 60; text: (sc.hw.system && sc.hw.system.family) || ""
                   color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 16; font.weight: Font.Bold; font.letterSpacing: 2 }
        }
        // the light scan (intro)
        Rectangle {
            visible: sc.scan >= 0
            width: sc.cs[2] - 20; height: 26
            transform: Matrix4x4 { matrix: M.toQt(M.faceTop(sc.cs[0] + 10, sc.cs[1] + (sc.cs[3] - 26) * sc.scan, 0, 0, sc.thick + 2)) }
            gradient: Gradient {
                GradientStop { position: 0; color: Tokens.accentA(0) }
                GradientStop { position: 0.8; color: Tokens.accentA(0.35) }
                GradientStop { position: 1; color: Qt.rgba(0.72, 1, 0.9, 0.95) }
            }
        }
    }

    // ================================================================ labels (on the screen)
    readonly property var anchorsAt: {
        var t = tpl, f = t.fans[t.fans.length - 1]
        var a = [["fans", f[0] + f[2], f[1], 17 + 130 * apart], ["cpu", t.cpu[0] + t.cpu[2], t.cpu[1] + t.cpu[3] / 2, 7],
                 ["gpu", t.gpu[0] + t.gpu[2], t.gpu[1] + t.gpu[3] / 2, 7], ["nvme", t.m2[0][0] + t.m2[0][2], t.m2[0][1] + 8, 7 + 50 * apart],
                 ["ram", t.ram[0][0] + t.ram[0][2], t.ram[0][1] + 10, 7 + 50 * apart], ["battery", t.battery[0] + t.battery[2], t.battery[1] + t.battery[3] / 2, 12 + 30 * apart]]
        var out = {}
        for (var i = 0; i < a.length; ++i) out[a[i][0]] = at(a[i][1], a[i][2], a[i][3])
        return out
    }
    readonly property real lx: width - 176
    readonly property var want: ["fans", "cpu", "gpu", "nvme", "ram", "battery"].map(function (k) { return sc.anchorsAt[k][1] })
    readonly property var ly: D.spread(want, 64, 40, height - 70)
    LeaderLabel { px: sc.anchorsAt.fans[0]; py: sc.anchorsAt.fans[1]; ly: sc.ly[0]; lx: sc.lx; ex: sc.lx - 36; name: "Fans"; reveal: sc.labelReveal
                  value: sc.fansL.length ? F.rpm(sc.fanAvg) : F.DASH
                  sub: sc.fansL.length ? (sc.fanAvg <= 0 ? Tr.t("stopped: the laptop is cool") : Tr.line(sc.fansL.map(function (v) { return Math.round(v) }).join(" / ") + " rpm"))
                                       : Tr.t("Speed not reported") }
    LeaderLabel { px: sc.anchorsAt.cpu[0]; py: sc.anchorsAt.cpu[1]; ly: sc.ly[1]; lx: sc.lx; ex: sc.lx - 36; name: "CPU"; reveal: sc.labelReveal
                  valueColor: Tokens.ypHeat; value: F.temp(sc.cpuL.temp); sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""]) }
    LeaderLabel { visible: sc.hasGpu; px: sc.anchorsAt.gpu[0]; py: sc.anchorsAt.gpu[1]; ly: sc.ly[2]; lx: sc.lx; ex: sc.lx - 36; name: "GPU"; reveal: sc.labelReveal
                  valueColor: Tokens.ypWarm; value: F.temp(sc.gpuL.temp); sub: F.join([F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : ""]) }
    LeaderLabel { visible: sc.drives.length > 0; px: sc.anchorsAt.nvme[0]; py: sc.anchorsAt.nvme[1]; ly: sc.ly[3]; lx: sc.lx; ex: sc.lx - 36; reveal: sc.labelReveal
                  readonly property var dd: sc.drives.length ? sc.drives[0] : ({})
                  readonly property var dl: sc.driveLive(dd)
                  name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
                  value: F.temp(dl.temp); sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb) }
    LeaderLabel { visible: sc.slots > 0; px: sc.anchorsAt.ram[0]; py: sc.anchorsAt.ram[1]; ly: sc.ly[4]; lx: sc.lx; ex: sc.lx - 36; name: "Memory"; reveal: sc.labelReveal
                  value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
                  sub: sc.sticks.length ? F.join([sc.sticks.length + " × " + sc.sticks[0].gb + " GB", sc.sticks[0].form || ""]) : "" }
    LeaderLabel { visible: sc.bat !== null; px: sc.anchorsAt.battery[0]; py: sc.anchorsAt.battery[1]; ly: sc.ly[5]; lx: sc.lx; ex: sc.lx - 36; name: "Battery"; reveal: sc.labelReveal
                  valueColor: Tokens.accent; value: sc.batL ? F.pct(sc.batL.pct) : F.DASH
                  sub: !sc.batL ? "" : sc.batL.plugged ? Tr.t("Plugged in") : Tr.t("On battery") }

    // ================================================================ pointer: hover, click, drag, wheel
    property bool dragging: false
    function topPoly(r, z) { return [at(r[0], r[1], z), at(r[0] + r[2], r[1], z), at(r[0] + r[2], r[1] + r[3], z), at(r[0], r[1] + r[3], z)] }
    function partAt(px, py) {
        var t = tpl
        for (var i = 0; i < t.fans.length; ++i) {
            var f = t.fans[i]
            if (M.inPoly(topPoly([f[0] - f[2], f[1] - f[2], 2 * f[2], 2 * f[2]], 17 + 130 * apart), px, py)) return "fans"
        }
        for (var j = parts.length - 1; j >= 0; --j) {
            var p = parts[j]
            if (!p.show || p.key === "") continue
            if (M.inPoly(topPoly(p.r, p.z + p.d + p.up * apart), px, py)) return p.key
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
                    sc.userYaw = Math.max(-70, Math.min(70, y0 + (m.x - sx) * 0.35))
                    sc.userPitch = Math.max(-38, Math.min(22, p0 + (m.y - sy) * 0.25))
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
        onDoubleClicked: { resetCam.restart() }
        onWheel: function (w) { sc.userZoom = Math.max(0.7, Math.min(1.7, sc.userZoom * (w.angleDelta.y > 0 ? 1.08 : 1 / 1.08))) }
    }
    ParallelAnimation {
        id: resetCam
        NumberAnimation { target: sc; property: "userYaw"; to: 0; duration: 600; easing.type: Easing.InOutCubic }
        NumberAnimation { target: sc; property: "userPitch"; to: 0; duration: 600; easing.type: Easing.InOutCubic }
        NumberAnimation { target: sc; property: "userZoom"; to: 1; duration: 600; easing.type: Easing.InOutCubic }
    }

    // take apart / put together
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
    Text {                                       // which layout this is (the family's usual one)
        x: 0; y: 40; visible: sc.openPart === ""; opacity: sc.labelReveal * 0.9
        text: Tr.line(Tr.t("Layout: ") + Tr.t(sc.tpl.name || "Two fans, rear vents") + Tr.t(" (the usual layout of this model family)"))
        color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11
    }
    Text {
        anchors.right: parent.right; anchors.bottom: parent.bottom; visible: sc.openPart === ""
        text: Tr.t("Drag to turn · wheel to zoom · double-click to reset"); color: Tokens.dim; opacity: sc.labelReveal
        font.family: Tokens.font; font.pixelSize: 11
    }
}
