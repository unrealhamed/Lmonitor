import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// 1.42.0: a download that stands still or failed: the way to get the new version by hand. It opens with one soft movement,
// a light passes over it and the arrow nods a few times, then it is quiet. No movement in Lite mode / Power saver.
Item {
    id: root
    property bool open: false
    property real k: open ? 1 : 0
    Behavior on k { NumberAnimation { duration: Motion.ms(520); easing.type: Easing.OutCubic } }
    width: parent ? parent.width : 400; height: Math.round((box.height + 4) * k)
    visible: k > 0; clip: k < 1
    function go() { Qt.openUrlExternally("https://github.com/unrealhamed/Lmonitor/releases/latest") }
    onOpenChanged: if (open && !Motion.still) hello.restart()
    Rectangle {
        id: box
        y: 2 + 14 * (1 - root.k); opacity: root.k
        x: 1; width: parent.width - 2; height: Math.max(48, msg.height + 22); radius: 13
        color: ma.containsMouse ? Tokens.accentA(0.18) : Tokens.accentA(0.11)
        border.width: 1; border.color: Tokens.accentA(ma.containsMouse ? 0.7 : 0.45)
        Behavior on color { ColorAnimation { duration: Motion.ms(160) } }
        activeFocusOnTab: root.open
        Accessible.role: Accessible.Link; Accessible.name: msg.text
        Keys.onSpacePressed: root.go()
        Keys.onReturnPressed: root.go()
        FocusRing { gap: -1; radius: 13 }
        Rectangle {                              // the light: part of the panel's own shape, so it never shows an edge
            id: light
            property real p: -0.3
            readonly property real peak: Math.max(0, Math.min(1, Math.min(p + 0.3, 1.3 - p) / 0.3)) * (Tokens.light ? 0.55 : 0.22)
            anchors.fill: parent; radius: parent.radius; visible: p > -0.3 && p < 1.3
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: Math.max(0, Math.min(1, light.p - 0.18)); color: Qt.rgba(1, 1, 1, 0) }
                GradientStop { position: Math.max(0, Math.min(1, light.p)); color: Qt.rgba(1, 1, 1, light.peak) }
                GradientStop { position: Math.max(0, Math.min(1, light.p + 0.18)); color: Qt.rgba(1, 1, 1, 0) } }
        }
        Rectangle {                              // a ring that opens around the arrow once
            id: ring; property real r: 0
            x: 29 - width / 2; anchors.verticalCenter: parent.verticalCenter; width: 28 + 26 * r; height: width; radius: width / 2
            color: "transparent"; border.width: 2; border.color: Tokens.accent; opacity: r > 0 && r < 1 ? 0.7 * (1 - r) : 0
        }
        Rectangle { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 14; color: Tokens.accent
                    Icon { id: arrow; property real dy: 0; anchors.centerIn: parent; anchors.verticalCenterOffset: dy; name: "dl"; size: 15; stroke: 2.2; color: Tokens.accentText } }
        Text { id: msg; x: 56; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 44; wrapMode: Text.WordWrap
               text: Tr.t("Download stuck? Get the new version straight from GitHub."); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.DemiBold }
        Icon { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; name: "chev"; color: Tokens.accent }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.go() }
    }
    ParallelAnimation {
        id: hello
        SequentialAnimation { PauseAnimation { duration: 260 }
                              NumberAnimation { target: light; property: "p"; from: -0.3; to: 1.3; duration: 1100; easing.type: Easing.InOutSine } }
        SequentialAnimation { PauseAnimation { duration: 260 }
                              NumberAnimation { target: ring; property: "r"; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic; } }
        SequentialAnimation { loops: 3
                              NumberAnimation { target: arrow; property: "dy"; to: 3; duration: 260; easing.type: Easing.InOutSine }
                              NumberAnimation { target: arrow; property: "dy"; to: 0; duration: 420; easing.type: Easing.OutBack }
                              PauseAnimation { duration: 260 } }
    }
}
