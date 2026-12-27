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
    // 1.44.0, the required update's window: says when the download is slow (orange) or failed (red), and why
    property bool full: false
    property bool live: true                      // the window is on screen
    readonly property bool failed: full && st === "error" && u.download === true
    property bool slow: false
    readonly property bool off: failed || slow
    property int news: 0                          // readings with new bytes; a speed is shown after three of them and 2 s
    property real since: 0
    readonly property bool known: speed > 0 && (!full || (news >= 3 && lastT - since >= 2000))
    readonly property color ink: failed ? Tokens.danger : slow ? Tokens.warnText : Tokens.accent
    // slow: more than 3 min left, 20 s without a byte, or 2 min on the way. Normal again under 2.5 min left, so it does not flicker
    function look() {
        var rest = (u.total || 0) - (u.done || 0)
        slow = full && st === "downloading" && (stuck || Date.now() - since > 120000 || (known && rest / speed > (slow ? 150 : 180)))
    }
    Timer { interval: 1000; repeat: true; running: up.full && up.st === "downloading"; onTriggered: up.look() }
    readonly property real k: failed ? Math.max(0, Math.min(1, u.progress || 0)) : st === "downloading" ? Math.max(0, Math.min(1, u.progress || 0)) : 1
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
            speed = speed > 0 ? speed * 0.7 + s * 0.3 : s; news++
        }
        if (d < lastDone) { speed = 0; news = 0 }                // a new download
        if (d !== lastDone) { stuck = false; still.restart() }
        lastDone = d; lastT = t
    }
    onUChanged: sample()
    // 1.42.0: no new byte for 20 seconds: say so, with the way to get the file by hand. It goes away when it moves again
    property bool stuck: false
    onStChanged: { stuck = false; slow = false; since = Date.now(); speed = 0; news = 0; lastDone = -1; sample(); if (st === "downloading") still.restart(); else still.stop() }
    Timer { id: still; interval: 20000; onTriggered: { up.stuck = up.st === "downloading"; up.speed = 0; up.news = 0; up.look() } }
    function mb(b) { return (b / 1048576).toFixed(b >= 104857600 ? 0 : 1) }
    function rate(b) { return full && b < 104858 ? Math.max(1, Math.round(b / 1024)) + " KB/s" : mb(b) + " MB/s" }
    function timeLeft() {
        var rest = (u.total || 0) - (u.done || 0)
        if (!known || rest <= 0) return ""
        var s = Math.ceil(rest / speed)
        if (full && s > 600) return Tr.t("more than 10 min left")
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
                Text { text: up.failed ? Tr.t("The download did not finish") : up.slow ? Tr.t("The download is slow...")
                           : up.st === "downloading" ? Tr.line(Tr.t("Downloading version ") + (up.u.version || ""))
                           : up.st === "verifying" ? Tr.t("Checking that the file is genuine...")
                           : up.st === "ready" ? Tr.t("Installing. Lmonitor opens again by itself")
                           : ""
                       color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.DemiBold }
                Text { text: up.failed ? Tr.line([(up.u.total || 0) > 0 ? up.mb(up.u.done || 0) + " / " + up.mb(up.u.total) + " MB" : "",
                                                  up.u.cause === "net" ? Tr.t("no connection") : ""].filter(function (x) { return x !== "" }).join("  ·  "))
                           : up.st !== "downloading" ? Tr.t("Your settings and games are kept.")
                           : (up.u.total || 0) > 0
                             ? Tr.line(up.mb(up.u.done || 0) + " / " + up.mb(up.u.total) + " MB"
                                       + (up.known ? "  ·  " + up.rate(up.speed) : "")
                                       + (up.timeLeft() ? "  ·  " + up.timeLeft() : ""))
                             : Tr.t("Starting...")
                       color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12 }
            }
            Text {
                id: pct
                anchors.right: parent.right
                text: up.failed || up.st === "downloading" ? Math.floor(up.k * 100) + "%" : up.st === "ready" ? "✓" : "···"
                color: up.ink; font.family: Tokens.fontDisplay; font.pixelSize: 30; font.weight: Font.Bold
            }
        }
        Item {                                       // the bar
            id: bar
            width: parent.width; height: 12
            Rectangle { anchors.fill: parent; radius: height / 2; color: Tokens.track }
            Item {
                width: Math.max(bar.height, bar.width * up.k); height: bar.height
                Behavior on width { enabled: !Motion.reduced; NumberAnimation { duration: Motion.ms(350); easing.type: Easing.OutCubic } }
                // a soft glow under the fill
                Rectangle { x: -3; y: -4; width: parent.width + 6; height: parent.height + 8; radius: height / 2
                            color: Tokens.tint(up.ink, 0.18) }
                Rectangle {
                    id: fill
                    anchors.fill: parent; radius: height / 2
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: up.failed ? Tokens.danger : up.slow ? Tokens.orange : up.full ? Tokens.logoA : Tokens.accent }
                        GradientStop { position: 0.6; color: up.failed ? Tokens.danger : up.slow ? Qt.lighter(Tokens.orange, 1.12) : up.full ? Motion.mix(Tokens.logoA, Tokens.logoB, 0.6) : Tokens.cyan }
                        GradientStop { position: 1.0; color: up.failed ? Tokens.danger : up.slow ? Qt.lighter(Tokens.orange, 1.2) : up.full ? Tokens.logoB : Tokens.violet }
                    }
                    // the light running through the bar
                    Item { x: 5; width: parent.width - 10; height: parent.height; clip: true      // short of the round ends: a clip is square
                    Rectangle {
                        visible: !up.off && !up.stuck            // stopped or stuck: no light stands still in the bar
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
                            running: up.visible && up.live && !Motion.reduced && !Motion.still && !up.stuck && !up.off
                        }
                    }
                    }
                }
                // the bright head at the tip, gently breathing
                Rectangle {
                    visible: up.st === "downloading" && up.k < 1
                    x: parent.width - width / 2 - 2; anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20; radius: 10; color: Tokens.tint(up.full ? up.ink : Tokens.accent, 0.30)
                    SequentialAnimation on scale {
                        running: up.visible && up.live && !Motion.reduced && !Motion.still && !up.stuck && !up.off; loops: Animation.Infinite
                        NumberAnimation { to: 1.35; duration: 650; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 0.9; duration: 650; easing.type: Easing.InOutSine }
                    }
                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: "white" }
                }
            }
        }
        Row {                                        // why, in plain words
            visible: up.off; width: parent.width; spacing: 8
            Rectangle { id: mark; width: 18; height: 18; radius: 9; color: Tokens.tint(up.ink, 0.18)
                        Text { anchors.centerIn: parent; text: "!"; color: up.ink; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold } }
            Text { width: parent.width - mark.width - 8; wrapMode: Text.WordWrap; lineHeight: 1.15; color: up.failed ? Tokens.danger : Tokens.warnText; font.family: Tokens.font; font.pixelSize: 13
                   text: !up.failed ? Tr.t("The internet is slow, or the download from GitHub is stuck. It goes on by itself. If you do not want to wait, get it from the website.")
                       : up.u.cause === "net" ? Tr.t("Lmonitor could not reach the download server. Try once more, or get the new version from the website.")
                       : up.u.cause === "file" ? Tr.t("The file was damaged on the way, so it was not installed. Try once more, or get the new version from the website.")
                       : Tr.t(up.u.text || "") }
        }
        GetFromGitHub { open: up.stuck && !up.full }
    }
}
