import QtQuick
import QtQuick.Window
import Lmonitor

// The one live chart line of the window (1.40.0). The readings sit on fixed time slots and every
// slot has its own moment; the picture is drawn when readings arrive (4 times a second) and in
// between it only slides, by the clock: where a point stands depends on the time alone, so a new
// picture takes over exactly where the old one was. A few slots are drawn past the right edge and
// slide in. Time runs left to right in Persian too.
// series: [[v, ...], ...] oldest first, `slots + extra` points; null = no reading (a gap).
Item {
    id: root
    property var series: []
    property var colors: []
    property real lo: 0
    property real hi: 100
    property int slots: 60
    property int extra: 0
    property real slotMs: 250
    property real endMs: 0              // the moment the last slot ends
    property real delayMs: 0            // the right edge shows the clock minus this
    property real fillTop: 0.40         // the fill's strength under the line, fading down
    property real lineWidth: 1.8
    property real pad: 2
    readonly property real step: slots > 1 ? width / (slots - 1) : 1
    readonly property bool onScreen: visible && width > 0 && (Window.window ? Window.window.visible : true)
    property int key: 0
    readonly property bool quick: step * 1000 / slotMs > 60         // pixels a second: a slower line looks the same at half the pictures
    onOnScreenChanged: if (key) onScreen ? Clock.want(key, quick) : Clock.drop(key)
    onQuickChanged: if (key && onScreen) Clock.want(key, quick)
    Component.onCompleted: { key = Clock.newKey(); if (onScreen) Clock.want(key, quick); turn() }
    Component.onDestruction: Clock.drop(key)
    onSeriesChanged: cv.requestPaint()
    onColorsChanged: cv.requestPaint()
    onLoChanged: cv.requestPaint()
    onHiChanged: cv.requestPaint()
    onSlotsChanged: cv.requestPaint()
    onFillTopChanged: cv.requestPaint()
    // inside the mirrored window (Persian) it turns itself back
    property bool upright: false
    function turn() { Qt.callLater(function () { if (root && root.parent) root.upright = Tr.rtl && Tr.mirrored(root.parent) }) }
    Connections { target: Tr; function onLangChanged() { root.turn() } }
    onParentChanged: turn()
    property real drawnEnd: 0
    readonly property real smoothPos: drawnEnd <= 0 ? 0 : cv.x - step * extra - step * (drawnEnd % 1e7) / slotMs      // read by the smoothness test
    Item {
        id: box
        anchors.fill: parent; clip: true
        transform: Scale { origin.x: box.width / 2; xScale: root.upright ? -1 : 1 }
        Canvas {
            id: cv
            readonly property real minX: root.width - width
            x: root.drawnEnd <= 0 ? minX
               : Math.min(0, Math.max(minX, -root.step * ((Clock.now - root.delayMs - root.drawnEnd) / root.slotMs + root.extra)))
            width: root.width + (root.extra + 1) * root.step; height: root.height
            renderStrategy: Canvas.Immediate          // the picture and its place change in the same frame
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                root.drawnEnd = root.endMs
                var c = getContext("2d"); c.reset()
                var H = height, st = root.step, n = root.slots + root.extra, lo = root.lo, span = Math.max(1e-6, root.hi - root.lo), p = root.pad
                if (width <= 0 || H <= 0) return
                var all = root.series || []
                for (var s = 0; s < all.length; ++s) {
                    var a = all[s] || [], col = root.colors[s] !== undefined ? Qt.lighter(root.colors[s], 1) : Tokens.accent
                    var i = 0, off = n - a.length
                    while (i < a.length) {
                        while (i < a.length && (a[i] === null || a[i] === undefined)) ++i
                        var from = i
                        while (i < a.length && a[i] !== null && a[i] !== undefined) ++i
                        if (i - from < 2) continue
                        var trace = function () {
                            for (var k = from; k < i; ++k) {
                                var x = (off + k) * st, y = H - p - Math.min(1, Math.max(0, (a[k] - lo) / span)) * (H - 2 * p)
                                k === from ? c.moveTo(x, y) : c.lineTo(x, y)
                            }
                        }
                        if (root.fillTop > 0) {
                            c.beginPath(); trace(); c.lineTo((off + i - 1) * st, H); c.lineTo((off + from) * st, H); c.closePath()
                            var g = c.createLinearGradient(0, 0, 0, H)
                            g.addColorStop(0, Qt.rgba(col.r, col.g, col.b, root.fillTop)); g.addColorStop(0.6, Qt.rgba(col.r, col.g, col.b, root.fillTop * 0.78))
                            g.addColorStop(1, Qt.rgba(col.r, col.g, col.b, root.fillTop * 0.38))
                            c.fillStyle = g; c.fill()
                        }
                        c.beginPath(); trace()
                        c.strokeStyle = col; c.lineWidth = root.lineWidth; c.lineJoin = "round"; c.lineCap = "round"; c.stroke()
                    }
                }
            }
        }
    }
}
