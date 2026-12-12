import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The small title over a panel or a list (1.40.0), with an optional text at its far end.
Item {
    id: root
    property string text: ""
    property string side: ""
    property color sideColor: Tokens.dim
    property bool big: false                      // larger (Hardware)
    width: parent ? parent.width : 300; height: big ? 20 : 16
    Text { x: 6; text: Tr.t(root.text); color: Tokens.sub; font.family: Tokens.font; font.pointSize: root.big ? 10 : 8.4; font.weight: Font.DemiBold }
    Text { anchors.right: parent.right; anchors.rightMargin: 6; text: root.side; color: root.sideColor
           font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
}
