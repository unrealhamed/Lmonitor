import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// "More options": rarely used settings stay one click away (1.40.0).
// bar (1.41.1): a button as wide as its column - icon, words, chevron - for a part people should not miss.
Item {
    id: root
    property string text: "More options"
    property bool open: false
    property bool bar: false
    property string icon: ""
    width: bar && parent ? parent.width : row.width + 12; height: bar ? 46 : 30
    activeFocusOnTab: bar
    Keys.onSpacePressed: root.open = !root.open
    Keys.onReturnPressed: root.open = !root.open
    Rectangle {
        visible: root.bar; anchors.fill: parent; radius: Tokens.radius
        color: ma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi
        border.width: root.activeFocus && Motion.keys ? 2 : 1; border.color: root.activeFocus && Motion.keys ? Tokens.accent : Tokens.lineStrong
    }
    Row {
        id: row
        x: root.bar ? 16 : 6; anchors.verticalCenter: parent.verticalCenter; spacing: root.bar ? 10 : 6
        Icon { visible: !root.bar; name: "chev"; size: 13; color: ma.containsMouse ? Tokens.text : Tokens.sub; anchors.verticalCenter: parent.verticalCenter
               rotation: root.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } }
        Icon { visible: root.bar && root.icon !== ""; name: root.icon || "dots"; size: 17; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
        Text { text: Tr.t(root.text); color: root.bar || ma.containsMouse ? Tokens.text : Tokens.sub; anchors.verticalCenter: parent.verticalCenter
               font.family: Tokens.font; font.pointSize: root.bar ? 9.8 : 8.4; font.weight: Font.DemiBold }
    }
    Icon { visible: root.bar; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
           name: "chev"; size: 16; color: Tokens.text; rotation: root.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.open = !root.open }
}
