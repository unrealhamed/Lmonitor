import QtQuick
import Lmonitor
import "../components"

// Overlay settings (1.40.0): the game bar over a game picture, where it will be on the screen (drag
// it there to place it); its design, its place, and the rarely used settings under "More options".
// Every control writes through backend.setSetting (engine validation) and is saved to
// settings.json. The preview is the same OverlayBar / OverlayCard the game shows.
Item {
    id: page
    readonly property var s: backend.settings
    Component.onCompleted: backend.setOverlayPageOpen(true)
    Component.onDestruction: backend.setOverlayPageOpen(false)
    readonly property bool isCard: s.ov_design === "card"     // the card shows a fixed set: no density, no metrics
    readonly property var place: backend.overlayPlace
    property alias more: disc.open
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
              Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Game bar"); color: Tokens.text
                     font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
              ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: page.s.on
                             onToggled: function (v) { backend.setSetting("on", v) } } }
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
                width: parent.width; height: scene.height + 48
                ScenePreview {
                    id: scene
                    y: 10; anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width - 20, page.height * 0.56 * 16 / 9); height: width * 9 / 16
                    fx: page.place.x; fy: page.place.y
                    minScale: 0.3
                    overlay: page.isCard ? ovCard : ovBar        // also while it is switched off
                    onPlaced: function (x, y) { backend.placeOverlay(x, y) }
                }
                Note { anchors.horizontalCenter: parent.horizontalCenter; y: scene.y + scene.height + 11
                       text: !page.s.on ? Tr.t("Preview - the game bar is off. Turn it on to see it in games.")
                             : backend.overlay.groups.length > 0 ? Tr.t("Live preview - the numbers the game shows")
                             : Tr.t("Preview - demo numbers. In a game the real ones show here.") }
                Component { id: ovBar
                    OverlayBar { model: backend.overlay.groups.length > 0 ? backend.overlay : backend.preview; style: backend.settings } }
                Component { id: ovCard
                    OverlayCard { objectName: "previewCard"; model: backend.overlay.card ? backend.overlay : backend.preview; style: backend.settings } }
            }

            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Column {                            // ---- design
                    width: parent.w; spacing: 22
                    ListGroup {
                        width: parent.width; title: "Design"
                        ListRow { title: "Style"
                                  note: page.isCard ? "Card: FPS, CPU, GPU and RAM in one small card." : "Bar: one slim line of numbers - the least space over your game."
                                  Segmented { model: ["Bar", "Card"]; index: page.isCard ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("ov_design", i === 1 ? "card" : "bar") } } }
                        ListRow { visible: !page.isCard; title: "Density"
                                  note: ({compact: "FPS and usage only.", balanced: "Usage, temperatures and FPS lows.",
                                          detailed: "Everything, plus the graph.", "": "You picked the numbers yourself."})[backend.density] || ""
                                  Segmented { model: ["Compact", "Balanced", "Detailed"]
                                              index: ["compact", "balanced", "detailed"].indexOf(backend.density)
                                              onPicked: function (i) { backend.setDensity(["compact", "balanced", "detailed"][i]) } } }
                        ListRow { visible: !page.isCard; title: "Direction"
                                  Segmented { model: ["Horizontal", "Vertical"]; index: page.s.layout === "v" ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("layout", i === 1 ? "v" : "h") } } }
                        SliderItem { visible: !page.isCard; label: Tr.t("Text size"); unit: " pt"; from: 8; to: 18; step: 1; value: page.s.text
                                     onMoved: function (v) { backend.setSetting("text", v) } }
                        SliderItem { visible: !page.isCard; label: Tr.t("Background"); unit: "%"; from: 40; to: 100; step: 5; value: page.s.alpha
                                     onMoved: function (v) { backend.setSetting("alpha", v) } }
                        SliderItem { visible: page.isCard; label: Tr.t("Card size"); unit: "%"; from: 80; to: 160; step: 5; value: page.s.card_size
                                     onMoved: function (v) { backend.setSetting("card_size", v) } }
                        SliderItem { visible: page.isCard; label: Tr.t("Background"); unit: "%"; from: 0; to: 100; step: 5; value: page.s.card_alpha
                                     onMoved: function (v) { backend.setSetting("card_alpha", v) } }
                    }
                    Column {
                        visible: !page.isCard
                        width: parent.width; spacing: 10
                        SectionTitle { text: "What the bar shows" }
                        Card {
                            width: parent.width; height: chips.height + 32
                            Column {
                                id: chips
                                x: 18; y: 16; width: parent.width - 36; spacing: 10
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
                                Note { width: parent.width; text: Tr.t("Picking numbers here makes the density your own.") }
                            }
                        }
                    }
                }

                Column {                            // ---- position, then more options
                    width: parent.w; spacing: 8
                    ListGroup {
                        width: parent.width; title: "Position"
                        ListRow { title: "Place on screen"; note: "Pick a spot, or drag it in the preview."
                                  PosGrid { columns: 3; cells: ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br"]; value: page.s.pos
                                            onPicked: function (v) { backend.setSetting("pos", v) } } }
                        ListRow { title: "F9 slides it in and out"
                                  note: page.s.show_mode === "hotkey" ? "Press F9 in a game to show it for a moment" : "Always visible now. More options has the F9 mode."
                                  Pill { small: true; icon: "play"; label: Tr.t("Try"); onClicked: backend.tryReveal() } }
                    }
                    Disclose { id: disc }
                    ListGroup {
                        visible: page.more
                        width: parent.width
                        ListRow { title: "Show on"
                                  Segmented { model: ["Primary (Windows)"].concat(backend.screens.map(function (x) { return x.replace("\\\\.\\", "") }))
                                              index: ["primary"].concat(backend.screens).indexOf(page.s.monitor)
                                              onPicked: function (i) { backend.setSetting("monitor", ["primary"].concat(backend.screens)[i]) } } }
                        ListRow { icon: "key"; title: "F9 slides it in"; note: "Hidden until you press F9 in a game"
                                  ToggleSwitch { checked: page.s.show_mode === "hotkey"; onToggled: function (v) { backend.setSetting("show_mode", v ? "hotkey" : "always") } } }
                        ListRow { visible: page.s.show_mode === "hotkey"; title: "Stay on screen after F9"
                                  Segmented { model: ["3 s", "5 s", "10 s"]; index: [3, 5, 10].indexOf(page.s.hotkey_secs)
                                              onPicked: function (i) { backend.setSetting("hotkey_secs", [3, 5, 10][i]) } } }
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
