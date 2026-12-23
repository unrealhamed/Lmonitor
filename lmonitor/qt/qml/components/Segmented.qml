import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// Choice of a few options. model: list of strings; `index` is the selected one (-1 = none).
// A sunk well with the chosen option as a raised glass tile that slides between options. Each
// option is as wide as its text; given another width, the options share the difference.
Rectangle {
    id: root
    property var model: []
    property int index: 0
    signal picked(int i)
    // the keyboard: Left / Right move the mark, Space / Enter choose (like components/PosGrid.qml)
    property int mark: 0
    activeFocusOnTab: true
    Accessible.role: Accessible.PageTabList; Accessible.name: Tr.t(model[activeFocus ? mark : index] || "")
    onActiveFocusChanged: if (activeFocus) mark = Math.max(0, index)
    function move(d) { Motion.keys = true; mark = Math.max(0, Math.min(model.length - 1, mark + (Tr.rtl ? -d : d))) }
    Keys.onLeftPressed: move(-1)
    Keys.onRightPressed: move(1)
    Keys.onSpacePressed: if (mark !== index) picked(mark)
    Keys.onReturnPressed: if (mark !== index) picked(mark)
    Keys.onEnterPressed: if (mark !== index) picked(mark)
    FocusRing {}
    implicitWidth: natural + 6
    width: implicitWidth
    height: 32; radius: 10
    color: Tokens.well
    property real natural: 0
    readonly property real extra: (width - 6 - natural) / Math.max(1, model.length)
    function measure() {
        var w = 0
        for (var i = 0; i < rep.count; ++i) { var it = rep.itemAt(i); if (it) w += it.need }
        natural = w + 2 * Math.max(0, rep.count - 1)
    }
    readonly property Item at: { rep.count; natural; return index >= 0 ? rep.itemAt(index) : null }
    Rectangle {                                   // the raised tile under the chosen option
        visible: root.at !== null
        x: root.at ? root.at.x + 3 : 3; y: 3; width: root.at ? root.at.width : 0; height: root.height - 6
        radius: 7; color: Tokens.raised
        border.width: 1; border.color: Tokens.line
        Behavior on width { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } }
        Behavior on x { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } }
        Rectangle { x: 6; y: 1; width: parent.width - 12; height: 1; color: Tokens.glassHi }
    }
    Row {
        x: 3; y: 3; height: root.height - 6; spacing: 2
        Repeater {
            id: rep
            model: root.model
            onItemAdded: Qt.callLater(root.measure)
            onItemRemoved: Qt.callLater(root.measure)
            Item {
                readonly property bool on: index === root.index
                readonly property real need: txt.implicitWidth + 24
                onNeedChanged: Qt.callLater(root.measure)
                width: Math.max(10, need + root.extra); height: parent.height
                Rectangle { anchors.fill: parent; visible: root.activeFocus && Motion.keys && root.mark === index; radius: 7; color: "transparent"
                            border.width: 2; border.color: Tokens.accentA(0.7) }
                Text { id: txt; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 8); horizontalAlignment: Text.AlignHCenter
                       elide: Text.ElideRight; text: Tr.t(modelData)
                       color: parent.on || segMouse.containsMouse ? Tokens.text : Tokens.sub
                       font.family: Tokens.font; font.pointSize: 8.7
                       font.weight: parent.on ? Font.DemiBold : Font.Normal }
                MouseArea { id: segMouse; anchors.fill: parent; hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor; onClicked: root.picked(index) }
            }
        }
    }
}
