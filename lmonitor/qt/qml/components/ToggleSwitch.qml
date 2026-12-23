import QtQuick
import Lmonitor
import "."

// On / off switch (1.40.0): the accent color when on, a white knob with a soft edge.
Rectangle {
    id: root
    property bool checked: false
    signal toggled(bool on)
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox; Accessible.checked: checked
    Keys.onPressed: function (e) {
        if (e.key !== Qt.Key_Space && e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
        e.accepted = true; if (!e.isAutoRepeat) toggled(!checked)
    }
    FocusRing {}
    width: 38; height: 22; radius: 11
    opacity: enabled ? 1 : 0.45
    color: checked ? Tokens.accent : Tokens.lineStrong
    Behavior on color { ColorAnimation { duration: Motion.ms(160) } }
    Rectangle { y: 2.6; width: 18; height: 18.6; radius: 9; color: Qt.rgba(0, 0, 0, 0.14); x: knob.x }
    Rectangle {
        id: knob
        y: 2; width: 18; height: 18; radius: 9; color: "white"
        x: root.checked ? parent.width - width - 2 : 2
        Behavior on x { NumberAnimation { duration: Motion.ms(200); easing.type: Easing.OutCubic } }
    }
    MouseArea { anchors.fill: parent; anchors.margins: -6; enabled: root.enabled
                cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
