import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml: upright text inside the mirrored (Persian) window

// The "Card" design of the overlay (Overlay > Design). 1.31.4: design "B - Widget" (picked by the
// user from three mockups): a small dark see-through widget -
//   120  FPS           ~~~^~~~~^~     the FPS number, frame time, the frame-time line
//        8.3 ms
//   (o) 88%    (o) 69%    (o) 4.3G   CPU / GPU load and RAM used, each with a small ring
//   CPU 67°    GPU 63°    RAM        and the CPU / GPU temperature next to the name
// Look: one quiet material (dark, see-through, a hairline light edge and a dark outer edge),
// calm system colors, grey names, white numbers with fixed-width digits (they do not
// jump while they change), an 8 px grid. 176 x 104 px at 100%; Overlay > Card look sets the size
// (card_size %) and the background (card_alpha %).
// Data: backend.overlay.card (OverlayModel.CARD_KEYS, read whatever the bar shows) + .graph.
// Honest: a missing reading shows "—" and an empty ring; no animation between readings.
// English only (the overlay never shows Persian). Cheap: fixed items, a reading only changes texts
// and arc angles.
Item {
    id: card
    // Persian: inside the mirrored main window this turns itself back (as the bar does)
    property bool upright: false
    onUprightChanged: Tr.rev++
    function checkUpright() { card.upright = Tr.rtl && card.parent !== null && Tr.mirrored(card.parent) }
    transform: Scale { origin.x: card.width / 2; xScale: card.upright ? -1 : 1 }
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { if (typeof card.checkUpright === "function") card.checkUpright() }) } }
    Component.onCompleted: Qt.callLater(function () { if (typeof card.checkUpright === "function") card.checkUpright() })   // the object may be gone by then

    property var model: ({groups: [], graph: null, card: null})
    property var style: ({})                       // the settings: card_size (%), card_alpha (%)
    property bool still: false                     // a fixed picture (the Overlay page): no timer, nothing moves
    property string edge: ""                       // as OverlayBar: the screen edge it touches
    readonly property var d: (model && model.card) ? model.card : ({})
    readonly property var graph: model ? model.graph : null

    // ---- size and background (Overlay > Card look)
    readonly property real k: Math.max(0.8, Math.min(1.6, ((style && style.card_size) || 100) / 100))
    readonly property real a: Math.max(0, Math.min(1, (style && style.card_alpha !== undefined ? style.card_alpha : 70) / 100))
    function px(v) { return Math.round(v * k) }
    readonly property int cardW: px(176)
    readonly property int cardH: px(104)

    // ---- the look
    readonly property string face: "Segoe UI Variable"     // the Windows 11 system font
    readonly property color cLabel: Qt.rgba(1, 1, 1, 0.92)
    readonly property color cSecondary: Qt.rgba(235 / 255, 235 / 255, 245 / 255, 0.60)
    readonly property color cTertiary: Qt.rgba(235 / 255, 235 / 255, 245 / 255, 0.36)
    readonly property color cGreen: "#30D158"
    readonly property color cYellow: "#FFD60A"
    readonly property color cOrange: "#FF9F0A"
    readonly property color cRed: "#FF453A"
    // a see-through card: a soft outline keeps the numbers readable over a bright game
    readonly property int tStyle: a < 0.4 ? Text.Outline : Text.Normal
    readonly property color tStyleColor: Qt.rgba(0, 0, 0, 0.55)
    readonly property real edgeK: Math.min(1, a / 0.7)          // the edges fade with the background

    implicitWidth: cardW
    implicitHeight: cardH
    readonly property real cx: edge === "right" ? width - implicitWidth
                             : edge === "center" ? Math.round((width - implicitWidth) / 2) : 0

    // "67°C" -> {n: "67", u: "°C"};  "88%" -> {n: "88", u: "%"};  "4.3/16GB" -> {n: "4.3", u: "GB"}
    function split(t) {
        t = String(t === undefined || t === null ? "\u2014" : t)
        var m = /^~?(-?[0-9.]+)(?:\/[0-9.]+)?\s*(.*)$/.exec(t)
        return m ? {n: m[1], u: m[2]} : {n: t, u: ""}
    }
    function num(t) { var v = parseFloat(split(t).n); return isNaN(v) ? null : v }
    function frac(v) { return v === null ? -1 : Math.max(0, Math.min(1, v / 100)) }
    // temperature: green when cool, yellow warm, orange hot, red very hot; load: green, red when high
    function tempColor(v) { return v === null ? cTertiary : v >= 85 ? cRed : v >= 65 ? cOrange : v >= 50 ? cYellow : cGreen }
    function useColor(v) { return v !== null && v >= 80 ? cRed : cGreen }
    function pct(t) { var v = num(t); return v === null ? "\u2014" : Math.round(v) + "%" }
    function deg(t) { var v = num(t); return v === null ? "\u2014" : Math.round(v) + "°" }
    function gb(t) { var v = num(t); return v === null ? "\u2014" : split(t).n + (split(t).u.charAt(0) || "G") }

    component Label: Text {
        font.family: card.face
        font.features: {"tnum": 1}   // fixed-width digits
        style: card.tStyle; styleColor: card.tStyleColor
    }

    Item {                                          // the panel
        x: card.cx; width: card.cardW; height: card.cardH
        readonly property real r: card.px(16)
        Rectangle {                                 // the dark outer edge
            anchors.fill: parent; anchors.margins: -1; radius: parent.r + 1; color: "transparent"
            border.width: card.a > 0.05 ? 1 : 0; border.color: Qt.rgba(0, 0, 0, 0.45 * card.edgeK)
        }
        Rectangle {                                 // the material + the hairline light edge
            objectName: "cardBg"
            anchors.fill: parent; radius: parent.r
            color: Qt.rgba(28 / 255, 28 / 255, 30 / 255, Math.min(1, 1.06 * card.a))
            border.width: card.a > 0.05 ? 1 : 0; border.color: Qt.rgba(1, 1, 1, 0.13 * card.edgeK)
        }

        // ---- FPS
        Label {
            id: fpsNum
            readonly property bool live: card.num(card.d.fps) !== null
            x: card.px(14); y: card.px(8)
            text: live ? card.split(card.d.fps).n : "\u2014"      // no game: one quiet dash
            color: live ? card.cLabel : card.cSecondary
            font.pixelSize: card.px(26); font.weight: Font.DemiBold
        }
        Label {
            id: fpsLab
            x: fpsNum.x + fpsNum.implicitWidth + card.px(6); y: card.px(13)
            text: "FPS"; color: card.cSecondary; font.pixelSize: card.px(11); font.weight: Font.DemiBold
        }
        Label {
            x: fpsLab.x; y: card.px(26)
            text: card.num(card.d.ft) !== null ? card.split(card.d.ft).n + " ms" : ""
            color: card.cTertiary; font.pixelSize: card.px(10)
        }
        FrameGraph {                                // the frame-time line (only from real frames)
            readonly property int x0: Math.max(card.px(104), fpsLab.x + card.px(46))
            visible: !!card.graph && card.graph.length > 1 && card.cardW - card.px(14) - x0 > card.px(24)
            x: x0; y: card.px(13); width: card.cardW - card.px(14) - x0; height: card.px(22)
            values: card.graph || []; still: card.still
            gap: (card.model && card.model.graph_gap) || 0; atMs: (card.model && card.model.graph_ms) || 0
            lineWidth: Math.max(1, 1.2 * card.k)
            color: Qt.rgba(1, 1, 1, 0.75)
        }

        // ---- CPU / GPU / RAM: (ring) value, and the name (+ temperature) under it
        Repeater {
            model: [["CPU", "c_use", "c_temp"], ["GPU", "g_use", "g_temp"], ["RAM", "r_use", ""]]
            Item {
                readonly property var row: modelData
                readonly property bool ram: row[0] === "RAM"
                x: card.px(14 + index * 52); y: card.px(52)
                width: card.px(52); height: card.px(40)
                Reading {
                    y: 0
                    text: ram ? card.gb(card.d.r_amt) : card.pct(card.d[row[1]])
                    frac: card.frac(card.num(card.d[row[1]]))
                    tone: card.useColor(card.num(card.d[row[1]]))
                    missing: card.num(ram ? card.d.r_amt : card.d[row[1]]) === null
                }
                Row {
                    y: card.px(21); spacing: card.px(4)
                    Label { text: row[0]; color: card.cSecondary; font.pixelSize: card.px(10); font.weight: Font.DemiBold }
                    Label { visible: !ram; text: card.deg(card.d[row[2]])
                            color: card.tempColor(card.num(card.d[row[2]]))
                            font.pixelSize: card.px(10); font.weight: Font.DemiBold }
                }
            }
        }
    }

    // ---- a small ring and its value next to it
    Timer {
        id: glide
        property bool again: false              // a ring is still on its way
        interval: 33; repeat: true
        onTriggered: Qt.callLater(function () { if (!glide.again) glide.stop(); glide.again = false })
    }

    component Reading: Item {
        id: rd
        property string text: "\u2014"
        property real frac: -1
        // 1.31.5: the arc moves smoothly to a new reading (the number next to it is the measured one)
        // 1.42.0: in 30 steps a second, all rings together: an animation drew the overlay with every frame of the screen,
        // 144 times a second over a game, for a ring of 14 px
        readonly property real aim: Math.max(0, frac)
        property real shown: 0
        Component.onCompleted: shown = aim
        onAimChanged: if (card.still || Motion.still || Motion.reduced) shown = aim; else glide.start()
        Connections {
            target: glide
            function onTriggered() {
                if (rd.shown === rd.aim) return
                rd.shown = Math.abs(rd.aim - rd.shown) < 0.012 ? rd.aim : rd.shown + (rd.aim - rd.shown) * 0.28
                if (rd.shown !== rd.aim) glide.again = true
            }
        }
        property color tone: "white"
        property bool missing: false
        readonly property int dd: card.px(14)
        readonly property real sw: 2.5 * card.k
        width: dd + card.px(5) + val.implicitWidth; height: Math.max(dd, val.implicitHeight)
        Shape {
            anchors.verticalCenter: parent.verticalCenter
            width: rd.dd; height: rd.dd
            preferredRendererType: Shape.CurveRenderer
            ShapePath {                              // the track
                strokeColor: Qt.rgba(1, 1, 1, 0.14); strokeWidth: rd.sw; fillColor: "transparent"
                PathAngleArc { centerX: rd.dd / 2; centerY: rd.dd / 2
                               radiusX: (rd.dd - rd.sw) / 2; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
            }
            ShapePath {                              // the reading
                strokeColor: rd.frac > 0.004 && !rd.missing ? rd.tone : "transparent"
                strokeWidth: rd.sw; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathAngleArc { centerX: rd.dd / 2; centerY: rd.dd / 2
                               radiusX: (rd.dd - rd.sw) / 2; radiusY: radiusX
                               startAngle: -90; sweepAngle: 360 * rd.shown }
            }
        }
        Label {
            id: val
            x: rd.dd + card.px(5); anchors.verticalCenter: parent.verticalCenter
            text: rd.text; color: rd.missing ? card.cSecondary : card.cLabel
            font.pixelSize: card.px(13); font.weight: Font.Medium
        }
    }
}
