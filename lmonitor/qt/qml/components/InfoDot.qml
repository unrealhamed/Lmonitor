import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "."                      // components/Text.qml

// A small "i" beside a word like "1% Low" (1.42.0): resting on it or a click says in one plain line what it means
// (Lmonitor/terms.js; Main.qml shows the box above everything, always inside the window). No term: no dot.
Item {
    id: root
    property string term: ""                     // a key of terms.js
    readonly property var info: Terms.terms[term] || null
    visible: info !== null
    width: visible ? 16 : 0; height: 16
    activeFocusOnTab: visible
    Accessible.role: Accessible.Button
    Accessible.name: info ? Tr.t(info[0]) + ": " + Tr.t(info[1]) : ""
    function show() { var w = root.Window.window; if (info && w && w.explainTerm) w.explainTerm(info[0], info[1], root) }
    Keys.onSpacePressed: show()
    Keys.onReturnPressed: show()
    Rectangle {
        anchors.centerIn: parent; width: 14; height: 14; radius: 7
        color: ma.containsMouse || (root.activeFocus && Motion.keys) ? Tokens.accentA(0.18) : Tokens.fg(0.06)
        border.width: 1; border.color: ma.containsMouse || (root.activeFocus && Motion.keys) ? Tokens.accentA(0.5) : Tokens.line
        Text { anchors.centerIn: parent; text: "i"; color: ma.containsMouse ? Tokens.accent : Tokens.sub
               font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.Bold }
    }
    HintArea { id: ma; anchors.margins: -4; text: root.info ? root.info[1] : ""; onClicked: function (m) { m.accepted = true; root.show() } }
}
