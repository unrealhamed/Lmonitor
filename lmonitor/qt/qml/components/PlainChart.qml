import QtQuick
import Lmonitor
import "."

// A still chart of something already recorded (a session's report): one or several lines over the
// whole width, the scale at the right, a reading where the pointer is. Time runs left to right in
// Persian too. series: [[v, ...], ...], null = no reading. lo / hi: the scale (hi 0 = from the data).
// Optional marks (1.41.0, a session's report): bands [[from, to], ...] (0..1 of the width, e.g. "slowed
// by heat"), drops [{at, before, low}] (a sharp fall of the frame rate) and a dashed level line.
Item {
    id: root
    property var series: []
    property var colors: []
    property bool fill: true
    property real lo: 0
    property real hi: 0
    property string unit: ""
    property int minutes: 0
    property var labels: []                 // 1.41.0: a name for each point (months, days) instead of "minute N" in the tip
    property bool bare: false               // 1.41.0: a small trend - the line only, no scale (the values are in the tip)
    property real reveal: 1                 // 0..1 of the width that is shown
    property var bands: []
    property color bandColor: Tokens.orange
    property var states: []                 // 1.41.1: [[from, to, color, opacity], ...]: what was going on, as a quiet band behind the lines
    property var drops: []
    property color dropColor: Tokens.danger
    property real level: -1                 // < 0: no dashed line
    property color levelColor: Tokens.text
    // up to this many readings missing in a row (a program drew nothing new for a moment) are joined by
    // a dashed line over a lighter fill; a longer pause stays open. No value is made up for them.
    readonly property int bridge: 3
    readonly property real most: { var m = 0; (series || []).forEach(function (a) { (a || []).forEach(function (v) { if (v !== null && v > m) m = v }) }); return m }
    // round numbers on the scale: three to five steps of 5, 10, 20, 25, 50, 100 ...
    readonly property real stepV: { if (hi > 0) return 20; var c = [5, 10, 20, 25, 50, 100, 200, 500, 1000]; for (var i = 0; i < c.length; ++i) if (most * 1.03 / c[i] <= 5) return c[i]; return 2000 }
    readonly property real peak: hi > 0 ? hi : Math.max(stepV * 2, Math.ceil(most * 1.03 / stepV) * stepV)
    readonly property int divs: Math.round((peak - lo) / stepV)
    readonly property real plotW: bare ? width : width - 34
    readonly property real plotH: height - ((states || []).length ? 12 : 2)      // the lines stay above the states' edge
    onSeriesChanged: cv.requestPaint()
    onColorsChanged: cv.requestPaint()
    onPeakChanged: cv.requestPaint()
    onLevelChanged: cv.requestPaint()
    onPlotHChanged: cv.requestPaint()
    Item {
        id: up
        anchors.fill: parent
        transform: Scale { origin.x: up.width / 2; xScale: Tr.rtl ? -1 : 1 }
        Repeater {
            model: root.bare ? 0 : root.divs + 1
            Item {
                y: Math.round(root.plotH * index / root.divs); width: root.width
                Rectangle { width: root.plotW; height: 1; color: Tokens.line }
                Text { x: root.plotW + 6; y: -7; text: Math.round(root.peak - (root.peak - root.lo) * index / root.divs) + (root.unit === "°" ? "°" : "")
                       color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 }
            }
        }
        Repeater {                              // the states: a faint wash over the height, solid along the bottom edge
            model: root.states || []
            Item { x: modelData[0] * root.plotW; width: Math.max(1, (modelData[1] - modelData[0]) * root.plotW); height: root.height
                   Rectangle { width: parent.width; height: parent.height - 8; color: modelData[2]; opacity: 0.13 * modelData[3] }
                   Rectangle { y: parent.height - 8; width: parent.width; height: 8; color: modelData[2]; opacity: modelData[3] } }
        }
        Repeater {                              // the bands, behind the lines
            model: root.bands || []
            Rectangle { x: modelData[0] * root.plotW; width: Math.max(3, (modelData[1] - modelData[0]) * root.plotW); height: root.plotH
                        color: Qt.rgba(root.bandColor.r, root.bandColor.g, root.bandColor.b, 0.16)
                        Rectangle { width: parent.width; height: 3; radius: 1.5; color: root.bandColor } }
        }
        Item {                                  // reveal: a running test uncovers its line smoothly (1.41.1)
            width: Math.ceil(root.plotW * root.reveal); height: root.height; clip: root.reveal < 1
            Canvas {
                id: cv
                width: root.plotW; height: root.height
                onWidthChanged: requestPaint()
                onPaint: {
                    var c = getContext("2d"); c.reset()
                    var H = root.plotH
                    ;(root.series || []).forEach(function (a, k) {
                        if (!a || a.length < 2) return
                        var dx = width / (a.length - 1), col = root.colors[k] || Tokens.blue, open = false, x0 = 0, lastX = 0
                        function y(v) { return H - (v - root.lo) / Math.max(1, root.peak - root.lo) * H }
                        c.lineWidth = 1.8; c.lineJoin = "round"; c.strokeStyle = col
                        function end() {
                            c.stroke()
                            if (root.fill) { c.lineTo(lastX, H); c.lineTo(x0, H); c.closePath()
                                             var g = c.createLinearGradient(0, 0, 0, H)
                                             var f = root.series.length > 1 ? 0.34 : 0.44
                                             g.addColorStop(0, Qt.rgba(col.r, col.g, col.b, f)); g.addColorStop(0.6, Qt.rgba(col.r, col.g, col.b, f * 0.78))
                                             g.addColorStop(1, Qt.rgba(col.r, col.g, col.b, f * 0.34)); c.fillStyle = g; c.fill() }
                            open = false
                        }
                        for (var j = 1; j < a.length; ++j) {         // the short holes
                            if (a[j] !== null && a[j] !== undefined) continue
                            var b = j; while (b < a.length && (a[b] === null || a[b] === undefined)) ++b
                            if (b < a.length && b - j <= root.bridge && a[j - 1] !== null && a[j - 1] !== undefined) {
                                var xa = (j - 1) * dx, xb = b * dx, ya = y(a[j - 1]), yb = y(a[b])
                                if (root.fill) { c.beginPath(); c.moveTo(xa, ya); c.lineTo(xb, yb); c.lineTo(xb, H); c.lineTo(xa, H); c.closePath()
                                                 c.fillStyle = Qt.rgba(col.r, col.g, col.b, root.series.length > 1 ? 0.12 : 0.17); c.fill() }
                                c.beginPath()
                                for (var q = 0, N = Math.max(3, Math.round(Math.hypot(xb - xa, yb - ya) / 7)); q < N; ++q) {
                                    c.moveTo(xa + (xb - xa) * q / N, ya + (yb - ya) * q / N); c.lineTo(xa + (xb - xa) * (q + 0.55) / N, ya + (yb - ya) * (q + 0.55) / N) }
                                c.stroke()
                            }
                            j = b
                        }
                        for (var i = 0; i < a.length; ++i) {
                            if (a[i] === null || a[i] === undefined) { if (open) end(); continue }
                            if (!open) { c.beginPath(); c.moveTo(i * dx, y(a[i])); x0 = i * dx; open = true } else c.lineTo(i * dx, y(a[i]))
                            lastX = i * dx
                        }
                        if (open) end()
                    })
                    if (root.level >= root.lo && root.level <= root.peak) {      // the dashed level line
                        var ly = Math.round(H - (root.level - root.lo) / Math.max(1, root.peak - root.lo) * H) + 0.5
                        c.beginPath(); c.lineWidth = 1.3; c.strokeStyle = Qt.rgba(root.levelColor.r, root.levelColor.g, root.levelColor.b, 0.75)
                        for (var dxl = 0; dxl < width; dxl += 9) { c.moveTo(dxl, ly); c.lineTo(Math.min(width, dxl + 5), ly) }
                        c.stroke()
                    }
                }
            }
        }
        Repeater {                              // the sharp drops: a thin line and a dot at the top
            model: root.drops || []
            Item {
                x: modelData.at * root.plotW; width: 1; height: root.height
                Rectangle { width: 1; height: parent.height; color: root.dropColor; opacity: 0.55 }
                Rectangle { x: -4; y: -4; width: 9; height: 9; radius: 4.5; color: root.dropColor; border.width: 2; border.color: Tokens.card }
            }
        }
        MouseArea {
            id: ma
            width: root.plotW; height: root.height; hoverEnabled: true; acceptedButtons: Qt.NoButton
            readonly property var first: (root.series || [])[0] || []
            readonly property int at: first.length > 1 ? Math.max(0, Math.min(first.length - 1, Math.round(mouseX / width * (first.length - 1)))) : 0
            Rectangle { visible: ma.containsMouse; x: ma.at / Math.max(1, ma.first.length - 1) * ma.width; width: 1; height: parent.height; color: Tokens.dim; opacity: 0.6 }
            Rectangle {
                visible: ma.containsMouse && ma.first.length > 1
                x: Math.min(ma.width - width, ma.at / Math.max(1, ma.first.length - 1) * ma.width + 10); y: 4; radius: 8
                width: tip.width + 18; height: tip.height + 12; color: "transparent"
                Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
                Column { id: tip; x: 9; y: 6; spacing: 2
                         Text { text: (root.labels || []).length > ma.at ? Tr.t(root.labels[ma.at]) : Tr.line(Tr.t("minute ") + Math.round(ma.at / Math.max(1, ma.first.length - 1) * root.minutes)); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8 }
                         Repeater { model: (root.series || []).length
                                    Row { spacing: 6
                                          Rectangle { width: 8; height: 8; radius: 4; color: root.colors[index] || Tokens.blue; anchors.verticalCenter: parent.verticalCenter }
                                          Text { readonly property var v: ((root.series || [])[index] || [])[ma.at]
                                                 text: v === null || v === undefined ? (root.unit === " FPS" ? Tr.t("no new picture here") : "—") : Math.round(v) + root.unit; color: Tokens.text
                                                 font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } } } }
            }
        }
    }
}
