import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// The M.2 drive (NVMe, or SATA: its connector has a second notch) with its heatsink (desktop) or sticker (laptop) lifted: the memory chips,
// the cache and the controller. While Windows reads or writes, data runs along the board
// (faster with more traffic); the bars below are the live read / write speed.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [40, 160, 760, 360]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property bool sata: part === "m2sata"              // the same stick with a SATA drive on it
    readonly property bool laptop: hw.kind === "laptop"
    readonly property var drive: F.driveOf(hw, sata ? "m2sata" : "nvme")
    readonly property var dl: lv.drives && drive.id !== undefined ? lv.drives[drive.id] || ({}) : ({})
    readonly property real rd: dl.read || 0
    readonly property real wr: dl.write || 0
    function bar(v, full) { return v > 0.05 ? Math.max(6, full * Math.min(1, sata ? v / 550 : Math.sqrt(v / 14000))) : 0 }

    property real lid: 0
    property real k: 0
    readonly property var labels: [lCtrl, lNand]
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

    // ---- the board
    Rectangle { x: 70; y: 250; width: 460; height: 110; radius: 8; color: Tokens.ypPcb; border.width: 1; border.color: Tokens.ypPcbLine }
    Sketch { d: D.traces(76, 256, 448, 98, 18); stroke: Tokens.light ? "#A9D3C2" : "#1F4A3C"; opacity: 0.6 }
    Sketch { d: { var s = ""; for (var i = 0; i < 10; ++i) if (!(dv.sata && i === 1) && i !== 8) s += D.rect(514, 262 + i * 9, 14, 5); return s } fill: "#C9A24A" }
    Rectangle { x: 84; y: 296; width: 18; height: 18; radius: 9; color: Tokens.ypHole; border.width: 1; border.color: Tokens.ypLineHi }
    Rectangle {
        id: ctrl; x: 420; y: 276; width: 70; height: 58; radius: 4; border.width: 1; border.color: Tokens.ypLineHi
        // the controller warms up while it works (from the page clock)
        color: Motion.mix(Qt.color(Tokens.light ? "#B5BDC8" : "#3A3F48"), Tokens.ypHot, dv.rd + dv.wr > 0.5 ? Motion.breathe(2) : 0)
    }
    Text { x: 420; y: 302; width: 70; horizontalAlignment: Text.AlignHCenter; text: "CTRL"; color: Tokens.light ? "#2B3440" : "#C7CDD8"
           font.family: Tokens.font; font.pixelSize: 9; font.weight: Font.Bold }
    Rectangle { x: 340; y: 282; width: 56; height: 46; radius: 3; color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi }
    Text { x: 340; y: 300; width: 56; horizontalAlignment: Text.AlignHCenter; text: "DRAM"; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 8 }
    Repeater { model: [130, 232]
               Item { Rectangle { x: modelData; y: 270; width: 88; height: 70; radius: 3; color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi }
                      Text { x: modelData; y: 300; width: 88; horizontalAlignment: Text.AlignHCenter; text: "NAND"; color: Tokens.ypSub
                             font.family: Tokens.font; font.pixelSize: 9 } } }

    // ---- data on the move (only while there is traffic)
    Airflow { d: "M174,305 C260,330 380,330 455,305"; count: 6; duration: 1.6; cool: Tokens.cyan; warm: Tokens.cyan
              visible: !Motion.reduced && dv.rd > 0.5; speed: Math.max(0.6, Math.min(3, 0.6 + Math.log(1 + dv.rd) / 3)); reveal: dv.k }
    Airflow { d: "M455,305 L524,305"; count: 4; duration: 0.8; cool: Tokens.cyan; warm: Tokens.cyan
              visible: !Motion.reduced && dv.rd > 0.5; speed: Math.max(0.6, Math.min(3, 0.6 + Math.log(1 + dv.rd) / 3)); reveal: dv.k }
    Airflow { d: "M524,318 L455,318 C380,345 260,345 174,318"; count: 4; duration: 1.8; cool: Tokens.orange; warm: Tokens.orange
              visible: !Motion.reduced && dv.wr > 0.5; speed: Math.max(0.6, Math.min(3, 0.6 + Math.log(1 + dv.wr) / 3)); reveal: dv.k }

    // ---- heatsink (desktop) or sticker (laptop), lifted away
    Item {
        opacity: 1 - dv.lid; visible: opacity > 0.01
        transform: Translate { y: -70 * dv.lid }
        Rectangle { visible: !dv.laptop; x: 76; y: 244; width: 440; height: 122; radius: 10; color: Tokens.light ? "#D6DCE3" : "#232A35"; border.width: 1; border.color: Tokens.ypLineHi }
        Sketch { visible: !dv.laptop; d: D.fins(82, 250, 428, 110, 6, 2, true); fill: Tokens.light ? "#C3CAD4" : "#2E3540" }
        Rectangle { visible: dv.laptop; x: 110; y: 262; width: 300; height: 86; radius: 4; color: "#D8DCE3" }
        Text { visible: dv.laptop; x: 110; y: 296; width: 300; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
               text: F.driveType(dv.drive) + " " + F.size(dv.drive.size_gb).replace(" ", ""); color: "#2A303A"; font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.ExtraBold }
    }

    // ---- read / write right now
    Item {
        opacity: dv.k
        transform: Translate { y: 8 * (1 - dv.k) }
        Repeater {
            // a fixed list (1.40.4): built from dv.rd / dv.wr it was made again at every reading, so the bars
            // were drawn anew and jumped instead of sliding
            model: [{n: "Read", c: Tokens.cyan, y: 420}, {n: "Write", c: Tokens.orange, y: 460}]
            Item {
                readonly property real v: index === 0 ? dv.rd : dv.wr
                Text { x: 70; y: modelData.y - 2; text: Tr.rtl ? Tr.t(modelData.n) : modelData.n.toUpperCase(); color: Tokens.ypCaps
                       font.family: Tokens.font; font.pointSize: 7.875; font.weight: Font.Bold; font.letterSpacing: Tr.rtl ? 0 : 1.2 }
                Rectangle { x: 130; y: modelData.y; width: 400; height: 10; radius: 5; color: Tokens.ypInner }
                Rectangle { x: 130; y: modelData.y; height: 10; radius: 5; color: modelData.c; width: dv.bar(v, 400)
                            Behavior on width { NumberAnimation { duration: Motion.ms(600); easing.type: Easing.OutCubic } } }
                Text { x: 330; width: 200; y: modelData.y - 20; horizontalAlignment: Text.AlignRight; text: F.mbs(v); color: modelData.c
                       font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.Bold }
            }
        }
    }

    DLabel { id: lCtrl; ly: 296; px: 455; py: 296; delay: 1000; name: "Controller"; valueColor: Tokens.ypTemp(dv.dl.temp, "drive")
             value: F.temp(dv.dl.temp); sub: dv.dl.health ? Tr.line(Tr.t("Health: ") + Tr.t(dv.dl.health)) : "" }
    DLabel { id: lNand; ly: 220; px: 276; py: 272; delay: 1100; name: "Storage"
             value: F.size(dv.drive.size_gb) || F.DASH
             sub: F.join([dv.sata ? "SATA" : "", dv.drive.model || "", dv.drive.letters && dv.drive.letters.length ? dv.drive.letters.join(" ") : ""]) }
}
