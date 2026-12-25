import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// One line that says the answer and opens for the reasons (1.42.0): its name, a short value at the far end, a chevron.
Item {
    id: root
    property string title: ""
    property string icon: ""                     // 1.43.0: a quiet line icon before the name
    property string side: ""
    property color sideColor: Tokens.sub
    property bool open: false
    property bool first: false
    property bool strong: false                  // the headings of a long report: bolder, so the eye finds them (Sessions)
    readonly property alias built: fold.built
    default property alias body: fold.body
    width: parent ? parent.width : 400
    height: visible ? head.height + fold.height : 0
    Rectangle { visible: !root.first; width: parent.width; height: 1; color: Tokens.line }
    Item {
        id: head
        width: parent.width; height: 46
        activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.name: Tr.t(root.title)
        Keys.onSpacePressed: root.open = !root.open
        Keys.onReturnPressed: root.open = !root.open
        Rectangle { x: -10; y: 4; width: parent.width + 20; height: parent.height - 7; radius: 10; color: ma.containsMouse ? Tokens.well : "transparent" }
        FocusRing { gap: -3; radius: 10 }
        Icon { id: pic; visible: root.icon !== ""; anchors.verticalCenter: parent.verticalCenter; name: root.icon || "dots"; size: 16; color: Tokens.dim }
        Text { id: tt; x: pic.visible ? 26 : 0; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(root.title); color: Tokens.text; font.family: Tokens.font; font.pointSize: root.strong ? 10.6 : 9.8; font.weight: root.strong ? Font.Bold : Font.DemiBold }
        Text { anchors.right: chev.left; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width - tt.x - tt.width - 50); elide: Text.ElideRight
               text: root.side; color: root.sideColor; font.family: Tokens.font; font.pointSize: 9.8 }
        Icon { id: chev; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; name: "chev"; size: 14; color: Tokens.dim
               rotation: root.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.open = !root.open }
    }
    Fold { id: fold; y: head.height; open: root.open; gap: 16 }
}
