import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// A 2.5" SATA SSD with its aluminium cover lifted: memory chips, controller, cache, the SATA
// data and power plugs. Data runs in and out on the cable while Windows reads / writes.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [60, 120, 760, 400]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property bool laptop: hw.kind === "laptop"
    readonly property var drive: F.driveOf(hw, "ssd")
    readonly property var dl: lv.drives && drive.id !== undefined ? lv.drives[drive.id] || ({}) : ({})
    readonly property real rd: dl.read || 0
    readonly property real wr: dl.write || 0
    function bar(v, full) { return v > 0.05 ? Math.max(6, full * Math.min(1, v / 550)) : 0 }

    property real lid: 0
    property real k: 0
    readonly property var labels: [lDet, lCtrl]
    function enter() { closeA.stop(); openA.restart(); for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { openA.stop(); closeA.restart(); for (var j = 0; j < labels.length; ++j) labels[j].hide() }
    SequentialAnimation { id: openA
        ScriptAction { script: { dv.lid = 0; dv.k = 0 } }
        ParallelAnimation {
            SequentialAnimation { PauseAnimation { duration: Motion.reduced ? 0 : 250 }
                NumberAnimation { target: dv; property: "lid"; to: 1; duration: Motion.reduced ? 200 : 900
                                  easing.type: Easing.BezierSpline; easing.bezierCurve: [0.3, 0.7, 0.2, 1, 1, 1] } }
            SequentialAnimation { PauseAnimation { duration: Motion.reduced ? 0 : 700 }
                NumberAnimation { target: dv; property: "k"; to: 1; duration: 500; easing.type: Easing.OutCubic } } } }
    ParallelAnimation { id: closeA
        NumberAnimation { target: dv; property: "lid"; to: 0; duration: 450; easing.type: Easing.InCubic }
        NumberAnimation { target: dv; property: "k"; to: 0; duration: 300 } }

    Rectangle { x: 130; y: 210; width: 330; height: 170; radius: 8; color: Tokens.ypPcb; border.width: 1; border.color: Tokens.ypPcbLine }
    Sketch { d: D.traces(136, 216, 318, 158, 18); stroke: Tokens.light ? "#A9D3C2" : "#1F4A3C"; opacity: 0.6 }
    Repeater { model: [[150, 232], [236, 232], [150, 296], [236, 296]]
               Item { Rectangle { x: modelData[0]; y: modelData[1]; width: 74; height: 52; radius: 3; color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi }
                      Text { x: modelData[0]; y: modelData[1] + 20; width: 74; horizontalAlignment: Text.AlignHCenter; text: "NAND"; color: Tokens.ypDim
                             font.family: Tokens.font; font.pointSize: 6.375 } } }
    Rectangle { x: 330; y: 246; width: 70; height: 62; radius: 4; border.width: 1; border.color: Tokens.ypLineHi
                color: Motion.mix(Qt.color(Tokens.light ? "#B5BDC8" : "#3A3F48"), Tokens.ypHot, dv.rd + dv.wr > 0.5 ? Motion.breathe(2) : 0) }
    Text { x: 330; y: 271; width: 70; horizontalAlignment: Text.AlignHCenter; text: "CTRL"; color: Tokens.light ? "#2B3440" : "#C7CDD8"
           font.family: Tokens.font; font.pixelSize: 9; font.weight: Font.Bold }
    Rectangle { x: 330; y: 318; width: 70; height: 34; radius: 3; color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi }
    Text { x: 330; y: 330; width: 70; horizontalAlignment: Text.AlignHCenter; text: "DRAM"; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 8 }
    Rectangle { x: 452; y: 262; width: 16; height: 50; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
    Sketch { d: { var s = ""; for (var i = 0; i < 7; ++i) s += D.rect(455, 266 + i * 6, 10, 3); return s } fill: "#C9A24A" }
    // in a desktop two cables, in a laptop the drive sits straight in its socket
    Rectangle { visible: dv.laptop; x: 468; y: 254; width: 20; height: 66; radius: 3; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
    Sketch { visible: !dv.laptop; d: "M468,276 C510,276 500,256 530,256 L578,256"; stroke: "#7A2F3A"; sw: 7 }
    Sketch { visible: !dv.laptop; d: "M468,300 C510,300 505,330 540,330 L578,330"; stroke: Tokens.light ? "#B9C1CC" : "#262C36"; sw: 9 }
    Text { x: dv.laptop ? 464 : 492; y: 232; text: "SATA"; color: Tokens.ypCaps; font.family: Tokens.font; font.pointSize: 6.75; font.weight: Font.Bold; font.letterSpacing: 1 }
    Text { visible: !dv.laptop; x: 492; y: 342; text: Tr.rtl ? Tr.t("Power") : "POWER"; color: Tokens.ypDim; font.family: Tokens.font; font.pointSize: 6.75; font.weight: Font.Bold; font.letterSpacing: Tr.rtl ? 0 : 1 }

    Airflow { d: dv.laptop ? "M390,280 L484,280" : "M440,290 C470,290 490,250 530,250 L575,250"; count: 5; duration: 1.2; cool: Tokens.cyan; warm: Tokens.cyan
              visible: !Motion.reduced && dv.rd > 0.5; reveal: dv.k; speed: Math.max(0.6, Math.min(3, 0.6 + Math.log(1 + dv.rd) / 3)) }
    Airflow { d: dv.laptop ? "M484,296 L390,296" : "M575,262 L530,262 C490,262 475,304 440,304"; count: 3; duration: 1.4; cool: Tokens.orange; warm: Tokens.orange
              visible: !Motion.reduced && dv.wr > 0.5; reveal: dv.k; speed: Math.max(0.6, Math.min(3, 0.6 + Math.log(1 + dv.wr) / 3)) }

    // ---- the aluminium cover with the detected name
    Item {
        opacity: 1 - dv.lid; visible: opacity > 0.01
        transform: Translate { y: -70 * dv.lid }
        Rectangle { x: 110; y: 190; width: 370; height: 210; radius: 14; border.width: 1; border.color: Tokens.light ? "#9CA6B3" : "#4A5260"
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Tokens.light ? "#DCE1E7" : "#3A414C" }
                        GradientStop { position: 0.5; color: Tokens.light ? "#CBD1D9" : "#2A3039" }
                        GradientStop { position: 1; color: Tokens.light ? "#D6DCE3" : "#343B46" } } }
        Rectangle { x: 150; y: 236; width: 200; height: 118; radius: 6; color: Tokens.light ? "#EEF1F5" : "#1A1F27" }
        Text { x: 170; y: 258; text: "SSD"; color: Tokens.light ? "#2B3440" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.ExtraBold }
        Text { x: 170; y: 282; width: 170; elide: Text.ElideRight; text: F.join([F.size(dv.drive.size_gb), "SATA"]); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 11 }
        Repeater { model: [[126, 206], [464, 206], [126, 384], [464, 384]]
                   Rectangle { x: modelData[0] - 4; y: modelData[1] - 4; width: 8; height: 8; radius: 4; color: Tokens.ypHole; border.width: 1; border.color: Tokens.ypLineHi } }
    }

    Item {
        opacity: dv.k
        Repeater {
            // a fixed list (1.40.4): built from dv.rd / dv.wr it was made again at every reading, so the bars
            // were drawn anew and jumped instead of sliding
            model: [{n: "Read", c: Tokens.cyan, y: 440}, {n: "Write", c: Tokens.orange, y: 480}]
            Item {
                readonly property real v: index === 0 ? dv.rd : dv.wr
                Text { x: 130; y: modelData.y - 2; text: Tr.rtl ? Tr.t(modelData.n) : modelData.n.toUpperCase(); color: Tokens.ypCaps
                       font.family: Tokens.font; font.pointSize: 7.875; font.weight: Font.Bold; font.letterSpacing: Tr.rtl ? 0 : 1.2 }
                Rectangle { x: 190; y: modelData.y; width: 270; height: 10; radius: 5; color: Tokens.ypInner }
                Rectangle { x: 190; y: modelData.y; height: 10; radius: 5; color: modelData.c; width: dv.bar(v, 270)
                            Behavior on width { NumberAnimation { duration: Motion.ms(600); easing.type: Easing.OutCubic } } }
                Text { x: 260; width: 200; y: modelData.y - 20; horizontalAlignment: Text.AlignRight; text: F.mbs(v); color: modelData.c
                       font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.Bold }
            }
        }
    }

    DLabel { id: lDet; ly: 150; px: 365; py: 246; lx: 600; delay: 1000; name: "Detected"; valueColor: Tokens.ypRead
             value: dv.drive.model || F.DASH; sub: F.join([F.size(dv.drive.size_gb), "SATA", dv.drive.form === "2.5" || dv.laptop ? "2.5\"" : "", dv.drive.letters ? dv.drive.letters.join(" ") : ""]) }
    DLabel { id: lCtrl; ly: 420; px: 400; py: 300; lx: 600; delay: 1100; name: "Controller"; valueColor: Tokens.ypTemp(dv.dl.temp, "drive")
             value: F.temp(dv.dl.temp); sub: dv.dl.health ? Tr.line(Tr.t("Health: ") + Tr.t(dv.dl.health)) : "" }
}
