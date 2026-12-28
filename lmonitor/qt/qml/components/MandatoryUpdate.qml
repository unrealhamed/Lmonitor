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
    readonly property bool busy: st === "downloading" || st === "ready"
    readonly property bool lost: st === "error" && u.download === true      // the download failed (not the installation)
    property bool live: true                     // the window is on screen and somebody works with it
    visible: u.mandatory === true
    focus: visible
    Keys.onPressed: function (e) {               // no key gets past it (Esc does not close it); Tab goes to its first button
        if (e.key === Qt.Key_Tab || e.key === Qt.Key_Backtab) (go.enabled ? go : mu.nextItemInFocusChain(true)).forceActiveFocus(Qt.TabFocusReason)
        e.accepted = true
    }

    Rectangle { anchors.fill: parent; color: Tokens.bg0; opacity: 0.94 }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onWheel: function (w) { w.accepted = true } }

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 48); height: col.height + 56
        radius: 20; color: "transparent"
        Glass { anchors.fill: parent; radius: 20; fill: Tokens.menu; line: Tokens.lineStrong }
        transform: Scale { origin.x: card.width / 2; xScale: Tr.rtl ? -1 : 1 }   // Persian: right to left (texts turn themselves back)
        Column {
            id: col
            x: 28; y: 28; width: parent.width - 56; spacing: 14
            Item {
                width: parent.width; height: Math.max(72, head.implicitHeight)   // 1.31.4: a long (Persian) title wraps
                Image { id: logo; width: 64; height: 64; source: "../Lmonitor/logo.png"; sourceSize.width: 128; sourceSize.height: 128
                        smooth: true; mipmap: true
                        transform: Scale { origin.x: 32; xScale: Tr.rtl ? -1 : 1 }
                                        SequentialAnimation on rotation {
                            running: mu.visible && !mu.busy && !Motion.still && !Motion.resting; loops: Animation.Infinite
                            PauseAnimation { duration: 2600 }
                            NumberAnimation { to: -8; duration: 120 } NumberAnimation { to: 8; duration: 160 }
                            NumberAnimation { to: -4; duration: 140 } NumberAnimation { to: 0; duration: 120 }
                        } }
                Column {
                    id: head
                    x: 80; width: parent.width - 80; anchors.verticalCenter: logo.verticalCenter; spacing: 3
                    Text { text: Tr.t("Required update"); color: Tokens.warn; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.Bold }
                    Text { text: Tr.t("Update Lmonitor to keep using it"); color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 24; font.weight: Font.Bold
                           width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                }
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 14; lineHeight: 1.25
                text: Tr.line(Tr.t("You have version ") + (mu.u.current || "") + Tr.t(". It no longer works. Install the new version first."))
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; lineHeight: 1.25
                readonly property string why: (Tr.lang === "fa" ? mu.u.reason_fa : mu.u.reason_en) || Tr.t("it fixes something important")
                text: Tr.line(Tr.t("Version ") + (mu.u.version || "") + Tr.t(" is a required update: ") + why.replace(/[.\s]+$/, "") + ".")
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 13; lineHeight: 1.25
                text: Tr.t("It takes about a minute and Lmonitor opens again by itself. Your settings and games are kept. If you close Lmonitor now, you see this again next time.")
            }
            Text {                       // the install failed several times: the release page, to do it by hand
                visible: mu.u.manual === true && !mu.busy && mu.st !== "error"
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12
                text: Tr.t("It did not install several times. You can also download it yourself from the release page and open it.")
            }
            Text {
                visible: mu.u.retried === true && mu.st === "available"
                width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warn; font.family: Tokens.font; font.pixelSize: 12
                text: Tr.t("It did not finish last time. Please try again.")
            }
            // ---- progress / state
            Column {
                visible: mu.busy || mu.st === "error"
                width: parent.width; spacing: 8
                Text {
                    visible: mu.st === "error" && !mu.lost
                    width: parent.width; wrapMode: Text.WordWrap; font.family: Tokens.font; font.pixelSize: 13
                    color: Tokens.danger
                    text: Tr.line(Tr.t("That did not work: ") + Tr.t(mu.u.text || "") + (mu.u.code !== undefined && mu.u.code !== null ? " (" + Tr.t("setup code") + " " + mu.u.code + ")" : "")
                                  + " " + Tr.t("Your current version is still there."))
                }
                UpdateProgress { id: upg; visible: mu.busy || mu.lost; width: parent.width; u: mu.u; full: true; live: mu.live }
                SiteCard { open: mu.visible && (mu.st === "error" || upg.slow); live: mu.live }
            }
            Row {
                spacing: 10
                Pill { id: go; primary: true; enabled: !mu.busy; opacity: enabled ? 1 : 0.5
                       label: mu.st === "error" ? Tr.t("Try again") : Tr.t("Update now"); onClicked: backend.installUpdate() }
                Pill { visible: mu.u.manual === true && !mu.busy && mu.st !== "error"      // (the website card is there then)
                       label: Tr.t("Open the download page"); onClicked: backend.openUpdatePage() }
                Pill { enabled: !mu.busy || mu.st === "downloading"; opacity: enabled ? 1 : 0.5
                       label: Tr.t("Close Lmonitor"); onClicked: backend.quitApp() }
            }
        }
    }
}
