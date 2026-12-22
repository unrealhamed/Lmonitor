import QtQuick
import Lmonitor

// The line around the button the keyboard is on (Tab). A mouse click does not move the keyboard there, so it stays hidden.
Rectangle {
    property int gap: 3                          // negative: inside, where the edge would be cut
    anchors.fill: parent; anchors.margins: -gap
    radius: (parent.radius || 0) + gap; color: "transparent"
    visible: parent.activeFocus
    border.width: 2; border.color: Tokens.accent
}
