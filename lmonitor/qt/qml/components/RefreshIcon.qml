import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// 1.41.1: read again - a small round icon beside a section's title on the Tools pages (they read by themselves when they
// open). Its words come as a tooltip; it turns while the page reads. Reached with Tab, pressed with Space / Enter.
Item {
    id: root
    property bool busy: false
    property string tip: "Refresh"
    signal clicked()
    width: 24; height: 24; z: 20
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: Tr.t(tip)
    function go() { if (!busy) clicked() }
    Keys.onSpacePressed: go()
    Keys.onReturnPressed: go()
    Rectangle { anchors.fill: parent; radius: 8; color: ma.containsMouse ? Tokens.fg(0.10) : "transparent"
                border.width: root.activeFocus ? 2 : 0; border.color: Tokens.accent }
    Icon { id: ic; anchors.centerIn: parent; name: "refresh"; size: 14; color: root.busy ? Tokens.accent : ma.containsMouse ? Tokens.text : Tokens.sub
           RotationAnimation on rotation { running: root.busy && root.visible && Motion.active && !Motion.reduced; from: 0; to: 360; duration: 1100; loops: Animation.Infinite
                                           onRunningChanged: if (!running) ic.rotation = 0 } }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: root.busy ? Qt.ArrowCursor : Qt.PointingHandCursor; onClicked: root.go() }
    Rectangle {                                  // the tooltip
        visible: opacity > 0; opacity: ma.containsMouse || root.activeFocus ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 120 } }
        anchors.horizontalCenter: parent.horizontalCenter; y: parent.height + 5
        width: tipT.implicitWidth + 18; height: 24; radius: 7; color: Tokens.menu; border.width: 1; border.color: Tokens.lineStrong
        Text { id: tipT; anchors.centerIn: parent; text: Tr.t(root.busy ? "Reading..." : root.tip); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.2 }
    }
}
