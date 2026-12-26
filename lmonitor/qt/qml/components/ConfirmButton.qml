import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// Two-step button for anything that changes the PC: first click asks
// "Are you sure?", second click does it. Cancels itself after 6 seconds.
Item {
    id: root
    property string label: ""
    property string question: Tr.t("Are you sure?")
    property bool primary: false
    property bool danger: false
    property string icon: ""
    property bool small: false
    property bool ready: true
    property bool asking: false
    signal confirmed()
    onReadyChanged: if (!ready) { asking = false; t.stop() }        // something else has started: a "Yes" now would do nothing
    implicitWidth: asking ? askRow.width : pill.implicitWidth
    implicitHeight: pill.height
    opacity: ready ? 1 : 0.4
    Behavior on implicitWidth { NumberAnimation { duration: Motion.ms(120) } }
    Pill { id: pill; visible: !root.asking; label: root.label; icon: root.icon; small: root.small; primary: root.primary; danger: root.danger
           onClicked: if (root.ready) { root.asking = true; t.restart() } }
    Row {
        id: askRow; visible: root.asking; spacing: 8
        Text { anchors.verticalCenter: parent.verticalCenter; text: root.question; color: Tokens.warn
               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold }
        Pill { label: Tr.t("Yes"); primary: true; small: root.small; onClicked: { root.asking = false; t.stop(); root.confirmed() } }
        Pill { label: Tr.t("No"); small: root.small; onClicked: { root.asking = false; t.stop() } }
    }
    Timer { id: t; interval: 6000; onTriggered: root.asking = false }
}
