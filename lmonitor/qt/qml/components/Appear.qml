import QtQuick
import Lmonitor

// Put this in a dialog or a box: it comes in with the menus' own movement (a soft fade and a little growth) each time
// it is shown. Nothing moves in Lite mode, Power saver or with animations off in Windows.
Item {
    id: root
    property bool on: parent ? parent.visible : false
    function run() { if (on && !Motion.still && parent) go.restart() }
    onOnChanged: run()
    Component.onCompleted: run()
    ParallelAnimation {
        id: go
        NumberAnimation { target: root.parent; property: "opacity"; from: 0; to: 1; duration: 170; easing.type: Easing.OutCubic }
        NumberAnimation { target: root.parent; property: "scale"; from: 0.95; to: 1; duration: 210; easing.type: Easing.OutBack; easing.overshoot: 0.8 }
    }
}
