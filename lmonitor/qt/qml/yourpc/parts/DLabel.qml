import QtQuick
import Lmonitor
import "../../components"
import "../fmt.js" as F

// A label of a detail picture: the dot appears, the line draws itself to the label column,
// then the name, the value (its number counts up the first time) and one line under it.
// show() / hide() are called by the detail picture (delay in ms from its opening).
Item {
    id: l
    property real px: 0; property real py: 0       // the dot on the part
    property real ly: 0                            // the label's middle line
    property real lx: 588
    property string name: ""
    property string value: "—"
    property string sub: ""
    property color valueColor: Tokens.ypText
    property int delay: 900
    property real d: 0                             // line drawn 0..1
    property real k: 0                             // text shown 0..1
    property real count: 1                         // count-up 0..1
    readonly property bool latin: !Tr.rtl
    // the picture is drawn smaller in a small window; its words shrink less, so they stay readable (1.42.0)
    readonly property real tk: { var p = l.parent; while (p && p.fit === undefined) p = p.parent
                                 return Math.max(1, Math.min(1.3, p ? 1 / Math.max(0.1, p.fit) : 1)) }
    readonly property real len: Math.abs(l.lx - 40 - l.px) + Math.abs(l.ly - l.py) + 40

    function show() { hideAnim.stop(); d = 0; k = 0; count = 0; showAnim.restart() }
    function hide() { showAnim.stop(); hideAnim.restart() }
    function now() { showAnim.stop(); hideAnim.stop(); d = 1; k = 1; count = 1 }
    SequentialAnimation {
        id: showAnim
        PauseAnimation { duration: Motion.reduced ? 0 : l.delay }
        ParallelAnimation {
            NumberAnimation { target: l; property: "d"; to: 1; duration: Motion.reduced ? 1 : 700; easing.type: Easing.OutCubic }
            SequentialAnimation {
                PauseAnimation { duration: Motion.reduced ? 0 : 150 }
                NumberAnimation { target: l; property: "k"; to: 1; duration: Motion.reduced ? 150 : 500; easing.type: Easing.OutCubic }
            }
            SequentialAnimation {
                PauseAnimation { duration: Motion.reduced ? 0 : 150 }
                NumberAnimation { target: l; property: "count"; to: 1; duration: Motion.reduced ? 1 : 900; easing.type: Easing.OutCubic }
            }
        }
    }
    NumberAnimation { id: hideAnim; target: l; properties: "k,d"; to: 0; duration: 300; easing.type: Easing.InQuad }

    // "1 640 rpm" at count 0.5 -> "820 rpm": the first number of the text counts up
    function counted(v, c) {
        if (c >= 1) return v
        var m = /^([^0-9]*)([0-9](?:[0-9.,]| (?=[0-9]))*)(.*)$/.exec(v)
        if (!m) return v
        var raw = m[2].replace(/[ ,]/g, ""), target = parseFloat(raw)
        if (!isFinite(target)) return v
        var dec = (raw.split(".")[1] || "").length
        var n = (target * c).toFixed(dec)
        if (m[2].indexOf(" ") >= 0 && target >= 1000) { var s = String(Math.round(target * c)); n = s.length > 3 ? s.slice(0, -3) + " " + s.slice(-3) : s }
        return m[1] + n + m[3]
    }

    Sketch {
        d: "M" + l.px + "," + l.py + " L" + (l.lx - 40) + "," + l.py + " L" + (l.lx - 22) + "," + l.ly + " L" + (l.lx - 10) + "," + l.ly
        stroke: Tokens.ypLineHi; sw: 1
        dash: [l.len, l.len]; dashOffset: l.len * (1 - l.d)
        visible: l.d > 0
    }
    Rectangle { x: l.px - 3.5; y: l.py - 3.5; width: 7; height: 7; radius: 3.5; color: l.valueColor
                border.width: 2; border.color: Tokens.bg0; opacity: Math.min(1, l.d * 4); scale: 0.5 + 0.5 * Math.min(1, l.d * 3) }
    Item {
        opacity: l.k
        transform: Translate { x: -8 * (1 - l.k) }
        Text { x: l.lx; y: l.ly - 17 * l.tk; width: 230
               text: l.latin ? F.caps(l.name) : Tr.t(l.name)
               color: Tokens.ypCaps; font.family: Tokens.font; font.pointSize: (l.latin ? 7.875 : 8.625) * l.tk
               font.weight: Font.Bold; font.letterSpacing: l.latin ? 1.2 : 0 }
        Text { x: l.lx; y: l.ly - 2 * l.tk; width: 230
               text: l.counted(l.value, l.count)
               color: l.valueColor; font.family: Tokens.font; font.pixelSize: 16 * l.tk; font.weight: Font.Bold }
        Text { x: l.lx; y: l.ly + 18 * l.tk; width: l.tk > 1 ? 208 : 230; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPointSize: 6
               text: Tr.line(l.sub); color: Tokens.ypDim; font.family: Tokens.font; font.pointSize: 7.875 * l.tk }
    }
}
