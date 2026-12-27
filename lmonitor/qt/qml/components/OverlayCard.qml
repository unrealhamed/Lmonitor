import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml: upright text inside the mirrored (Persian) window

// The Dashboard overlay (1.43.0: nested rings). Three rings in one circle - GPU outside, CPU in the middle, RAM inside - with
// the FPS and the names beside them; under them the frame time of the last seconds with a dashed line at 16.7 ms (60 FPS:
// under it a game looks smooth). No game open: it says so, and the card is only as tall as the rings, without a graph
// (user, 2026-12-25). A number is white, yellow, red or (temperatures) dark red by its value (engine.Thresholds) - no glow;
// a ring takes the colour of its number, the dot beside the name keeps the part's own (user, 2026-12-25). Its words are English in both languages.
// Data: backend.overlay.card (OverlayModel.CARD_KEYS + game, reads), .graph. A missing reading is a "—" and an
// empty ring. Cheap: a reading only changes texts and arc angles, all rings together, in step with the line.
Item {
    id: card
    property bool upright: false                   // as the bar: turned back inside the mirrored main window
    onUprightChanged: Tr.rev++
    function checkUpright() { card.upright = Tr.rtl && card.parent !== null && Tr.mirrored(card.parent) }
    transform: Scale { origin.x: card.width / 2; xScale: card.upright ? -1 : 1 }
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { if (typeof card.checkUpright === "function") card.checkUpright() }) } }
    Component.onCompleted: Qt.callLater(function () { if (typeof card.checkUpright === "function") card.checkUpright() })   // the object may be gone by then

    property var model: ({groups: [], graph: null, card: null})
    property var style: ({})                       // the settings: card_size (%), card_alpha (%)
    property bool still: false                     // a fixed picture (the Overlay page): no timer, nothing moves
    readonly property var d: (model && model.card) ? model.card : ({})
    readonly property var graph: model ? model.graph : null
    readonly property bool game: d.game === true

    readonly property real k: Math.max(0.8, Math.min(1.6, ((style && style.card_size) || 100) / 100))
    readonly property real a: Math.max(0, Math.min(1, (style && style.card_alpha !== undefined ? style.card_alpha : 75) / 100))
    function px(v) { return Math.round(v * k) }
    readonly property int margin: px(12)           // room for the shadow and the glow
    readonly property real glassX: margin
    readonly property real glassW: px(228)
    readonly property real glassH: px(game ? 150 : 104)      // no game: no graph and no empty place for one
    implicitWidth: glassW + 2 * margin
    implicitHeight: glassH + 2 * margin

    function num(t) { var m = /^~?(-?[0-9.]+)/.exec(String(t === undefined || t === null ? "" : t)); return m ? parseFloat(m[1]) : null }
    function whole(t, u) { var v = num(t); return v === null ? "\u2014" : Math.round(v) + u }
    // the numbers follow the same rule as the bar's (engine Thresholds); a dot always keeps its part's colour,
    // a ring has it too until its load is high: then the number's yellow / red
    readonly property var tones: (model && model.tones) || ({})
    readonly property var tints: (model && model.tints) || ({})       // the makers' colours, RAM grey: the same as the bar's names
    readonly property var parts: [
        {name: "GPU", tint: tints.GPU || "#7ee36a", use: "g_use", temp: "g_temp", r: 36},
        {name: "CPU", tint: tints.CPU || "#5fb0ff", use: "c_use", temp: "c_temp", r: 27},
        {name: "RAM", tint: tints.RAM || "#b0b0b0", use: "r_use", temp: "", r: 18}]
    component Label: OverlayText { glass: card.a }

    OverlayGlass { x: card.margin; y: card.margin; width: card.glassW; height: card.glassH; radius: card.px(20); k: card.k; alpha: card.a; still: card.still }
    Item {
        x: card.margin; y: card.margin; width: card.glassW; height: card.glassH

        // ---- the rings
        Repeater { model: card.parts; Ring { x: card.px(12); y: card.px(12); part: modelData } }

        // ---- the FPS, and which colour is which
        Item {
            id: side
            x: card.px(106); y: card.px(11); width: card.glassW - x - card.px(12); height: card.px(82)
            Label { id: fps; visible: card.game; text: card.whole(card.d.fps, ""); color: "white"
                    font.pixelSize: card.px(26); font.weight: Font.DemiBold; y: -card.px(3) }
            Label { visible: card.game; x: fps.width + card.px(5); anchors.baseline: fps.baseline; text: "FPS"; color: Qt.rgba(1, 1, 1, 0.65); font.pixelSize: card.px(11); font.weight: Font.Bold }
            // never "no game" when the FPS just cannot be read
            Label { visible: !card.game; width: parent.width; height: card.px(26); verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; lineHeight: 0.95
                    text: card.d.reads === false ? "FPS cannot be read" : "No game is open"; color: Qt.rgba(1, 1, 1, 0.72)
                    font.pixelSize: card.px(11) }
            Column {
                y: card.px(33); spacing: card.px(2)
                Repeater {
                    model: card.parts
                    Item {
                        width: side.width; height: card.px(15)
                        Rectangle { width: card.px(7); height: width; radius: width / 2; color: modelData.tint; anchors.verticalCenter: parent.verticalCenter }
                        Label { x: card.px(13); text: modelData.name; color: Qt.rgba(1, 1, 1, 0.72); font.pixelSize: card.px(10); font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                        // two columns, so each number keeps its place: the load, and the temperature (RAM has none)
                        Label { anchors.right: parent.right; anchors.rightMargin: card.px(38); anchors.verticalCenter: parent.verticalCenter
                                font.pixelSize: card.px(13); font.weight: Font.DemiBold
                                text: card.whole(card.d[modelData.use], "%"); color: card.tones[modelData.use] || "white" }
                        Label { visible: modelData.temp !== ""; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: card.px(13)
                                text: card.whole(card.d[modelData.temp], "°C"); color: card.tones[modelData.temp] || "white" }
                    }
                }
            }
        }

        // ---- the graph and what it shows
        Item {
            x: card.px(13); y: card.px(98); width: card.glassW - 2 * x; height: card.px(42)
            visible: card.game
            Label { text: "Frame time"; color: Qt.rgba(1, 1, 1, 0.65); font.pixelSize: card.px(10); height: card.px(13); verticalAlignment: Text.AlignVCenter }
            Label { anchors.right: parent.right; height: card.px(13); verticalAlignment: Text.AlignVCenter; font.pixelSize: card.px(10); font.weight: Font.DemiBold
                    text: card.num(card.d.ft) === null ? "\u2014" : card.num(card.d.ft).toFixed(1) + " ms"
                    color: "white" }
            FrameGraph {
                id: line
                paced: card.paced
                visible: card.game && !!card.graph && card.graph.length > 1
                y: card.px(16); width: parent.width; height: card.px(26); still: card.still
                values: visible ? card.graph : []; gap: (card.model && card.model.graph_gap) || 0; atMs: (card.model && card.model.graph_ms) || 0
                mark: 16.7; fill: true; lineWidth: 1.3 * card.k; color: Qt.rgba(1, 1, 1, 0.75)
            }
        }
    }

    // The rings glide to each new reading in about half a second, and rest until the next one. The rings and the line take their
    // steps together: in the overlay's window from its one beat (`paced`), about 30 pictures a second instead of 80 (1.44.0).
    property bool paced: false
    property bool gliding: false
    property bool again: false                  // a ring is still on its way
    readonly property bool sliding: !still && (gliding || line.sliding)
    signal turn(real dt)
    function glide(dt) { again = false; turn(dt); if (!again) gliding = false }
    function beat(dt) { if (line.sliding) line.step(); if (gliding) glide(dt) }
    FrameAnimation { running: card.gliding && !card.paced; onTriggered: card.glide(frameTime) }
    component Ring: Item {
        id: rg
        property var part
        readonly property var v: card.num(card.d[part.use])
        readonly property real aim: v === null ? 0 : Math.max(0, Math.min(1, v / 100))
        property real shown: 0
        Component.onCompleted: shown = aim
        // no game open: a small change is taken in one step. The loads of a resting PC change a little every second, and gliding there
        // drew the card nearly without a pause all day (1.44.0)
        onAimChanged: if (card.still || Motion.still || Motion.reduced || (!card.game && Math.abs(aim - shown) < 0.12)) shown = aim; else card.gliding = true
        Connections {
            target: card
            function onTurn(dt) {
                if (rg.shown === rg.aim) return
                rg.shown = Math.abs(rg.aim - rg.shown) < 0.006 ? rg.aim : rg.shown + (rg.aim - rg.shown) * (1 - Math.exp(-Math.min(dt, 0.1) * 7))
                if (rg.shown !== rg.aim) card.again = true
            }
        }
        width: card.px(80); height: width
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: Qt.rgba(1, 1, 1, 0.12); strokeWidth: 6 * card.k; fillColor: "transparent"
                PathAngleArc { centerX: rg.width / 2; centerY: rg.width / 2; radiusX: rg.part.r * card.k; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
            }
            ShapePath {
                strokeColor: rg.shown > 0.004 ? card.tones[rg.part.use] || rg.part.tint : "transparent"
                strokeWidth: 6 * card.k; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathAngleArc { centerX: rg.width / 2; centerY: rg.width / 2; radiusX: rg.part.r * card.k; radiusY: radiusX; startAngle: -90; sweepAngle: 360 * rg.shown }
            }
        }
    }
}
