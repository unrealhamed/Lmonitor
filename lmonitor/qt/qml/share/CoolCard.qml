import QtQuick
import Lmonitor

// The share card of one cooling test (1.41.1), in the style and the two sizes of ShareCard.qml (a game session):
// 1080 x 1920 or 1600 x 900, dark or light, its own language. Only measured numbers (backend.cooling_card); a
// missing one shows "—". Drawn and saved by components/ShareDialog.qml.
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
    readonly property bool gpuOnly: d.kind === "gpu"
    readonly property var cond: d.cond || ({})
    readonly property var line: d.line || ({})
    function known(v) { return v !== null && v !== undefined }
    function tr(s) { return fa ? Tr.tRaw(s) : s }
    function both(p) { return p ? p[fa ? 1 : 0] : "" }
    function num(v, unit) { return known(v) ? "\u200E" + Math.round(v) + unit + "\u200E" : "—" }
    function day(t) { var x = new Date((t || 0) * 1000); return x.getDate() + " " + (fa ? Tr._monFa : Tr._mon)[x.getMonth()] + " " + x.getFullYear() }
    function painted() { cv.requestPaint() }
    onDChanged: cv.requestPaint()
    onLightChanged: cv.requestPaint()
    onWideChanged: cv.requestPaint()

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: card.light ? "#F7F9FD" : "#0E1320" }
            GradientStop { position: 1; color: card.light ? "#E4EAF4" : "#1A2236" }
        }
    }
    Rectangle {
        width: card.width * 0.9; height: width; radius: width / 2
        x: card.width * 0.45; y: -width * 0.55
        color: Qt.rgba(card.accent.r, card.accent.g, card.accent.b, card.light ? 0.10 : 0.16)
    }
    Item {
        id: head
        x: 72 * card.u; y: 64 * card.u; width: card.width - 144 * card.u; height: 64 * card.u
        Image { id: logo; anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                width: 52 * card.u; height: width; source: "../Lmonitor/logo.png"; sourceSize.width: 128; sourceSize.height: 128; smooth: true }
        Text { anchors.left: logo.right; anchors.leftMargin: 16 * card.u; anchors.verticalCenter: parent.verticalCenter
               text: "Lmonitor"; color: card.ink; font.family: Tokens.fontDisplay; font.pixelSize: 32 * card.u; font.weight: Font.Bold }
        Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
               text: card.day(card.d.when); color: card.soft; font.family: Tokens.font; font.pixelSize: 26 * card.u }
    }
    Column {
        id: main
        x: 72 * card.u; y: head.y + head.height + (card.wide ? 36 : 90) * card.u
        width: card.wide ? card.width * 0.56 - 72 * card.u : card.width - 144 * card.u
        spacing: (card.wide ? 24 : 44) * card.u
        Column {
            width: parent.width; spacing: 8 * card.u
            Text { width: parent.width; horizontalAlignment: Text.AlignLeft; text: card.tr("Cooling test"); color: card.accent
                   font.family: Tokens.font; font.pixelSize: 26 * card.u; font.weight: Font.Bold; font.capitalization: card.fa ? Font.MixedCase : Font.AllUppercase }
            Text { width: parent.width; horizontalAlignment: Text.AlignLeft; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap
                   text: card.tr(card.d.title || ""); color: card.ink; font.family: Tokens.fontDisplay; font.pixelSize: (card.wide ? 42 : 56) * card.u; font.weight: Font.Bold }
        }
        Row {
            width: parent.width; spacing: 18 * card.u
            Repeater {
                model: [{t: "While busy", v: card.num(card.gpuOnly ? card.d.gpu_end : card.d.cpu_end, "°C"), big: true},
                        {t: "against the first test", v: card.d.rel && card.d.rel.vs ? card.both(card.d.rel.vs.short) : "—", tone: card.d.rel && card.d.rel.vs ? card.d.rel.vs.tone : ""},
                        {t: "Cooled down in 2 min", v: card.d.recovery ? card.num(card.d.recovery.pct, "%") : "—"}]
                Rectangle {
                    width: (main.width - 36 * card.u) / 3; height: (card.wide ? 150 : 190) * card.u; radius: 26 * card.u
                    color: card.panel; border.width: 1; border.color: card.edge
                    Column {
                        anchors.left: parent.left; anchors.leftMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter; spacing: 4 * card.u
                        Text { anchors.left: parent.left; text: modelData.v; color: modelData.big ? card.accent : modelData.tone === "good" ? Tokens.good : modelData.tone === "warn" ? Tokens.warn : card.ink
                               width: (main.width - 36 * card.u) / 3 - 48 * card.u; horizontalAlignment: Text.AlignLeft; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 20 * card.u
                               height: (card.wide ? 72 : 96) * card.u; verticalAlignment: Text.AlignVCenter; font.family: Tokens.fontDisplay; font.pixelSize: (card.wide ? 54 : 72) * card.u; font.weight: Font.Bold }
                        Text { anchors.left: parent.left; text: card.tr(modelData.t); color: card.soft; font.family: Tokens.font; font.pixelSize: 24 * card.u }
                    }
                }
            }
        }
        Rectangle {                               // the temperature over the test; time runs left to right in Persian too
            width: parent.width; height: (card.wide ? 230 : 500) * card.u; radius: 26 * card.u
            color: card.panel; border.width: 1; border.color: card.edge
            Text { y: 20 * card.u; anchors.left: parent.left; anchors.leftMargin: 24 * card.u
                   text: card.tr("Temperature"); color: card.soft; font.family: Tokens.font; font.pixelSize: 24 * card.u; font.weight: Font.DemiBold }
            Text { y: 20 * card.u; anchors.right: parent.right; anchors.rightMargin: 24 * card.u; text: card.tr("work, then 2 minutes of rest"); color: card.faint
                   font.family: Tokens.font; font.pixelSize: 21 * card.u }
            Canvas {
                id: cv
                x: 24 * card.u; y: 64 * card.u; width: parent.width - 48 * card.u; height: parent.height - 88 * card.u
                renderTarget: Canvas.Image
                onPaint: {
                    var c = getContext("2d"); c.reset()
                    var two = [[card.line.c || [], Tokens.cpu], [card.line.g || [], Tokens.gpu]], lo = 20, hi = 100
                    if (card.line.span > 0) {     // the rest, shaded
                        var x0 = card.line.load / card.line.span * width
                        c.fillStyle = Qt.rgba(card.accent.r, card.accent.g, card.accent.b, 0.10); c.fillRect(x0, 0, width - x0, height)
                    }
                    two.forEach(function (s) {
                        var v = s[0], n = v.length, on = false
                        if (n < 2) return
                        c.lineWidth = 4 * card.u; c.lineJoin = "round"; c.strokeStyle = s[1]; c.beginPath()
                        for (var i = 0; i < n; ++i) {
                            if (!card.known(v[i])) { on = false; continue }
                            var y = height - 6 - (Math.max(lo, Math.min(hi, v[i])) - lo) / (hi - lo) * (height - 12)
                            if (on) c.lineTo(i / (n - 1) * width, y); else c.moveTo(i / (n - 1) * width, y)
                            on = true
                        }
                        c.stroke()
                    })
                }
            }
        }
    }
    Column {
        id: side
        x: card.wide ? card.width * 0.56 + 24 * card.u : 72 * card.u
        y: card.wide ? main.y : main.y + main.height + 44 * card.u
        width: card.wide ? card.width * 0.44 - 96 * card.u : card.width - 144 * card.u
        spacing: 14 * card.u
        Repeater {
            model: [{t: "Processor", v: card.d.cpu, x: card.num(card.d.cpu_max, "°C"), show: !card.gpuOnly && !!card.d.cpu},
                    {t: "Graphics card", v: card.d.gpu, x: card.num(card.d.gpu_max, "°C"), show: (card.gpuOnly || card.d.kind === "both") && !!card.d.gpu},
                    {t: "PC", v: card.d.pc, x: "", show: !!card.d.pc},
                    {t: "Power mode", v: card.tr(card.cond.plan || ""), x: "", show: !!card.cond.plan},
                    {t: "Tags", v: (card.d.tags || []).map(card.tr).join(" · "), x: "", show: (card.d.tags || []).length > 0}]
            Rectangle {
                visible: modelData.show
                width: side.width; height: visible ? (card.wide ? 96 : 110) * card.u : 0; radius: 22 * card.u
                color: card.panel; border.width: 1; border.color: card.edge
                Column {
                    anchors.left: parent.left; anchors.leftMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 48 * card.u - hot.width; spacing: 4 * card.u
                    Text { width: parent.width; horizontalAlignment: Text.AlignLeft; text: card.tr(modelData.t); color: card.soft; font.family: Tokens.font; font.pixelSize: 22 * card.u }
                    Text { width: parent.width; horizontalAlignment: Text.AlignLeft; elide: Text.ElideRight; text: modelData.v || ""; color: card.ink
                           font.family: Tokens.font; font.pixelSize: (card.wide ? 28 : 32) * card.u; font.weight: Font.DemiBold }
                }
                Column {
                    id: hot
                    visible: modelData.x !== ""
                    anchors.right: parent.right; anchors.rightMargin: 24 * card.u; anchors.verticalCenter: parent.verticalCenter
                    Text { anchors.right: parent.right; text: modelData.x; color: card.ink; font.family: Tokens.fontDisplay; font.pixelSize: (card.wide ? 34 : 40) * card.u; font.weight: Font.Bold }
                    Text { anchors.right: parent.right; text: card.tr("hottest"); color: card.faint; font.family: Tokens.font; font.pixelSize: 20 * card.u }
                }
            }
        }
        Text { visible: (card.d.limit_texts || []).length > 0; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; maximumLineCount: 3; elide: Text.ElideRight
               text: card.both((card.d.limit_texts || [])[0]); color: card.soft; font.family: Tokens.font; font.pixelSize: 24 * card.u; topPadding: 6 * card.u }
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 48 * card.u
        text: (card.d.link || "") + "  ·  " + card.tr("free and open source")
        color: card.faint; font.family: Tokens.font; font.pixelSize: 24 * card.u
    }
}
