import QtQuick
import Lmonitor

// 1.40.0: a quiet game picture behind the overlay previews (sky, sun, hills, a road), drawn once
// per size - nothing moves, so it costs nothing while the page is open.
Canvas {
    id: root
    property real radius: 14
    // a picture keeps its left and right in Persian too
    transform: Scale { origin.x: root.width / 2; xScale: root.mirrorBack && Tr.rtl ? -1 : 1 }
    property bool mirrorBack: true
    renderStrategy: Canvas.Cooperative
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        var c = getContext("2d"), w = width, h = height
        if (w <= 0 || h <= 0) return
        c.reset()
        c.beginPath(); c.roundedRect(0, 0, w, h, radius, radius); c.clip()
        var sx = w / 1600, sy = h / 900
        function path(pts, fill, alpha) {
            c.globalAlpha = alpha === undefined ? 1 : alpha
            c.beginPath(); c.moveTo(pts[0] * sx, pts[1] * sy)
            for (var i = 2; i < pts.length; i += 2) c.lineTo(pts[i] * sx, pts[i + 1] * sy)
            c.closePath(); c.fillStyle = fill; c.fill(); c.globalAlpha = 1
        }
        var sky = c.createLinearGradient(0, 0, 0, h)
        sky.addColorStop(0, "#3b4d66"); sky.addColorStop(0.55, "#8b8fa0"); sky.addColorStop(1, "#d8a47e")
        c.fillStyle = sky; c.fillRect(0, 0, w, h)
        c.globalAlpha = 0.75; c.fillStyle = "#f1cf9e"
        c.beginPath(); c.arc(1150 * sx, 470 * sy, 70 * Math.min(sx, sy), 0, 2 * Math.PI); c.fill(); c.globalAlpha = 1
        path([0,560, 180,420, 330,520, 520,360, 700,500, 860,400, 1040,520, 1240,380, 1420,490, 1600,410, 1600,900, 0,900], "#5a6577", 0.75)
        path([0,640, 240,520, 420,610, 640,500, 860,620, 1100,520, 1320,620, 1600,540, 1600,900, 0,900], "#47514a")
        var g = c.createLinearGradient(0, 690 * sy, 0, h)
        g.addColorStop(0, "#3e4a3f"); g.addColorStop(1, "#1f2621")
        c.fillStyle = g; c.beginPath(); c.moveTo(0, h); c.lineTo(0, 700 * sy)
        c.bezierCurveTo(300 * sx, 660 * sy, 600 * sx, 700 * sy, 800 * sx, 690 * sy)
        c.bezierCurveTo(1000 * sx, 680 * sy, 1300 * sx, 650 * sy, 1600 * sx, 690 * sy)
        c.lineTo(w, h); c.closePath(); c.fill()
        path([700,900, 780,690, 820,690, 960,900], "#2a2f2c")
        c.strokeStyle = "#c9b98f"; c.globalAlpha = 0.7; c.lineWidth = Math.max(1, 5 * sx)
        for (var y = 700; y < 900; y += 56) { c.beginPath(); c.moveTo(800 * sx, y * sy); c.lineTo(800 * sx, Math.min(900, y + 30) * sy); c.stroke() }
        c.globalAlpha = 1
    }
}
