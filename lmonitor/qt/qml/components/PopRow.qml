import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// One line of a PopMenu. on: chosen (bold, in the accent). ask: a question instead of the text after the first click;
// the second click does it (deleting something).
Item {
    id: root
    property string icon: ""
    property string text: ""
    property bool raw: false                     // the text is a name, not a text of the app
    property bool on: false
    property bool danger: false
    property string ask: ""
    property bool asking: false
    property Component picture: null             // instead of an icon: a program's own picture (28 px)
    signal clicked()
    default property alias extra: slot.data      // something of its own at the far end
    width: parent ? parent.width : 220; height: 36
    activeFocusOnTab: true
    Accessible.role: Accessible.MenuItem; Accessible.name: txt.text
    function press() { if (ask !== "" && !asking) { asking = true; return } asking = false; clicked() }
    onVisibleChanged: asking = false
    Keys.onSpacePressed: press()
    Keys.onReturnPressed: press()
    Keys.onEnterPressed: press()
    readonly property color ink: danger ? Tokens.danger : on ? Tokens.text : Tokens.text
    Rectangle { anchors.fill: parent; radius: 9
                color: root.asking ? Tokens.tint(Tokens.danger, 0.16) : ma.containsMouse || (root.activeFocus && Motion.keys) ? (root.danger ? Tokens.tint(Tokens.danger, 0.12) : Tokens.accentA(0.14)) : root.on ? Tokens.accentA(0.10) : "transparent"
                Behavior on color { ColorAnimation { duration: Motion.ms(110) } } }
    FocusRing { gap: -1; radius: 9 }
    Loader { x: 10; anchors.verticalCenter: parent.verticalCenter; sourceComponent: root.picture }
    Icon { visible: root.icon !== ""; x: 11; anchors.verticalCenter: parent.verticalCenter; name: root.icon || "dots"; size: 16; color: root.danger ? Tokens.danger : root.on ? Tokens.accent : Tokens.sub }
    Text { id: txt; x: root.picture ? 48 : root.icon !== "" ? 38 : 12; width: parent.width - x - slot.width - 14; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter
           text: root.asking ? Tr.t(root.ask) : root.raw ? root.text : Tr.t(root.text); color: root.ink
           font.family: Tokens.font; font.pointSize: 9.2; font.weight: root.on || root.asking ? Font.DemiBold : Font.Normal }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.press() }
    Item { id: slot; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
}
