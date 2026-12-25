import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// "Beta" beside the app's name (1.43.0): the place where people look to see what program this is. Quiet on purpose: it is a fact, not a
// warning. What it means shows while the mouse rests on it.
Rectangle {
    id: badge
    width: word.implicitWidth + 12; height: 16; radius: 8
    color: Tokens.accentA(Tokens.light ? 0.12 : 0.20); border.width: 1; border.color: Tokens.accentA(0.45)
    Text { id: word; anchors.centerIn: parent; text: Tr.t("Beta"); color: Tokens.light ? Tokens.accent : Tokens.text; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold }
    HintArea { text: "Lmonitor is in beta: updates may come often and without much notice."; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton }
}
