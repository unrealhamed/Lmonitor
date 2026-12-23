import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// The window's one hint box (1.42.0; every tooltip was a box of its own, cut by its card or the window's edge).
// As wide as its text (at most 320), under the item or above it when there is no room, always inside the window.
Item {
    id: root
    property string text: ""
    property var owner: null
    property rect at: Qt.rect(0, 0, 0, 0)        // the item's place in this layer
    visible: box.opacity > 0
    Rectangle {
        id: box
        objectName: "hintBox"
        opacity: root.owner !== null && root.text !== "" ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Motion.ms(120) } }
        width: Math.min(320, root.width - 24, t.implicitWidth + 22); height: t.height + 14; radius: 8
        x: Math.max(12, Math.min(root.width - width - 12, root.at.x + root.at.width / 2 - width / 2))
        y: root.at.y + root.at.height + 6 + height > root.height - 12 ? Math.max(12, Math.min(root.height - height - 12, root.at.y - height - 6)) : root.at.y + root.at.height + 6
        color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        Text { id: t; x: 11; y: 7; width: parent.width - 22; wrapMode: Text.WordWrap; text: root.text; color: Tokens.text
               horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
               font.family: Tokens.font; font.pointSize: 8.6; lineHeight: 1.1 }
    }
}
