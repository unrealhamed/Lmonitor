import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// "More options": rarely used settings stay one click away (1.40.0).
Item {
    id: root
    property string text: "More options"
    property bool open: false
    width: row.width + 12; height: 30
    Row {
        id: row
        x: 6; anchors.verticalCenter: parent.verticalCenter; spacing: 6
        Icon { name: "chev"; size: 13; color: ma.containsMouse ? Tokens.text : Tokens.sub; anchors.verticalCenter: parent.verticalCenter
               rotation: root.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Text { text: Tr.t(root.text); color: ma.containsMouse ? Tokens.text : Tokens.sub
               font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.open = !root.open }
}
