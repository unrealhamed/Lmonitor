import QtQuick
import QtQuick.Window
import Lmonitor
import "components"

// The real overlay: a frameless, transparent, always-on-top window.
// Python (OverlayHost) places it, makes it click-through and handles F9 /
// move mode. In move mode the bar can be dragged; right-click ends it.
Window {
    id: w
    visible: false
    color: "transparent"
    // The window only grows while the numbers change (99 -> 100 fps, 9 -> 10 W...).
    // Resizing an always-on-top window over a game every half second costs the game
    // frames, so it shrinks only when the settings change.
    property real keepW: 1
    property real keepH: 1
    width: keepW
    height: keepH
    // 1.31.0: two designs - the classic bar or the card (Overlay > Design); only one exists at a time
    readonly property bool card: backend.settings.ov_design === "card"
    readonly property Item bar: ld.item
    function grow() {
        if (!bar) return
        if (bar.implicitWidth > keepW) keepW = bar.implicitWidth
        if (bar.implicitHeight > keepH) keepH = bar.implicitHeight
    }
    function fit() { if (bar) { keepW = Math.max(1, bar.implicitWidth); keepH = Math.max(1, bar.implicitHeight) } }
    // the content stayed clearly smaller for a while (a metric switched off, "N/A" -> a number):
    // the window gets smaller again, once - not with every changing digit
    Timer {
        interval: 8000; repeat: true; running: w.visible
        onTriggered: if (w.bar && (w.keepW > w.bar.implicitWidth + 24 || w.keepH > w.bar.implicitHeight + 8)) w.fit()
    }
    Connections {
        target: w.bar
        function onImplicitWidthChanged() { w.grow() }
        function onImplicitHeightChanged() { w.grow() }
    }
    Connections {
        target: backend
        function onSettingsChanged() { w.fit() }
    }
    Component.onCompleted: fit()
    title: Tr.t("Lmonitor overlay")

    readonly property string edge: ({left: "left", right: "right", center: "center", ml: "left", mc: "center", mr: "right", bl: "left", bc: "center", br: "right"})[backend.settings.pos] || ""
    Loader {
        id: ld
        anchors.fill: parent
        sourceComponent: w.card ? cardDesign : barDesign
        onLoaded: w.fit()
    }
    Component {
        id: barDesign
        OverlayBar { objectName: "ovBar"; model: backend.overlay; style: backend.settings; edge: w.edge }
    }
    Component {
        id: cardDesign
        OverlayCard { objectName: "ovCard"; model: backend.overlay; style: backend.settings; edge: w.edge }
    }
    Rectangle {                         // move-mode outline
        visible: backend.moving
        x: w.bar ? w.bar.cx : 0; width: w.bar ? w.bar.implicitWidth : 0; height: w.bar ? w.bar.implicitHeight : 0
        color: "transparent"
        radius: 10
        border.width: 2
        border.color: Tokens.cyan
    }
    MouseArea {
        anchors.fill: parent
        enabled: backend.moving
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: function (m) {
            if (m.button === Qt.RightButton) backend.setMoving(false)
            else w.startSystemMove()
        }
        onReleased: backend.saveMoved()
    }
}
