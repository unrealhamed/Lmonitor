import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../lift.js" as L
import "../fmt.js" as F

// Laptop: the cooler lifted off the board, then one chip in its layers (1.43.0, approved picture docs/design/chip-lift.html).
// The map itself leans back and its own cooler goes up (LaptopScene); here is only what is seen then: the chips under it with
// their paste and, for one chip, copper plate, paste, chip and board one above the other. Made when a part is opened, gone after.
Item {
    id: lf
    property var scene
    property Item under                     // behind the lifted cooler
    property Item over                      // in front of it
    readonly property var rig: scene.rig
    readonly property var c: rig.c
    readonly property bool gen: scene.neutral
    readonly property string n: rig.part === "gpu" && scene.hasGpu ? "gpu" : "cpu"
    readonly property var chips: scene.hasGpu ? ["cpu", "gpu"] : ["cpu"]
    function boxOf(p) { return p === "gpu" ? scene.gpuR : scene.cpuR }
    readonly property var r: boxOf(n)
    readonly property var m: L.mid(r)
    readonly property real deep: c.b                                                     // 0..1: the second step
    readonly property real cooling: 1 - L.io((deep - 0.1) / 0.5)                         // the rest of the laptop goes
    readonly property color face: Tokens.light ? Tokens.ypBody : Tokens.ypPart
    readonly property color inner: Tokens.light ? Tokens.ypDie : Tokens.ypChip
    readonly property color boardC: Tokens.light ? "#DCE2EA" : Tokens.ypBoard
    readonly property color traceC: Tokens.light ? "#BAC4D1" : Tokens.ypTrace
    readonly property var cd: scene.cpuD
    readonly property var lvC: scene.cpuL
    readonly property var lvG: scene.gpuL
    readonly property var loads: (scene.lv.cores || []).map(function (q) { return q.load })
    readonly property int small: cd.e_cores || 0
    readonly property int big: small ? cd.p_cores || 4 : cd.cores || loads.length || 4
    readonly property real vram: lvG.vram && lvG.vram[1] ? lvG.vram[0] / lvG.vram[1] : 0
    readonly property bool moves: !Motion.reduced
    function memory(q) { return [[4, -20], [36, -20], [4, q[3] + 4], [36, q[3] + 4]].map(function (v) { return [q[0] + v[0] * q[2] / 66, q[1] + v[1], 26 * Math.min(1, q[2] / 66), 14] }) }
    function screws(q) { return [[q[0] - 13, q[1] - 2], [q[0] + q[2] + 13, q[1] - 2], [q[0] - 13, q[1] + q[3] + 2], [q[0] + q[2] + 13, q[1] + q[3] + 2]] }

    component Holes: Repeater {                              // where the cooler is screwed on
        property var chip
        model: lf.screws(chip)
        Rectangle { x: modelData[0] - 3.4; y: modelData[1] - 3.4; width: 6.8; height: 6.8; radius: 3.4; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypEdge
                    Rectangle { anchors.centerIn: parent; width: 2.8; height: 2.8; radius: 1.4; color: Tokens.ypHole } }
    }
    component Memory: Repeater {                             // the graphics memory around its chip, filled as far as it is used
        id: mem
        property var chip
        property real near: 0
        model: lf.memory(chip)
        Slab {
            rig: lf.rig; box: modelData; high: 1.6; r: 2; fill: Tokens.light ? Tokens.ypDie : "#20262F"; line: Tokens.light ? Tokens.ypEdge : "#2F3743"
            readonly property real v: Math.max(0, Math.min(1, lf.vram * 4 - index)) * mem.near
            Rectangle { visible: parent.v > 0; x: modelData[0] + 2; y: modelData[1] + 2; width: (modelData[2] - 4) * parent.v; height: modelData[3] - 4; radius: 1; color: Tokens.gpu; opacity: 0.85 }
        }
    }
    component Chip: Item {                                   // exactly the square of the map; close up its working parts are seen
        id: ch
        property string part: "cpu"
        property real near: 0
        readonly property bool cpu: part === "cpu"
        readonly property var q: lf.boxOf(part)
        readonly property color tone: cpu ? Tokens.cpu : Tokens.gpu
        readonly property var die: { var a = cpu ? L.mix(12, 6, near) : L.mix(14, 9, near), b = cpu ? L.mix(14, 7, near) : a
                                     return [q[0] + a, q[1] + b, q[2] - 2 * a, q[3] - 2 * b] }
        Slab { rig: lf.rig; box: ch.q; high: 2.4; r: 6; fill: lf.face; line: Tokens.ypEdge }
        Slab {
            rig: lf.rig; box: ch.die; z0: 2.4; high: 1.6; r: 3; fill: lf.inner; line: ch.near > 0.02 ? Tokens.tint(ch.tone, 0.9 * ch.near) : "transparent"; lw: 0.8
            Loader {
                active: ch.near > 0; opacity: ch.near
                x: ch.die[0] + 1.5; y: ch.die[1] + 1.5; width: ch.die[2] - 3; height: ch.die[3] - 3
                sourceComponent: ch.cpu ? cpuCores : gpuCores
            }
            Text { visible: ch.near < 1; opacity: 1 - ch.near; x: ch.q[0]; y: ch.q[1] + ch.q[3] / 2 - 6; width: ch.q[2]; horizontalAlignment: Text.AlignHCenter; text: ch.cpu ? "CPU" : "GPU"
                   color: Tokens.light ? "#F2F5F9" : Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
        }
    }
    Component { id: cpuCores; Cores { loads: lf.loads; big: lf.big; small: lf.small; cols: lf.big > 4 ? (lf.small ? 3 : 4) : 2; tone: Tokens.cpu } }
    Component { id: gpuCores; Cores { big: 12; cols: 4; loads: { var a = []; for (var i = 0; i < 12; ++i) a.push(lf.lvG.use); return a } tone: Tokens.gpu } }
    component Grease: Paste { property string part: "cpu"; readonly property var q: lf.boxOf(part); readonly property real gx: part === "cpu" ? 7 : 10; readonly property real gy: part === "cpu" ? 8 : 10
                              rig: lf.rig; z0: 4.2; box: [q[0] + gx, q[1] + gy, q[2] - 2 * gx, q[3] - 2 * gy] }

    Item {
        parent: lf.under
        // ---- what stays: the piece of the board under the chosen chip, with its contacts
        Level {
            rig: lf.rig; n: 3; show: lf.deep > 0 ? 1 : 0
            readonly property var p: [lf.m[0] - lf.r[2] / 2 - 44, lf.m[1] - lf.r[3] / 2 - (lf.n === "gpu" ? 25 : 19), lf.r[2] + 88, lf.r[3] + (lf.n === "gpu" ? 50 : 38)]
            Slab { rig: lf.rig; box: parent.p; z0: -4; high: 4; r: 9; fill: lf.boardC; line: Tokens.ypEdge
                   Item { x: parent.parent.box[0] + 3; y: parent.parent.box[1] + 3; width: parent.parent.width - 6; height: parent.parent.height - 6; clip: true
                          Sketch { x: -parent.x; y: -parent.y; stroke: lf.traceC
                                   d: { var o = lf.scene.boardBox, q = parent.parent.parent.box, a = o[0] + Math.floor((q[0] - o[0]) / 24) * 24, b = o[1] + Math.floor((q[1] - o[1]) / 24) * 24
                                        return D.traces(a, b, q[0] + q[2] + 24 - a, q[1] + q[3] + 24 - b, 24) } } } }
            Item {
                opacity: Math.max(0, Math.min(1, (lf.deep - 0.45) * 4)); visible: opacity > 0
                Rectangle { x: lf.r[0]; y: lf.r[1]; width: lf.r[2]; height: lf.r[3]; radius: 4; color: Tokens.ypSlot; border.width: 0.8; border.color: Tokens.ypLineHi }
                Sketch { d: D.pins(lf.r[0], lf.r[1], lf.r[2], lf.r[3], 5, 1.2); fill: Tokens.ypCaps }
            }
            Holes { chip: lf.r }
            Memory { chip: lf.r; near: 1; model: lf.n === "gpu" ? lf.memory(lf.r) : [] }
        }
        // ---- the chips on the board, with the paste on them
        Level {
            rig: lf.rig; n: 4; show: lf.rig.t > 0 ? lf.cooling : 0
            Repeater {
                model: lf.chips
                Item {
                    visible: lf.deep === 0 || modelData !== lf.n
                    Rectangle {                              // the shade of the cooler just above
                        readonly property var q: lf.boxOf(modelData)
                        x: q[0] - 8; y: q[1] - 8 + 10 * lf.c.lift; width: q[2] + 16; height: q[3] + 16; radius: 5; color: "black"
                        opacity: 0.42 * lf.c.k * (1 - Math.min(1, lf.c.lift * 1.5)); visible: opacity > 0.004
                    }
                    Holes { chip: lf.boxOf(modelData) }
                    Memory { chip: lf.scene.gpuR; near: 0; model: modelData === "gpu" ? lf.memory(lf.scene.gpuR) : [] }
                    Chip { part: modelData }
                    Grease { part: modelData; opacity: lf.gen && lf.rig.t < 0.4 ? 0 : L.mix(0.95, 0.3, L.cl((lf.rig.t - 0.75) * 4)); visible: lf.c.lift > 0 }
                    Text { readonly property var q: lf.boxOf(modelData); opacity: L.cl((lf.rig.t - 0.8) * 5); visible: opacity > 0
                           x: q[0]; y: q[1] + q[3] / 2 - 6 - 5.4 * lf.rig.rise; width: q[2]; horizontalAlignment: Text.AlignHCenter; text: modelData.toUpperCase()
                           color: Tokens.light ? "#F2F5F9" : Tokens.ypText; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
                }
            }
        }
        // ---- the chosen chip, and its paste
        Level { rig: lf.rig; n: 2; show: lf.deep > 0 ? 1 : 0; Chip { part: lf.n; near: L.io((lf.deep - 0.25) / 0.5) } }
        Level { rig: lf.rig; n: 1; show: lf.deep > 0 ? L.mix(0.3, 1, L.cl((lf.deep - 0.15) * 4)) : 0; Grease { part: lf.n } }

        Repeater {                                           // the paste draws threads while the plate comes off
            readonly property real u: L.cl((lf.rig.t - 0.4) / 0.6)
            readonly property real a: lf.moves && !lf.gen && lf.rig.goal > 0 ? L.cl(u * 9) * L.cl((0.5 - u) * 6) : 0
            id: threads
            model: a > 0 ? lf.chips.length * 7 : 0
            Rectangle {
                readonly property var q: L.mid(lf.boxOf(lf.chips[Math.floor(index / 7)]))
                readonly property real px: q[0] + (index % 7 % 4 - 1.5) * 8
                readonly property real py: q[1] + (index % 7 % 3 - 1) * 12
                readonly property var p0: L.pt(lf.c, 4, px, py, 5)
                readonly property var p1: L.pt(lf.c, 0, px, py, 0)
                x: p0[0] - 1.2; y: p1[1]; width: 2.4; height: Math.max(0, p0[1] - p1[1]); radius: 1.2
                color: Tokens.light ? "#8D97A5" : "#9AA4B2"; opacity: threads.a
            }
        }
        Sketch {                                             // thin lines: here the screws go back in
            visible: opacity > 0.01; opacity: 0.55 * L.cl((lf.c.lift - 0.5) * 2) * (lf.rig.hot < 0 ? 1 : 0.35)
            stroke: Tokens.ypDim; dash: [3, 5]
            d: { if (lf.c.lift < 0.5) return ""
                 var s = "", near = lf.c.z > 0.4
                 ;(near ? [lf.n] : lf.chips).forEach(function (p) { lf.screws(lf.boxOf(p)).forEach(function (q, i) {
                     if (near && i < 2) return
                     var a = L.pt(lf.c, 0, q[0], q[1], 0), b = L.pt(lf.c, 3, q[0], q[1], 0); s += "M" + D.f(a[0]) + "," + D.f(a[1]) + " V" + D.f(b[1]) + " " }) })
                 return s }
        }
        Repeater {                                           // the heat on its way up to the plate
            model: lf.rig.goal === 1 && lf.rig.t > 0.85 ? lf.chips : []
            Airflow {
                readonly property var q: L.mid(lf.boxOf(modelData))
                readonly property var p0: L.pt(L.laptop(1, lf.r), 4, q[0], q[1], 6)
                readonly property var p1: L.pt(L.laptop(1, lf.r), 0, q[0], q[1], 0)
                d: "M" + p0[0] + "," + (p0[1] - 14) + " L" + p1[0] + "," + (p1[1] + 34)
                reach: 999; count: 3; duration: 2.8
            }
        }
    }

    Item {
        parent: lf.over
        // ---- the plate of the chosen chip with its piece of the pipes: on the lifted cooler they are the same picture
        Level {
            rig: lf.rig; n: 0; show: lf.deep > 0 ? 1 : 0
            readonly property string cut: lf.deep > 0 ? D.clip(lf.scene.pipeLines, lf.r[0] - 24, lf.r[1] - 12, lf.r[2] + 48, lf.r[3] + 24).join(" ") : ""
            Plate { chip: lf.r; rise: lf.rig.rise; loose: lf.scene.loose }
            Pipes { d: parent.cut }
            HeatDash { d: parent.cut; sw: 1.8; dashLen: 6; gapLen: 22 }
        }
        // ---- a model that is not in the list: its parts are real, the way of the cooler is not known
        Level {
            rig: lf.rig; n: 0; visible: lf.gen && opacity > 0.004; show: lf.gen ? L.cl((lf.rig.t - 0.02) / 0.3) * lf.cooling : 0
            readonly property var a: L.mid(lf.scene.cpuR)
            readonly property var b: lf.scene.hasGpu ? L.mid(lf.scene.gpuR) : a
            Sketch { stroke: Tokens.tint(Tokens.ypCopperA, 0.85); sw: 3.2; dash: [1.6, 2.2]
                     d: { var s = "", a = parent.a, b = parent.b
                          ;[-7, 7].forEach(function (o) { s += "M" + (a[0] + 14) + "," + (a[1] - 10 + o)
                              if (lf.scene.hasGpu) s += " C" + (a[0] + 60) + "," + (a[1] - 10 + o) + " " + (b[0] - 50) + "," + (b[1] - 14 + o) + " " + b[0] + "," + (b[1] - 14 + o)
                              s += " C" + (b[0] + 70) + "," + (b[1] - 14 + o) + " 280," + (82 + o * 0.7) + " 330," + (82 + o * 0.7) + " " })
                          return s } }
            Repeater { model: lf.chips; Plate { chip: lf.boxOf(modelData); rise: lf.rig.rise; loose: lf.scene.loose } }
            Sketch { d: D.rect(330, 72, 190, 20) + D.circle(455, 150, 36) + D.circle(362, 150, 36); stroke: Tokens.ypLineHi; sw: 1.2; dash: [4, 3.4] }
            Repeater { model: [[425, 82], [455, 150], [362, 150]]
                       Text { x: modelData[0] - 20; y: modelData[1] - 11; width: 40; horizontalAlignment: Text.AlignHCenter; text: "?"; color: Tokens.ypSub
                              font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold } }
        }

        // ---- what is what: beside the lifted cooler, then beside the layers
        component Tag: DLabel { property int step: 1; property int i: 0
                                lx: 596; room: lf.scene.tagRoom; delay: i * 110; opacity: step === 1 || lf.rig.hot < 0 || lf.rig.hot === i ? 1 : 0.4
                                Behavior on opacity { NumberAnimation { duration: Motion.ms(180) } } }
        function at(step, i, x, y, h) { return L.pt(L.laptop(step, lf.r), i, x, y, h) }
        id: tags
        readonly property bool up1: lf.rig.goal === 1 && lf.rig.t > 0.7 && lf.rig.t < 1.05
        readonly property bool up2: lf.rig.goal === 2 && lf.rig.t > 1.74
        onUp1Changed: [t1, t2, t3, t4].forEach(function (l) { up1 ? l.show() : l.hide() })
        onUp2Changed: [u1, u2, u3, u4].forEach(function (l) { up2 ? l.show() : l.hide() })
        readonly property string sink: F.known(lf.scene.sinkT) ? "≈ " + lf.scene.sinkT + " °C" : F.DASH
        readonly property string cpuName: "CPU" + (lf.cd.model ? " · " + lf.cd.model : "")
        readonly property string gpuName: "GPU · " + F.shortGpu(lf.scene.gpuD.name)
        readonly property var fin: { var a = (lf.scene.lay.fins || []).concat(lf.scene.lay.side_fins || []); return lf.gen || !a.length ? [330, 72, 190, 20] : a.reduce(function (x, y) { return y[0] > x[0] ? y : x }) }
        readonly property var fan: lf.gen || !lf.scene.fanList.length ? [455, 150, 36] : lf.scene.fanList.reduce(function (x, y) { return y[0] > x[0] ? y : x })
        readonly property var outs: ({back: (lf.scene.lay.fins || []).length > 0, side: (lf.scene.lay.side_fins || []).length > 0})

        // the words in the order of the places they point at: their lines never cross, whatever the model (1.46.0)
        readonly property var way: { var y = [t1.p[1], t2.p[1], t3.p[1], lf.scene.hasGpu ? t4.p[1] : 1e4], row = [], py = [], last = -1e9
                                     ;[0, 1, 2, 3].sort(function (a, b) { return y[a] - y[b] || a - b }).forEach(function (n, k) { row[n] = [92, 184, 296, 384][k]; last = py[n] = Math.max(y[n], last + 6) })
                                     return {row: row, py: py} }
        readonly property var row: way.row

        Tag { id: t1; i: 0; readonly property var p: tags.at(1, 0, tags.fin[0] + tags.fin[2] - 3, tags.fin[1] + tags.fin[3] - 4, 5); px: p[0]; py: tags.way.py[0]; ly: tags.row[0]; name: "Heatsink"; valueColor: Tokens.ypTemp(lf.scene.sinkT, "gpu")
              value: tags.sink; sub: lf.gen ? Tr.t("A general shape") : Tr.t(tags.outs.back && tags.outs.side ? "Two ways out: back and side" : tags.outs.side ? "One way out: the side" : "One way out: the back") }
        Tag { id: t2; i: 1; readonly property var p: tags.at(1, 0, tags.fan[0] + tags.fan[2] - 2, tags.fan[1], 3); px: p[0]; py: tags.way.py[1]; ly: tags.row[1]; name: "Fans"
              value: F.fans(lf.scene.fansL); sub: lf.gen ? Tr.t("Their places are not known") : !lf.scene.fansL.length ? Tr.t("Speed not known") : lf.scene.fanAvg <= 0 ? Tr.t("off: the laptop is cool") : Tr.t("Blows the warm air out") }
        Tag { id: t3; i: 2; readonly property var p: tags.at(1, 4, lf.scene.cpuR[0] + lf.scene.cpuR[2] - 5, lf.scene.cpuR[1] + lf.scene.cpuR[3] * 0.4, 3); px: p[0]; py: tags.way.py[2]; ly: tags.row[2]; name: tags.cpuName
              valueColor: Tokens.ypTemp(lf.lvC.temp, "cpu"); value: F.temp(lf.lvC.temp); sub: F.known(lf.lvC.use) ? Tr.line(Tr.t("Load") + " " + F.pct(lf.lvC.use)) : "" }
        Tag { id: t4; visible: lf.scene.hasGpu; i: 3; readonly property var p: tags.at(1, 4, lf.scene.gpuR[0] + lf.scene.gpuR[2] - 5, lf.scene.gpuR[1] + lf.scene.gpuR[3] - 6, 3); px: p[0]; py: tags.way.py[3]; ly: tags.row[3]; name: tags.gpuName
              valueColor: Tokens.ypTemp(lf.lvG.temp, "gpu"); value: F.temp(lf.lvG.temp); sub: F.known(lf.lvG.use) ? Tr.line(Tr.t("Load") + " " + F.pct(lf.lvG.use)) : "" }

        Tag { id: u1; step: 2; i: 0; readonly property var p: tags.at(2, 0, lf.r[0] + lf.r[2] + 4, lf.m[1] + 18, 3); px: p[0]; py: p[1]; ly: 84; name: "Heatsink"; valueColor: Tokens.ypTemp(lf.scene.sinkT, "gpu")
              value: tags.sink; sub: Tr.t("Takes the heat from the chip") }
        Tag { id: u2; step: 2; i: 1; readonly property var p: tags.at(2, 1, lf.r[0] + lf.r[2] - 14, lf.m[1], 5); px: p[0]; py: p[1]; ly: 180; name: "Thermal paste"
              value: Tr.t("Passes the heat on"); sub: Tr.t("Between the chip and the copper") }
        Tag { id: u3; step: 2; i: 2; readonly property var p: tags.at(2, 2, lf.r[0] + lf.r[2] - 10, lf.m[1] + 10, 4); px: p[0]; py: p[1]; ly: 282; name: lf.n === "gpu" ? tags.gpuName : tags.cpuName
              readonly property var q: lf.n === "gpu" ? lf.lvG : lf.lvC
              valueColor: Tokens.ypTemp(q.temp, lf.n); value: F.temp(q.temp)
              sub: Tr.line([F.known(q.use) ? Tr.t("Load") + " " + F.pct(q.use) : "", lf.n === "cpu" && lf.cd.cores ? lf.cd.cores + Tr.t(" cores") : ""].filter(function (s) { return s }).join(" · ")) }
        Tag { id: u4; step: 2; i: 3; readonly property var v: lf.memory(lf.r)[3]
              readonly property var p: lf.n === "gpu" ? tags.at(2, 3, v[0] + v[2] - 3, v[1] + 7, 2) : tags.at(2, 3, lf.r[0] + lf.r[2] + 30, lf.m[1] + 6, 0)
              px: p[0]; py: p[1]; ly: 398; name: lf.n === "gpu" ? "VRAM" : "Motherboard"
              value: lf.n === "gpu" ? (lf.lvG.vram ? lf.lvG.vram[0].toFixed(1) + " / " + Math.round(lf.lvG.vram[1]) + " GB" : F.DASH) : Tr.t("Power and data")
              sub: Tr.t(lf.n === "gpu" ? "The chips around the GPU" : "reach the chip through these dots") }
    }

    // what lies at a point of the picture: at the lifted cooler a chip (it opens), at the layers a layer or its words
    function hit(x, y) {
        var t = rig.t, i, q
        if (t === 2) {
            if (x > 575) { var ys = [84, 180, 282, 398]; for (i = 0; i < 4; ++i) if (Math.abs(y - ys[i]) < 44) return {layer: i}; return {} }
            var grow = [14, -6, 2, 22], look2 = rig.c
            for (i = 0; i < 4; ++i) { var a = L.pt(look2, i, r[0] - grow[i], r[1] - grow[i], 5), b = L.pt(look2, i, r[0] + r[2] + grow[i], r[1] + r[3] + grow[i], 0)
                if (x >= a[0] && x <= b[0] && y >= a[1] && y <= b[1]) return {layer: i} }
            return {}
        }
        for (i = 0; t === 1 && i < chips.length; ++i) {
            q = boxOf(chips[i]); var p0 = L.pt(rig.c, 4, q[0] - 6, q[1] - 6, 5), p1 = L.pt(rig.c, 4, q[0] + q[2] + 6, q[1] + q[3] + 6, 0)
            if (x >= p0[0] && x <= p1[0] && y >= p0[1] && y <= p1[1] || x > 575 && Math.abs(y - (chips[i] === "gpu" ? tags.row[3] : tags.row[2])) < 40) return {part: chips[i]}
        }
        return {}
    }
}
