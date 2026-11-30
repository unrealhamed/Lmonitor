import QtQuick
import Lmonitor

// The last 60 seconds of network traffic: download above the middle line, upload below it,
// thin lines with light fills. A new reading comes once a second; in between the picture slides
// smoothly (the page's own clock), so it moves in real time. Time runs
// left to right in Persian too.
Item {
    id: ms
    property var down: []
    property var up: []
    property color downColor: Tokens.accent
    property color upColor: Tokens.ypWrite
    property int slots: 60
    property int interval: backend.interval || 1000
    readonly property real step: width / (slots - 1)
    clip: true

    property real t0: 0
    // slides on the page's own clock (50 steps a second, the same frames as the fans): no
    // second clock that would make the window draw twice as often
    readonly property real progress: { Motion.t; return t0 <= 0 || Motion.reduced ? 0 : Math.max(0, Math.min(1, (Date.now() - t0) / interval)) }
    onDownChanged: cv.requestPaint()
    onUpChanged: cv.requestPaint()
    onWidthChanged: cv.requestPaint()
    onHeightChanged: cv.requestPaint()

    Item {                                   // undo the window's mirroring: time left -> right
        id: upright
        anchors.fill: parent
        transform: Scale { origin.x: upright.width / 2; xScale: Tr.rtl ? -1 : 1 }
        Rectangle { y: Math.round(ms.height / 2); width: parent.width; height: 1; color: Tokens.line }
        Canvas {
            id: cv
            x: -ms.step * ms.progress
            width: ms.width + ms.step; height: ms.height
            renderStrategy: Canvas.Threaded
            renderTarget: Canvas.FramebufferObject
            onPainted: ms.t0 = Date.now()
            onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var W = ms.width, H = height, mid = H / 2, st = ms.step, n = ms.slots + 1
                var mx = 131072                                   // at least 0.125 MB/s full scale
                var all = [ms.down || [], ms.up || []]
                for (var a = 0; a < 2; ++a)
                    for (var i = 0; i < all[a].length; ++i) if (all[a][i] > mx) mx = all[a][i]
                for (var s = 0; s < 2; ++s) {
                    var arr = all[s], dir = s === 0 ? -1 : 1, c = s === 0 ? ms.downColor : ms.upColor
                    var pts = []
                    for (var j = 0; j < n; ++j) {
                        var src = arr.length - n + j
                        var v = src >= 0 ? arr[src] : null
                        pts.push(v === null || v === undefined ? null : [j * st, mid + dir * (mid - 2) * Math.min(1, v / mx)])
                    }
                    // fill
                    ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, 0.16)
                    var open = false
                    ctx.beginPath()
                    for (var k = 0; k < pts.length; ++k) {
                        var p = pts[k]
                        if (!p) { if (open) { ctx.lineTo(pts[k - 1][0], mid); ctx.closePath(); open = false } continue }
                        if (!open) { ctx.moveTo(p[0], mid); open = true }
                        ctx.lineTo(p[0], p[1])
                    }
                    if (open) { ctx.lineTo(pts[pts.length - 1][0], mid); ctx.closePath() }
                    ctx.fill()
                    // line
                    ctx.strokeStyle = c; ctx.lineWidth = 1.4; ctx.lineJoin = "round"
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
}
