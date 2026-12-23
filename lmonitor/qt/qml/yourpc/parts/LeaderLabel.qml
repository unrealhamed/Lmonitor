import QtQuick
import Lmonitor
import "../../components"
import "../fmt.js" as F

// A reading next to the picture: a dot on the part, a thin line to the label column, then
// the name (small caps), the value (big) and one line under it. Values are real readings;
// unknown shows "—". The text is also a button without a look of its own: it says so with activated() / pointed()
// and the scene does what a click on the part itself does; only the keyboard's focus draws a ring.
Item {
    id: l
    property real px: 0; property real py: 0       // the dot on the part
    property real ly: 0                            // the label's middle line
    property real lx: 588                          // the label column
    property real ex: lx - 48                      // where the line bends
    property string name: ""
    property string value: "—"
    property string sub: ""
    property color valueColor: Tokens.ypText
    property real hover: 0                         // 0..1 the part is pointed at
    property real reveal: 1                        // 0..1 (intro)
    property color tone: Tokens.ypText             // the part's color, for the dot at the line's end
    property string key: ""                        // the part it opens (cpu, gpu, fans...)
    property bool can: false                       // the part can be opened now
    signal activated()
    signal pointed(bool on)
    readonly property bool latin: !Tr.rtl
    // the picture is drawn smaller in a small window; its small words shrink less, so they stay readable (1.42.0)
    readonly property real tk: { var p = l.parent; while (p && p.fit === undefined) p = p.parent
                                 return Math.max(1, Math.min(1.18, p ? 1 / Math.max(0.1, p.fit) : 1)) }
    opacity: reveal

    Item {
        id: area
        x: l.lx - 8; y: l.ly - 18 * l.tk; height: 52 * l.tk
        width: Math.min(200, Math.max(nameT.implicitWidth, valueT.implicitWidth, subT.implicitWidth)) + 16
        activeFocusOnTab: l.can && l.visible
        onActiveFocusChanged: l.pointed(activeFocus)
        Keys.onPressed: function (e) {
            if (!l.can || e.isAutoRepeat || [Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].indexOf(e.key) < 0) return
            e.accepted = true; l.activated()
        }
        Rectangle { anchors.fill: parent; radius: 8; color: "transparent"; visible: area.activeFocus && Motion.keys; border.width: 1.5; border.color: Tokens.accent }
        MouseArea { anchors.fill: parent; enabled: l.can; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onContainsMouseChanged: l.pointed(containsMouse)
                    onClicked: l.activated() }
    }
    Sketch {
        d: "M" + l.px + "," + l.py + " L" + l.ex + "," + l.py + " L" + (l.ex + 10) + "," + l.ly + " L" + (l.lx - 10) + "," + l.ly
        stroke: l.hover > 0 ? Qt.tint(Tokens.ypLineHi, Tokens.accentA(0.7 * l.hover)) : Tokens.ypLineHi
        sw: 1
    }
    Rectangle { x: l.px - 3; y: l.py - 3; width: 6; height: 6; radius: 3; color: l.valueColor }
    Rectangle { x: l.lx - 13; y: l.ly - 3; width: 6; height: 6; radius: 3; color: l.tone }      // the line's end, beside the text: the part's color
    Text {
        id: nameT
        x: l.lx; y: l.ly - 16 - (l.tk - 1) * 16; width: 200
        text: l.latin ? F.caps(l.name) : Tr.t(l.name)
        color: Tokens.ypCaps; font.family: Tokens.font; font.pointSize: (l.latin ? 7.875 : 8.625) * l.tk
        font.weight: Font.Bold; font.letterSpacing: l.latin ? 1.2 : 0
    }
    Text {
        id: valueT
        x: l.lx; y: l.ly - 1; width: 200
        text: l.value
        color: l.hover > 0.5 ? Tokens.accent : l.valueColor
        font.family: Tokens.font; font.pixelSize: 16; font.weight: Font.Bold
        Behavior on color { ColorAnimation { duration: Motion.ms(250) } }
    }
    Text {
        id: subT
        x: l.lx; y: l.ly + 19; width: 200; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPointSize: 6
        text: Tr.line(l.sub); color: Tokens.ypDim
        font.family: Tokens.font; font.pointSize: 7.875 * l.tk
    }
}
