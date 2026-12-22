import QtQuick
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// Overlay settings. 1.41.0: a simple view first - one switch, five overlays to choose (Minimal, Full,
// Dashboard (the card design), Graph, Custom; OverlayPresets in the engine). Custom's "What the bar shows"
// is the first thing under Advanced settings (opened when Custom is picked); it keeps its own numbers.
// Then where it sits and F9 (on / off with a slide), and every other setting behind the big "Advanced
// settings" button. Settings that match no preset show "Custom" and keep working as before. The graph
// overlay's own settings (HudSettings) are under Advanced when Graph is chosen. Every control
// writes through the backend (engine validation) and is saved to settings.json. The previews are the
// same OverlayBar / OverlayCard / GraphHud the game shows. 1.41.1: the five presets come first, in large tiles - every
// tile shows its own overlay, the real component, big enough to read - then one small card with the place picker and F9.
// 1.41.1: the previews are fixed pictures with sample numbers (backend.sampleBars / sampleHuds, engine OverlaySample):
// no readings, no timers, no motion. They are drawn again only when a setting, the theme or the language changes the
// way they look (live, the page took 30 - 50 % of a processor core). The page takes one thing from the readings: which
// ones a game's overlay cannot get on this PC (backend.overlayHints, told only when it changes).
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var s: backend.settings
    Component.onCompleted: backend.refreshSamples()
    readonly property bool isCard: s.ov_design === "card"     // the card shows a fixed set: no density, no metrics
    readonly property var place: backend.overlayPlace
    readonly property string preset: backend.overlayPreset
    readonly property bool isGraph: preset === "graph"
    property int hudN: 0                                           // the graph overlay shown and set: 0 / 1
    readonly property var h: backend.hudStyles[hudN] || ({})
    readonly property var hudRel0: (backend.hudStates[0] || ({rel: {x: 1, y: 0}})).rel
    property alias more: disc.open
    property alias advanced: adv.open
    component Note: Text { color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap; lineHeight: 1.1 }
    component Chip: Rectangle {                 // a chip: filled when on
        id: ch
        property string text: ""
        property bool on: false
        signal clicked()
        activeFocusOnTab: true
        Keys.onSpacePressed: ch.clicked()
        Keys.onReturnPressed: ch.clicked()
        FocusRing {  }
        width: ct.implicitWidth + 22; height: 28; radius: 14
        color: on ? Tokens.accentA(0.14) : cma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.05)) : Tokens.cardHi
        border.width: 1; border.color: on ? Tokens.accentA(0.45) : Tokens.line
        Text { id: ct; anchors.centerIn: parent; text: ch.text; color: ch.on ? Tokens.accent : Tokens.text
               font.family: Tokens.font; font.pointSize: 8.4; font.weight: ch.on ? Font.DemiBold : Font.Normal }
        MouseArea { id: cma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ch.clicked() }
    }
    // a bar in a tile: one with many numbers stands there line by line (flat it would be cut or too small to read)
    component TileBar: OverlayBar {
        still: true
        readonly property int numbers: (model && model.groups ? model.groups : []).reduce(function (n, g) { return n + g.items.length }, 0)
        style: numbers > 6 ? Object.assign({}, backend.settings, {layout: "v"}) : backend.settings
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

            Card {                                  // ---- the presets
                width: parent.width; height: presetCol.height + 32
                Column {
                    id: presetCol
                    x: 18; y: 16; width: parent.width - 36; spacing: 12
                    Text { objectName: "presetTitle"; text: Tr.t("Choose your overlay"); color: Tokens.text; font.family: Tokens.font
                           font.pointSize: 10; font.weight: Font.DemiBold }
                    Item {              // 1.41.1: all of one size: five in a row in a wide window, else three and two in the middle
                        id: presets
                        readonly property bool wide: width >= 1240
                        readonly property real w: Math.floor(wide ? (width - 48) / 5 : (width - 24) / 3)
                        readonly property real h: (wide ? 190 : 168) + 66
                        width: parent.width; height: wide ? h : 2 * h + 12
                        function px(i) { return wide || i < 3 ? i * (w + 12) : Math.round((width - 2 * w - 12) / 2) + (i - 3) * (w + 12) }
                        Repeater {          // 1.41.0: + Custom; the card is called "Dashboard" (the key stays "card")
                            model: [{key: "minimal", icon: "overlay", title: "Minimal", note: "A thin bar with FPS and how busy your PC is."},
                                    {key: "full", icon: "sliders", title: "Full", note: "Every number, with a small graph."},
                                    {key: "card", icon: "dash", title: "Dashboard", note: "FPS, CPU, GPU and RAM with rings, in one small box."},
                                    {key: "graph", icon: "graph", title: "Graph", note: "Small moving graphs of the numbers you choose."},
                                    {key: "custom", icon: "layers", title: "Custom", note: "The bar with the numbers you pick yourself."}]
                            Rectangle {
                                id: tile
                                objectName: "preset_" + modelData.key
                                readonly property bool on: page.preset === modelData.key
                                x: presets.px(index); y: presets.wide || index < 3 ? 0 : presets.h + 12; width: presets.w; height: presets.h; radius: 12
                                color: on ? Tokens.accentA(0.12) : tma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.05)) : Tokens.cardHi
                                border.width: on ? 1.5 : 1; border.color: on ? Tokens.accentA(0.6) : Tokens.line
                                ScenePreview {              // the overlay of this preset, small: a fixed picture
                                    id: tileScene
                                    objectName: "tilePreview_" + modelData.key
                                    x: 6; y: 6; width: parent.width - 12; height: presets.wide ? 190 : 168
                                    // 1.41.1: always the whole overlay, as big as the tile allows
                                    draggable: false; still: true; minScale: 0.2; clip: true; sceneRadius: 9
                                    fx: modelData.key === "graph" ? page.hudRel0.x : page.place.x
                                    fy: modelData.key === "graph" ? page.hudRel0.y : page.place.y
                                    overlay: modelData.key === "graph" ? tileHud : modelData.key === "card" ? tileCard
                                             : modelData.key === "minimal" ? tileMin : modelData.key === "full" ? tileFull : tileCustom
                                }
                                Column {
                                    x: 12; y: tileScene.y + tileScene.height + 8; width: parent.width - 24; spacing: 2
                                    Text { width: parent.width; text: Tr.t(modelData.title); elide: Text.ElideRight
                                           color: tile.on ? Tokens.accent : Tokens.text; font.family: Tokens.font
                                           font.pointSize: 9.6; font.weight: Font.DemiBold }
                                    Note { width: parent.width; text: Tr.t(modelData.note); maximumLineCount: 1; elide: Text.ElideRight }
                                }
                                activeFocusOnTab: true
                                Keys.onSpacePressed: { backend.setOverlayPreset(modelData.key); if (modelData.key === "custom") page.advanced = true }
                                Keys.onReturnPressed: { backend.setOverlayPreset(modelData.key); if (modelData.key === "custom") page.advanced = true }
                                FocusRing { gap: -2 }
                                MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                            onClicked: { backend.setOverlayPreset(modelData.key); if (modelData.key === "custom") page.advanced = true } }
                            }
                        }
                    }
                    Note { objectName: "sampleNote"; width: parent.width; text: Tr.t("Preview with sample numbers") }
                    Note { width: parent.width; visible: page.preset === "custom"
                           text: Tr.t("Custom: under Advanced settings, choose what the bar shows and how it looks. Your choices are kept, even if you try another overlay.") }
                }
            }

            Card {                                  // ---- 1.41.1: where it sits and F9, in one small card (no large preview)
                id: placeCard
                objectName: "placeCard"
                readonly property bool side: width >= 860           // both side by side, else one under the other
                readonly property real w: side ? width / 2 : width
                width: parent.width; height: placeRows.height + (under.visible ? under.height + 16 : 0)
                Flow {
                    id: placeRows
                    width: parent.width
                    ListRow { id: posRow; objectName: "posRow"; first: true; width: placeCard.w
                              height: placeCard.side ? Math.max(implicitHeight, f9Row.implicitHeight) : implicitHeight
                              title: "Place on screen"; note: "Pick a spot for the overlay."
                              PosGrid { columns: 3
                                        cells: page.isGraph ? ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]
                                                            : ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br"]
                                        value: page.isGraph ? (page.h.hud_pos || "") : page.s.pos
                                        at: page.isGraph ? (backend.hudStates[page.hudN] || ({rel: null})).rel : page.place      // dragged: the nearest spot
                                        onPicked: function (v) { if (page.isGraph) backend.setHudSetting(page.hudN, "hud_pos", v); else backend.setSetting("pos", v) } } }
                    ListRow { id: f9Row; objectName: "f9Row"; icon: "key"; first: placeCard.side; width: placeCard.w      // 1.41.0: every overlay
                              height: placeCard.side ? posRow.height : implicitHeight
                              title: "F9 turns the overlay on and off"; noteLines: 3
                              note: page.s.f9_on !== false ? "Press F9 in a game to show it. Press F9 again to hide it."
                                                           : "F9 is off. Use the switch at the top of this page."
                              ToggleSwitch { checked: page.s.f9_on !== false; onToggled: function (v) { backend.setSetting("f9_on", v) } } }
                }
                Rectangle { visible: placeCard.side; x: Math.round(placeCard.w); y: 14; width: 1; height: placeRows.height - 28; color: Tokens.line }
                Column {
                    id: under
                    x: 16; y: placeRows.height + 2; width: parent.width - 32; spacing: 8
                    visible: gaps.visible || offNote.visible
                    Note { id: offNote; objectName: "offNote"; width: parent.width; visible: !backend.overlayOn
                           text: Tr.t("The overlay is off. Turn it on to see it in games.") }
                    Flow {                              // readings this PC does not give the overlay, each with its reason
                        id: gaps
                        objectName: "missingRow"
                        width: parent.width
                        readonly property var items: backend.overlayHints.gaps || []
                        visible: items.length > 0
                        spacing: 8
                        Text { text: Tr.t("Hard to read in games:"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                               height: 26; verticalAlignment: Text.AlignVCenter }
                        Repeater {
                            model: gaps.items
                            Rectangle {                 // the reading's name, then its "i": one piece each
                                width: gapRow.width + 18; height: 26; radius: 13; color: Tokens.well
                                Row { id: gapRow; anchors.centerIn: parent; spacing: 6
                                      Text { text: Tr.t(modelData.t); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold
                                             anchors.verticalCenter: parent.verticalCenter }
                                      WhyDot { kind: modelData.k; missing: true; anchors.verticalCenter: parent.verticalCenter } }
                            }
                        }
                    }
                }
                // the preset tiles' overlays (the same components, each preset's own numbers)
                Component { id: tileMin; TileBar { model: backend.sampleBars.minimal } }
                Component { id: tileFull; TileBar { model: backend.sampleBars.full } }
                Component { id: tileCustom; TileBar { model: backend.sampleBars.custom } }
                Component { id: tileCard; OverlayCard { still: true; model: backend.sampleBars.card; style: backend.settings } }
                Component { id: tileHud                 // three charts and more stand two by two in the tile, so they can be read
                    GraphHud {
                        readonly property var st: backend.hudStyles[0] || ({})
                        info: backend.sampleHuds[0]; animate: false
                        style: (st.hud_items || []).length > 2 && st.hud_layout !== "h" ? Object.assign({}, st, {hud_layout: "grid"}) : st
                    } }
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
                           text: page.isGraph ? Tr.t("Which graphs, how many seconds, how they look, and a second one")
                                              : page.preset === "custom" ? Tr.t("What the bar shows, its look, screen, order and more")
                                              : Tr.t("Look, screen, order, settings for each game and safe mode") }
                }
                Icon { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
                       name: "chev"; size: 16; color: Tokens.accent
                       rotation: adv.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
                activeFocusOnTab: true
                Keys.onSpacePressed: adv.open = !adv.open
                Keys.onReturnPressed: adv.open = !adv.open
                FocusRing { gap: -2 }
                MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: adv.open = !adv.open }
            }

            ListGroup {                     // ---- 1.41.0: Custom - what the bar shows (under Advanced, first)
                objectName: "barShows"
                visible: page.advanced && page.preset === "custom"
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
                                        Row { spacing: 3
                                            Chip { text: Tr.t(modelData.label); on: !!page.s.show[modelData.key]
                                                   onClicked: backend.setShow(modelData.key, !page.s.show[modelData.key]) }
                                            InfoDot { term: Terms.of(modelData.label); anchors.verticalCenter: parent.verticalCenter } }
                                    }
                                }
                            }
                        }
                    }
                }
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
                    width: parent.w; spacing: 8
                    Item { id: disc; property bool open: true; width: 1; height: 0 }   // all shown under Advanced
                    ListGroup {
                        visible: page.more
                        width: parent.width; title: "More options"
                        ListRow { title: "Show on"; visible: backend.screens.length > 1
                                  Segmented { model: ["Main screen"].concat(backend.screenLabels)
                                              index: ["primary"].concat(backend.screens).indexOf(page.s.monitor)
                                              onPicked: function (i) { backend.setSetting("monitor", ["primary"].concat(backend.screens)[i]) } } }
                        ListRow { icon: "motion"; title: "Move with mouse"; note: backend.moving ? "Drag the bar, then press Done" : "Drag it on your screen. Its place is remembered."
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
                                                  Icon { name: "chev"; size: 13; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter; opacity: index < page.s.order.groups.length - 1 ? 1 : 0.3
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
                                  : gp.count > 0 ? Tr.line(gp.count + (gp.count === 1 ? Tr.t(" game has its own settings") : Tr.t(" games have their own settings")))
                                  : "Change the overlay while a game is open, and that game keeps its own settings."
                            ToggleSwitch { checked: profRow.gp.on === true; onToggled: function (v) { backend.setSetting("profiles_on", v) } }
                        }
                        ListRow { visible: backend.gameProfile.has_own === true; title: "Use the normal settings for this game"
                                  Pill { small: true; label: Tr.t("Reset"); onClicked: backend.forgetGameProfile() } }
                        ListRow {                   // anti-cheat safe mode
                            id: safeRow
                            readonly property var safe: backend.overlayHints.safe
                            icon: "shield"; title: "Anti-cheat safe mode"
                            note: safe.active ? Tr.line(Tr.t("Active now") + (safe.game ? "  ·  " + safe.game : "")) : Tr.t("Not active now")
                            Segmented { model: ["Automatic", "Always on", "Off"]
                                        index: ["auto", "always", "off"].indexOf(page.s.safe_mode)
                                        onPicked: function (i) { backend.setSetting("safe_mode", ["auto", "always", "off"][i]) } }
                        }
                    }
                    Note { visible: page.more; x: 4; width: parent.width - 8
                           text: page.s.safe_mode === "off" ? Tr.t("Safe mode is off. Lmonitor keeps reading every sensor in every game. Some games with strict anti-cheat (Warzone, Valorant, Fortnite...) may not like that.")
                                 : Tr.t("Lmonitor never touches a game. But some games with strict anti-cheat (Warzone, Valorant, Fortnite...) do not like programs that read sensors. While such a game is open, Lmonitor stops reading the CPU's temperature, power use and speed; they show \"—\". FPS, GPU, RAM and the overlay keep working.") }
                    Note { visible: page.more; x: 4; width: parent.width - 8
                           text: Tr.t("No program can promise what an anti-cheat accepts. The choice is yours.") }
                    Item { width: 1; height: 2 }
                    ConfirmButton { objectName: "overlayReset"; visible: page.more; small: true; danger: true; label: Tr.t("Put the overlay settings back")
                                    question: Tr.t("Put only the overlay's look and place back?"); onConfirmed: backend.resetSettings() }
                }
            }
        }
    }
}
