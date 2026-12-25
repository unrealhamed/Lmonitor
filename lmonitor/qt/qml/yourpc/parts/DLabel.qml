import QtQuick
import Lmonitor
import "../../components"
import "../fmt.js" as F

// A label of a detail picture: the dot appears, the line draws itself to the label column,
// then the name, the value and one line under it.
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
    property real room: 230                        // how wide the words may be: longer ones are written smaller, never cut
    readonly property bool latin: !Tr.rtl
    // the picture is drawn smaller in a small window; its words shrink less, so they stay readable (1.42.0)
    readonly property real tk: { var p = l.parent; while (p && p.fit === undefined) p = p.parent
                                 return Math.max(1, Math.min(1.3, p ? 1 / Math.max(0.1, p.fit) : 1)) }
    readonly property real len: Math.abs(l.lx - 40 - l.px) + Math.abs(l.ly - l.py) + 40

    function show() { hideAnim.stop(); d = 0; k = 0; showAnim.restart() }
    function hide() { showAnim.stop(); hideAnim.restart() }
    function now() { showAnim.stop(); hideAnim.stop(); d = 1; k = 1 }
    SequentialAnimation {
        id: showAnim
        PauseAnimation { duration: Motion.reduced ? 0 : l.delay }
        ParallelAnimation {
            NumberAnimation { target: l; property: "d"; to: 1; duration: Motion.reduced ? 1 : 700; easing.type: Easing.OutCubic }
            SequentialAnimation {
                PauseAnimation { duration: Motion.reduced ? 0 : 150 }
                NumberAnimation { target: l; property: "k"; to: 1; duration: Motion.reduced ? 150 : 500; easing.type: Easing.OutCubic }
            }
        }
    }
    NumberAnimation { id: hideAnim; target: l; properties: "k,d"; to: 0; duration: 300; easing.type: Easing.InQuad }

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
        Text { x: l.lx; y: l.ly - 17 * l.tk; width: l.room; fontSizeMode: Text.HorizontalFit; minimumPointSize: 6; elide: Text.ElideRight; horizontalAlignment: Text.AlignLeft
               text: l.latin ? F.caps(l.name) : Tr.t(l.name)
               color: Tokens.ypCaps; font.family: Tokens.font; font.pointSize: (l.latin ? 7.875 : 8.625) * l.tk
               font.weight: Font.Bold; font.letterSpacing: l.latin ? 1.2 : 0 }
        Text { x: l.lx; y: l.ly - 2 * l.tk; width: l.room; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9
               text: l.value
               color: l.valueColor; font.family: Tokens.font; font.pixelSize: 16 * l.tk; font.weight: Font.Bold }
        Text { x: l.lx; y: l.ly + 18 * l.tk; width: Math.min(l.room, l.tk > 1 ? 208 : 230); wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; horizontalAlignment: Text.AlignLeft       // a long one goes on in a second line, never smaller
               text: Tr.line(l.sub); color: Tokens.ypDim; font.family: Tokens.font; font.pointSize: 7.875 * l.tk }
    }
}
