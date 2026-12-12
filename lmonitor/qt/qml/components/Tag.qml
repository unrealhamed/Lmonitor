import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// A small colored label ("Hot", "Solved", "1 open").
Rectangle {
    id: root
    property string text: ""
    property color tone: Tokens.good
    width: t.implicitWidth + 16; height: 20; radius: 10; color: Tokens.tint(tone, 0.14)
    Text { id: t; anchors.centerIn: parent; text: root.text; color: root.tone
           font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold }
}
