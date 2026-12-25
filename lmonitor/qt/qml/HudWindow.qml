import QtQuick
import QtQuick.Window
import Lmonitor
import "components"

// The graph overlay's window: frameless, transparent, always
// on top, click-through. While Lmonitor's own window is in front it can be dragged
// (Python's _Drag lets the window take the mouse only then). Its size depends on the settings
// only, so new numbers never resize it over the game.
Window {
    id: w
    property int slot: 0
    readonly property var st: backend.hudStates[slot] || ({grab: false})
    visible: false
    color: "transparent"
    width: hudView.implicitWidth
    height: hudView.implicitHeight
    title: Tr.t("Lmonitor graph overlay")

    GraphHud {
        id: hudView
        animate: w.visible && !Motion.still      // hidden (off / F9), Lite mode, Power saver: its scroll clock stops
        info: backend.huds[w.slot] || ({items: [], accent: "#35d6ff"})
        style: backend.hudStyles[w.slot] || ({})
    }
    Rectangle {                         // one outline around all the capsules while they can be dragged
        x: hudView.margin - 4; y: hudView.margin - 4; width: hudView.glassW + 8; height: hudView.glassH + 8
        visible: w.st.grab
        color: "transparent"; radius: 19
        border.width: 2; border.color: Tokens.cyan
    }
    MouseArea {
        anchors.fill: parent
        enabled: w.st.grab
        cursorShape: Qt.SizeAllCursor
        onPressed: { backend.dragStart(w.slot); w.startSystemMove() }  // Python saves the new place when the button is released
    }
}
