import QtQuick
import Lmonitor

// On / off switch (1.40.0): the accent color when on, a white knob with a soft edge.
Rectangle {
    id: root
    property bool checked: false
    signal toggled(bool on)
    width: 38; height: 22; radius: 11
    opacity: enabled ? 1 : 0.45
    color: checked ? Tokens.accent : Tokens.lineStrong
    Behavior on color { ColorAnimation { duration: 160 } }
    Rectangle { y: 2.6; width: 18; height: 18.6; radius: 9; color: Qt.rgba(0, 0, 0, 0.14); x: knob.x }
    Rectangle {
        id: knob
        y: 2; width: 18; height: 18; radius: 9; color: "white"
        x: root.checked ? parent.width - width - 2 : 2
        Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }
    MouseArea { anchors.fill: parent; anchors.margins: -6; enabled: root.enabled
                cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
