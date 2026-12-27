import QtQuick
import QtQuick.Window
import Lmonitor
import "components"

// The real overlay: a frameless, transparent, always-on-top window.
// Python (OverlayHost) places it, makes it click-through and handles F9. While Lmonitor's own
// window is in front it can be dragged (backend.moving).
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
    function fit() { if (bar) { if (bar.settle) bar.settle(); keepW = Math.max(1, bar.implicitWidth); keepH = Math.max(1, bar.implicitHeight) } }
    // the content stayed clearly smaller for a while (a metric switched off, "N/A" -> a number):
    // the window gets smaller again, once - not with every changing digit
    Timer {
        interval: 8000; repeat: true; running: w.visible
        onTriggered: if (w.bar && (w.keepW > w.bar.implicitWidth + 24 || w.keepH > w.bar.implicitHeight + 8)) w.fit()
    }
    Connections {
        target: w.bar
        function onImplicitWidthChanged() { w.grow() }
        function onImplicitHeightChanged() { if (w.card) w.fit(); else w.grow() }      // the dashboard: smaller at once when the game closes
    }
    Connections {
        target: backend
        function onSettingsChanged() { w.fit() }
    }
    // 1.44.0: one beat for all that moves here, about 30 a second (qt/bridge.py setOverlayBeat): the line, the rings and a new reading
    // share one picture. Before, each asked for its own: 80 pictures a second for the dashboard in a game.
    property var view: backend.overlay       // the reading that is shown
    property var next: null                  // one that waits for the next beat
    readonly property bool sliding: visible && bar !== null && bar.sliding === true
    property real beatAt: 0
    function take(v) { next = null; view = v }
    onSlidingChanged: { beatAt = 0; backend.setOverlayBeat(sliding ? w.screen.refreshRate || 60 : 0); if (!sliding && next) take(next) }
    Connections {
        target: backend
        function onOverlayChanged() {
            var v = backend.overlay
            if (w.sliding && !!v.card === !!w.view.card && v.simple === w.view.simple) w.next = v; else w.take(v)       // another look: at once
        }
        function onOverlayBeat() {
            var t = Date.now(), dt = w.beatAt ? (t - w.beatAt) / 1000 : 0.033
            w.beatAt = t
            if (w.next) w.take(w.next)
            if (w.sliding) w.bar.beat(dt)
        }
    }
    Component.onCompleted: fit()
    title: Tr.t("Lmonitor overlay")

    // where the glass stands inside the window (it is smaller than the window: the shadow, and the smart bar's message)
    property string side: "left"             // set by OverlayHost
    readonly property real glassX: bar ? bar.glassX : 0
    readonly property real glassW: bar ? bar.glassW : 0
    readonly property real glassMargin: bar ? bar.margin : 0
    Loader {
        id: ld
        anchors.fill: parent
        // every look starts as a new bar: nothing of the look before is left (its numbers, its width)
        sourceComponent: w.card ? cardDesign : backend.overlay.simple === true ? smartDesign : barDesign
        onLoaded: { w.fit(); fadeIn.restart() }
        NumberAnimation { id: fadeIn; target: ld; property: "opacity"; from: 0; to: 1; duration: Motion.ms(180); easing.type: Easing.OutCubic }
    }
    Component {
        id: barDesign
        OverlayBar { objectName: "ovBar"; paced: true; model: w.view; style: backend.settings; side: w.side; width: w.width }
    }
    Component {
        id: smartDesign
        OverlayBar { objectName: "ovBar"; paced: true; model: w.view; style: backend.settings; side: w.side; width: w.width }
    }
    Component {
        id: cardDesign
        OverlayCard { objectName: "ovCard"; paced: true; model: w.view; style: backend.settings }
    }
    Rectangle {                         // outline while the mouse can drag it
        visible: backend.moving
        x: w.glassX - 3; y: w.glassMargin - 3; width: w.glassW + 6; height: (w.bar ? w.bar.glassH : 0) + 6
        color: "transparent"
        radius: Math.min(height / 2, 20)
        border.width: 2
        border.color: Tokens.cyan
    }
    MouseArea {
        anchors.fill: parent
        enabled: backend.moving
        cursorShape: Qt.SizeAllCursor
        onPressed: { backend.dragStart(-1); w.startSystemMove() }      // Python saves the new place when the button is released
    }
}
