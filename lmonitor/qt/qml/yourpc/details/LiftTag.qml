import QtQuick
import Lmonitor
import "../parts"

// The words beside one layer of an opened part (Opened.qml).
DLabel {
    id: tag
    property var op
    property int i: 0                       // its place in op.ys
    property bool mine: true
    property var dot: [0, 0]                // on the picture
    readonly property bool wanted: mine && op.up
    lx: 596; room: op.scene.tagRoom; delay: i * 110; ly: op.ys[i]; px: dot[0]; py: dot[1]
    opacity: op.rig.hot < 0 || op.rig.hot === op.of[i] ? 1 : 0.4
    Behavior on opacity { NumberAnimation { duration: Motion.ms(180) } }
    onWantedChanged: wanted ? show() : hide()
}
