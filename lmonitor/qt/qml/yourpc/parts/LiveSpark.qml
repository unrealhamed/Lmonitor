import QtQuick
import Lmonitor

// A small live chart of one reading (the last ~60 s): a line with a soft fill that fades
// downward. A new reading comes once a second and in between it slides smoothly on the
// page's own clock (no second clock). Time runs left to right in Persian too.
Item {
    id: sp
    property var values: []
    property color color: Tokens.accent
    property real maxValue: 100              // 0 = scale to the highest value shown
    property real minValue: 0                // with maxValue 0: the bottom follows the lowest value
    property int slots: 60
    property real lineWidth: 1.6
    property real fillTop: 0.32              // fill opacity at the line
    property int interval: backend.interval || 1000
    readonly property real step: width / (slots - 1)
    clip: true

    property real t0: 0
    readonly property real progress: { Motion.t; return t0 <= 0 || Motion.reduced ? 0 : Math.max(0, Math.min(1, (Date.now() - t0) / interval)) }
    onValuesChanged: cv.requestPaint()
    onColorChanged: cv.requestPaint()
    onWidthChanged: cv.requestPaint()
    onHeightChanged: cv.requestPaint()

    Item {
        id: upright
        anchors.fill: parent
        transform: Scale { origin.x: upright.width / 2; xScale: Tr.rtl ? -1 : 1 }
        Canvas {
            id: cv
            x: -sp.step * sp.progress
            width: sp.width + sp.step; height: sp.height
            renderStrategy: Canvas.Threaded
            renderTarget: Canvas.FramebufferObject
            onPainted: sp.t0 = Date.now()
            onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var H = height, st = sp.step, n = sp.slots + 1, arr = sp.values || []
                var lo = 0, hi = sp.maxValue
                if (hi <= 0) {                              // scale to what is shown
                    lo = Infinity; hi = -Infinity
                    for (var a = 0; a < arr.length; ++a) if (arr[a] !== null && arr[a] !== undefined) {
                        lo = Math.min(lo, arr[a]); hi = Math.max(hi, arr[a]) }
                    if (!isFinite(lo)) return
                    var pad = Math.max(2, (hi - lo) * 0.25); lo -= pad; hi += pad
                }
                var pts = []
                for (var j = 0; j < n; ++j) {
                    var src = arr.length - n + j
                    var v = src >= 0 ? arr[src] : null
                    pts.push(v === null || v === undefined ? null
                             : [j * st, H - 1.5 - (H - 3) * Math.max(0, Math.min(1, (v - lo) / (hi - lo)))])
                }
                var c = sp.color
                var g = ctx.createLinearGradient(0, 0, 0, H)
                g.addColorStop(0, Qt.rgba(c.r, c.g, c.b, sp.fillTop))
                g.addColorStop(1, Qt.rgba(c.r, c.g, c.b, 0))
                ctx.fillStyle = g
                var open = false, first = null, lastP = null
                ctx.beginPath()
                for (var k = 0; k < pts.length; ++k) {
                    var p = pts[k]
                    if (!p) { if (open) { ctx.lineTo(lastP[0], H); ctx.lineTo(first[0], H); ctx.closePath(); open = false } continue }
                    if (!open) { ctx.moveTo(p[0], p[1]); first = p; open = true } else ctx.lineTo(p[0], p[1])
                    lastP = p
                }
                if (open) { ctx.lineTo(lastP[0], H); ctx.lineTo(first[0], H); ctx.closePath() }
                ctx.fill()
                ctx.strokeStyle = c; ctx.lineWidth = sp.lineWidth; ctx.lineJoin = "round"; ctx.lineCap = "round"
                ctx.beginPath(); open = false
                for (var q = 0; q < pts.length; ++q) {
                    var pp = pts[q]
                    if (!pp) { open = false; continue }
                    if (!open) { ctx.moveTo(pp[0], pp[1]); open = true } else ctx.lineTo(pp[0], pp[1])
                }
                ctx.stroke()
            }
        }
    }
}
