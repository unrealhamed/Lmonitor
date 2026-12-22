import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

Rectangle {
    id: root
    property bool checked: false
    signal toggled(bool on)
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox; Accessible.checked: checked
    Keys.onPressed: function (e) {
        if (e.key !== Qt.Key_Space && e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
        e.accepted = true; if (!e.isAutoRepeat) toggled(!checked)
    }
    FocusRing {}
    width: 18; height: 18; radius: 5
    color: checked ? Tokens.accent : Tokens.cardHi
    border.width: checked ? 0 : 1; border.color: ma.containsMouse ? Tokens.accent : Tokens.lineStrong
    Text { anchors.centerIn: parent; visible: root.checked; text: ""; color: Tokens.accentText
           font.family: Tokens.iconFont; font.pixelSize: 12 }
    MouseArea { id: ma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true
                cursorShape: Qt.PointingHandCursor; onClicked: root.toggled(!root.checked) }
}
