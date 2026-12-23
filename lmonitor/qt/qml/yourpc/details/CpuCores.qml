import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// The processor with its lid lifted: every core as a tile colored by its load right now
// (Windows' per-core times; Intel P- and E-cores marked). The lid lifts away, the tiles pop
// in one after the other; closing puts the lid back.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [110, 110, 690, 400]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var c: lv.cpu || ({})
    readonly property var cd: page && page.hw ? page.hw.cpu || ({}) : ({})
    readonly property var cores: lv.cores || []
    readonly property int n: Math.max(1, cores.length || cd.cores || 8)
    readonly property int cols: Math.ceil(Math.sqrt(n))
    readonly property int rows: Math.ceil(n / cols)
    readonly property real gap: 8
    readonly property real area: 250
    readonly property real tw: (area - (cols - 1) * gap) / cols
    readonly property real th: Math.min(tw * 1.13, (area - (rows - 1) * gap) / rows)
    readonly property real gx0: 300 - (cols * tw + (cols - 1) * gap) / 2
    readonly property real gy0: 300 - (rows * th + (rows - 1) * gap) / 2
    readonly property int busiest: {
        var b = -1, v = -1
        for (var i = 0; i < cores.length; ++i) if (cores[i].load > v) { v = cores[i].load; b = i }
        return b
    }
    function coreName(i) {
        var k = cores.length > i ? cores[i].kind : ""
        if (k === "P") return "P" + (i + 1)
        if (k === "E") { var p = 0; for (var j = 0; j < cores.length; ++j) if (cores[j].kind === "P") p++; return "E" + (i - p + 1) }
        return Tr.line(Tr.t("Core") + " " + (i + 1))
    }
    function uc(v) { return v >= 70 ? Tokens.ypRed : v >= 50 ? Tokens.ypHeat : v >= 30 ? Tokens.ypWarm : Tokens.accent }

    property real lid: 0                    // 0 on the chip .. 1 lifted away
    property real pop: 0                    // tiles shown
    readonly property var labels: [lT, lL, lP]
    function enter() { lidDown.stop(); lidUp.restart(); popIn.restart(); for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { lidUp.stop(); popIn.stop(); lidDown.restart(); for (var j = 0; j < labels.length; ++j) labels[j].hide() }
    SequentialAnimation { id: lidUp
        PauseAnimation { duration: Motion.reduced ? 0 : 250 }
        NumberAnimation { target: dv; property: "lid"; to: 1; duration: Motion.reduced ? 200 : 900
                          easing.type: Easing.BezierSpline; easing.bezierCurve: [0.3, 0.7, 0.2, 1, 1, 1] } }
    NumberAnimation { id: lidDown; target: dv; property: "lid"; to: 0; duration: 450; easing.type: Easing.InCubic }
    SequentialAnimation { id: popIn
        ScriptAction { script: dv.pop = 0 }
        PauseAnimation { duration: Motion.reduced ? 0 : 550 }
        NumberAnimation { target: dv; property: "pop"; to: 1; duration: Motion.reduced ? 1 : 450 + dv.n * 50 } }

    // ---- the package: board, contacts, the chip under the lid
    Rectangle { x: 135; y: 135; width: 330; height: 330; radius: 18; color: Tokens.ypPcb; border.width: 1; border.color: Tokens.ypPcbLine }
    Sketch { d: D.traces(141, 141, 318, 318, 18); stroke: Tokens.light ? "#A9D3C2" : "#1F4A3C"; opacity: 0.5 }
    Sketch { d: { var s = ""; for (var i = 0; i < 20; ++i) s += D.rect(150 + i * 15, 452, 8, 5); return s } fill: "#C9A24A"; opacity: 0.7 }
    Rectangle { x: dv.gx0 - 14; y: dv.gy0 - 14; width: dv.cols * dv.tw + (dv.cols - 1) * dv.gap + 28
                height: dv.rows * dv.th + (dv.rows - 1) * dv.gap + 28; radius: 12
                color: Tokens.ypPart; border.width: 1; border.color: Tokens.light ? "#A8B1BD" : "#4A5260" }
    Repeater {
        model: dv.n
        Item {
            id: tile
            readonly property var cv: dv.cores.length > index ? dv.cores[index] : null
            readonly property real v: cv ? cv.load : 0
            readonly property real x0: dv.gx0 + (index % dv.cols) * (dv.tw + dv.gap)
            readonly property real y0: dv.gy0 + Math.floor(index / dv.cols) * (dv.th + dv.gap)
            // pops in after the ones before it
            readonly property real k: Math.max(0, Math.min(1, (dv.pop * (dv.n + 8) - index) / 8))
            x: x0; y: y0; width: dv.tw; height: dv.th
            opacity: k
            scale: 0.6 + 0.4 * (k < 1 ? 1 - Math.pow(1 - k, 3) * (1 - 0.3 * Math.sin(k * Math.PI)) : 1)
            Rectangle { anchors.fill: parent; radius: 9; color: Qt.rgba(dv.uc(tile.v).r, dv.uc(tile.v).g, dv.uc(tile.v).b, 0.18 + tile.v / 150)
                        Behavior on color { ColorAnimation { duration: Motion.ms(600) } } }
            Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 8; color: "transparent"; border.width: 1.5; border.color: "white"
                        opacity: tile.v >= 70 ? 0.9 : index === dv.busiest && tile.v >= 15 ? 0.45 : 0
                        Behavior on opacity { NumberAnimation { duration: Motion.ms(400) } } }
            Text { width: parent.width; y: parent.height * 0.3; horizontalAlignment: Text.AlignHCenter
                   text: tile.cv ? Math.round(tile.v) + "%" : F.DASH; color: Tokens.light ? "#10161E" : "white"
                   font.family: Tokens.font; font.pixelSize: Math.max(10, Math.min(18, dv.tw * 0.28)); font.weight: Font.ExtraBold }
            Text { width: parent.width; y: parent.height * 0.66; horizontalAlignment: Text.AlignHCenter
                   text: dv.coreName(index); color: Tokens.light ? "#2B3440" : "#C7CDD8"; elide: Text.ElideRight
                   font.family: Tokens.font; font.pixelSize: Math.max(7, Math.min(10, dv.tw * 0.16)); font.weight: Font.DemiBold }
        }
    }

    // ---- the lid (heat spreader) with the name
    Item {
        opacity: 1 - dv.lid
        transform: Translate { y: -70 * dv.lid }
        visible: opacity > 0.01
        Rectangle { x: 150; y: 150; width: 300; height: 300; radius: 16; border.width: 1; border.color: Tokens.light ? "#9CA6B3" : "#5A6370"
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.light ? "#D9DEE5" : "#454D59" }
                                         GradientStop { position: 1; color: Tokens.light ? "#C6CDD6" : "#323943" } } }
        Text { x: 150; y: 262; width: 300; horizontalAlignment: Text.AlignHCenter; text: dv.cd.brand || "CPU"
               color: Tokens.light ? "#3A4350" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 28; font.weight: Font.ExtraBold; font.letterSpacing: 5 }
        Text { x: 150; y: 304; width: 300; horizontalAlignment: Text.AlignHCenter; text: (dv.cd.model || "").toUpperCase()
               color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 12; font.letterSpacing: 2 }
    }

    DLabel { id: lT; ly: 230; px: 465; py: 230; delay: 1000; name: "Temperature"; valueColor: Tokens.ypTemp(dv.c.temp)
             value: F.temp(dv.c.temp); sub: dv.cd.p_cores ? Tr.line(dv.cd.p_cores + " P + " + dv.cd.e_cores + " E" + Tr.t(" cores")) : Tr.line(dv.n + Tr.t(" cores")) }
    DLabel { id: lL; ly: 330; px: 465; py: 330; delay: 1100; name: "Load"; valueColor: Tokens.accent
             value: F.pct(dv.c.use); sub: dv.busiest >= 0 ? Tr.line(Tr.t("busiest: ") + dv.coreName(dv.busiest)) : "" }
    DLabel { id: lP; ly: 430; px: 465; py: 430; delay: 1200; name: "Power"
             value: F.watts(dv.c.power); sub: F.mhz(dv.c.clock) }
}
