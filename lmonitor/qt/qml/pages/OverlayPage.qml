import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// Overlay settings. 1.41.0: a simple view first - one switch, five overlays to choose (Minimal, Full,
// Dashboard (the card design), Graph, Custom; OverlayPresets in the engine). Custom shows "What the bar
// shows" and its design right under the choice, and keeps its own numbers while another one is tried.
// Then where it sits and F9 (on / off with a slide), and every other setting behind the big "Advanced
// settings" button. Settings that match no preset show "Custom" and keep working as before. The graph
// overlay's own settings (HudSettings) are under Advanced when Graph is chosen. Every control
// writes through the backend (engine validation) and is saved to settings.json. The preview is the
// same OverlayBar / OverlayCard / GraphHud the game shows.
Item {
    id: page
    readonly property var s: backend.settings
    Component.onCompleted: { backend.setOverlayPageOpen(true); if (isGraph) backend.setHudPageOpen(true) }
    Component.onDestruction: { backend.setOverlayPageOpen(false); if (isGraph) backend.setHudPageOpen(false) }
    readonly property bool isCard: s.ov_design === "card"     // the card shows a fixed set: no density, no metrics
    readonly property var place: backend.overlayPlace
    readonly property string preset: backend.overlayPreset
    readonly property bool isGraph: preset === "graph"
    property int hudN: 0                                           // the graph overlay shown and set: 0 / 1
    readonly property var h: backend.hudStyles[hudN] || ({})
    readonly property var hudRel: (backend.hudStates[hudN] || ({rel: {x: 1, y: 0}})).rel
    onIsGraphChanged: backend.setHudPageOpen(isGraph)              // its preview reads live charts
    property alias more: disc.open
    property alias advanced: adv.open
    component Note: Text { color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap; lineHeight: 1.1 }
    component Chip: Rectangle {                 // a chip: filled when on
        id: ch
        property string text: ""
        property bool on: false
        signal clicked()
        width: ct.implicitWidth + 22; height: 28; radius: 14
        color: on ? Tokens.accentA(0.14) : cma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.05)) : Tokens.cardHi
        border.width: 1; border.color: on ? Tokens.accentA(0.45) : Tokens.line
        Text { id: ct; anchors.centerIn: parent; text: ch.text; color: ch.on ? Tokens.accent : Tokens.text
               font.family: Tokens.font; font.pointSize: 8.4; font.weight: ch.on ? Font.DemiBold : Font.Normal }
        MouseArea { id: cma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ch.clicked() }
    }
    property Component acts: Component {
        Row { spacing: 10
              Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Overlay"); color: Tokens.text
                     font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
              ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: backend.overlayOn
                             onToggled: function (v) { backend.setOverlayOn(v) } } }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body
            width: flick.width; spacing: 14

            Card {                                  // the preview over a game picture
                id: prev
                width: parent.width; height: scene.height + 48 + (gaps.visible ? gaps.height + 8 : 0)
                ScenePreview {
                    id: scene
                    y: 10; anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width - 20, page.height * 0.56 * 16 / 9); height: width * 9 / 16
                    fx: page.isGraph ? page.hudRel.x : page.place.x; fy: page.isGraph ? page.hudRel.y : page.place.y
                    minScale: 0.3
                    overlay: page.isGraph ? ovHud : page.isCard ? ovCard : ovBar        // also while it is switched off
                    onPlaced: function (x, y) { if (page.isGraph) backend.placeHud(page.hudN, x, y); else backend.placeOverlay(x, y) }
                }
                Note { anchors.horizontalCenter: parent.horizontalCenter; y: scene.y + scene.height + 11
                       text: !backend.overlayOn ? Tr.t("Preview - the overlay is off. Turn it on to see it in games.")
                             : page.isGraph ? Tr.t("Preview - real numbers from the last minutes. Drag it to place it.")
                             : backend.overlay.groups.length > 0 ? Tr.t("Live preview - the numbers the game shows")
                             : Tr.t("Preview - demo numbers. In a game the real ones show here.") }
                Row {                               // 1.41.0: readings the overlay cannot show here, each with its reason
                    id: gaps
                    objectName: "missingRow"
                    readonly property var st: backend.dashboard.status || ({})
                    readonly property var why: backend.dashboard.why || ({})
                    readonly property var items: {
                        var out = []
                        if (backend.dashboard.ready) {
                            if (st.cpu_sensor === false) out.push({k: "cpu", t: "CPU temperature"})
                            if (st.gpu_sensor === false) out.push({k: "gpu", t: "GPU temperature"})
                            if (why.fps && why.fps.cause !== "nogame" && why.fps.cause !== "unsupported") out.push({k: "fps", t: "FPS"})
                        }
                        return out
                    }
                    visible: items.length > 0
                    anchors.horizontalCenter: parent.horizontalCenter; y: scene.y + scene.height + 32; spacing: 12
                    Text { text: Tr.t("Shows -- in games:"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                           anchors.verticalCenter: parent.verticalCenter }
                    Repeater {
                        model: gaps.items
                        Row { spacing: 4; anchors.verticalCenter: parent.verticalCenter
                              Text { text: Tr.t(modelData.t); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold
                                     anchors.verticalCenter: parent.verticalCenter }
                              WhyDot { kind: modelData.k; missing: true; anchors.verticalCenter: parent.verticalCenter } }
                    }
                }
                Component { id: ovBar
                    OverlayBar { model: backend.overlay.groups.length > 0 ? backend.overlay : backend.preview; style: backend.settings } }
                Component { id: ovCard
                    OverlayCard { objectName: "previewCard"; model: backend.overlay.card ? backend.overlay : backend.preview; style: backend.settings } }
                Component { id: ovHud
                    GraphHud { info: backend.huds[page.hudN] || ({items: [], accent: "#35d6ff"}); style: page.h; animate: page.visible } }
            }

            Card {                                  // ---- the presets
                width: parent.width; height: presetCol.height + 32
                Column {
                    id: presetCol
                    x: 18; y: 16; width: parent.width - 36; spacing: 12
                    Text { objectName: "presetTitle"; text: Tr.t("Choose your overlay"); color: Tokens.text; font.family: Tokens.font
                           font.pointSize: 10; font.weight: Font.DemiBold }
                    Row {
                        id: presets
                        width: parent.width; spacing: 10
                        readonly property real w: (width - 40) / 5
                        Repeater {          // 1.41.0: + Custom; the card is called "Dashboard" (the key stays "card")
                            model: [{key: "minimal", icon: "overlay", title: "Minimal", note: "A slim bar: FPS and usage."},
                                    {key: "full", icon: "sliders", title: "Full", note: "The bar with every number and the frame graph."},
                                    {key: "card", icon: "chip", title: "Dashboard", note: "FPS, CPU, GPU and RAM with rings, in one small panel."},
                                    {key: "graph", icon: "graph", title: "Graph", note: "Live charts of FPS, frame time and temperatures."},
                                    {key: "custom", icon: "layers", title: "Custom", note: "The bar with the numbers you pick yourself."}]
                            Rectangle {
                                id: tile
                                objectName: "preset_" + modelData.key
                                readonly property bool on: page.preset === modelData.key
                                width: presets.w; height: 92; radius: 12
                                color: on ? Tokens.accentA(0.12) : tma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.05)) : Tokens.cardHi
                                border.width: on ? 1.5 : 1; border.color: on ? Tokens.accentA(0.6) : Tokens.line
                                Column {
                                    x: 12; y: 12; width: parent.width - 24; spacing: 5
                                    Icon { name: modelData.icon; size: 18; color: tile.on ? Tokens.accent : Tokens.sub }
                                    Text { width: parent.width; text: Tr.t(modelData.title); elide: Text.ElideRight
                                           color: tile.on ? Tokens.accent : Tokens.text; font.family: Tokens.font
                                           font.pointSize: 9.6; font.weight: Font.DemiBold }
                                    Note { width: parent.width; text: Tr.t(modelData.note); maximumLineCount: 2; elide: Text.ElideRight }
                                }
                                MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                            onClicked: backend.setOverlayPreset(modelData.key) }
                            }
                        }
                    }
                    Note { width: parent.width; visible: page.preset === "custom"
                           text: Tr.t("Custom: pick below what the bar shows and how it looks. Your picks stay saved when you try another overlay.") }
                }
            }

            ListGroup {                     // ---- 1.41.0: Custom - what the bar shows, then how it looks
                objectName: "barShows"
                visible: page.preset === "custom"
                width: parent.width; title: "What the bar shows"
                Item {
                    width: parent.width; height: chips.height + 28
                    Column {
                        id: chips
                        x: 16; y: 14; width: parent.width - 32; spacing: 10
                        Repeater {              // one line per part: its name, then its numbers
                            model: backend.groups
                            Item {
                                id: gr
                                readonly property string key: modelData.name.toUpperCase()
                                readonly property var info: ({FPS: ["game", "Frame rate"], GPU: ["gpu", "Graphics card"], CPU: ["chip", "Processor"],
                                                              RAM: ["ram", "Memory"], NET: ["net", "Network"], FAN: ["fan", "Fans"]})[key] || ["dots", modelData.name]
                                width: chips.width; height: Math.max(40, gf.height + 12)
                                Rectangle { visible: index > 0; y: -5; width: parent.width; height: 1; color: Tokens.line }
                                Rectangle { y: 6; width: 28; height: 28; radius: 7; color: Tokens.well
                                            Icon { anchors.centerIn: parent; name: gr.info[0] } }
                                Text { x: 38; y: 11; width: 92; elide: Text.ElideRight; text: Tr.t(gr.info[1]); color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                Flow {
                                    id: gf
                                    x: 134; y: 6; width: parent.width - x; spacing: 6
                                    Repeater {
                                        model: modelData.items
                                        Chip { text: Tr.t(modelData.label); on: !!page.s.show[modelData.key]
                                               onClicked: backend.setShow(modelData.key, !page.s.show[modelData.key]) }
                                    }
                                }
                            }
                        }
                    }
                }
                Item {                              // the design of the same bar, in the same panel
                    width: parent.width; height: 34
                    Rectangle { x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                    Text { x: 16; y: 12; text: Tr.t("Design"); color: Tokens.sub; font.family: Tokens.font
                           font.pointSize: 8.4; font.weight: Font.DemiBold }
                }
                ListRow { title: "Direction"
                          Segmented { model: ["Horizontal", "Vertical"]; index: page.s.layout === "v" ? 1 : 0
                                      onPicked: function (i) { backend.setSetting("layout", i === 1 ? "v" : "h") } } }
                SliderItem { label: Tr.t("Text size"); unit: " pt"; from: 8; to: 18; step: 1; value: page.s.text
                             onMoved: function (v) { backend.setSetting("text", v) } }
                SliderItem { label: Tr.t("Background"); unit: "%"; from: 40; to: 100; step: 5; value: page.s.alpha
                             onMoved: function (v) { backend.setSetting("alpha", v) } }
            }

            Row {                                   // ---- where it sits, its hotkey
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                ListGroup {
                    width: parent.w; title: "Position"
                    ListRow { title: "Place on screen"; note: "Pick a spot, or drag it in the preview."
                              PosGrid { columns: 3
                                        cells: page.isGraph ? ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]
                                                            : ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br"]
                                        value: page.isGraph ? (page.h.hud_pos || "") : page.s.pos
                                        onPicked: function (v) { if (page.isGraph) backend.setHudSetting(page.hudN, "hud_pos", v); else backend.setSetting("pos", v) } } }
                }
                ListGroup {
                    width: parent.w; title: "Hotkey"
                    ListRow { objectName: "f9Row"; icon: "key"; title: "F9 turns the overlay on and off"; noteLines: 2   // 1.41.0: every overlay
                              note: page.s.f9_on !== false ? "Press F9 in a game: it slides in. Press it again: it slides out."
                                                           : "Off: F9 does nothing. Use the switch at the top."
                              ToggleSwitch { checked: page.s.f9_on !== false; onToggled: function (v) { backend.setSetting("f9_on", v) } } }
                }
            }

            Rectangle {                     // ---- 1.41.0: Advanced is a big button now (the small link went unseen)
                id: adv
                objectName: "advanced"
                property bool open: false
                width: parent.width; height: 64; radius: 14
                color: am.containsMouse || open ? Tokens.accentA(0.12) : Tokens.accentA(0.07)
                border.width: 1.5; border.color: am.containsMouse || open ? Tokens.accentA(0.65) : Tokens.accentA(0.38)
                Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 36; height: 36; radius: 10
                            color: Tokens.accentA(0.14)
                            Icon { anchors.centerIn: parent; name: "sliders"; size: 18; color: Tokens.accent } }
                Column {
                    x: 64; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 120; spacing: 3
                    Text { text: Tr.t("Advanced settings"); color: Tokens.accent; font.family: Tokens.font
                           font.pointSize: 10; font.weight: Font.DemiBold }
                    Note { width: parent.width; elide: Text.ElideRight; maximumLineCount: 1
                           text: page.isGraph ? Tr.t("Charts, how long they show, look, and a second graph overlay")
                                              : Tr.t("Design, screen, order, settings for each game and anti-cheat safe mode") }
                }
                Icon { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
                       name: "chev"; size: 16; color: Tokens.accent
                       rotation: adv.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
                MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: adv.open = !adv.open }
            }

            HudSettings {                           // ---- the graph overlay's own settings
                visible: page.advanced && page.isGraph
                width: parent.width
                n: page.hudN
                onPicked: function (i) { page.hudN = i }
            }
            Row {
                visible: page.advanced && !page.isGraph
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Column {                            // ---- design (Custom has it above, with its numbers)
                    id: designCol
                    visible: page.preset !== "custom"
                    width: parent.w; spacing: 22
                    ListGroup {
                        width: parent.width; title: "Design"
                        ListRow { visible: !page.isCard; title: "Direction"
                                  Segmented { model: ["Horizontal", "Vertical"]; index: page.s.layout === "v" ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("layout", i === 1 ? "v" : "h") } } }
                        SliderItem { visible: !page.isCard; label: Tr.t("Text size"); unit: " pt"; from: 8; to: 18; step: 1; value: page.s.text
                                     onMoved: function (v) { backend.setSetting("text", v) } }
                        SliderItem { visible: !page.isCard; label: Tr.t("Background"); unit: "%"; from: 40; to: 100; step: 5; value: page.s.alpha
                                     onMoved: function (v) { backend.setSetting("alpha", v) } }
                        SliderItem { visible: page.isCard; label: Tr.t("Dashboard size"); unit: "%"; from: 80; to: 160; step: 5; value: page.s.card_size
                                     onMoved: function (v) { backend.setSetting("card_size", v) } }
                        SliderItem { visible: page.isCard; label: Tr.t("Background"); unit: "%"; from: 0; to: 100; step: 5; value: page.s.card_alpha
                                     onMoved: function (v) { backend.setSetting("card_alpha", v) } }
                    }
                }

                Column {                            // ---- more options
                    width: designCol.visible ? parent.w : parent.width; spacing: 8
                    Item { id: disc; property bool open: true; width: 1; height: 0 }   // all shown under Advanced
                    ListGroup {
                        visible: page.more
                        width: parent.width; title: "More options"
                        ListRow { title: "Show on"
                                  Segmented { model: ["Primary (Windows)"].concat(backend.screens.map(function (x) { return x.replace("\\\\.\\", "") }))
                                              index: ["primary"].concat(backend.screens).indexOf(page.s.monitor)
                                              onPicked: function (i) { backend.setSetting("monitor", ["primary"].concat(backend.screens)[i]) } } }
                        ListRow { icon: "motion"; title: "Move with mouse"; note: backend.moving ? "Drag the bar, then press Done" : "Drag it on the real screen - the position is saved"
                                  Pill { small: true; primary: backend.moving; label: backend.moving ? Tr.t("Done") : Tr.t("Move")
                                         onClicked: backend.setMoving(!backend.moving) } }
                        Item {                      // the order of the groups on the bar
                            visible: !page.isCard
                            width: parent.width; height: visible ? ordCol.height + 20 : 0
                            Rectangle { x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                            Column {
                                id: ordCol; x: 16; y: 10; width: parent.width - 32; spacing: 8
                                Text { text: Tr.t("Order on the bar"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                Flow {
                                    width: parent.width; spacing: 6
                                    Repeater {
                                        model: page.s.order ? page.s.order.groups : []
                                        Rectangle {
                                            width: oRow.width + 12; height: 28; radius: 14; color: Tokens.cardHi; border.width: 1; border.color: Tokens.line
                                            Row { id: oRow; anchors.centerIn: parent; spacing: 6
                                                  Icon { name: "back"; size: 13; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter; opacity: index > 0 ? 1 : 0.3
                                                         MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: backend.moveGroup(modelData, -1) } }
                                                  Text { text: modelData.toUpperCase(); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                                                  Icon { name: "chev"; size: 13; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter
                                                         MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: backend.moveGroup(modelData, 1) } } }
                                        }
                                    }
                                }
                            }
                        }
                        ListRow {                   // every game keeps its own overlay settings
                            id: profRow
                            readonly property var gp: backend.gameProfile
                            icon: "game"; title: "Settings for each game"
                            note: !gp.on ? "Every game uses the same overlay settings."
                                  : gp.game ? Tr.line(Tr.t("Playing now: ") + gp.game + Tr.t(". Changes you make now are kept for this game only."))
                                  : gp.count > 0 ? Tr.line(gp.count + Tr.t(" game(s) have their own settings"))
                                  : "Change the overlay while a game runs and that game keeps its own settings."
                            ToggleSwitch { checked: profRow.gp.on === true; onToggled: function (v) { backend.setSetting("profiles_on", v) } }
                        }
                        ListRow { visible: backend.gameProfile.has_own === true; title: "Use the normal settings for this game"
                                  Pill { small: true; label: Tr.t("Reset"); onClicked: backend.forgetGameProfile() } }
                        ListRow {                   // anti-cheat safe mode
                            id: safeRow
                            readonly property var safe: backend.dashboard.safe || ({active: false, game: ""})
                            icon: "shield"; title: "Anti-cheat safe mode"
                            note: safe.active ? Tr.line(Tr.t("Active now") + (safe.game ? "  ·  " + safe.game : "")) : Tr.t("Not active now")
                            Segmented { model: ["Automatic", "Always on", "Off"]
                                        index: ["auto", "always", "off"].indexOf(page.s.safe_mode)
                                        onPicked: function (i) { backend.setSetting("safe_mode", ["auto", "always", "off"][i]) } }
                        }
                    }
                    Note { visible: page.more; x: 4; width: parent.width - 8
                           text: Tr.t("Lmonitor never touches a game: it injects nothing and reads no game memory. But games with kernel anti-cheat (Warzone, Valorant, Fortnite...) can object to hardware-sensor drivers. While such a game runs, safe mode stops using the sensor driver, so CPU temperature, power and clock show -- until you close the game. FPS, GPU, RAM and the overlays keep working.") }
                    Note { visible: page.more; x: 4; width: parent.width - 8
                           text: Tr.t("No tool can promise what an anti-cheat will accept. Use at your own risk.") }
                    Item { width: 1; height: 2 }
                    Pill { visible: page.more; small: true; danger: true; label: Tr.t("Reset overlay settings"); onClicked: backend.resetSettings() }
                }
            }
        }
    }
}
