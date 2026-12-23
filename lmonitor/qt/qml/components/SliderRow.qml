import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// A slider with its name above it and its value at the far end (1.40.0). No label: the slider alone.
Item {
    id: root
    property string label: ""
    property real from: 0
    property real to: 100
    property real step: 1
    property real value: 0
    property string unit: ""
    signal moved(real v)
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider; Accessible.name: label
    function nudge(d) { var v = Math.max(from, Math.min(to, value + (Tr.rtl ? -d : d) * step)); if (v !== value) moved(v) }
    Keys.onLeftPressed: nudge(-1)
    Keys.onRightPressed: nudge(1)
    height: label !== "" ? 40 : 20
    Text { visible: root.label !== ""; text: root.label; color: Tokens.text
           font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
    Text { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.bottomMargin: 1; text: Math.round(root.value) + root.unit
           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9 }
    Rectangle {
        id: track
        y: root.height - 13; width: parent.width - 60; height: 6; radius: 3; color: Tokens.lineStrong
        Rectangle { width: knob.x + knob.width / 2; height: parent.height; radius: 3; color: Tokens.accent }
        Rectangle {
            id: knob; width: 16; height: 16; radius: 8; y: -5; color: Tokens.accent
            scale: drag.pressed ? 1.12 : 1
            Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 12; visible: root.activeFocus && Motion.keys; color: "transparent"; border.width: 2; border.color: Tokens.accent }
            x: Math.max(0, Math.min(1, (root.value - root.from) / (root.to - root.from))) * (track.width - width)
        }
        MouseArea {
            id: drag
            anchors.fill: parent; anchors.topMargin: -10; anchors.bottomMargin: -10
            cursorShape: Qt.PointingHandCursor
            function setFrom(mx) {
                var f = Math.max(0, Math.min(1, (mx - knob.width / 2) / (track.width - knob.width)))
                var v = root.from + f * (root.to - root.from)
                v = Math.round(v / root.step) * root.step
                if (v !== root.value) root.moved(v)
            }
            onPressed: function (m) { setFrom(m.x) }
            onPositionChanged: function (m) { if (pressed) setFrom(m.x) }
        }
    }
}
