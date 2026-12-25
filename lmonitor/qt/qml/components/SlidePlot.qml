import QtQuick
import Lmonitor

// A line that slides (1.43.0): the graph overlay's capsules and the dashboard while no game is open. A new reading is painted
// outside the plot, on the right, and slides in at the real speed of time; where the line stands depends on the clock alone,
// so the next picture takes over without a jump. Whoever uses it gives the clock (nowMs): one for all the lines of an overlay.
Item {
    id: plot
    clip: true
    property var series: []
    property var lines: null                 // several lines in one plot (fans): [{series, color}]
    property real max: 100
    property color ink: "white"
    property bool plain: false               // every line in "ink" (something is off)
    property real lineWidth: 1.5
    property int points: 60
    property int extra: 0                    // slots that wait outside the plot
    property real slotMs: 1000
    property real endMs: 0
    property real delayMs: 0
    property real nowMs: 0
    property bool moving: false
    readonly property real step: points > 1 ? width / (points - 1) : width
    property real drawnEnd: 0                // endMs of the picture on screen
    readonly property real smoothPos: drawnEnd <= 0 ? 0 : cv.x - step * extra - step * (drawnEnd % 1e7) / slotMs      // read by the smoothness test
    readonly property bool held: moving && drawnEnd > 0 && cv.x <= cv.minX + 0.001       // it ran out of readings and waits
    Canvas {
        id: cv
        readonly property real minX: plot.width - width
        x: !plot.moving || plot.drawnEnd <= 0 ? Math.max(minX, -plot.extra * plot.step)       // the newest point at the right edge
           : Math.min(0, Math.max(minX, -plot.step * ((plot.nowMs - plot.delayMs - plot.drawnEnd) / plot.slotMs + plot.extra)))
        width: plot.width + (plot.extra + 1) * plot.step; height: plot.height
        renderStrategy: Canvas.Immediate     // the picture and its place change in the same frame
        readonly property var watch: [plot.series, plot.lines, plot.ink, plot.plain, plot.max, plot.lineWidth]
        onWatchChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onVisibleChanged: requestPaint()
        onPaint: {
            plot.drawnEnd = plot.endMs
            var ctx = getContext("2d")
            ctx.reset()
            var all = plot.lines && plot.lines.length ? plot.lines : [{series: plot.series, color: plot.ink}]
            for (var i = 0; i < all.length; ++i) draw(ctx, all[i].series || [], plot.plain ? plot.ink : all[i].color, all.length === 1)
        }
        function draw(ctx, v, c, area) {
            if (typeof c === "string") c = Qt.lighter(c, 1.0)     // a "#rrggbb" from Python
            var H = height, mx = plot.max > 0 ? plot.max : 100, seg = []
            function flush() {
                if (seg.length > 1) {
                    ctx.beginPath(); ctx.moveTo(seg[0][0], seg[0][1])
                    for (var b = 1; b < seg.length; ++b) ctx.lineTo(seg[b][0], seg[b][1])
                    ctx.strokeStyle = c; ctx.lineWidth = plot.lineWidth; ctx.lineJoin = "round"; ctx.lineCap = "round"
                    ctx.stroke()
                    if (area) {
                        ctx.lineTo(seg[seg.length - 1][0], H); ctx.lineTo(seg[0][0], H); ctx.closePath()
                        var gr = ctx.createLinearGradient(0, 0, 0, H)
                        gr.addColorStop(0, Qt.rgba(c.r, c.g, c.b, 0.24)); gr.addColorStop(1, Qt.rgba(c.r, c.g, c.b, 0))
                        ctx.fillStyle = gr; ctx.fill()
                    }
                }
                seg = []
            }
            for (var i = 0; i < v.length; ++i) {
                if (v[i] === null || v[i] === undefined) flush()
                else seg.push([i * plot.step, H - 1.5 - Math.min(Math.max(v[i], 0), mx) / mx * (H - 3)])
            }
            flush()
        }
    }
}
