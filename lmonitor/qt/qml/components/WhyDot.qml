import QtQuick
import QtQuick.Window
import Lmonitor
import "."                      // components/Text.qml

// A small "i" next to a reading that shows "--" (1.41.0). A click opens the reason in plain words
// and the fix when there is one (Main.qml's WhyBox; the cause comes from engine.Missing through
// backend.dashboard.why). Nothing shows while the reading is there. Never used in the game overlays.
Item {
    id: root
    property string kind: "cpu"                  // cpu / fan / gpu / fps
    property bool missing: false                 // the reading shows "--" right now
    readonly property var info: (backend.dashboard.why || ({}))[kind] || null
    visible: missing && info !== null
    width: visible ? 16 : 0; height: 16
    Rectangle {
        anchors.centerIn: parent; width: 14; height: 14; radius: 7
        color: ma.containsMouse ? Tokens.accentA(0.18) : Tokens.fg(0.06)
        border.width: 1; border.color: ma.containsMouse ? Tokens.accentA(0.5) : Tokens.line
        Text { anchors.centerIn: parent; text: "i"; color: ma.containsMouse ? Tokens.accent : Tokens.sub
               font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.Bold }
    }
    MouseArea {
        id: ma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        onClicked: function (m) { m.accepted = true; root.Window.window.explainMissing(root.kind, root) }
    }
}
