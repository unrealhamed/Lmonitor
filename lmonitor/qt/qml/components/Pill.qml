import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// Button. primary = filled with the accent; danger = red text; otherwise a glass button. icon: a
// name of Lmonitor/icons.js before the text. States: hover, pressed, disabled (enabled: false).
Rectangle {
    id: root
    property string label: ""
    property string icon: ""
    property bool primary: false
    property bool danger: false
    property bool small: false
    property bool strong: false                  // an icon of its own, bold and in the accent (the three dots)
    property string hint: ""                     // what it does, shown while the mouse rests on it (English)
    signal clicked()
    activeFocusOnTab: true
    Accessible.role: Accessible.Button; Accessible.name: Tr.t(label || hint)
    Keys.onPressed: function (e) {
        if (e.key !== Qt.Key_Space && e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
        e.accepted = true; if (!e.isAutoRepeat) clicked()
    }
    FocusRing {}
    implicitWidth: row.width + (small ? 22 : 28)
    height: strong ? 32 : small ? 26 : 30; radius: 9
    opacity: enabled ? 1 : 0.45
    scale: ma.pressed ? 0.97 : 1
    Behavior on scale { NumberAnimation { duration: Motion.ms(90) } }
    color: primary ? (ma.containsMouse ? Tokens.accentHover : Tokens.accent)
         : danger ? (ma.containsMouse ? Tokens.tint(Tokens.danger, 0.10) : Tokens.cardHi)
         : strong ? Tokens.accentA(ma.containsMouse ? 0.26 : 0.15)
         : (ma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi)
    border.width: primary ? 0 : 1
    border.color: strong ? Tokens.accentA(0.45) : danger ? Tokens.tint(Tokens.danger, 0.40) : Tokens.line
    Behavior on color { ColorAnimation { duration: Motion.ms(90) } }
    Rectangle { x: 6; y: 1; width: parent.width - 12; height: 1; color: root.primary ? Qt.rgba(1, 1, 1, 0.28) : Tokens.glassHi }
    readonly property color ink: root.primary ? Tokens.accentText : root.danger ? Tokens.danger : root.strong ? Tokens.accent : Tokens.text
    Row {
        id: row
        anchors.centerIn: parent; spacing: 6
        Icon { visible: root.icon !== ""; name: root.icon || "dots"; size: root.strong ? 22 : 14; stroke: root.strong ? 4 : 1.6; color: root.ink; anchors.verticalCenter: parent.verticalCenter }
        Text { id: txt; visible: root.label !== ""; text: Tr.t(root.label); color: root.ink; anchors.verticalCenter: parent.verticalCenter
               font.family: Tokens.font; font.pointSize: root.small ? 8.4 : 8.9; font.weight: Font.DemiBold }
    }
    HintArea { id: ma; text: root.hint; also: root.activeFocus; enabled: root.enabled; onClicked: root.clicked() }
}
