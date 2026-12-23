import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../../components"
import "../parts"
import "../fmt.js" as F

// A hard drive with its cover lifted (new, in the style of the others): the spinning
// platter, and the read / write head arm that swings across the tracks while Windows reads
// or writes and parks at the edge when the drive is idle.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [60, 110, 760, 420]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var drive: F.driveOf(hw, "hdd")
    // the size of the case only when the drive says it, or in a laptop (there is no room for 3.5")
    readonly property string inch: drive.form === "2.5" || drive.form === "3.5" ? drive.form + "\"" : hw.kind === "laptop" ? "2.5\"" : ""
    readonly property var dl: lv.drives && drive.id !== undefined ? lv.drives[drive.id] || ({}) : ({})
    readonly property real rd: dl.read || 0
    readonly property real wr: dl.write || 0
    readonly property bool busy: rd + wr > 0.3
    function bar(v, full) { return v > 0.05 ? Math.max(6, full * Math.min(1, v / 250)) : 0 }

    property real lid: 0
    property real k: 0
    readonly property var labels: [lDet, lTemp]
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

    // ---- the casting
    Rectangle { x: 120; y: 160; width: 370; height: 290; radius: 16; color: Tokens.light ? "#D9DEE5" : "#262C35"; border.width: 1; border.color: Tokens.ypLineHi }
    Rectangle { x: 132; y: 172; width: 346; height: 266; radius: 12; color: Tokens.light ? "#E8ECF1" : "#1B2029"; border.width: 1; border.color: Tokens.ypLine }

    // ---- the platter: a mirror disc with tracks; a sheen turns with it
    Item {
        id: platter
        x: 268 - 118; y: 305 - 118; width: 236; height: 236
        Rectangle { anchors.fill: parent; radius: width / 2; color: Tokens.light ? "#C9D0D9" : "#3A414C"; border.width: 1; border.color: Tokens.ypLineHi }
        Repeater { model: 6
                   Rectangle { anchors.centerIn: parent; width: 220 - index * 26; height: width; radius: width / 2; color: "transparent"
                               border.width: 1; border.color: Tokens.light ? Qt.rgba(1, 1, 1, 0.5) : Qt.rgba(1, 1, 1, 0.06) } }
        Shape {
            id: sheen
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            property real angle: 0
            rotation: angle
            ShapePath {
                strokeWidth: -1
                fillGradient: ConicalGradient {
                    centerX: 118; centerY: 118; angle: 0
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                    GradientStop { position: 0.08; color: Qt.rgba(1, 1, 1, Tokens.light ? 0.45 : 0.16) }
                    GradientStop { position: 0.2; color: Qt.rgba(1, 1, 1, 0) }
                    GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0) }
                    GradientStop { position: 0.58; color: Qt.rgba(1, 1, 1, Tokens.light ? 0.35 : 0.1) }
                    GradientStop { position: 0.7; color: Qt.rgba(1, 1, 1, 0) }
                    GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                }
                PathAngleArc { centerX: 118; centerY: 118; radiusX: 117; radiusY: 117; startAngle: 0; sweepAngle: 360 }
            }
            Connections { target: Motion; enabled: sheen.visible
                          function onStepped(dt) { sheen.angle = (sheen.angle + dt * 180) % 360 } }
        }
        Rectangle { anchors.centerIn: parent; width: 52; height: 52; radius: 26; color: Tokens.ypHub; border.width: 1; border.color: Tokens.ypLineHi }
        Repeater { model: 6
                   Rectangle { x: 118 + 16 * Math.cos(index * Math.PI / 3) - 3; y: 118 + 16 * Math.sin(index * Math.PI / 3) - 3
                               width: 6; height: 6; radius: 3; color: Tokens.ypHole } }
    }

    // ---- the head arm: swings across the tracks while busy, parks when idle
    Item {
        id: arm
        x: 440; y: 400
        property real target: 34                // degrees: 34 = parked at the edge
        rotation: target
        Behavior on rotation { NumberAnimation { duration: Motion.reduced ? 0 : 180; easing.type: Easing.InOutQuad } }
        Timer {
            interval: 170 + Math.random() * 220; repeat: true
            running: dv.busy && Motion.active && !Motion.reduced && dv.lid > 0.9
            onTriggered: { arm.target = -4 + Math.random() * 30; interval = 140 + Math.random() * 260 }
            onRunningChanged: if (!running) arm.target = 34
        }
        Sketch { d: "M-14,-6 L-150,-150 L-156,-144 L-14,6 Z"; fill: Tokens.light ? "#AEB7C3" : "#5A6370" }
        Rectangle { x: -164; y: -164; width: 16; height: 22; radius: 3; rotation: -45; color: Tokens.light ? "#8E98A6" : "#7A8392" }
        Rectangle { x: -22; y: -22; width: 44; height: 44; radius: 22; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: -7; y: -7; width: 14; height: 14; radius: 7; color: Tokens.ypHole }
    }
    Rectangle { x: 452; y: 172; width: 26; height: 70; radius: 4; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }   // the magnet

    // ---- the cover with the detected name
    Item {
        opacity: 1 - dv.lid; visible: opacity > 0.01
        transform: Translate { y: -70 * dv.lid }
        Rectangle { x: 120; y: 160; width: 370; height: 290; radius: 16; border.width: 1; border.color: Tokens.light ? "#9CA6B3" : "#4A5260"
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Tokens.light ? "#DCE1E7" : "#3A414C" }
                        GradientStop { position: 0.5; color: Tokens.light ? "#CBD1D9" : "#2A3039" }
                        GradientStop { position: 1; color: Tokens.light ? "#D6DCE3" : "#343B46" } } }
        Rectangle { x: 160; y: 220; width: 220; height: 120; radius: 6; color: Tokens.light ? "#EEF1F5" : "#1A1F27" }
        Text { x: 180; y: 244; text: "HDD"; color: Tokens.light ? "#2B3440" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.ExtraBold }
        Text { x: 180; y: 268; width: 190; elide: Text.ElideRight; text: F.join([F.size(dv.drive.size_gb), dv.inch]); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 11 }
    }

    Item {
        opacity: dv.k
        Repeater {
            // a fixed list (1.40.4): built from dv.rd / dv.wr it was made again at every reading, so the bars
            // were drawn anew and jumped instead of sliding
            model: [{n: "Read", c: Tokens.cyan, y: 480}, {n: "Write", c: Tokens.orange, y: 516}]
            Item {
                readonly property real v: index === 0 ? dv.rd : dv.wr
                Text { x: 120; y: modelData.y - 2; text: Tr.rtl ? Tr.t(modelData.n) : modelData.n.toUpperCase(); color: Tokens.ypCaps
                       font.family: Tokens.font; font.pointSize: 7.875; font.weight: Font.Bold; font.letterSpacing: Tr.rtl ? 0 : 1.2 }
                Rectangle { x: 180; y: modelData.y; width: 310; height: 10; radius: 5; color: Tokens.ypInner }
                Rectangle { x: 180; y: modelData.y; height: 10; radius: 5; color: modelData.c; width: dv.bar(v, 310)
                            Behavior on width { NumberAnimation { duration: Motion.ms(600); easing.type: Easing.OutCubic } } }
                Text { x: 290; width: 200; y: modelData.y - 20; horizontalAlignment: Text.AlignRight; text: F.mbs(v); color: modelData.c
                       font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.Bold }
            }
        }
    }

    DLabel { id: lDet; ly: 190; px: 380; py: 230; lx: 600; delay: 1000; name: "Detected"; valueColor: Tokens.ypRead
             value: dv.drive.model || F.DASH; sub: F.join([F.size(dv.drive.size_gb), Tr.t("Hard drive"), dv.inch, dv.drive.letters ? dv.drive.letters.join(" ") : ""].filter(function (x) { return x }).map(function (x) { return "\u2068" + x + "\u2069" })) }
    DLabel { id: lTemp; ly: 330; px: 486; py: 330; lx: 600; delay: 1100; name: "Temperature"; valueColor: Tokens.ypTemp(dv.dl.temp, "drive")
             value: F.temp(dv.dl.temp)
             sub: dv.busy ? Tr.t("reading or writing") : Tr.t("resting") }
}
