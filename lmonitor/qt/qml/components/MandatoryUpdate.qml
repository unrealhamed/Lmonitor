import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// A mandatory update (1.28.1, lmonitor/updater.py): covers the whole window and takes every click
// and key, so nothing behind it can be used. Update now -> download (with progress) -> signature /
// SHA-256 check -> install -> Lmonitor restarts. Close Lmonitor (or closing the window) quits the
// app completely. There is no "later".
Item {
    id: mu
    property var u: ({})                         // backend.update
    readonly property string st: u.state || ""
    readonly property bool busy: st === "downloading" || st === "verifying" || st === "ready"
    visible: u.mandatory === true
    focus: visible
    Keys.onPressed: function (e) { e.accepted = true }          // no key gets past it (Esc does not close it)

    Rectangle { anchors.fill: parent; color: Tokens.bg0; opacity: 0.94 }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onWheel: function (w) { w.accepted = true } }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 48); height: col.height + 56
        radius: 20; color: Tokens.card; border.width: 1; border.color: Tokens.lineStrong
        transform: Scale { origin.x: card.width / 2; xScale: Tr.rtl ? -1 : 1 }   // Persian: right to left (texts turn themselves back)
        Column {
            id: col
            x: 28; y: 28; width: parent.width - 56; spacing: 14
            Item {
                width: parent.width; height: 72
                Image { id: logo; width: 64; height: 64; source: "../Lmonitor/logo.png"; sourceSize.width: 128; sourceSize.height: 128
                        smooth: true; mipmap: true
                        // a small nudge every few seconds: "come on, update me"
                        SequentialAnimation on rotation {
                            running: mu.visible && !mu.busy && !Motion.reduced; loops: Animation.Infinite
                            PauseAnimation { duration: 2600 }
                            NumberAnimation { to: -8; duration: 120 } NumberAnimation { to: 8; duration: 160 }
                            NumberAnimation { to: -4; duration: 140 } NumberAnimation { to: 0; duration: 120 }
                        } }
                Column {
                    x: 80; anchors.verticalCenter: logo.verticalCenter; spacing: 3
                    Text { text: Tr.t("Required update"); color: Tokens.warn; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.Bold }
                    Text { text: Tr.t("Hold on, time traveller!"); color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 24; font.weight: Font.Bold }
                }
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 14; lineHeight: 1.25
                text: Tr.line(Tr.t("Your PC lives in the present, but this Lmonitor (version ") + (mu.u.current || "") + Tr.t(") is stuck in the past."))
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; lineHeight: 1.25
                readonly property string why: (Tr.lang === "fa" ? mu.u.reason_fa : mu.u.reason_en) || Tr.t("it fixes something that cannot wait")
                text: Tr.line(Tr.t("Version ") + (mu.u.version || "") + Tr.t(" is a required update: ") + why + ".")
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 13; lineHeight: 1.25
                text: Tr.t("Update now and we're back in business in about a minute. If you'd rather not, Lmonitor will close - it can't keep running on the old version.")
            }
            Text {                       // the install failed several times: the release page, to do it by hand
                visible: mu.u.manual === true && !mu.busy
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12
                text: Tr.t("It did not install several times. You can also download the installer from the release page and run it yourself.")
            }
            Text {
                visible: mu.u.retried === true && mu.st === "available"
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warn; font.family: Tokens.font; font.pixelSize: 12
                text: Tr.t("The last try did not finish installing. Let's give it another go.")
            }
            // ---- progress / state
            Column {
                visible: mu.busy || mu.st === "error"
                width: parent.width; spacing: 8
                Text {
                    width: parent.width; wrapMode: Text.WordWrap; font.family: Tokens.font; font.pixelSize: 13
                    color: mu.st === "error" ? Tokens.danger : Tokens.text
                    text: mu.st === "downloading" ? Tr.line(Tr.t("Fetching version ") + (mu.u.version || "") + " · " + Math.round((mu.u.progress || 0) * 100) + "%")
                        : mu.st === "verifying" ? Tr.t("Checking the signature...")
                        : mu.st === "ready" ? Tr.t("Installing - Lmonitor will be right back.")
                        : Tr.line(Tr.t("That did not work: ") + Tr.t(mu.u.text || "") + (mu.u.code !== undefined && mu.u.code !== null ? " (" + Tr.t("setup code") + " " + mu.u.code + ")" : "")
                                  + " " + Tr.t("Your current version is untouched."))
                }
                Rectangle {
                    visible: mu.busy
                    width: parent.width; height: 6; radius: 3; color: Tokens.track
                    Rectangle { height: parent.height; radius: 3; color: Tokens.accent
                                width: parent.width * (mu.st === "downloading" ? (mu.u.progress || 0) : 1)
                                Behavior on width { NumberAnimation { duration: 200 } } }
                }
            }
            Row {
                spacing: 10
                Pill { primary: true; enabled: !mu.busy; opacity: enabled ? 1 : 0.5
                       label: mu.st === "error" ? Tr.t("Try again") : Tr.t("Update now"); onClicked: backend.installUpdate() }
                Pill { visible: mu.u.manual === true && !mu.busy
                       label: Tr.t("Open the download page"); onClicked: backend.openUpdatePage() }
                Pill { enabled: !mu.busy || mu.st === "downloading"; opacity: enabled ? 1 : 0.5
                       label: Tr.t("Close Lmonitor"); onClicked: backend.quitApp() }
            }
        }
    }
}
