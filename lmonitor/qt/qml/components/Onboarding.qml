import QtQuick
import QtQuick.Window
import Lmonitor
import "."                      // components/Text.qml

// The first-run screens (1.41.0): only on a new install (backend.onboardPending), never after an
// update. Three screens: your sensors (a live check: what reads, and for what does not, the real
// reason and its fix - engine.Missing), pick your overlay (the presets of the Overlay page, with a
// preview), your hotkey (F9, and where games are recorded). Skippable at any time (Esc too).
Item {
    id: ob
    property bool open: false
    signal closed()
    property int at: 0
    readonly property int count: 3
    readonly property bool last: at >= count - 1
    visible: opacity > 0
    opacity: open ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Motion.ms(220) } }
    onOpenChanged: if (open) { at = 0; waited = 0; takeKeys() }
    function takeKeys() { Qt.callLater(function () { if (ob.open) card.forceActiveFocus() }) }
    Component.onCompleted: if (open) takeKeys()
    function next() { if (last) finish(); else at += 1 }
    function back() { if (at > 0) at -= 1 }
    function finish() { backend.setHudPageOpen(false); closed() }

    // the graph preset's preview needs the graph values while it is on screen
    readonly property bool graphShown: open && at === 1 && backend.overlayPreset === "graph"
    onGraphShownChanged: backend.setHudPageOpen(graphShown)

    readonly property var d: backend.dashboard || ({})
    readonly property var why: d.why || ({})
    readonly property bool ready: d.ready === true
    // 1.41.1: "Checking..." ends: after 15 s without an answer the line says so
    property int waited: 0
    readonly property bool late: waited >= 15
    Timer { interval: 1000; repeat: true; running: ob.open && ob.at === 0 && !ob.late; onTriggered: ob.waited += 1 }
    // one line per sensor (Backend.readable, the same answer the Overlay page gives): ok (reads now), off (fans that
    // stand still), wait (still starting), late (no answer), or missing with its reason
    function state(kind) { var s = (ready ? (d.can || ({}))[kind] : "") || "wait"; return s === "wait" && late ? "late" : s }
    readonly property var fixLabel: ({admin: "Open again as administrator", pawnio: "Install PawnIO",
                                      presentmon: "Start the FPS counter again"})

    Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.45) }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons
                onPressed: ob.takeKeys()
                onWheel: function (w) { w.accepted = true } }      // nothing behind can be clicked

    Rectangle {
        id: card
        objectName: "onboarding"
        anchors.centerIn: parent
        width: Math.min(parent.width - 60, 720); height: Math.min(parent.height - 60, stage.y + stage.need + 24 + foot.height + 22)      // as high as this step needs (1.41.1)
        Behavior on height { enabled: ob.open; NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } }
        radius: Tokens.radius + 4; color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.accentA(0.55) }
        scale: ob.open ? 1 : 0.94
        Behavior on scale { NumberAnimation { duration: Motion.ms(260); easing.type: Easing.OutBack } }
        focus: true
        Keys.onEscapePressed: ob.finish()
        Keys.onReturnPressed: ob.next()
        Keys.onEnterPressed: ob.next()
        LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true

        Rectangle {                                // soft accent glow at the top
            anchors.fill: parent; anchors.margins: 1; radius: parent.radius - 1
            gradient: Gradient { GradientStop { position: 0.0; color: Tokens.accentA(0.14) }
                                 GradientStop { position: 0.45; color: "transparent" } }
        }
        Text { anchors.left: parent.left; anchors.leftMargin: 28; y: 24
               text: Tr.t("Step " + (ob.at + 1) + " of " + ob.count); color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
        Text { objectName: "skip"; anchors.right: parent.right; anchors.rightMargin: 28; y: 22
               text: Tr.t("Skip"); color: skipMa.containsMouse ? Tokens.accent : Tokens.sub
               font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold
               MouseArea { id: skipMa; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true
                           cursorShape: Qt.PointingHandCursor; onClicked: ob.finish() } }
        Text { id: title
               anchors.left: parent.left; anchors.leftMargin: 28; y: 48; width: parent.width - 56
               horizontalAlignment: Text.AlignLeft
               text: Tr.t(["What Lmonitor can read", "Pick your overlay", "One key for games"][ob.at]); color: Tokens.text
               font.family: Tokens.font; font.pixelSize: 24; font.bold: true }
        Text { id: sub
               anchors.left: parent.left; anchors.leftMargin: 28; anchors.top: title.bottom; anchors.topMargin: 6
               width: parent.width - 56; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
               text: Tr.t(["This is what Lmonitor can read on this PC right now.",
                           "The numbers you see on top of your games. You can change it at any time.",
                           "One key is all you need in a game."][ob.at])
               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4; lineHeight: 1.15 }

        Item {                                     // the screen
            id: stage
            readonly property real sceneH: Math.min(300, ob.height - 60 - y - 24 - foot.height - 22 - tiles.height - 12)
            readonly property real need: ob.at === 0 ? sensCol.height : ob.at === 1 ? Math.max(120, sceneH) + 12 + tiles.height : keyCol.height
            anchors.left: parent.left; anchors.right: parent.right; anchors.leftMargin: 28; anchors.rightMargin: 28
            anchors.top: sub.bottom; anchors.topMargin: 18; height: need

            // ---- 1: your sensors
            Column {
                id: sensCol
                visible: ob.at === 0
                width: parent.width; spacing: 8
                Repeater {
                    model: [{k: "cpu", icon: "chip", t: "CPU temperature and power use"},
                            {k: "gpu", icon: "gpu", t: "Graphics card temperature"},
                            {k: "fan", icon: "fan", t: "Fan speeds"},
                            {k: "fps", icon: "game", t: "FPS in games"}]
                    Rectangle {
                        id: srow
                        objectName: "sensor_" + modelData.k
                        readonly property string s: ob.state(modelData.k)
                        readonly property var w: ob.why[modelData.k] || null
                        readonly property bool showWhy: s === "missing" && w !== null
                        width: parent.width; height: Math.max(52, rowText.height + 20); radius: 12; color: Tokens.well
                        Rectangle { id: ico; anchors.left: parent.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter
                                    width: 30; height: 30; radius: 8; color: Tokens.fg(0.05)
                                    Icon { anchors.centerIn: parent; name: modelData.icon; size: 17 } }
                        Text { id: stateT; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                               text: Tr.t(srow.s === "ok" ? "Works" : srow.s === "off" ? "Off now" : srow.s === "wait" ? "Checking..." : srow.s === "late" ? "Not read" : "Not available")
                               color: srow.s === "ok" ? Tokens.green : srow.s === "wait" || srow.s === "off" ? Tokens.dim : Tokens.orange
                               font.family: Tokens.font; font.pointSize: 9; font.weight: Font.Bold }
                        Column {
                            id: rowText
                            anchors.left: ico.right; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter
                            width: srow.width - 54 - stateT.width - 30; spacing: 4
                            Text { width: parent.width; horizontalAlignment: Text.AlignLeft; text: Tr.t(modelData.t); color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                            Text { visible: srow.showWhy || srow.s === "off" || srow.s === "late"; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
                                   text: srow.s === "off" ? Tr.t("The fans are off right now: your PC is cool enough without them.")
                                         : srow.s === "late" ? Tr.t("No answer yet. When it comes, you see it on the Hardware page.") : srow.w ? Tr.t(srow.w.text) : ""
                                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4 }
                            Pill { visible: srow.showWhy && !!srow.w.fix; small: true; anchors.left: parent.left
                                   label: srow.w && srow.w.fix ? Tr.t(ob.fixLabel[srow.w.fix]) : ""
                                   onClicked: backend.fixMissing(srow.w.fix) }
                        }
                    }
                }
            }

            // ---- 2: pick your overlay
            Column {
                visible: ob.at === 1
                width: parent.width; spacing: 12
                ScenePreview {
                    id: scene
                    enabled: false                     // only a picture here: it is placed on the Overlay page
                    LayoutMirroring.enabled: false; LayoutMirroring.childrenInherit: true   // drawn as in the game
                    anchors.horizontalCenter: parent.horizontalCenter
                    height: Math.max(120, stage.sceneH); width: height * 16 / 9
                    readonly property string p: backend.overlayPreset
                    fx: 0; fy: 0; minScale: 0.25
                    overlay: p === "graph" ? obHud : backend.settings.ov_design === "card" ? obCard : obBar
                }
                Component { id: obBar
                    OverlayBar { still: true; model: scene.p === "custom" ? backend.sampleBars.custom : backend.sampleBars.minimal; style: backend.settings } }
                Component { id: obCard
                    OverlayCard { still: true; model: backend.sampleBars.card; style: backend.settings } }
                Component { id: obHud
                    GraphHud { info: backend.sampleHuds[0] || ({items: [], accent: "#35d6ff"}); style: (backend.hudStyles || [])[0] || ({}); animate: false } }
                Row {
                    id: tiles
                    width: parent.width; spacing: 8
                    Repeater {
                        model: [{key: "minimal", icon: "overlay", title: "Simple"}, {key: "custom", icon: "sliders", title: "Custom"},
                                {key: "card", icon: "dash", title: "Dashboard"}, {key: "graph", icon: "graph", title: "Graph"}]
                        Rectangle {
                            objectName: "ob_preset_" + modelData.key
                            readonly property bool on: backend.overlayPreset === modelData.key
                            width: (tiles.width - 24) / 4; height: 46; radius: 12
                            color: on ? Tokens.accentA(0.14) : tma.containsMouse ? Tokens.fg(0.06) : Tokens.well
                            border.width: on ? 1.5 : 1; border.color: on ? Tokens.accent : Tokens.line
                            Row { anchors.centerIn: parent; spacing: 7
                                  Icon { name: modelData.icon; size: 16; color: parent.parent.on ? Tokens.accent : Tokens.sub; anchors.verticalCenter: parent.verticalCenter }
                                  Text { text: Tr.t(modelData.title); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4
                                         font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
                            MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.setOverlayPreset(modelData.key) }
                        }
                    }
                }
            }

            // ---- 3: your hotkey
            Column {
                id: keyCol
                visible: ob.at === 2
                width: parent.width; spacing: 14
                Repeater {
                    model: [{key: backend.settings.overlay_key || "F9", t: "Shows and hides the overlay in a game.", n: "Press it again to bring it back."}]   // 1.41.0: F10 is gone
                    Row {
                        anchors.left: parent.left; spacing: 16
                        Rectangle { width: Math.max(64, obKey.implicitWidth + 28); height: 52; radius: 10; color: Tokens.well; border.width: 1; border.color: Tokens.lineStrong
                                    Rectangle { anchors.fill: parent; anchors.bottomMargin: 4; radius: 10; color: Tokens.raised
                                                Text { id: obKey; anchors.centerIn: parent; text: modelData.key; color: Tokens.text
                                                       font.family: Tokens.fontDisplay; font.pixelSize: 18; font.weight: Font.Bold } } }
                        Column { anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                 Text { anchors.left: parent.left; text: Tr.t(modelData.t); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                                 Text { anchors.left: parent.left; text: Tr.t(modelData.n); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 } }
                    }
                }
                Rectangle {
                    width: parent.width; height: sessCol.height + 24; radius: 12; color: Tokens.well
                    Column {
                        id: sessCol
                        x: 14; y: 12; width: parent.width - 28; spacing: 4
                        Row { anchors.left: parent.left; spacing: 8
                              Icon { name: "game"; size: 16; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                              Text { text: Tr.t("Your games are recorded by themselves"); color: Tokens.text; font.family: Tokens.font
                                     font.pointSize: 9.6; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
                        Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
                               text: Tr.t("When you play for a minute or more, Lmonitor saves it. On the Sessions page you see how smooth the game was, and why. Nothing leaves your PC.")
                               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.15 }
                    }
                }
            }
        }

        Item {                                     // dots + buttons
            id: foot
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.leftMargin: 28; anchors.rightMargin: 28; anchors.bottomMargin: 22; height: 36
            Row { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                  Repeater { model: ob.count
                             Rectangle { required property int index
                                         width: index === ob.at ? 18 : 7; height: 7; radius: 3.5
                                         color: index === ob.at ? Tokens.accent : Tokens.fg(0.18) } } }
            Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                  Pill { visible: ob.at > 0; label: Tr.t("Back"); onClicked: ob.back() }
                  Pill { objectName: "obNext"; primary: true; label: Tr.t(ob.last ? "Start using Lmonitor" : "Next"); onClicked: ob.next() } }
        }
    }
}
