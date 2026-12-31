import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// About (1.40.0): the app with its logo, updates, your data and privacy.
Flickable {
    id: page
    readonly property Item scroller: page       // Back returns to the same place (Main.qml)
    contentHeight: col.height + 32
    boundsBehavior: Flickable.StopAtBounds
    property int cleared: 0                       // 1: deleted, 2: not all of it
    readonly property var u: backend.update
    readonly property bool two: width >= 900      // two columns when there is room: all of it in one look
    Flow {
        id: col
        readonly property real cw: page.two ? (width - 28) / 2 : width
        width: Math.min(page.width, page.two ? 1240 : 760); x: (page.width - width) / 2; spacing: 28

        Card {                                      // ---- the app
            width: parent.width; height: Math.max(124, info.height + (page.two ? 36 : 52))
            Spot { name: "beta" }
            Image { x: 26; anchors.verticalCenter: parent.verticalCenter; width: 72; height: 72; source: "../Lmonitor/logo.png"
                    sourceSize.width: 144; sourceSize.height: 144; smooth: true; mipmap: true
                    transform: Scale { origin.x: 36; xScale: Tr.rtl ? -1 : 1 } }
            Column {
                id: info
                x: 118; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 142; spacing: 3
                Row { spacing: 9
                      Text { text: "Lmonitor"; color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 20; font.weight: Font.DemiBold }
                      BetaBadge { anchors.verticalCenter: parent.verticalCenter } }
                Text { text: Tr.line(Tr.t("Version ") + backend.version); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 10 }
                Item { width: 1; height: 2 }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; lineHeight: 1.15
                       text: Tr.t("Lmonitor shows how your PC is doing: FPS, temperatures, RAM and internet. You can see them on top of your games, and it keeps a record of every game you play.") }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2; lineHeight: 1.15
                       text: Tr.t("Lmonitor is in beta: updates may come often and without much notice.") }
                Text { text: Tr.t("Made by Hamed, a new developer, together with Claude."); color: Tokens.dim
                       font.family: Tokens.font; font.pointSize: 8.4 }
                Item { width: 1; height: 6 }
                Row { spacing: 8                    // getting to know the app: here and nowhere else
                      Pill { objectName: "newsAgain"; visible: !!backend.whatsNewLatest.items; small: true; icon: "spark"; label: Tr.t("What's new"); onClicked: Window.window.showWhatsNew() }
                      Pill { objectName: "tourAgain"; small: true; icon: "play"; label: Tr.t("Show the tour again"); onClicked: Window.window.showTour() }
                      Pill { small: true; label: "GitHub"; onClicked: Qt.openUrlExternally("https://github.com/unrealhamed/Lmonitor") }
                      Pill { objectName: "whyMade"; small: true; label: Tr.t("Why I made it"); onClicked: Qt.openUrlExternally("https://unrealhamed.github.io/Lmonitor/" + (Tr.lang === "fa" ? "fa/" : "") + "#story") } }
            }
        }

        Column {                                    // ---- updates
            width: col.cw; spacing: 10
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
                                       : page.u.state === "ready" ? Tr.t("Installing. Lmonitor opens again by itself.")
                                       : page.u.state === "error" ? (page.u.known ? Tr.t(page.u.text) : (page.u.text || "").indexOf("Download failed: ") === 0
                                                                     ? Tr.line(Tr.t("Download failed: ") + Tr.t(page.u.text.slice(17)))
                                                                     : Tr.line(Tr.t("Could not check: ") + Tr.t(page.u.text || "")))
                                       : Tr.t("Lmonitor looks for a new version when it opens") }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4
                                   text: Tr.t("The file is checked before it is installed. If something goes wrong, your current version stays.") }
                        }
                        Row {
                            id: updBtns; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            Pill { visible: page.u.state === "available"; primary: true
                                   label: Tr.line(Tr.t("Download and install ") + page.u.version); onClicked: backend.installUpdate() }
                            Pill { visible: page.u.state !== "available"; primary: true; enabled: ["checking", "downloading", "ready"].indexOf(page.u.state) < 0
                                   label: page.u.state === "checking" ? Tr.t("Checking...") : Tr.t("Check for updates")
                                   onClicked: backend.checkUpdate() }
                        }
                    }
                    GetFromGitHub { open: page.u.state === "error" && page.u.download === true && !Window.window.failShown }
                    Rectangle {                     // what the new version changes (the release's own text)
                        visible: page.u.state === "available" && !!page.u.notes
                        width: parent.width; height: visible ? notes.height + 20 : 0; radius: 12; color: Tokens.well
                        Text { id: notes; x: 12; y: 10; width: parent.width - 24; wrapMode: Text.WordWrap; text: backend.update.notes || ""
                               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.2 }
                    }
                }
            }
        }

        Column {                                    // ---- your data and privacy
            width: col.cw; spacing: 8
            ListGroup {
                width: parent.width; title: "Your data and privacy"
                ListRow { icon: "lock"; title: "Everything stays on this PC"
                          note: "No account, no tracking. Lmonitor goes online only to look for a new version." }
                ListRow { icon: "folder"; title: "Open the data folder"; clickable: true; onClicked: backend.openDataFolder() }
                ListRow { icon: "trash"; title: "Delete my history"; titleColor: Tokens.danger
                          note: page.cleared === 2 ? "Some of it could not be deleted, because another program is using it. Try again in a moment."
                                : page.cleared === 1 ? "Deleted. Your settings were kept." : "Games, PC check results and network counts. Settings and cooling tests stay."
                          ConfirmButton { small: true; danger: true; label: Tr.t("Delete")
                                          question: Tr.t("Are you sure?")
                                          onConfirmed: page.cleared = backend.clearHistory() ? 1 : 2 } }
            }
            Disclose { id: words; objectName: "wordList"; text: "What do these words mean?" }      // 1.42.0: every word with an "i", in one list
            Card {
                visible: words.open; width: parent.width; height: wordCol.height + 32
                Column {
                    id: wordCol; x: 18; y: 16; width: parent.width - 36; spacing: 10
                    Repeater {
                        model: words.open ? Terms.order : []
                        Item {
                            width: wordCol.width; height: Math.max(wT.height, wX.height)
                            Text { id: wT; width: 96; wrapMode: Text.WordWrap; text: Tr.t(Terms.terms[modelData][0]); color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold }
                            Text { id: wX; x: 106; width: parent.width - x; wrapMode: Text.WordWrap; text: Tr.t(Terms.terms[modelData][1]); color: Tokens.sub
                                   font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.15 }
                        }
                    }
                }
            }
            Disclose { id: det; text: "What Lmonitor keeps" }
            Card {
                visible: det.open; width: parent.width; height: keeps.height + 32
                Column {
                    id: keeps; x: 18; y: 16; width: parent.width - 36; spacing: 8
                    Repeater {
                        model: ["Your settings, game sessions, PC check results, network count and a list of errors are in the folder %APPDATA%\\Lmonitor on this PC. Delete that folder and they are gone.",
                                "Lmonitor only goes online to GitHub: to look for a new version, and to download it when you press Install. Nothing about you or your PC is sent.",
                                "A game session holds the game's name, the time, FPS, temperatures and the names of busy programs. Nothing from inside the game.",
                                "FPS comes from Microsoft's PresentMon and temperatures from LibreHardwareMonitor. Lmonitor never puts anything into a game.",
                                "The Optimizer always asks first, and you can undo every change."]
                        Text { width: keeps.width; wrapMode: Text.WordWrap; text: Tr.t(modelData); color: Tokens.sub
                               font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.15 }
                    }
                }
            }
        }
    }
}
