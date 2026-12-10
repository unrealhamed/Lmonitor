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
// Honest: a missing reading shows "--" and an empty ring; no animation between readings.
// English only (the overlay never shows Persian). Cheap: fixed items, a reading only changes texts
// and arc angles.
Item {
    id: card
    // Persian: inside the mirrored main window this turns itself back (as the bar does)
    property bool upright: false
    onUprightChanged: Tr.rev++
    function checkUpright() { card.upright = Tr.rtl && card.parent !== null && Tr.mirrored(card.parent) }
    transform: Scale { origin.x: card.width / 2; xScale: card.upright ? -1 : 1 }
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { card.checkUpright() }) } }
    Component.onCompleted: Qt.callLater(function () { card.checkUpright() })

    property var model: ({groups: [], graph: null, card: null})
    property var style: ({})                       // the settings: card_size (%), card_alpha (%)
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
        t = String(t === undefined || t === null ? "--" : t)
        var m = /^~?(-?[0-9.]+)(?:\/[0-9.]+)?\s*(.*)$/.exec(t)
        return m ? {n: m[1], u: m[2]} : {n: t, u: ""}
    }
    function num(t) { var v = parseFloat(split(t).n); return isNaN(v) ? null : v }
    function frac(v) { return v === null ? -1 : Math.max(0, Math.min(1, v / 100)) }
    // temperature: green when cool, yellow warm, orange hot, red very hot; load: green, red when high
    function tempColor(v) { return v === null ? cTertiary : v >= 85 ? cRed : v >= 65 ? cOrange : v >= 50 ? cYellow : cGreen }
    function useColor(v) { return v !== null && v >= 80 ? cRed : cGreen }
    function pct(t) { var v = num(t); return v === null ? "--" : Math.round(v) + "%" }
    function deg(t) { var v = num(t); return v === null ? "--" : Math.round(v) + "°" }
    function gb(t) { var v = num(t); return v === null ? "--" : split(t).n + (split(t).u.charAt(0) || "G") }

    component Label: Text {
        font.family: card.face
        font.features: {"tnum": text.indexOf("--") < 0 ? 1 : 0}   // fixed-width digits; "--" stays tight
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
            text: live ? card.split(card.d.fps).n : "–"      // no game: one quiet dash (big "--" looked like "- -")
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
            text: card.num(card.d.ft) !== null ? card.split(card.d.ft).n + " ms" : "-- ms"
            color: card.cTertiary; font.pixelSize: card.px(10)
        }
        FrameGraph {                                // the frame-time line (only from real frames)
            readonly property int x0: Math.max(card.px(104), fpsLab.x + card.px(46))
            visible: !!card.graph && card.graph.length > 1 && card.cardW - card.px(14) - x0 > card.px(24)
            x: x0; y: card.px(13); width: card.cardW - card.px(14) - x0; height: card.px(22)
            values: card.graph || []
            gap: (card.model && card.model.graph_gap) || 0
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

    // ---- 1.31.5: the frame-time line on a fixed time scale (the newest FrameGraph.secs seconds).
    // Every frame sits where it really was in time, so the line does not stretch with the FPS; a
    // new picture is drawn once per reading (5 times a second in a game) and between readings it
    // slides left at the real speed of time (a GPU move, ~30 times a second, only while sliding),
    // so it scrolls evenly instead of jumping. The right edge is the reading's own delay plus
    // `lead` behind real time. The height scale snaps to fixed steps, so it does not jump either.
    component FrameGraph: Item {
        id: fg
        property var values: []                    // frame times (ms), oldest first
        property real gap: 0                       // s from the newest frame to the reading
        property real secs: 2.0                    // = OverlayModel.CARD_GRAPH_SECS
        property real lead: 0.25                   // s drawn past the right edge, slid in until the next reading
        property color color: "white"
        property real lineWidth: 1.2
        readonly property real pps: width > 0 ? width / secs : 1      // px per second
        clip: true
        readonly property var steps: [10, 16.7, 25, 33.3, 50, 75, 100, 150, 250, 500, 1000]
        property real topMs: 25                    // ms at the top
        function pickTop() {
            var v = (values || []).slice().sort(function (a, b) { return a - b })
            if (!v.length) return
            var want = Math.max(4, v[Math.floor(v.length / 2)] * 2.2)
            for (var i = 0; i < steps.length; ++i)
                if (steps[i] >= want) { topMs = steps[i]; return }
            topMs = steps[steps.length - 1]
        }
        onValuesChanged: { pickTop(); cv.requestPaint() }
        onTopMsChanged: cv.requestPaint()
        onWidthChanged: cv.requestPaint()
        onHeightChanged: cv.requestPaint()
        onGapChanged: cv.requestPaint()
        property real t0: 0                        // when the picture on screen was drawn
        property real slid: 0                      // px it has moved since
        readonly property real slideMax: lead * pps
        Timer {
            interval: 33; repeat: true
            running: fg.visible && fg.t0 > 0 && fg.slid < fg.slideMax
            onTriggered: fg.slid = Math.min(fg.slideMax, (Date.now() - fg.t0) / 1000 * fg.pps)
        }
        Canvas {
            id: cv
            x: -fg.slid
            width: fg.width + Math.ceil(fg.slideMax); height: fg.height
            renderStrategy: Canvas.Threaded
            renderTarget: Canvas.FramebufferObject
            onPainted: { fg.t0 = Date.now(); fg.slid = 0 }
            onPaint: {
                var c = getContext("2d")
                c.reset()
                var v = fg.values || [], n = v.length
                if (n < 2 || width <= 0 || height <= 0) return
                var H = height, top = fg.topMs, pxMs = fg.pps / 1000
                var x = width - fg.gap * fg.pps     // where the newest frame ended
                c.beginPath()
                for (var i = n - 1; i >= 0; --i) {
                    var y = H - 1 - Math.min(Math.max(v[i], 0), top) / top * (H - 2)
                    if (i === n - 1) c.moveTo(x, y); else c.lineTo(x, y)
                    x -= v[i] * pxMs
                    if (x < -2) break
                }
                c.strokeStyle = fg.color; c.lineWidth = fg.lineWidth; c.lineJoin = "round"
                c.stroke()
            }
        }
    }

    // ---- a small ring and its value next to it
    component Reading: Item {
        id: rd
        property string text: "--"
        property real frac: -1
        // 1.31.5: the arc moves smoothly to a new reading (the number next to it is the measured one)
        property real shown: Math.max(0, frac)
        Behavior on shown { enabled: !Motion.reduced; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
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
