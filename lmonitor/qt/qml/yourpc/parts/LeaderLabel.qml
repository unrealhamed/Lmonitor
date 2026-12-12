import QtQuick
import Lmonitor
import "../../components"

// A reading next to the picture: a dot on the part, a thin line to the label column, then
// the name (small caps), the value (big) and one line under it. Values are real readings;
// unknown shows "—".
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
    property bool plate: false                     // a backing plate (3D zoomed in: the model may be behind the text)
    property bool lineOn: true                     // false: the part's point is out of view (zoomed in): no line, no dot
    readonly property bool latin: !Tr.rtl
    opacity: reveal

    Rectangle {
        x: l.lx - 8; y: l.ly - 21; width: 216; height: 58; radius: 8
        color: Qt.rgba(Tokens.bg0.r, Tokens.bg0.g, Tokens.bg0.b, .86); border.width: 1; border.color: Tokens.line
        opacity: l.plate ? 1 : 0; visible: opacity > .01
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    Sketch {
        visible: l.lineOn
        d: "M" + l.px + "," + l.py + " L" + l.ex + "," + l.py + " L" + (l.ex + 10) + "," + l.ly + " L" + (l.lx - 10) + "," + l.ly
        stroke: l.hover > 0 ? Qt.tint(Tokens.ypLineHi, Tokens.accentA(0.7 * l.hover)) : Tokens.ypLineHi
        sw: 1
    }
    Rectangle { visible: l.lineOn; x: l.px - 3; y: l.py - 3; width: 6; height: 6; radius: 3; color: l.valueColor }
    Text {
        x: l.lx; y: l.ly - 16; width: 180
        text: l.latin ? l.name.toUpperCase() : Tr.t(l.name)
        color: Tokens.ypCaps; font.family: Tokens.font; font.pointSize: l.latin ? 7.875 : 8.625
        font.weight: Font.Bold; font.letterSpacing: l.latin ? 1.2 : 0
    }
    Text {
        x: l.lx; y: l.ly - 1; width: 190
        text: l.value
        color: l.hover > 0.5 ? Tokens.accent : l.valueColor
        font.family: Tokens.font; font.pixelSize: 16; font.weight: Font.Bold
        Behavior on color { ColorAnimation { duration: 250 } }
    }
    Text {
        x: l.lx; y: l.ly + 19; width: 200; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPointSize: 6
        text: Tr.line(l.sub); color: Tokens.ypDim
        font.family: Tokens.font; font.pointSize: 7.875
    }
}
