import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// One row of a ListGroup: an icon tile, a title and a note, and its control on the far side
// (put it inside), or just a `value`. clickable: the whole row reacts and shows a chevron.
Item {
    id: root
    property string icon: ""                      // a name of Lmonitor/icons.js
    property color iconTint: "transparent"        // a colored tile (state) instead of the plain one
    property string title: ""
    property color titleColor: Tokens.text
    property string note: ""
    property color noteColor: Tokens.sub
    property int noteLines: 3
    property string value: ""
    property color valueColor: Tokens.sub
    property bool valueStrong: false
    property bool valueLow: false                 // the value on the note's line: the title gets the whole width
    property bool clickable: false
    property bool chevron: clickable
    property int minHeight: 46
    property bool big: false                      // larger texts (Hardware)
    property bool first: parent && parent.children.length > 0 && parent.children[0] === root
    property real controlWidth: ctl.childrenRect.width + (valueT.visible && !valueLow ? valueT.implicitWidth + (ctl.childrenRect.width > 0 ? 8 : 0) : 0)
    default property alias control: ctl.data
    signal clicked()
    activeFocusOnTab: clickable
    Accessible.role: clickable ? Accessible.Button : Accessible.StaticText; Accessible.name: Tr.t(title)
    Keys.enabled: clickable
    Keys.onPressed: function (e) {
        if (e.key !== Qt.Key_Space && e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
        e.accepted = true; if (!e.isAutoRepeat) clicked()
    }
    FocusRing { gap: -2; radius: 14 }
    width: parent ? parent.width : 400
    implicitHeight: Math.max(minHeight, texts.height + 18, ctl.childrenRect.height + 14)
    height: visible ? implicitHeight : 0
    Rectangle { visible: !root.first; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
    Rectangle {
        anchors.fill: parent; anchors.margins: 2; radius: 14
        color: root.clickable && ma.containsMouse ? Tokens.well : "transparent"
    }
    Rectangle {                                   // the icon tile
        x: 16; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 7
        visible: root.icon !== ""
        color: root.iconTint.a > 0 ? Tokens.tint(root.iconTint, 0.14) : Tokens.well
        Icon { anchors.centerIn: parent; name: root.icon || "dots"; color: root.iconTint.a > 0 ? root.iconTint : Tokens.sub }
    }
    Column {
        id: texts
        x: root.icon !== "" ? 56 : 16; anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - root.controlWidth - (root.chevron ? 40 : 16) - 12; spacing: 1
        Text { width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; text: Tr.t(root.title); color: root.titleColor
               font.family: Tokens.font; font.pointSize: root.big ? 11 : 9.6; font.weight: Font.DemiBold }
        Text { id: noteT; visible: root.note !== ""; width: parent.width - (root.valueLow && valueT.visible ? valueT.width + 10 : 0); wrapMode: Text.WordWrap; maximumLineCount: root.noteLines; elide: Text.ElideRight
               text: Tr.t(root.note); color: root.noteColor; font.family: Tokens.font; font.pointSize: root.big ? 9.8 : 8.3 }
    }
    Item {
        id: ctl
        anchors.right: valueT.visible ? valueT.left : parent.right
        anchors.rightMargin: valueT.visible ? 8 : root.chevron ? 38 : 16
        anchors.verticalCenter: parent.verticalCenter
        width: childrenRect.width; height: childrenRect.height
    }
    Text { id: valueT; visible: root.value !== ""; text: root.value; color: root.valueColor
           // beside the note: never more than 60 % of the line, so a long value cannot push the note away
           width: root.valueLow ? Math.min(implicitWidth, texts.width * 0.6) : implicitWidth; elide: Text.ElideRight
           anchors.right: parent.right; anchors.rightMargin: root.chevron ? 38 : 16; y: root.valueLow ? texts.y + noteT.y + (noteT.height - height) / 2 : (root.height - height) / 2
           font.family: Tokens.font; font.pointSize: root.big ? 10.6 : 9; font.weight: root.valueStrong ? Font.DemiBold : Font.Normal }
    Icon { visible: root.chevron; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
           name: "chev"; color: Tokens.dim; opacity: 0.75 }
    MouseArea { id: ma; anchors.fill: parent; z: -1; enabled: root.clickable; hoverEnabled: true
                cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
