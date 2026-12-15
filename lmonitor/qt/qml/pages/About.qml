import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// About (1.40.0): the app with its logo, updates, your data and privacy.
Flickable {
    id: page
    contentHeight: col.height + 32
    boundsBehavior: Flickable.StopAtBounds
    property bool cleared: false
    readonly property var u: backend.update
    Column {
        id: col
        width: Math.min(page.width, 760); x: (page.width - width) / 2; spacing: 28

        Card {                                      // ---- the app
            width: parent.width; height: Math.max(124, info.height + 52)
            Image { x: 26; anchors.verticalCenter: parent.verticalCenter; width: 72; height: 72; source: "../Lmonitor/logo.png"
                    sourceSize.width: 144; sourceSize.height: 144; smooth: true; mipmap: true
                    transform: Scale { origin.x: 36; xScale: Tr.rtl ? -1 : 1 } }
            Column {
                id: info
                x: 118; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 142; spacing: 3
                Text { text: "Lmonitor"; color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 20; font.weight: Font.DemiBold }
                Text { text: Tr.line(Tr.t("Version ") + backend.version); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 10 }
                Item { width: 1; height: 2 }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; lineHeight: 1.15
                       text: Tr.t("Lmonitor is an overlay and system monitor for Windows. It shows FPS, CPU, GPU, RAM and network readings on top of your games, and keeps a record of your game sessions.") }
                Row { spacing: 8
                      Text { text: Tr.t("Made by unrealhamed, a new developer, together with Claude."); color: Tokens.dim
                             font.family: Tokens.font; font.pointSize: 8.4 }
                      Text { text: "GitHub"; color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold
                             MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                         onClicked: Qt.openUrlExternally("https://github.com/unrealhamed/Lmonitor") } } }
            }
        }

        Column {                                    // ---- updates
            width: parent.width; spacing: 10
            SectionTitle { text: "Updates" }
            Card {
                width: parent.width; height: upd.height + 34
                Column {
                    id: upd
                    x: 18; y: 17; width: parent.width - 36; spacing: 12
                    Item {
                        width: parent.width; height: Math.max(updText.height, 30)
                        Column {
                            id: updText; width: parent.width - updBtns.width - 16; spacing: 2
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold
                                   text: page.u.state === "available" ? Tr.line(Tr.t("Version ") + page.u.version + Tr.t(" is available"))
                                       : page.u.state === "none" ? Tr.t("You have the latest version")
                                       : page.u.state === "checking" ? Tr.t("Checking...")
                                       : page.u.state === "downloading" ? Tr.t("Downloading...")
                                       : page.u.state === "ready" ? Tr.t("Installing - Lmonitor will restart")
                                       : page.u.state === "error" ? ((page.u.text || "").indexOf("Download failed: ") === 0
                                                                     ? Tr.line(Tr.t("Download failed: ") + Tr.t(page.u.text.slice(17)))
                                                                     : Tr.line(Tr.t("Could not check: ") + Tr.t(page.u.text || "")))
                                       : Tr.t("Lmonitor checks for updates at start") }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4
                                   text: Tr.t("The installer is checked (size and SHA-256) before it runs. If anything fails, your current version stays as it is.") }
                        }
                        Row {
                            id: updBtns; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            Pill { visible: page.u.state === "available"; primary: true
                                   label: Tr.line(Tr.t("Download and install ") + page.u.version); onClicked: backend.installUpdate() }
                            Pill { visible: page.u.state !== "available"; primary: true
                                   label: page.u.state === "checking" ? Tr.t("Checking...") : Tr.t("Check for updates")
                                   onClicked: backend.checkUpdate() }
                        }
                    }
                    Rectangle {                     // what the new version changes (the release's own text)
                        visible: page.u.state === "available" && !!page.u.notes
                        width: parent.width; height: visible ? notes.height + 20 : 0; radius: 12; color: Tokens.well
                        Text { id: notes; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; text: backend.update.notes || ""
                               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.2 }
                    }
                    Rectangle { width: parent.width; height: 1; color: Tokens.line; visible: !!backend.whatsNewLatest.slides }
                    Pill { visible: !!backend.whatsNewLatest.slides; small: true; icon: "spark"; label: Tr.t("What's new"); onClicked: Window.window.showWhatsNew() }
                }
            }
        }

        Column {                                    // ---- your data and privacy
            width: parent.width; spacing: 8
            ListGroup {
                width: parent.width; title: "Your data and privacy"
                ListRow { icon: "lock"; title: "Everything stays on this PC"
                          note: "No account, no cloud, no usage tracking." }
                ListRow { icon: "folder"; title: "Open the data folder"; clickable: true; onClicked: backend.openDataFolder() }
                ListRow { icon: "trash"; title: "Delete my history"; titleColor: Tokens.danger
                          note: page.cleared ? "Deleted. Your settings were kept." : "Games, PC check results and network counts. Settings stay."
                          ConfirmButton { small: true; danger: true; label: Tr.t("Delete")
                                          question: Tr.t("Are you sure?")
                                          onConfirmed: { backend.clearHistory(); page.cleared = true } } }
            }
            Disclose { id: det; text: "What Lmonitor keeps" }
            Card {
                visible: det.open; width: parent.width; height: keeps.height + 32
                Column {
                    id: keeps; x: 18; y: 16; width: parent.width - 36; spacing: 8
                    Repeater {
                        model: ["Settings, your game sessions, PC check results, the Optimizer's list of changes, your own network count and an error log are kept in %APPDATA%\\Lmonitor. Delete that folder and they are gone.",
                                "Internet: only GitHub, to look for a new version (at start and every 3 hours) and to download it when you press Install. Nothing about you or your PC is sent.",
                                "Game sessions hold the game's file name, times, frame rates, temperatures, load and the names of busy background programs - nothing from inside the game.",
                                "Lmonitor reads frame times with Microsoft's PresentMon and sensors with LibreHardwareMonitor. It never injects anything into a game.",
                                "The Optimizer changes nothing without asking, and every change it makes can be undone in its History."]
                        Text { width: keeps.width; wrapMode: Text.WordWrap; text: Tr.t(modelData); color: Tokens.sub
                               font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.15 }
                    }
                }
            }
        }
    }
}
