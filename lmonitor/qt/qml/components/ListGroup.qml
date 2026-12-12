import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// A titled group of rows on one glass panel (1.40.0 lists). Put ListRow items inside; thin lines
// separate them. `side`: a short text at the far end of the title. inset: a list inside a panel.
Column {
    id: root
    property string title: ""
    property string side: ""
    property bool inset: false
    property bool big: false                      // a larger title (Hardware)
    default property alias rows: list.data
    spacing: 10
    Item {
        visible: root.title !== ""; width: root.width; height: root.big ? 20 : 16
        Text { x: 6; text: Tr.t(root.title); color: Tokens.sub
               font.family: Tokens.font; font.pointSize: root.big ? 10 : 8.4; font.weight: Font.DemiBold }
        Text { anchors.right: parent.right; anchors.rightMargin: 6; text: root.side; color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
    }
    Card {
        width: root.width; height: list.height; flat: root.inset
        Column { id: list; width: parent.width }
    }
}
