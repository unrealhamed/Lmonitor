import QtQuick
import Lmonitor
import "."

// The graph overlay's own settings (1.41.0: under Overlay > Advanced when the Graph preset is on; it
// had a page of its own before). Which charts, how long, how they look, and the second graph overlay.
// Its place and F10 are on the Overlay page itself (the position grid and the hotkey row), its look
// style comes with the preset. Every control writes through backend.setHudSetting (validated by the
// engine) and is saved in settings.json.
Column {
    id: hs
    property int n: 0                                   // which graph overlay: 0 / 1 (picked by the page)
    signal picked(int n)
    readonly property var h: backend.hudStyles[n] || ({})
    readonly property var items: h.hud_items || []
    readonly property var windows: [0, 60]
    spacing: 14
    component Note: Text { color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap; lineHeight: 1.1 }

    ListGroup {                                         // ---- graph 1 / graph 2
        width: parent.width; title: "Graph overlay"
        ListRow { title: "Settings for"; note: hs.n === 1 ? "A second graph overlay with its own charts and place." : ""
                  Segmented { objectName: "hudPick"; model: ["Graph 1", "Graph 2"]; index: hs.n; onPicked: function (i) { hs.picked(i) } } }
        ListRow { visible: hs.n === 1; title: "Show the second graph overlay"
                  ToggleSwitch { objectName: "hud2On"; checked: hs.h.hud_on === true
                                 onToggled: function (v) { backend.setHudSetting(1, "hud_on", v) } } }
    }

    Row {
        width: parent.width; spacing: 14
        readonly property real w: (width - 14) / 2
        Column {                            // ---- charts and their time
            width: parent.w; spacing: 22
            Column {
                width: parent.width; spacing: 10
                SectionTitle { text: "Charts"; side: Tr.line(hs.items.length + Tr.t(" of ") + backend.hudMaxItems) }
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
                                    readonly property int pos: hs.items.indexOf(modelData.key)
                                    readonly property bool on: pos >= 0
                                    readonly property bool full: !on && hs.items.length >= backend.hudMaxItems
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
                                                onClicked: backend.setHudItem(hs.n, modelData.key, !ch.on) }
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
                          note: hs.h.hud_window === 0
                                ? "Read 4 times a second. Frame time shows the worst frame of each moment, so stutters stand out."
                                : "Each point is the average of its moment; the small numbers on the right are the real lowest and highest readings."
                          Segmented { model: ["10 s", "1 min"]; index: hs.windows.indexOf(hs.h.hud_window)
                                      onPicked: function (i) { backend.setHudSetting(hs.n, "hud_window", hs.windows[i]) } } }
            }
        }

        Column {                            // ---- look
            width: parent.w; spacing: 8
            ListGroup {
                width: parent.width; title: "Look"
                ListRow { title: "Color theme"
                          Row { spacing: 8
                                Repeater {
                                    model: backend.hudThemes
                                    Rectangle {
                                        readonly property bool on: hs.h.hud_theme === modelData.key
                                        width: 20; height: 20; radius: 10; color: modelData.accent
                                        border.width: modelData.key === "mono" ? 1 : 0; border.color: Tokens.lineStrong
                                        Rectangle { visible: parent.on; anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"
                                                    border.width: 2; border.color: Tokens.accent }
                                        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                                                    onClicked: backend.setHudSetting(hs.n, "hud_theme", modelData.key) }
                                    }
                                } } }
                ListRow { title: "Layout"
                          Segmented { model: ["Column", "Row", "Grid"]; index: ["v", "h", "grid"].indexOf(hs.h.hud_layout)
                                      onPicked: function (i) { backend.setHudSetting(hs.n, "hud_layout", ["v", "h", "grid"][i]) } } }
                ListRow { title: "Size"
                          Segmented { model: ["Small", "Medium", "Large"]; index: ["s", "m", "l"].indexOf(hs.h.hud_size)
                                      onPicked: function (i) { backend.setHudSetting(hs.n, "hud_size", ["s", "m", "l"][i]) } } }
                SliderItem { label: Tr.t("Background opacity"); unit: "%"; from: 0; to: 100; step: 5; value: hs.h.hud_alpha || 0
                             onMoved: function (v) { backend.setHudSetting(hs.n, "hud_alpha", v) } }
                ListRow { icon: "motion"; title: "Motion"
                          Segmented { model: ["Smooth", "Power saver"]; index: hs.h.hud_motion === "saver" ? 1 : 0
                                      onPicked: function (i) { backend.setHudSetting(hs.n, "hud_motion", i === 1 ? "saver" : "smooth") } } }
                ListRow { icon: "monitor"; title: "Show on"
                          Segmented { model: ["Primary (Windows)"].concat(backend.screens.map(function (x) { return x.replace("\\\\.\\", "") }))
                                      index: ["primary"].concat(backend.screens).indexOf(hs.h.hud_monitor)
                                      onPicked: function (i) { backend.setHudSetting(hs.n, "hud_monitor", ["primary"].concat(backend.screens)[i]) } } }
            }
            Note { x: 4; width: parent.width - 8
                   text: Tr.t("The charts redraw only as often as their line really moves, the overlay never changes its size by itself, and mouse clicks go through it to the game.") }
            Item { width: 1; height: 2 }
            Pill { small: true; danger: true; label: Tr.t("Reset graph overlay settings"); onClicked: backend.resetHud(hs.n) }
        }
    }
}
