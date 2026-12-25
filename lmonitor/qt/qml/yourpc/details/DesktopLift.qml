import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../lift.js" as L
import "../fmt.js" as F

// Desktop: the processor's cooler or the graphics card lifted out of the case, then in its layers (1.43.0, approved picture
// docs/design/desktop-lift.html). The map itself leans back and its own cooler / card goes up (DesktopScene); here is only what
// is seen then. Made when a part is opened, gone after.
Item {
    id: lf
    property var scene
    property Item underC                    // behind the lifted cooler
    property Item underG                    // behind the lifted card
    property Item over                      // in front of all
    readonly property var rig: scene.rig
    readonly property var c: rig.c
    readonly property bool gpu: scene.onCard
    readonly property real deep: c.b                                  // 0..1: the second step
    readonly property var r: scene.cpuR
    readonly property var m: L.mid(r)
    readonly property var k: scene.cardR
    readonly property var chipR: [k[0] + k[2] / 2 - 23, k[1] + 24, 46, 46]        // the graphics chip on its board
    readonly property var cd: scene.cpuD
    readonly property var lvC: scene.cpuL
    readonly property var lvG: scene.gpuL
    readonly property var loads: (scene.lv.cores || []).map(function (q) { return q.load })
    readonly property int small: cd.e_cores || 0
    readonly property int big: small ? cd.p_cores || 4 : cd.cores || loads.length || 4
    readonly property real vram: lvG.vram && lvG.vram[1] ? lvG.vram[0] / lvG.vram[1] : 0
    readonly property color memC: Tokens.light ? Tokens.ypDie : "#20262F"
    readonly property color pasteC: Tokens.light ? "#8D97A5" : "#9AA4B2"

    component Flat: Item { property real z0: 0; y: -z0 * lf.rig.rise }
    component Pcb: Slab { property real gx: 0; property real gy: 0; rig: lf.rig; fill: lf.scene.boardC; line: Tokens.ypEdge
                          Item { x: box[0] + 3; y: box[1] + 3; width: box[2] - 6; height: box[3] - 6; clip: true
                                 Sketch { x: -parent.x; y: -parent.y; stroke: lf.scene.traceC; d: D.traces(gx, gy, box[0] + box[2] + 24 - gx, box[1] + box[3] + 24 - gy, 24) } } }

    Item {
        parent: lf.underC; visible: !lf.gpu
        // ---- what stays: the socket; close up only its piece of the board
        Level {
            rig: lf.rig; n: 4
            Pcb { visible: lf.deep > 0; opacity: L.cl(lf.deep * 6); box: [lf.m[0] - 62, lf.m[1] - 60, 124, 120]; z0: -4; high: 6.4; r: 9; gx: 160; gy: 68 }
            Rectangle {                                     // the shade of the cooler just above
                x: lf.scene.coolR[0]; y: lf.scene.coolR[1] + 12 * lf.c.lift; width: lf.scene.coolR[2]; height: lf.scene.coolR[3]; radius: lf.scene.water ? width / 2 : 6; color: "black"
                opacity: 0.4 * lf.c.k * (1 - L.cl(lf.c.lift * 1.4)); visible: opacity > 0.004
            }
            Flat {
                z0: 2.5
                Rectangle { x: lf.r[0] - 9; y: lf.r[1] - 9; width: 78; height: 78; radius: 5; color: Tokens.light ? Tokens.ypPartHi : Tokens.ypPart; border.width: 1; border.color: Tokens.ypEdge }
                Rectangle { x: lf.r[0]; y: lf.r[1]; width: 60; height: 60; radius: 3; color: Tokens.ypSlot; border.width: 0.8; border.color: Tokens.ypLineHi }
                Sketch { visible: lf.deep > 0.1; d: visible ? D.pins(lf.r[0], lf.r[1], 60, 60, 4, 1, 9) : ""; fill: Tokens.ypCaps }
                Repeater { model: lf.scene.bolts
                           Rectangle { x: modelData[0] - 4; y: modelData[1] - 4; width: 8; height: 8; radius: 4; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypEdge
                                       Rectangle { anchors.centerIn: parent; width: 3.4; height: 3.4; radius: 1.7; color: Tokens.ypHole } } }
            }
        }
        // ---- the chip with its cores, each filled as far as it works right now
        Level {
            rig: lf.rig; n: 3; show: lf.deep > 0 ? 1 : 0
            Slab { rig: lf.rig; box: lf.r; z0: 2.6; high: 1.8; r: 3; fill: Tokens.ypPcb; line: Tokens.ypPcbLine; lw: 0.8
                   Sketch { fill: Tokens.ypCopperA; d: { var s = ""; for (var i = 0; i < 9; ++i) s += D.rect(lf.r[0] + 5 + i * 5.8, lf.r[1] + 3, 3, 2) + D.rect(lf.r[0] + 5 + i * 5.8, lf.r[1] + 55, 3, 2); return s } } }
            Slab { rig: lf.rig; box: [lf.r[0] + 7, lf.r[1] + 9, 46, 42]; z0: 4.4; high: 1.6; r: 2; fill: lf.scene.inner; line: Tokens.tint(Tokens.cpu, 0.9); lw: 0.8
                   Cores { x: lf.r[0] + 8.5; y: lf.r[1] + 10.5; width: 43; height: 39; loads: lf.loads; big: lf.big; small: lf.small; tone: Tokens.cpu
                           cols: lf.small ? 2 : lf.big > 6 ? 4 : lf.big > 4 ? 3 : 2; smallCols: 3; gap: lf.big + lf.small > 16 ? 0.7 : 1 } }
        }
        // ---- its metal lid
        Level {
            rig: lf.rig; n: 2
            Slab { visible: lf.deep === 0; rig: lf.rig; box: lf.r; z0: 2.6; high: 1.6; r: 3; fill: Tokens.ypPcb; line: Tokens.ypPcbLine; lw: 0.8 }
            Slab { rig: lf.rig; box: [lf.r[0] + 3, lf.r[1] + 3, 54, 54]; z0: 4.2; high: 3; r: 6; line: Tokens.light ? "#9CA6B3" : "#7A8698"; lw: 0.8
                   shade: Gradient { GradientStop { position: 0; color: Tokens.light ? "#EEF1F5" : "#5A6473" } GradientStop { position: 0.55; color: Tokens.light ? "#C2CAD4" : "#353C47" } GradientStop { position: 1; color: Tokens.light ? "#D9DFE6" : "#454E5B" } }
                   Text { x: lf.r[0] + 5; y: lf.r[1] + 20; width: 50; horizontalAlignment: Text.AlignHCenter; text: lf.cd.brand || "CPU"; color: Tokens.light ? "#3A4350" : "#E1E6EE"
                          font.family: Tokens.font; font.pixelSize: 8; font.weight: Font.ExtraBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 5 }
                   Text { x: lf.r[0] + 5; y: lf.r[1] + 31; width: 50; horizontalAlignment: Text.AlignHCenter; text: (lf.cd.model || "").toUpperCase(); color: Tokens.light ? "#5B6574" : "#B4BDCA"
                          font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.DemiBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 4 } }
        }
        Level {
            rig: lf.rig; n: 1; show: lf.c.lift > 0 ? L.mix(L.mix(0.95, 0.45, L.cl((lf.rig.t - 0.75) * 4)), 1, L.cl(lf.deep * 4)) : 0
            Paste { rig: lf.rig; z0: 7.6; box: [lf.m[0] - 22, lf.m[1] - 22, 44, 44] }
        }
        Repeater {                                           // the paste draws threads while the cooler comes off
            id: threads
            readonly property real u: L.cl((lf.rig.t - 0.4) / 0.6)
            readonly property real a: !Motion.reduced && lf.rig.goal > 0 ? L.cl(u * 9) * L.cl((0.5 - u) * 6) : 0
            model: a > 0 ? 7 : 0
            Rectangle {
                readonly property real px: lf.m[0] + (index % 4 - 1.5) * 9
                readonly property real py: lf.m[1] + (index % 3 - 1) * 12
                readonly property var p0: L.pt(lf.c, 4, px, py, 8)
                readonly property var p1: L.pt(lf.c, 0, px, py, 0)
                x: p0[0] - 1.2; y: p1[1]; width: 2.4; height: Math.max(0, p0[1] - p1[1]); radius: 1.2; color: lf.pasteC; opacity: threads.a
            }
        }
        Sketch {                                             // thin lines: here the screws go back in
            visible: opacity > 0.01; opacity: 0.5 * L.cl((lf.c.lift - 0.5) * 2) * (lf.rig.hot < 0 ? 1 : 0.35); stroke: Tokens.ypDim; dash: [3, 5]
            d: { if (lf.c.lift < 0.5 || lf.gpu) return ""
                 var s = ""
                 lf.scene.bolts.forEach(function (q, i) { if (lf.c.z > 0.4 && i < 2) return
                     var a = L.pt(lf.c, 0, q[0], q[1], 0), b = L.pt(lf.c, 4, q[0], q[1], 3); s += "M" + D.f(a[0]) + "," + D.f(a[1]) + " V" + D.f(b[1]) + " " })
                 return s }
        }
        Repeater {                                           // the heat on its way up
            model: lf.rig.goal === 1 && lf.rig.t > 0.85 ? 1 : 0
            Airflow {
                readonly property var p0: L.pt(L.processor(1, lf.r), 4, lf.m[0], lf.m[1], 8)
                readonly property var p1: L.pt(L.processor(1, lf.r), 0, lf.m[0], lf.m[1], 0)
                d: "M" + p0[0] + "," + (p0[1] - 14) + " L" + p1[0] + "," + (p1[1] + 34); reach: 999; count: 3; duration: 2.8
            }
        }
    }

    Item {
        parent: lf.underG; visible: lf.gpu
        Level {                                              // its empty slot is in shade as long as the card is just above
            rig: lf.rig; n: 4; show: lf.scene.restK
            Rectangle { x: lf.k[0]; y: lf.k[1] + 12 * lf.c.lift; width: lf.k[2]; height: lf.k[3]; radius: 10; color: "black"
                        opacity: 0.4 * lf.c.k * (1 - L.cl(lf.c.lift * 1.4)); visible: opacity > 0.004 }
        }
        // ---- the back plate
        Level {
            rig: lf.rig; n: 3
            CardCover.Ports { rig: lf.rig; card: lf.k }
            Slab { rig: lf.rig; box: lf.k; high: 3; r: 8; fill: Tokens.light ? "#D5DCE5" : "#20262F"; line: Tokens.light ? "#7C899C" : "#59636F"; lw: 1.1
                   Sketch { fill: Tokens.light ? "#8492A5" : "#0B0E12"; d: D.fins(lf.k[0] + 12, lf.k[1] + 14, 68, lf.k[3] - 28, 5.4, 2.8, true) }       // the open end: air goes straight through
                   Sketch { stroke: lf.scene.cardC; d: "M" + (lf.k[0] + lf.k[2] * 0.36) + "," + (lf.k[1] + lf.k[3] - 10) + " L" + (lf.k[0] + lf.k[2] * 0.42) + "," + (lf.k[1] + 10) + " h4 L" + (lf.k[0] + lf.k[2] * 0.38) + "," + (lf.k[1] + lf.k[3] - 10) + " Z" }
                   Text { x: lf.k[0] + lf.k[2] * 0.45; y: lf.k[1] + lf.k[3] - 25; width: lf.k[2] * 0.55 - 14; horizontalAlignment: Text.AlignRight; text: F.cardName(lf.scene.gpuD.name); color: Tokens.light ? "#3A4350" : "#C7CDD8"
                          font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.ExtraBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 6 }
                   Repeater { model: [[-6, -6], [52, -6], [-6, 52], [52, 52]]
                              Rectangle { x: lf.chipR[0] + modelData[0] - 3; y: lf.chipR[1] + modelData[1] - 3; width: 6; height: 6; radius: 3; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypEdge
                                          Rectangle { anchors.centerIn: parent; width: 2.4; height: 2.4; radius: 1.2; color: Tokens.ypHole } } } }
        }
        // ---- its board: the chip, filled as far as it works; the memory, as far as it is used
        Level {
            rig: lf.rig; n: 2
            Pcb { box: [lf.k[0] + 4, lf.k[1] + 2, lf.k[2] - 6, lf.k[3] - 4]; z0: 2.6; high: 2.4; r: 5; gx: lf.k[0]; gy: lf.k[1] - 6
            }
            CardCover.Edge { rig: lf.rig; card: lf.k; z0: 3 }
            Repeater { model: 6
                       Slab { readonly property real xx: lf.k[0] + 14 + index * 11; visible: xx + 9 < lf.chipR[0] - 34; rig: lf.rig; box: [xx, lf.k[1] + 14, 8, 20]; z0: 5; high: 3; r: 1.5; fill: lf.scene.face; line: Tokens.ypEdge; lw: 0.8 } }
            CardCover.Plug { visible: lf.scene.cabled; rig: lf.rig; card: lf.k; z0: 5.4 }
            Slab { rig: lf.rig; box: lf.chipR; z0: 5; high: 2.2; r: 4; fill: lf.scene.face; line: Tokens.ypEdge }
            Slab { rig: lf.rig; box: [lf.chipR[0] + 7, lf.chipR[1] + 7, 32, 32]; z0: 7.2; high: 1.4; r: 2; fill: lf.scene.inner; line: Tokens.tint(Tokens.gpu, 0.9); lw: 0.8
                   Cores { x: lf.chipR[0] + 8.2; y: lf.chipR[1] + 8.2; width: 29.6; height: 29.6; big: 16; cols: 4; tone: Tokens.gpu; loads: { var a = []; for (var i = 0; i < 16; ++i) a.push(lf.lvG.use); return a } } }
            Repeater {
                id: mem
                readonly property var at: { var a = []; [-30, -15, 50, 65].forEach(function (o) { [0, 1].forEach(function (i) { a.push([lf.chipR[0] + o, lf.chipR[1] + 1 + i * 24, 11, 20]) }) }); return a }
                model: at
                Slab { rig: lf.rig; box: modelData; z0: 5; high: 1.8; r: 1.6; fill: lf.memC; line: Tokens.ypEdge; lw: 0.8
                       readonly property real v: Math.max(0, Math.min(1, lf.vram * 8 - index))
                       Rectangle { readonly property real h: (modelData[3] - 3) * parent.parent.v; visible: h > 0; x: modelData[0] + 1.5; y: modelData[1] + modelData[3] - 1.5 - h; width: modelData[2] - 3; height: h; radius: 1; color: Tokens.gpu; opacity: 0.85 } }
            }
        }
        // ---- its heatsink with the copper that touches the chip
        Level {
            rig: lf.rig; n: 1
            readonly property var s: [lf.k[0] + 7, lf.k[1] + 6, lf.k[2] - 14, lf.k[3] - 12]
            readonly property var q: L.mid(lf.chipR)
            readonly property string pipes: { var o = ""; [-19, -7, 7, 19].forEach(function (y) { [-1, 1].forEach(function (d) {
                o += "M" + q[0] + "," + D.f(q[1] + y * 0.55) + " L" + (q[0] + d * 24) + "," + D.f(q[1] + y * 0.55) + " C" + (q[0] + d * 42) + "," + D.f(q[1] + y * 0.55) + " " + (q[0] + d * 44) + "," + D.f(q[1] + y * 1.25)
                   + " " + (q[0] + d * 62) + "," + D.f(q[1] + y * 1.25) + " L" + (d > 0 ? s[0] + s[2] - 8 : s[0] + 8) + "," + D.f(q[1] + y * 1.25) + " " }) }); return o }
            Slab { rig: lf.rig; box: parent.s; z0: 6; high: 9; r: 3; side: Tokens.light ? Tokens.ypDie : Tokens.ypAluB; line: Tokens.ypEdge
                   shade: Gradient { GradientStop { position: 0; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } }
                   Sketch { fill: Tokens.tint(Tokens.ypFinL, 0.8); d: D.fins(parent.parent.box[0] + 3, parent.parent.box[1] + 2, parent.parent.box[2] - 6, parent.parent.box[3] - 4, 3.2, 1.3, true) } }
            Flat {
                z0: 16; visible: lf.deep > 0
                Pipes { d: parent.parent.pipes }
                Rectangle { x: lf.chipR[0] - 3; y: lf.chipR[1] + 3; width: 52; height: 40; radius: 4; border.width: 1; border.color: Tokens.ypPlateL
                            gradient: Gradient { GradientStop { position: 0; color: Tokens.ypPlateA } GradientStop { position: 1; color: Tokens.ypPlateB } } }
                HeatDash { d: lf.deep > 0.3 ? parent.parent.pipes : ""; sw: 1.6; dashLen: 6; gapLen: 22; opacity: L.cl(lf.deep * 3 - 1) }
            }
        }
    }

    // ---- what is what: beside the lifted part, then beside the layers
    function look(step) { return gpu ? L.card(step, k) : L.processor(step, r) }
    function at(step, i, x, y, h) { return L.pt(look(step), i, x, y, h) }
    readonly property bool up1: rig.goal === 1 && rig.t > 0.7 && rig.t < 1.05
    readonly property bool up2: rig.goal === 2 && rig.t > 1.74
    readonly property bool hasG: scene.hasGpu
    readonly property string cpuName: "CPU" + (cd.model ? " · " + cd.model : "")
    readonly property string gpuName: "GPU · " + F.cardName(scene.gpuD.name)
    readonly property string gpuRpm: lvG.fans && lvG.fans.length ? F.rpm(lvG.fans[0]) : F.known(lvG.fan_pct) ? F.pct(lvG.fan_pct) : F.DASH
    // whose look it has: the very card, its maker's usual one, or nobody knows
    readonly property var lk: scene.look
    readonly property string lookText: lk.sure === "general" || !lk.maker ? Tr.t("A general shape; its maker is not known") : Tr.line((lk.maker + " " + lk.name).trim() + (lk.sure === "maker" ? Tr.t(", its usual look") : ""))
    readonly property string shapeText: Tr.t(scene.water ? "Water pump; a general shape" : "A general shape")
    function work(q) { return F.known(q.use) ? Tr.line(Tr.t("Load") + " " + F.pct(q.use)) : "" }
    Item {
        id: tags
        parent: lf.over
        component Tag: DLabel {
            property int step: 2; property int i: 0; property bool mine: true; property var dot: [0, 0, 0]; property int from: i
            readonly property var p: lf.at(step, from, dot[0], dot[1], dot[2])
            readonly property bool wanted: mine && (step === 1 ? lf.up1 : lf.up2)
            lx: 596; room: lf.scene.tagRoom; delay: i * 110; px: p[0]; py: p[1]; opacity: step === 1 || lf.rig.hot < 0 || lf.rig.hot === i ? 1 : 0.4
            Behavior on opacity { NumberAnimation { duration: Motion.ms(180) } }
            onWantedChanged: wanted ? show() : hide()
        }
        Tag { step: 1; i: 0; dot: [lf.scene.water ? 262 : 278, 126, 24]; ly: 110; name: "CPU cooler"; value: lf.scene.coolerRpm; sub: lf.shapeText }
        Tag { step: 1; i: 1; from: 4; dot: [252, 138, 6]; ly: 300; name: lf.cpuName; valueColor: Tokens.ypTemp(lf.lvC.temp); value: F.temp(lf.lvC.temp); sub: lf.work(lf.lvC) }
        Tag { step: 1; i: 2; from: 4; mine: lf.hasG; dot: [434, 331, 26]; ly: 396; name: lf.gpuName; valueColor: Tokens.ypTemp(lf.lvG.temp, "gpu"); value: F.temp(lf.lvG.temp); sub: lf.work(lf.lvG) }

        Tag { mine: !lf.gpu; i: 0; dot: [lf.scene.water ? 264 : 278, 162, 24]; ly: 104; name: "CPU cooler"; value: lf.scene.coolerRpm; sub: lf.shapeText }
        Tag { mine: !lf.gpu; i: 1; dot: [244, 146, 8]; ly: 216; name: "Thermal paste"; value: Tr.t("Passes the heat on"); sub: Tr.t("Between the lid and the copper") }
        Tag { mine: !lf.gpu; i: 2; dot: [251, 150, 6]; ly: 306; name: "Metal lid"; value: Tr.t("Protects the cores"); sub: "" }
        Tag { mine: !lf.gpu; i: 3; dot: [248, 152, 5]; ly: 400; name: lf.cpuName; valueColor: Tokens.ypTemp(lf.lvC.temp); value: F.temp(lf.lvC.temp)
              sub: F.join([lf.work(lf.lvC), lf.cd.cores ? Tr.line(lf.cd.cores + Tr.t(" cores")) : ""]) }
        Tag { mine: !lf.gpu; i: 4; dot: [280, 156, 3]; ly: 512; name: "Motherboard"; value: Tr.t("Power and data"); sub: Tr.t("reach the chip through these dots") }

        readonly property real edge: lf.k[0] + lf.k[2]
        Tag { mine: lf.gpu; i: 0; dot: [tags.edge - 6, 301, 27]; ly: 126; name: "Cover and fans"; value: lf.gpuRpm; sub: lf.lookText }
        Tag { mine: lf.gpu; i: 1; dot: [tags.edge - 14, 298, 15]; ly: 252; name: "The card's heatsink"; value: Tr.t("Spreads the heat"); sub: Tr.t("Copper pipes and fins") }
        Tag { mine: lf.gpu; i: 2; dot: [mem.at[7][0] + 9, mem.at[7][1] + 12, 7]; ly: 382; name: lf.gpuName; valueColor: Tokens.ypTemp(lf.lvG.temp, "gpu"); value: F.temp(lf.lvG.temp)
              sub: F.join([lf.work(lf.lvG), lf.lvG.vram ? Tr.line("VRAM " + lf.lvG.vram[0].toFixed(1) + " / " + Math.round(lf.lvG.vram[1]) + " GB") : ""]) }
        Tag { mine: lf.gpu; i: 3; dot: [tags.edge - 8, 298, 3]; ly: 514; name: "Back plate"; value: Tr.t("Holds the card's board"); sub: "" }
    }

    // what lies at a point of the picture: at the lifted cooler the chip or the card (it opens), at the layers a layer or its words
    function inBox(x, y, i, b, h) { var a = L.pt(rig.c, i, b[0], b[1], h), e = L.pt(rig.c, i, b[0] + b[2], b[1] + b[3], 0); return x >= a[0] && x <= e[0] && y >= a[1] && y <= e[1] }
    function hit(x, y) {
        var i, ls = gpu ? [k, k, k, k] : [scene.coolR, [204, 124, 44, 44], r, r, [164, 86, 124, 120]], ly = gpu ? [126, 252, 382, 514] : [104, 216, 306, 400, 512]
        if (rig.t === 2) {
            for (i = 0; i < ls.length; ++i) if (x > 575 ? Math.abs(y - ly[i]) < 40 : inBox(x, y, i, ls[i], i ? 8 : 24)) return {layer: i}
            return {}
        }
        if (rig.t !== 1) return {}
        if (x > 575) return Math.abs(y - 300) < 40 ? {part: "cpu"} : hasG && Math.abs(y - 396) < 40 ? {part: "gpu"} : {}
        return inBox(x, y, 4, r, 8) ? {part: "cpu"} : hasG && inBox(x, y, 4, k, 20) ? {part: "gpu"} : {}
    }
}
