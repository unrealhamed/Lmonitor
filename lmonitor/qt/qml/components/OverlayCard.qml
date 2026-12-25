import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml: upright text inside the mirrored (Persian) window

// The Dashboard overlay (1.42.0: nested rings). Three rings in one circle - GPU outside, CPU in the middle, RAM inside - with
// the FPS and the names beside them; under them the frame time of the last seconds with a dashed line at 16.7 ms (60 FPS:
// under it a game looks smooth). No game open: it says so, and the graph shows the CPU, the GPU or the RAM over the last
// 10 seconds in real time (card_idle). The line above the graph always says what it shows.
// Something is off: the card gets a soft orange glow and only that ring (or the FPS, or the graph) turns orange; a hot part
// then shows its temperature, the reason for the orange, in place of its load.
// Data: backend.overlay.card (OverlayModel.CARD_KEYS + game, reads, idle), .graph, .off. A missing reading is a "—" and an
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
    readonly property var off: (model && model.off) || []
    readonly property bool game: d.game === true
    readonly property var idle: !game && d.idle ? d.idle : null
    property var line: idle                        // the points of that graph (Backend.idle_line; the real overlay: backend.idleLine)
    readonly property color warm: "#ffb14a"
    function isOff(keys) { return keys.some(function (x) { return card.off.indexOf(x) >= 0 }) }

    readonly property real k: Math.max(0.8, Math.min(1.6, ((style && style.card_size) || 100) / 100))
    readonly property real a: Math.max(0, Math.min(1, (style && style.card_alpha !== undefined ? style.card_alpha : 75) / 100))
    function px(v) { return Math.round(v * k) }
    readonly property int margin: px(12)           // room for the shadow and the glow
    readonly property real glassX: margin
    readonly property real glassW: px(212)
    readonly property real glassH: px(150)
    implicitWidth: glassW + 2 * margin
    implicitHeight: glassH + 2 * margin

    function num(t) { var m = /^~?(-?[0-9.]+)/.exec(String(t === undefined || t === null ? "" : t)); return m ? parseFloat(m[1]) : null }
    function whole(t, u) { var v = num(t); return v === null ? "\u2014" : Math.round(v) + u }
    readonly property var parts: [
        {name: "GPU", use: "g_use", temp: "g_temp", off: ["g_temp", "g_hot", "g_mem"], hot: ["g_temp", "g_hot"], tint: "#7ee36a", r: 36},
        {name: "CPU", use: "c_use", temp: "c_temp", off: ["c_temp"], hot: ["c_temp"], tint: "#5fb0ff", r: 27},
        {name: "RAM", use: "r_use", temp: "", off: ["r_use"], hot: [], tint: "#c49bff", r: 18}]
    component Label: OverlayText { glass: card.a }

    OverlayGlass { x: card.margin; y: card.margin; width: card.glassW; height: card.glassH; radius: card.px(20); k: card.k; alpha: card.a; still: card.still; alarm: card.off.length > 0 }
    Item {
        x: card.margin; y: card.margin; width: card.glassW; height: card.glassH

        // ---- the rings
        Repeater { model: card.parts; Ring { x: card.px(12); y: card.px(12); part: modelData } }

        // ---- the FPS, and which colour is which
        Item {
            id: side
            x: card.px(106); y: card.px(11); width: card.glassW - x - card.px(12); height: card.px(82)
            readonly property bool alarm: card.isOff(["fps"])
            Label { id: fps; visible: card.game; text: card.whole(card.d.fps, ""); color: side.alarm ? card.warm : "white"
                    font.pixelSize: card.px(24); font.weight: Font.DemiBold; y: -card.px(3) }
            Label { visible: card.game; x: fps.width + card.px(5); anchors.baseline: fps.baseline; text: "FPS"; color: Qt.rgba(1, 1, 1, 0.65); font.pixelSize: card.px(10); font.weight: Font.Bold }
            // never "no game" when the FPS just cannot be read
            Label { visible: !card.game; width: parent.width; height: card.px(26); verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; lineHeight: 0.95
                    text: Tr.t(card.d.reads === false ? "FPS cannot be read" : "No game is open"); color: Qt.rgba(1, 1, 1, 0.72)
                    font.family: Tokens.font; font.pixelSize: card.px(11) }
            Column {
                y: card.px(33); spacing: card.px(2)
                Repeater {
                    model: card.parts
                    Item {
                        id: leg
                        readonly property bool alarm: card.isOff(modelData.off)
                        width: side.width; height: card.px(15)
                        Rectangle { width: card.px(7); height: width; radius: width / 2; color: leg.alarm ? card.warm : modelData.tint; anchors.verticalCenter: parent.verticalCenter }
                        Label { x: card.px(13); text: modelData.name; color: Qt.rgba(1, 1, 1, 0.72); font.pixelSize: card.px(10); font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                        Label { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: card.px(12); font.weight: Font.DemiBold
                                text: card.isOff(modelData.hot) ? card.whole(card.d[modelData.temp], "°C") : card.whole(card.d[modelData.use], "%")
                                color: leg.alarm ? card.warm : "white" }
                    }
                }
            }
        }

        // ---- the graph and what it shows
        Item {
            id: gr
            x: card.px(13); y: card.px(98); width: card.glassW - 2 * x; height: card.px(42)
            readonly property bool alarm: card.game ? card.isOff(["ft"]) : false
            readonly property string idleName: card.idle ? card.idle.key.toUpperCase() : ""
            Label { text: card.idle ? Tr.line(gr.idleName + " · " + Tr.t("last 10 seconds")) : Tr.t("Frame time"); color: Qt.rgba(1, 1, 1, 0.65)
                    font.family: Tr.lang === "fa" && card.idle ? Tokens.font : "Cascadia Mono"; font.pixelSize: card.px(10); height: card.px(13); verticalAlignment: Text.AlignVCenter }
            Label { anchors.right: parent.right; height: card.px(13); verticalAlignment: Text.AlignVCenter; font.pixelSize: card.px(10); font.weight: Font.DemiBold
                    text: card.idle ? card.whole(card.d[card.idle.key.charAt(0) + "_use"], "%") : card.num(card.d.ft) === null ? "\u2014" : card.num(card.d.ft).toFixed(1) + " ms"
                    color: gr.alarm ? card.warm : "white" }
            FrameGraph {
                visible: card.game && !!card.graph && card.graph.length > 1
                y: card.px(16); width: parent.width; height: card.px(26); still: card.still
                values: visible ? card.graph : []; gap: (card.model && card.model.graph_gap) || 0; atMs: (card.model && card.model.graph_ms) || 0
                mark: 16.7; fill: true; lineWidth: 1.3 * card.k; color: gr.alarm ? card.warm : "white"
            }
            SlidePlot {
                id: idlePlot
                visible: card.idle !== null
                y: card.px(16); width: parent.width; height: card.px(26); lineWidth: 1.3 * card.k
                readonly property var ln: visible && card.line ? card.line : ({})
                series: ln.series || []; points: ln.points || 60; extra: ln.extra || 0
                slotMs: ln.slot_ms || 1000; endMs: ln.end_ms || 0; delayMs: ln.delay_ms || 0
                ink: !card.idle ? "white" : card.idle.key === "gpu" ? card.parts[0].tint : card.idle.key === "ram" ? card.parts[2].tint : card.parts[1].tint
                moving: !card.still && ln.moving === true
            }
            FrameAnimation { running: idlePlot.visible && idlePlot.moving && card.visible; onTriggered: idlePlot.nowMs = Date.now() }
        }
    }

    FrameAnimation {                            // the rings move in the same pictures as the line
        id: glide
        property bool again: false              // a ring is still on its way
        onTriggered: Qt.callLater(function () { if (!glide.again) glide.stop(); glide.again = false })
    }
    component Ring: Item {
        id: rg
        property var part
        readonly property var v: card.num(card.d[part.use])
        readonly property bool alarm: card.isOff(part.off)
        readonly property real aim: v === null ? 0 : Math.max(0, Math.min(1, v / 100))
        property real shown: 0
        Component.onCompleted: shown = aim
        onAimChanged: if (card.still || Motion.still || Motion.reduced) shown = aim; else glide.start()
        Connections {
            target: glide
            function onTriggered() {
                if (rg.shown === rg.aim) return
                rg.shown = Math.abs(rg.aim - rg.shown) < 0.012 ? rg.aim : rg.shown + (rg.aim - rg.shown) * (1 - Math.exp(-Math.min(glide.frameTime, 0.1) * 10))
                if (rg.shown !== rg.aim) glide.again = true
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
                strokeColor: rg.shown > 0.004 ? (rg.alarm ? card.warm : rg.part.tint) : "transparent"
                strokeWidth: 6 * card.k; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathAngleArc { centerX: rg.width / 2; centerY: rg.width / 2; radiusX: rg.part.r * card.k; radiusY: radiusX; startAngle: -90; sweepAngle: 360 * rg.shown }
            }
        }
    }
}
