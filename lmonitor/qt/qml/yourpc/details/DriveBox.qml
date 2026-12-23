import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../fmt.js" as F

// A drive whose type Windows does not report: a plain closed box with its name - no memory chips and no
// platter are drawn, because nothing says which it has. It only grows into place.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [60, 120, 760, 400]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var drive: F.driveOf(hw, "drive")
    readonly property var dl: lv.drives && drive.id !== undefined ? lv.drives[drive.id] || ({}) : ({})
    readonly property real rd: dl.read || 0
    readonly property real wr: dl.write || 0
    function bar(v, full) { return v > 0.05 ? Math.max(6, full * Math.min(1, v / 550)) : 0 }

    property real k: 0
    readonly property var labels: [lDet, lTemp]
    function enter() { closeA.stop(); openA.restart(); for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { openA.stop(); closeA.restart(); for (var j = 0; j < labels.length; ++j) labels[j].hide() }
    SequentialAnimation { id: openA
        ScriptAction { script: dv.k = 0 }
        PauseAnimation { duration: Motion.reduced ? 0 : 250 }
        NumberAnimation { target: dv; property: "k"; to: 1; duration: Motion.reduced ? 200 : 600; easing.type: Easing.OutCubic } }
    NumberAnimation { id: closeA; target: dv; property: "k"; to: 0; duration: 300 }

    Item {
        width: 820; height: 640; opacity: 0.4 + 0.6 * dv.k
        transform: Translate { y: 14 * (1 - dv.k) }
        Rectangle { x: 110; y: 190; width: 370; height: 190; radius: 14; border.width: 1; border.color: Tokens.light ? "#9CA6B3" : "#4A5260"
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Tokens.light ? "#DCE1E7" : "#3A414C" }
                        GradientStop { position: 0.5; color: Tokens.light ? "#CBD1D9" : "#2A3039" }
                        GradientStop { position: 1; color: Tokens.light ? "#D6DCE3" : "#343B46" } } }
        Rectangle { x: 150; y: 232; width: 220; height: 106; radius: 6; color: Tokens.light ? "#EEF1F5" : "#1A1F27" }
        Text { x: 170; y: 254; width: 184; text: Tr.t("Drive"); color: Tokens.light ? "#2B3440" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.ExtraBold }
        Text { x: 170; y: 280; width: 184; text: F.size(dv.drive.size_gb); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 11 }
        DriveLed { x: 448; y: 356; width: 8; height: 8; radius: 4; dl: dv.dl }
    }

    Item {
        opacity: dv.k
        Repeater {
            // a fixed list (1.40.4): built from dv.rd / dv.wr it was made again at every reading, so the bars
            // were drawn anew and jumped instead of sliding
            model: [{n: "Read", c: Tokens.cyan, y: 420}, {n: "Write", c: Tokens.orange, y: 460}]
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

    DLabel { id: lDet; ly: 150; px: 365; py: 246; lx: 600; delay: 700; name: "Detected"; valueColor: Tokens.ypRead
             value: dv.drive.model || F.DASH; sub: Tr.t("Windows does not say what kind of drive this is") }
    DLabel { id: lTemp; ly: 420; px: 440; py: 320; lx: 600; delay: 800; name: "Temperature"; valueColor: Tokens.ypTemp(dv.dl.temp, "drive")
             value: F.temp(dv.dl.temp); sub: dv.dl.health ? Tr.line(Tr.t("Health: ") + Tr.t(dv.dl.health)) : "" }
}
