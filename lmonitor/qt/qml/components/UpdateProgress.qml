import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// 1.31.2: the update's download bar (the update banner and the required-update window).
// A glowing gradient bar with a light running through it and a bright head at its tip, the
// percentage big, and under it the real size, speed and time left - worked out only from the
// bytes that really arrived (backend.update: progress, done, total); nothing is shown before
// there is something to measure. Checking the signature and installing keep the light running.
Item {
    id: up
    property var u: ({})                          // backend.update
    readonly property string st: u.state || ""
    readonly property real k: st === "downloading" ? Math.max(0, Math.min(1, u.progress || 0)) : 1
    readonly property bool working: st === "verifying" || st === "ready"
    implicitHeight: col.implicitHeight
    implicitWidth: 360

    // ---- speed / time left from the real bytes (a soft average of the last readings)
    property real speed: 0                        // bytes per second, 0 = not known yet
    property real lastDone: -1
    property real lastT: 0
    function sample() {
        if ((u.state || "") !== "downloading") return   // u, not st: st may not be updated yet here
        var d = u.done || 0, t = Date.now()
        if (lastDone >= 0 && d > lastDone && t > lastT) {
            var s = (d - lastDone) * 1000 / (t - lastT)
            speed = speed > 0 ? speed * 0.7 + s * 0.3 : s
        }
        if (d < lastDone) speed = 0                 // a new download
        if (d !== lastDone) { stuck = false; still.restart() }
        lastDone = d; lastT = t
    }
    onUChanged: sample()
    // 1.42.0: no new byte for 20 seconds: say so, with the way to get the file by hand. It goes away when it moves again
    property bool stuck: false
    onStChanged: { stuck = false; if (st === "downloading") still.restart(); else still.stop() }
    Timer { id: still; interval: 20000; onTriggered: { up.stuck = up.st === "downloading"; up.speed = 0 } }
    function mb(b) { return (b / 1048576).toFixed(b >= 104857600 ? 0 : 1) }
    function timeLeft() {
        var rest = (u.total || 0) - (u.done || 0)
        if (speed <= 0 || rest <= 0) return ""
        var s = Math.ceil(rest / speed)
        return s < 60 ? Tr.line(Tr.t("about ") + s + Tr.t(" s left")) : Tr.line(Tr.t("about ") + Math.ceil(s / 60) + Tr.t(" min left"))
    }

    Column {
        id: col
        width: parent.width; spacing: 10
        Item {
            width: parent.width; height: pct.height
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Text { text: up.st === "downloading" ? Tr.line(Tr.t("Downloading version ") + (up.u.version || ""))
                           : up.st === "verifying" ? Tr.t("Checking that the file is genuine...")
                           : up.st === "ready" ? Tr.t("Installing. Lmonitor opens again by itself")
                           : ""
                       color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.DemiBold }
                Text { text: up.st !== "downloading" ? Tr.t("Your settings and games are kept.")
                           : (up.u.total || 0) > 0
                             ? Tr.line(up.mb(up.u.done || 0) + " / " + up.mb(up.u.total) + " MB"
                                       + (up.speed > 0 ? "  ·  " + up.mb(up.speed) + " MB/s" : "")
                                       + (up.timeLeft() ? "  ·  " + up.timeLeft() : ""))
                             : Tr.t("Starting...")
                       color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12 }
            }
            Text {
                id: pct
                anchors.right: parent.right
                text: up.st === "downloading" ? Math.floor(up.k * 100) + "%" : up.st === "ready" ? "✓" : "···"
                color: Tokens.accent; font.family: Tokens.fontDisplay; font.pixelSize: 30; font.weight: Font.Bold
            }
        }
        Item {                                       // the bar
            id: bar
            width: parent.width; height: 12
            Rectangle { anchors.fill: parent; radius: height / 2; color: Tokens.track }
            Item {
                id: fillBox
                width: Math.max(bar.height, bar.width * up.k); height: bar.height
                Behavior on width { enabled: !Motion.reduced; NumberAnimation { duration: Motion.ms(350); easing.type: Easing.OutCubic } }
                // a soft glow under the fill
                Rectangle { x: -3; y: -4; width: parent.width + 6; height: parent.height + 8; radius: height / 2
                            color: Tokens.accentA(0.18) }
                Rectangle {
                    id: fill
                    anchors.fill: parent; radius: height / 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Tokens.accent }
                        GradientStop { position: 0.6; color: Tokens.cyan }
                        GradientStop { position: 1.0; color: Tokens.violet }
                    }
                    // the light running through the bar
                    Item { x: 5; width: parent.width - 10; height: parent.height; clip: true      // short of the round ends: a clip is square
                    Rectangle {
                        id: shine
                        width: 90; height: parent.height
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.55) }
                            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) }
                        }
                        NumberAnimation on x {
                            from: -90; to: Math.max(bar.width, 200); loops: Animation.Infinite
                            duration: up.working ? 900 : 1600
                            running: up.visible && !Motion.reduced && !Motion.still && !up.stuck
                        }
                    }
                    }
                }
                // the bright head at the tip, gently breathing
                Rectangle {
                    visible: up.st === "downloading" && up.k < 1
                    x: parent.width - width / 2 - 2; anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20; radius: 10; color: Tokens.accentA(0.30)
                    SequentialAnimation on scale {
                        running: up.visible && !Motion.reduced && !Motion.still && !up.stuck; loops: Animation.Infinite
                        NumberAnimation { to: 1.35; duration: 650; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 0.9; duration: 650; easing.type: Easing.InOutSine }
                    }
                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: "white" }
                }
            }
        }
        GetFromGitHub { open: up.stuck }
    }
}
