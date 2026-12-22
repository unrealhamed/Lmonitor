import QtQuick
import QtQuick.Window
import Lmonitor

// A mouse area with a hint (1.42.0): while the mouse rests on it, its text shows in the window's one hint box
// (Main.qml: showHint), which wraps, flips and shifts so it never leaves the window or gets cut by a card.
MouseArea {
    id: root
    property string text: ""                     // English; shown in the app's language
    property bool raw: false                     // true: the text is ready to show (already translated)
    property bool also: false                    // shown without the mouse too (keyboard focus)
    readonly property bool wanted: text !== "" && visible && (containsMouse || also)
    anchors.fill: parent
    hoverEnabled: true; cursorShape: Qt.PointingHandCursor
    function tell() {
        var w = root.Window.window
        if (!w || !w.showHint) return
        if (wanted) w.showHint(raw ? text : Tr.t(text), root)
        else w.hideHint(root)
    }
    onWantedChanged: tell()
    onTextChanged: if (wanted) tell()
    Component.onDestruction: { var w = root.Window.window; if (w && w.hideHint) w.hideHint(root) }
}
