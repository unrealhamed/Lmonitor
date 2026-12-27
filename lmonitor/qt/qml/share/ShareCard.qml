import QtQuick
import Lmonitor

// The share card of one game session (1.41.0): drawn at its real size (1080 x 1920 "story" or
// 1600 x 900 "wide") and saved as a PNG by components/ShareDialog.qml (grabToImage). Only measured
// numbers (backend.share_card); a missing one shows "—". Its own language (fa) and look (light),
// independent of the window's. Plain QtQuick Text: this item is never drawn mirrored.
Item {
    id: card
    property var d: ({})
    property bool wide: false
    property bool light: false
    property bool fa: false
    width: wide ? 1600 : 1080
    height: wide ? 900 : 1920
    LayoutMirroring.enabled: fa; LayoutMirroring.childrenInherit: true
    readonly property real u: wide ? height / 900 : width / 1080
    readonly property color ink: light ? "#141821" : "#F3F6FB"
    readonly property color soft: light ? "#4A5263" : "#A9B2C4"
    readonly property color faint: light ? "#7D8698" : "#6E7891"
    readonly property color panel: light ? Qt.rgba(1, 1, 1, 0.75) : Qt.rgba(1, 1, 1, 0.06)
    readonly property color edge: light ? Qt.rgba(0, 0, 0, 0.08) : Qt.rgba(1, 1, 1, 0.10)
    readonly property color accent: Tokens.accent
    readonly property string fnt: Tokens.font
    readonly property string disp: Tokens.fontDisplay
    function tr(s) { return fa ? Tr.tRaw(s) : s }
    function num(v) { return v === null || v === undefined ? "—" : String(v) }
    function temp(v) { return v === null || v === undefined ? "—" : v + "°C" }
    function painted() { spark.requestPaint() }
    onDChanged: spark.requestPaint()
    onLightChanged: spark.requestPaint()
    onWideChanged: spark.requestPaint()

    Rectangle {                                   // the background
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: card.light ? "#F7F9FD" : "#0E1320" }
            GradientStop { position: 1; color: card.light ? "#E4EAF4" : "#1A2236" }
        }
    }
    Rectangle {                                   // a soft glow of the accent
        width: card.width * 0.9; height: width; radius: width / 2
        x: card.width * 0.45; y: -width * 0.55
        color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, card.light ? 0.10 : 0.16)
    }

    // ---- the parts, placed differently for story and wide
    Item {
        id: head
        x: 72 * card.u; y: 64 * card.u; width: card.width - 144 * card.u; height: 64 * card.u
        Image { id: logo; anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                width: 52 * card.u; height: width; source: "../Lmonitor/logo.png"; sourceSize.width: 128; sourceSize.height: 128; smooth: true }
        Text { anchors.left: logo.right; anchors.leftMargin: 16 * card.u; anchors.verticalCenter: parent.verticalCenter
               text: "Lmonitor"; color: card.ink; font.family: card.disp; font.pixelSize: 32 * card.u; font.weight: Font.Bold }
        Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
               text: (card.fa ? card.d.when_fa : card.d.when) || ""; color: card.soft; font.family: card.fnt; font.pixelSize: 26 * card.u }
    }

    Column {
        id: main
        x: 72 * card.u; y: head.y + head.height + (card.wide ? 40 : 90) * card.u
        width: card.wide ? card.width * 0.56 - 72 * card.u : card.width - 144 * card.u
        spacing: (card.wide ? 26 : 44) * card.u
        Column {
            width: parent.width; spacing: 8 * card.u
            Text { width: parent.width; horizontalAlignment: Text.AlignLeft
                   text: card.tr(card.d.bench ? "FPS measurement" : "Game session"); color: card.accent
                   font.family: card.fnt; font.pixelSize: 26 * card.u; font.weight: Font.Bold; font.capitalization: card.fa ? Font.MixedCase : Font.AllUppercase }
            Text { width: parent.width; horizontalAlignment: Text.AlignLeft; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap
                   text: card.d.game || ""; color: card.ink; font.family: card.disp; font.pixelSize: (card.wide ? 60 : 78) * card.u; font.weight: Font.Bold }
            Text { visible: !!card.d.line; width: parent.width; horizontalAlignment: Text.AlignLeft; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight      // was it smooth, in one sentence
                   text: (card.fa ? card.d.line_fa : card.d.line) || ""; color: card.soft; font.family: card.fnt; font.pixelSize: (card.wide ? 26 : 32) * card.u }
        }
        Row {                                     // the three frame rates
            width: parent.width; spacing: 18 * card.u
            Repeater {
                model: [{k: "avg", t: "Average FPS", big: true}, {k: "low1", t: "1% Low"}, {k: "low01", t: "0.1% Low"}]
                Rectangle {
                    width: (main.width - 36 * card.u) / 3; height: (card.wide ? 150 : 190) * card.u; radius: 26 * card.u
                    color: card.panel; border.width: 1; border.color: card.edge
                    Column {
                        anchors.left: parent.left; anchors.leftMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter; spacing: 4 * card.u
                        Text { anchors.left: parent.left; text: card.num(card.d[modelData.k]); color: modelData.big ? card.accent : card.ink
                               font.family: card.disp; font.pixelSize: (card.wide ? 64 : 84) * card.u; font.weight: Font.Bold }
                        Text { anchors.left: parent.left; text: card.tr(modelData.t); color: card.soft; font.family: card.fnt; font.pixelSize: 24 * card.u }
                    }
                }
            }
        }
        Rectangle {                               // the frame time of the whole game
            // 1.41.1: taller in the story card - the frame time is the picture's story, and the card had ~400 px empty
            width: parent.width; height: (card.wide ? 230 : card.d.line ? 500 : 590) * card.u; radius: 26 * card.u
            color: card.panel; border.width: 1; border.color: card.edge
            Text { y: 20 * card.u; anchors.left: parent.left; anchors.leftMargin: 24 * card.u
                   text: card.tr("Frame time"); color: card.soft; font.family: card.fnt; font.pixelSize: 24 * card.u; font.weight: Font.DemiBold }
            Text { y: 20 * card.u; anchors.right: parent.right; anchors.rightMargin: 24 * card.u
                   text: card.d.ft_max > spark.hi * 1.001 ? card.tr("up to") + " \u2066" + Math.round(card.d.ft_max) + " ms\u2069" : card.tr("lower and flatter is smoother"); color: card.faint; font.family: card.fnt; font.pixelSize: 21 * card.u }
            Canvas {
                id: spark
                x: 24 * card.u; y: 64 * card.u; width: Math.max(0, parent.width - 48 * card.u); height: Math.max(0, parent.height - 88 * card.u)
                renderTarget: Canvas.Image
                readonly property real most: Math.max(card.d.ft_max || 0, card.d.ft_top || 0)
                // the top: 99.5 % of the seconds fit (ft_top), and the typical frame stays in the lower two thirds
                readonly property real hi: Math.max(5, Math.ceil(Math.max(card.d.ft_top || 0, (card.d.ft_typ || 0) * 1.5) / 5) * 5)
                readonly property real head: 30 * card.u
                onPaint: {
                    var c = getContext("2d"), v = card.d.ft || [], n = v.length
                    c.reset()
                    var ok = v.filter(function (x) { return x !== null && x !== undefined })
                    if (n < 2 || ok.length < 2) return
                    // from 0, like the Sessions page: a hitch of a few ms looks as small as it is
                    var most = Math.max.apply(null, ok), top = card.d.ft_top || most, typ = card.d.ft_typ || 0, hi = spark.hi
                    var cut = most > hi * 1.001
                    function px(i) { return i / (n - 1) * width }                     // time runs left to right in Persian too
                    function py(x) { return height - 4 - Math.min(x, hi) / hi * (height - 4 - spark.head) }
                    c.strokeStyle = card.edge; c.lineWidth = 2 * card.u
                    c.beginPath(); c.moveTo(0, py(0)); c.lineTo(width, py(0)); c.moveTo(0, py(hi)); c.lineTo(width, py(hi)); c.stroke()
                    if (typ > 0) {                                                     // the typical frame, dashed
                        c.strokeStyle = Tokens.green; c.lineWidth = 3 * card.u; c.beginPath()
                        for (var q = 0; q < width; q += 22 * card.u) { c.moveTo(q, py(typ)); c.lineTo(Math.min(width, q + 12 * card.u), py(typ)) }
                        c.stroke()
                    }
                    c.lineWidth = 4 * card.u; c.lineJoin = "round"; c.strokeStyle = card.accent
                    c.beginPath()
                    var on = false
                    for (var i = 0; i < n; ++i) {
                        if (v[i] === null || v[i] === undefined) { on = false; continue }
                        if (!on) c.moveTo(px(i), py(v[i])); else c.lineTo(px(i), py(v[i]))
                        on = true
                    }
                    c.stroke()
                    if (!cut) return
                    // the spikes over the top: a small mark each
                    c.fillStyle = Tokens.orange
                    for (i = 0; i < n; ++i) if (v[i] > hi * 1.001) {
                        var x = Math.max(8 * card.u, Math.min(width - 8 * card.u, px(i))), r = 8 * card.u
                        c.beginPath(); c.moveTo(x - r, 4 + r * 1.5); c.lineTo(x + r, 4 + r * 1.5); c.lineTo(x, 4); c.closePath(); c.fill()
                    }
                }
            }
            Repeater {                            // its scale: 0, the typical frame, the top
                model: card.d.ft && card.d.ft.length > 1 ? [[0, "0"], [spark.hi, spark.hi + " ms"]].concat(card.d.ft_typ ? [[card.d.ft_typ, card.tr("Usual frame") + " \u2066" + Number(card.d.ft_typ).toFixed(1) + " ms\u2069"]] : []) : []
                Text { x: spark.x + 4 * card.u; text: modelData[1]; color: index === 2 ? Tokens.green : card.faint; font.family: card.fnt; font.pixelSize: 20 * card.u
                       y: spark.y + spark.height - 4 - modelData[0] / spark.hi * (spark.height - 4 - spark.head) + (index === 2 ? 6 * card.u : -height - 2 * card.u) }
            }
            Text { visible: !(card.d.ft && card.d.ft.length > 1); anchors.centerIn: spark
                   text: card.tr("Not measured"); color: card.faint; font.family: card.fnt; font.pixelSize: 26 * card.u }
        }
    }

    Column {
        id: side
        x: card.wide ? card.width * 0.56 + 24 * card.u : 72 * card.u
        y: card.wide ? main.y : main.y + main.height + 44 * card.u
        width: card.wide ? card.width * 0.44 - 96 * card.u : card.width - 144 * card.u
        spacing: 14 * card.u
        Repeater {
            model: [{t: "Processor", v: card.d.cpu, x: card.temp(card.d.c_max), show: !!card.d.cpu},
                    {t: "Graphics card", v: card.d.gpu, x: card.temp(card.d.g_max), show: !!card.d.gpu},
                    {t: "PC", v: card.d.pc, x: "", show: !!card.d.pc},
                    {t: "Played", v: card.tr(card.d.duration || ""), x: "", show: !!card.d.duration}]
            Rectangle {
                visible: modelData.show
                width: side.width; height: visible ? (card.wide ? 96 : 110) * card.u : 0; radius: 22 * card.u
                color: card.panel; border.width: 1; border.color: card.edge
                Column {
                    anchors.left: parent.left; anchors.leftMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 48 * card.u - hot.width; spacing: 4 * card.u
                    Text { width: parent.width; horizontalAlignment: Text.AlignLeft; text: card.tr(modelData.t); color: card.soft
                           font.family: card.fnt; font.pixelSize: 22 * card.u }
                    Text { width: parent.width; horizontalAlignment: Text.AlignLeft; elide: Text.ElideRight; text: modelData.v || ""
                           color: card.ink; font.family: card.fnt; font.pixelSize: (card.wide ? 28 : 32) * card.u; font.weight: Font.DemiBold }
                }
                Column {
                    id: hot
                    visible: modelData.x !== ""
                    anchors.right: parent.right; anchors.rightMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter
                    Text { anchors.right: parent.right; text: modelData.x; color: card.ink; font.family: card.disp
                           font.pixelSize: (card.wide ? 34 : 40) * card.u; font.weight: Font.Bold }
                    Text { anchors.right: parent.right; text: card.tr("hottest"); color: card.faint; font.family: card.fnt; font.pixelSize: 20 * card.u }
                }
            }
        }
        Text { visible: !!card.d.throttle; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
               text: card.d.throttle ? card.tr(card.d.throttle) : ""; color: card.soft
               font.family: card.fnt; font.pixelSize: 24 * card.u; topPadding: 6 * card.u }
    }

    Text {                                        // the footer: where Lmonitor is
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 48 * card.u
        text: (card.d.link || "") + "  ·  " + card.tr("free and open source")
        color: card.faint; font.family: card.fnt; font.pixelSize: 24 * card.u
    }
}
