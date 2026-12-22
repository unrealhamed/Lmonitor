import QtQuick
import Lmonitor

// 1.41.0: the picture behind the overlay previews - Lmonitor's own abstract "desktop": a soft gradient of the
// window's background, a wide glow, and three flowing glassy bands with a bright edge, all in the app's own
// colours (the accent with the violet and blue data colours), so it follows the chosen accent and light / dark.
// Drawn here (no picture file): painted again only when its size or those colours change - nothing moves.
// (1.40.0 drew a sky with hills and a road.)
Canvas {
    id: root
    property real radius: 14
    // a picture keeps its left and right in Persian too
    transform: Scale { origin.x: root.width / 2; xScale: root.mirrorBack && Tr.rtl ? -1 : 1 }
    property bool mirrorBack: true
    readonly property color base: "#0E131A"        // a game's picture: dark in light mode too, so white overlay text on it can be read
    readonly property color c1: Tokens.accent
    readonly property color c2: Tokens.violet
    readonly property color c3: Tokens.blue
    readonly property bool light: false
    renderStrategy: Canvas.Cooperative
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onC1Changed: requestPaint()
    onC2Changed: requestPaint()
    onC3Changed: requestPaint()
    onBaseChanged: requestPaint()
    onLightChanged: requestPaint()
    function rgba(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function mix(a, b, k) { return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, 1) }
    onPaint: {
        var c = getContext("2d"), w = width, h = height
        if (w <= 0 || h <= 0) return
        c.reset()
        c.beginPath(); c.roundedRect(0, 0, w, h, radius, radius); c.clip()
        var L = light, k = L ? 0.75 : 1          // light mode: the same shapes, softer
        // 1. the ground: the window's own background, tinted toward violet at the top and the accent below
        var bg = c.createLinearGradient(0, 0, w, h)
        bg.addColorStop(0, mix(base, c2, L ? 0.16 : 0.22))
        bg.addColorStop(0.55, mix(base, c3, L ? 0.08 : 0.10))
        bg.addColorStop(1, mix(base, c1, L ? 0.14 : 0.16))
        c.fillStyle = bg; c.fillRect(0, 0, w, h)
        // 2. a wide glow behind the bands
        function glow(x, y, r, col, a) {
            var g = c.createRadialGradient(x, y, 0, x, y, r)
            g.addColorStop(0, rgba(col, a)); g.addColorStop(0.55, rgba(col, a * 0.35)); g.addColorStop(1, rgba(col, 0))
            c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r)
        }
        glow(w * 0.64, h * 0.56, w * 0.55, c1, 0.34 * k)
        glow(w * 0.22, h * 0.30, w * 0.38, c2, 0.26 * k)
        // 3. the bands: each a sheet between two flowing curves, a gradient across it, a bright upper edge
        function band(top, bot, cols, alpha, edge) {
            c.beginPath()
            c.moveTo(top[0] * w, top[1] * h)
            for (var i = 2; i < top.length; i += 6)
                c.bezierCurveTo(top[i] * w, top[i + 1] * h, top[i + 2] * w, top[i + 3] * h, top[i + 4] * w, top[i + 5] * h)
            c.lineTo(bot[0] * w, bot[1] * h)
            for (var j = 2; j < bot.length; j += 6)
                c.bezierCurveTo(bot[j] * w, bot[j + 1] * h, bot[j + 2] * w, bot[j + 3] * h, bot[j + 4] * w, bot[j + 5] * h)
            c.closePath()
            var g = c.createLinearGradient(0, h, w, 0)
            g.addColorStop(0, rgba(cols[0], alpha * 0.55)); g.addColorStop(0.5, rgba(cols[1], alpha)); g.addColorStop(1, rgba(cols[2], alpha * 0.45))
            c.fillStyle = g; c.fill()
            // the glassy edge along the top curve
            c.beginPath()
            c.moveTo(top[0] * w, top[1] * h)
            for (var m = 2; m < top.length; m += 6)
                c.bezierCurveTo(top[m] * w, top[m + 1] * h, top[m + 2] * w, top[m + 3] * h, top[m + 4] * w, top[m + 5] * h)
            c.lineWidth = Math.max(1, w / 700); c.strokeStyle = L ? Qt.rgba(1, 1, 1, 0.75 * edge) : Qt.rgba(1, 1, 1, 0.32 * edge); c.stroke()
        }
        // back: a wide, quiet sheet from the lower left up to the right
        band([-0.05, 0.92, 0.22, 0.70, 0.40, 0.98, 0.66, 0.58, 0.82, 0.34, 0.96, 0.40, 1.08, 0.20],
             [1.08, 0.46, 0.96, 0.62, 0.86, 0.56, 0.74, 0.78, 0.52, 1.10, 0.28, 0.86, -0.05, 1.08],
             [c2, c3, c1], 0.36 * k, 0.6)
        // middle: the main fold, brighter, crossing the middle
        band([-0.05, 0.70, 0.18, 0.46, 0.38, 0.84, 0.60, 0.50, 0.74, 0.30, 0.90, 0.22, 1.08, 0.08],
             [1.08, 0.24, 0.92, 0.38, 0.80, 0.44, 0.66, 0.64, 0.46, 0.96, 0.22, 0.62, -0.05, 0.86],
             [c3, c1, c2], 0.58 * k, 1.0)
        // front: a thin ribbon with a strong highlight
        band([-0.05, 0.40, 0.20, 0.30, 0.42, 0.62, 0.64, 0.42, 0.78, 0.30, 0.92, 0.12, 1.08, 0.04],
             [1.08, 0.10, 0.92, 0.18, 0.80, 0.36, 0.64, 0.48, 0.44, 0.70, 0.20, 0.40, -0.05, 0.48],
             [c1, c2, c3], 0.42 * k, 1.0)
        // 4. soft light where the folds meet, and a gentle vignette (dark) / haze (light) toward the edges
        glow(w * 0.60, h * 0.47, w * 0.16, L ? Qt.rgba(1, 1, 1, 1) : c1, L ? 0.35 : 0.22)
        var v = c.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.max(w, h) * 0.75)
        v.addColorStop(0, rgba(base, 0)); v.addColorStop(1, rgba(base, L ? 0.35 : 0.55))
        c.fillStyle = v; c.fillRect(0, 0, w, h)
    }
}
