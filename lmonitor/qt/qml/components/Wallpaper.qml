import QtQuick
import Lmonitor

// The still wallpaper behind the glass panels (1.40.0): four very soft color glows in the corners,
// painted once into a small picture that is stretched over the window. It is painted again only
// when the window's size, the light / dark mode or the accent changes. In Persian it is
// mirrored with the window: the accent glow stays behind the sidebar and never under the switches
// of the top bar (1.42.0: turned back, it was a blue band behind them).
Item {
    id: root
    property bool mirrored: true               // it sits inside the mirrored window (the start animation does not)
    Canvas {
        id: c
        width: Math.max(1, Math.ceil(root.width / 4)); height: Math.max(1, Math.ceil(root.height / 4))
        transformOrigin: Item.TopLeft
        smooth: true; antialiasing: false
        transform: [Scale { xScale: root.width / c.width; yScale: root.height / c.height },
                    Scale { origin.x: root.width / 2; xScale: Tr.rtl && !root.mirrored ? -1 : 1 }]
        readonly property var tints: [Tokens.wallA, Tokens.wallB, Tokens.wallC, Tokens.wallD]
        onTintsChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var x = getContext("2d"), w = width, h = height
            x.reset()
            var spots = [[0.06, 0, 0.62, 0.52], [1, 0.34, 0.52, 0.46], [0.86, 1, 0.60, 0.60], [0, 1, 0.52, 0.52]]
            for (var i = 0; i < 4; ++i) {
                var s = spots[i], t = tints[i], rx = s[2] * w, ry = s[3] * h
                x.save(); x.translate(s[0] * w, s[1] * h); x.scale(1, ry / rx)
                var g = x.createRadialGradient(0, 0, 0, 0, 0, rx)
                g.addColorStop(0, t); g.addColorStop(0.72, Qt.rgba(t.r, t.g, t.b, 0)); g.addColorStop(1, Qt.rgba(t.r, t.g, t.b, 0))
                x.fillStyle = g; x.fillRect(-rx, -rx, 2 * rx, 2 * rx); x.restore()
            }
        }
    }
}
