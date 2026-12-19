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
    Behavior on opacity { NumberAnimation { duration: Motion.reduced ? 0 : 220 } }
    onOpenChanged: if (open) { at = 0; takeKeys() }
    function takeKeys() { Qt.callLater(function () { if (ob.open) card.forceActiveFocus() }) }
    Component.onCompleted: if (open) takeKeys()
    function next() { if (last) finish(); else at += 1 }
    function back() { if (at > 0) at -= 1 }
    function finish() { backend.setHudPageOpen(false); closed() }

    // the graph preset's preview needs the graph values while it is on screen
    readonly property bool graphShown: open && at === 1 && backend.overlayPreset === "graph"
    onGraphShownChanged: backend.setHudPageOpen(graphShown)

    readonly property var d: backend.dashboard || ({})
    readonly property var st: d.status || ({})
    readonly property var why: d.why || ({})
    readonly property bool ready: d.ready === true
    // one line per sensor: ok (reads now), wait (still starting), or missing with its reason
    function state(kind) {
        if (!ready) return "wait"
        var w = why[kind] || {}
        if (kind === "cpu") return st.cpu_sensor === true ? "ok" : w.cause === "reading" ? "wait" : "missing"
        if (kind === "gpu") return st.gpu_sensor === true ? "ok" : "missing"
        if (kind === "fan") {
            if (!d.yp) return "wait"
            return d.yp.fans && d.yp.fans.length > 0 ? "ok" : w.cause === "reading" ? "wait" : "missing"
        }
        return w.cause === "nogame" || w.cause === "unsupported" ? "ok" : "missing"     // fps: the counter is ready
    }
    readonly property var fixLabel: ({admin: "Restart as administrator", pawnio: "Install PawnIO",
                                      presentmon: "Restart the frame counter"})

    Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.45) }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons
                onPressed: ob.takeKeys()
                onWheel: function (w) { w.accepted = true } }      // nothing behind can be clicked

    Rectangle {
        id: card
        objectName: "onboarding"
        anchors.centerIn: parent
        width: Math.min(parent.width - 60, 720); height: Math.min(parent.height - 60, 560)
        radius: Tokens.radius + 4; color: Tokens.card
        border.width: 1; border.color: Tokens.accentA(0.55)
        scale: ob.open ? 1 : 0.94
        Behavior on scale { NumberAnimation { duration: Motion.reduced ? 0 : 260; easing.type: Easing.OutBack } }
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
               text: Tr.line(Tr.t("Step") + " " + (ob.at + 1) + " / " + ob.count); color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
        Text { objectName: "skip"; anchors.right: parent.right; anchors.rightMargin: 24; y: 22
               text: Tr.t("Skip"); color: skipMa.containsMouse ? Tokens.accent : Tokens.sub
               font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold
               MouseArea { id: skipMa; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true
                           cursorShape: Qt.PointingHandCursor; onClicked: ob.finish() } }
        Text { id: title
               anchors.left: parent.left; anchors.leftMargin: 28; y: 48; width: parent.width - 56
               horizontalAlignment: Text.AlignLeft
               text: Tr.t(["Your sensors", "Pick your overlay", "Your hotkey"][ob.at]); color: Tokens.text
               font.family: Tokens.font; font.pixelSize: 24; font.bold: true }
        Text { id: sub
               anchors.left: parent.left; anchors.leftMargin: 28; anchors.top: title.bottom; anchors.topMargin: 6
               width: parent.width - 56; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
               text: Tr.t(["A live check of what Lmonitor can read on this PC. Nothing here is a guess.",
                           "What the overlay shows over your games. You can change it any time on the Overlay page.",
                           "One key is all you need in a game."][ob.at])
               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4; lineHeight: 1.15 }

        Item {                                     // the screen
            id: stage
            anchors.left: parent.left; anchors.right: parent.right; anchors.leftMargin: 28; anchors.rightMargin: 28
            anchors.top: sub.bottom; anchors.topMargin: 18; anchors.bottom: foot.top; anchors.bottomMargin: 14

            // ---- 1: your sensors
            Column {
                visible: ob.at === 0
                width: parent.width; spacing: 8
                Repeater {
                    model: [{k: "cpu", icon: "chip", t: "CPU temperature and power"},
                            {k: "gpu", icon: "gpu", t: "Graphics card temperature"},
                            {k: "fan", icon: "fan", t: "Fan speeds"},
                            {k: "fps", icon: "game", t: "Frame counter (FPS in games)"}]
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
                               text: Tr.t(srow.s === "ok" ? "Works" : srow.s === "wait" ? "Checking..." : "Not available")
                               color: srow.s === "ok" ? Tokens.green : srow.s === "wait" ? Tokens.dim : Tokens.orange
                               font.family: Tokens.font; font.pointSize: 9; font.weight: Font.Bold }
                        Column {
                            id: rowText
                            anchors.left: ico.right; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter
                            width: srow.width - 54 - stateT.width - 30; spacing: 4
                            Text { width: parent.width; horizontalAlignment: Text.AlignLeft; text: Tr.t(modelData.t); color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                            Text { visible: srow.showWhy; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
                                   text: srow.w ? Tr.t(srow.w.text) : ""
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
                    height: Math.max(120, stage.height - tiles.height - 12); width: height * 16 / 9
                    readonly property string p: backend.overlayPreset
                    fx: 0; fy: 0; minScale: 0.25
                    overlay: p === "graph" ? obHud : backend.settings.ov_design === "card" ? obCard : obBar
                }
                Component { id: obBar
                    OverlayBar { model: backend.overlay.groups.length > 0 ? backend.overlay : backend.preview; style: backend.settings } }
                Component { id: obCard
                    OverlayCard { model: backend.overlay.card ? backend.overlay : backend.preview; style: backend.settings } }
                Component { id: obHud
                    GraphHud { info: backend.huds[0] || ({items: [], accent: "#35d6ff"}); style: (backend.hudStyles || [])[0] || ({}); animate: ob.graphShown } }
                Row {
                    id: tiles
                    width: parent.width; spacing: 8
                    Repeater {
                        model: [{key: "minimal", icon: "overlay", title: "Minimal"}, {key: "full", icon: "sliders", title: "Full"},
                                {key: "card", icon: "chip", title: "Dashboard"}, {key: "graph", icon: "graph", title: "Graph"}]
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
                visible: ob.at === 2
                width: parent.width; spacing: 14
                Repeater {
                    model: [{key: "F9", t: "Shows or hides the overlay in a game.", n: "Bar and card"},
                            {key: "F10", t: "Shows or hides the graph overlay.", n: "Graph"}]
                    Row {
                        anchors.left: parent.left; spacing: 16
                        Rectangle { width: 64; height: 52; radius: 10; color: Tokens.well; border.width: 1; border.color: Tokens.lineStrong
                                    Rectangle { anchors.fill: parent; anchors.bottomMargin: 4; radius: 10; color: Tokens.raised
                                                Text { anchors.centerIn: parent; text: modelData.key; color: Tokens.text
                                                       font.family: Tokens.fontDisplay; font.pixelSize: 18; font.weight: Font.Bold } } }
                        Column { anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                 Text { text: Tr.t(modelData.t); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                                 Text { text: Tr.t(modelData.n); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 } }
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
                               text: Tr.t("Every game you play for a minute or more is saved on the Sessions page: its FPS, the drops and what caused them. Nothing leaves your PC.")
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
