import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// One item of the sidebar: an icon (components/Icon.qml), the name, an optional small badge on
// the far side ("On") or a dot (something new, e.g. an update).
Rectangle {
    id: root
    property string label: ""
    property string icon: ""
    property bool active: false
    property string badge: ""
    property bool dot: false
    signal clicked()
    activeFocusOnTab: true
    Accessible.role: Accessible.Button; Accessible.name: Tr.t(label)
    Keys.onPressed: function (e) {
        if (e.key !== Qt.Key_Space && e.key !== Qt.Key_Return && e.key !== Qt.Key_Enter) return
        e.accepted = true; if (!e.isAutoRepeat) clicked()
    }
    FocusRing { gap: -1 }
    height: 36; radius: 10
    color: active ? Tokens.accentA(Tokens.light ? 0.15 : 0.20) : (hover.containsMouse ? Tokens.well : "transparent")
    Behavior on color { ColorAnimation { duration: 120 } }
    Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: root.icon || "dots"; color: root.active ? Tokens.accent : Tokens.sub }
    Text { anchors.verticalCenter: parent.verticalCenter; x: 37
           text: Tr.t(root.label); color: Tokens.text
           font.family: Tokens.font; font.pointSize: 9.7
           font.weight: root.active ? Font.DemiBold : Font.Normal }
    Text { visible: root.badge !== ""; anchors.right: parent.right; anchors.rightMargin: 10
           anchors.verticalCenter: parent.verticalCenter
           text: root.badge; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.DemiBold }
    Rectangle { visible: root.dot; anchors.right: parent.right; anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 3.5; color: Tokens.accent }
    MouseArea { id: hover; anchors.fill: parent; hoverEnabled: true
                cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
