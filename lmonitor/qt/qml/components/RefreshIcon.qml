import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// 1.41.1: read again - a small round icon beside a section's title on the Tools pages (they read by themselves when they
// open). Its words come in the window's hint box; it turns while the page reads. Reached with Tab, pressed with Space / Enter.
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
                border.width: root.activeFocus && Motion.keys ? 2 : 0; border.color: Tokens.accent }
    Icon { id: ic; anchors.centerIn: parent; name: "refresh"; size: 14; color: root.busy ? Tokens.accent : ma.containsMouse ? Tokens.text : Tokens.sub
           RotationAnimation on rotation { running: root.busy && root.visible && Motion.active && !Motion.reduced; from: 0; to: 360; duration: 1100; loops: Animation.Infinite
                                           onRunningChanged: if (!running) ic.rotation = 0 } }
    HintArea { id: ma; text: root.busy ? "Reading..." : root.tip; also: root.activeFocus; cursorShape: root.busy ? Qt.ArrowCursor : Qt.PointingHandCursor; onClicked: root.go() }
}
