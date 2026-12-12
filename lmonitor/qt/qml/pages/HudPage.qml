import QtQuick
import Lmonitor
import "../components"

// Graph overlay settings (1.40.0): the charts over a game picture, where they will be on the screen
// (drag them there to place them), with the real numbers of the last minutes; which charts, how
// long, how they look. Every control writes through backend.setHudSetting (validated by the
// engine) and is saved in settings.json.
Item {
    id: page
    readonly property var s: backend.settings
    property int n: 0                                   // which graph overlay: 0 / 1
    readonly property var h: backend.hudStyles[n] || ({})
    readonly property var items: h.hud_items || []
    readonly property var rel: (backend.hudStates[n] || ({rel: {x: 1, y: 0}})).rel
    readonly property var windows: [0, 60]
    property alias more: disc.open
    component Note: Text { color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap; lineHeight: 1.1 }

    // the preview reads the same data as the overlay (the backend reads it while this
    // page is open)
    Component.onCompleted: backend.setHudPageOpen(true)
    Component.onDestruction: backend.setHudPageOpen(false)

    property Component acts: Component {
        Row { spacing: 14
              Segmented { anchors.verticalCenter: parent.verticalCenter; model: ["Graph 1", "Graph 2"]; index: page.n; onPicked: function (i) { page.n = i } }
              Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Graph overlay"); color: Tokens.text
                     font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
              ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: page.h.hud_on === true
                             onToggled: function (v) { backend.setHudSetting(page.n, "hud_on", v) } } }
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
                width: parent.width; height: scene.height + 48
                ScenePreview {
                    id: scene
                    y: 10; anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width - 20, page.height * 0.56 * 16 / 9); height: width * 9 / 16
                    fx: page.rel.x; fy: page.rel.y
                    overlay: page.items.length ? hudC : null        // also while it is switched off
                    onPlaced: function (x, y) { backend.placeHud(page.n, x, y) }
                }
                Component { id: hudC
                    GraphHud { info: backend.huds[page.n] || ({items: [], accent: "#35d6ff"}); style: page.h; animate: page.visible } }
                Note { anchors.horizontalCenter: parent.horizontalCenter; y: scene.y + scene.height + 11
                       text: !page.h.hud_on ? Tr.t("Preview - the graph overlay is off. Turn it on to see it in games.")
                                            : Tr.t("Preview - real numbers from the last minutes. Drag it to place it.") }
            }

            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Column {                            // ---- charts and their time
                    width: parent.w; spacing: 22
                    Column {
                        width: parent.width; spacing: 10
                        SectionTitle { text: "Charts"; side: Tr.line(page.items.length + Tr.t(" of ") + backend.hudMaxItems) }
                        Card {
                            width: parent.width; height: chartsCol.height + 32
                            Column {
                                id: chartsCol
                                x: 18; y: 16; width: parent.width - 36; spacing: 10
                                Flow {
                                    width: parent.width; spacing: 6
                                    Repeater {
                                        model: backend.hudCatalog
                                        Rectangle {         // a chip; its number = its place in the overlay
                                            id: ch
                                            readonly property int pos: page.items.indexOf(modelData.key)
                                            readonly property bool on: pos >= 0
                                            readonly property bool full: !on && page.items.length >= backend.hudMaxItems
                                            width: chipRow.width + 22; height: 28; radius: 14
                                            opacity: full ? 0.45 : 1
                                            color: on ? Tokens.accentA(0.14) : Tokens.cardHi
                                            border.width: 1; border.color: on ? Tokens.accentA(0.45) : Tokens.line
                                            Row {
                                                id: chipRow; anchors.centerIn: parent; spacing: 6
                                                Rectangle { visible: ch.on; width: 17; height: 17; radius: 8.5; color: Tokens.accent
                                                            anchors.verticalCenter: parent.verticalCenter
                                                            Text { anchors.centerIn: parent; text: ch.pos + 1; color: Tokens.accentText
                                                                   font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold } }
                                                Text { text: Tr.t(modelData.title); color: ch.on ? Tokens.accent : Tokens.text; anchors.verticalCenter: parent.verticalCenter
                                                       font.family: Tokens.font; font.pointSize: 8.4; font.weight: ch.on ? Font.DemiBold : Font.Normal }
                                            }
                                            MouseArea { anchors.fill: parent; enabled: !ch.full
                                                        cursorShape: Qt.PointingHandCursor
                                                        onClicked: backend.setHudItem(page.n, modelData.key, !ch.on) }
                                        }
                                    }
                                }
                                Note { width: parent.width
                                       text: Tr.t("Pick up to 6. They are shown in the order you pick them. FPS and frame time need a game in front.") }
                            }
                        }
                    }
                    ListGroup {
                        width: parent.width; title: "Time shown in each chart"
                        ListRow { title: "Length"; noteLines: 3
                                  note: page.h.hud_window === 0
                                        ? "Read 4 times a second. Frame time shows the worst frame of each moment, so stutters stand out."
                                        : "Each point is the average of its moment; the small numbers on the right are the real lowest and highest readings."
                                  Segmented { model: ["10 s", "1 min"]; index: page.windows.indexOf(page.h.hud_window)
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_window", page.windows[i]) } } }
                    }
                }

                Column {                            // ---- look and place
                    width: parent.w; spacing: 8
                    ListGroup {
                        width: parent.width; title: "Look"
                        ListRow { title: "Style"
                                  Segmented { model: ["Gaming HUD", "Clean"]; index: page.h.hud_style === "clean" ? 1 : 0
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_style", i === 1 ? "clean" : "hud") } } }
                        ListRow { title: "Color theme"
                                  Row { spacing: 8
                                        Repeater {
                                            model: backend.hudThemes
                                            Rectangle {
                                                readonly property bool on: page.h.hud_theme === modelData.key
                                                width: 20; height: 20; radius: 10; color: modelData.accent
                                                border.width: modelData.key === "mono" ? 1 : 0; border.color: Tokens.lineStrong
                                                Rectangle { visible: parent.on; anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"
                                                            border.width: 2; border.color: Tokens.accent }
                                                MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                                                            onClicked: backend.setHudSetting(page.n, "hud_theme", modelData.key) }
                                            }
                                        } } }
                        ListRow { title: "Layout"
                                  Segmented { model: ["Column", "Row", "Grid"]; index: ["v", "h", "grid"].indexOf(page.h.hud_layout)
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_layout", ["v", "h", "grid"][i]) } } }
                        ListRow { title: "Size"
                                  Segmented { model: ["Small", "Medium", "Large"]; index: ["s", "m", "l"].indexOf(page.h.hud_size)
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_size", ["s", "m", "l"][i]) } } }
                        SliderItem { label: Tr.t("Background opacity"); unit: "%"; from: 0; to: 100; step: 5; value: page.h.hud_alpha || 0
                                     onMoved: function (v) { backend.setHudSetting(page.n, "hud_alpha", v) } }
                        ListRow { title: "Place on screen"; note: "Pick a spot, or drag it in the preview."
                                  PosGrid { columns: 3; cells: ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]; value: page.h.hud_pos || ""
                                            onPicked: function (v) { backend.setHudSetting(page.n, "hud_pos", v) } } }
                    }
                    Disclose { id: disc }
                    ListGroup {
                        visible: page.more
                        width: parent.width
                        ListRow { icon: "key"; title: "F10 shows and hides it"
                                  ToggleSwitch { checked: page.h.hud_mode === "hotkey"; onToggled: function (v) { backend.setHudSetting(page.n, "hud_mode", v ? "hotkey" : "always") } } }
                        ListRow { icon: "motion"; title: "Motion"
                                  Segmented { model: ["Smooth", "Power saver"]; index: page.h.hud_motion === "saver" ? 1 : 0
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_motion", i === 1 ? "saver" : "smooth") } } }
                        ListRow { icon: "monitor"; title: "Show on"
                                  Segmented { model: ["Primary (Windows)"].concat(backend.screens.map(function (x) { return x.replace("\\\\.\\", "") }))
                                              index: ["primary"].concat(backend.screens).indexOf(page.h.hud_monitor)
                                              onPicked: function (i) { backend.setHudSetting(page.n, "hud_monitor", ["primary"].concat(backend.screens)[i]) } } }
                    }
                    Note { visible: page.more; x: 4; width: parent.width - 8
                           text: Tr.t("The charts redraw only as often as their line really moves, the overlay never changes its size by itself, and mouse clicks go through it to the game.") }
                    Item { width: 1; height: 2 }
                    Pill { visible: page.more; small: true; danger: true; label: Tr.t("Reset graph overlay settings"); onClicked: backend.resetHud(page.n) }
                }
            }
        }
    }
}
