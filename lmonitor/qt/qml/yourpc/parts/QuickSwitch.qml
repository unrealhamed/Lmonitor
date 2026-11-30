import QtQuick
import Lmonitor
import "../../components"

// A compact on / off switch with its name (the same three as on the Classic Home).
Rectangle {
    id: qs
    property string label: ""
    property bool on: false
    signal toggled(bool v)
    width: qsRow.width + 22; height: 32; radius: 9; color: Tokens.card
    border.width: 1; border.color: qs.on ? Tokens.accentA(0.45) : Tokens.line
    Behavior on border.color { ColorAnimation { duration: 200 } }
    Row { id: qsRow; anchors.centerIn: parent; spacing: 10
          Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t(qs.label); color: Tokens.text
                 font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.DemiBold }
          ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: qs.on; scale: 0.85
                         onToggled: function (v) { qs.toggled(v) } } }
}
