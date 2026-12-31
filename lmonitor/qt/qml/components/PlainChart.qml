import QtQuick
import QtQuick.Window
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
    property var names: []                  // what each line is, said beside its number under the pointer
    property int minutes: 0
    property bool bare: false               // 1.41.0: a small trend - the line only, no scale (the values are in the tip)
    property real reveal: 1                 // 0..1 of the width that is shown
    // where each reading stands, 0..1 of the width (a running test: its real time on an axis that is longer still);
    // empty = evenly over the whole width
    property var xs: []
    onXsChanged: cv.requestPaint()
    function pos(i, n) { return xs && xs.length ? (xs[i] === undefined ? 1 : xs[i]) : i / Math.max(1, n - 1) }
    function spot(f, n) {                   // the place of f (0..1) among the readings, with its fraction
        if (!(xs && xs.length)) return Math.max(0, Math.min(n - 1, f * (n - 1)))
        var i = Math.min(xs.length, n) - 1
        while (i > 0 && xs[i] > f) --i
        return i >= n - 1 ? n - 1 : i + Math.max(0, Math.min(1, (f - xs[i]) / Math.max(1e-6, xs[i + 1] - xs[i])))
    }
    property var bands: []
    property color bandColor: Tokens.orange
    property var states: []                 // 1.41.1: [[from, to, color, opacity], ...]: what was going on, as a quiet band behind the lines
    // 1.43.0, the cooling test: the states have names. Then the chart says the time under it, each line has a point under the pointer
    // and the pointer reads the state's name; ticks: the numbers of the scale (empty = even steps from lo to hi)
    property var stateNames: []
    readonly property bool phased: stateNames.length > 0
    property var ticks: []
    property real warnFrom: -1              // from this value on the pointer adds warnText
    property string warnText: ""
    readonly property int tickEvery: { var m = span / 60, c = [1, 2, 5, 10, 30, 60, 120, 240]; for (var i = 0; i < c.length; ++i) if (m / c[i] <= 8) return c[i]; return 480 }
    // 1.44.0, the cooling test: everything read at that moment stands under the pointer, whatever the chart draws.
    // {parts: [[name, color], ...], rows: [{label, unit, now (the chart draws this), vals: [[v, ...] for each part]}]}; null = the lines only
    property var moment: null
    property var notes: []                  // [[en, fa], ...] one for each reading: why it is so at that moment (two tests compared)
    property bool menus: false              // the right mouse button asks for a menu
    signal asked(real f, int mark, real mx, real my)        // f: the place in time (0..1), mark: the mark it is on (-1: none), the point in this item
    readonly property alias over: ma.over
    property var marks: []                  // [{at (0..1), auto, title, text, tone, to}]: a moment in which something changed
    // to (0..1): a level line runs from the reading at the mark up to there, so the eye sees if the graph went over or under it.
    // markTints: [over, under], the colours of the room between that line and the graph (empty = none)
    property var markTints: []
    property real tellFrom: 0               // the number after a mark gets a colour from this difference on (0 = never)
    onMarksChanged: cv.requestPaint()
    onMarkTintsChanged: cv.requestPaint()
    function valueAt(a, f) {                // the graph's own height at f, between two readings too; null where there is none
        if (!a || a.length < 2) return null
        var at = spot(f, a.length), p = a[Math.floor(at)], q = a[Math.ceil(at)], no = function (v) { return v === null || v === undefined }
        return no(p) ? (no(q) ? null : q) : no(q) ? p : p + (q - p) * (at - Math.floor(at))
    }
    property var drops: []
    property color dropColor: Tokens.danger
    property int hot: -1                    // 1.42.0: the drop that is pointed out (its place in drops)
    property var gaps: []                   // 1.43.0: [{at}]: here the game was closed for a moment
    // 1.43.0, the report of a session (docs/design/sessions): hatched parts that are not counted, small round icons on a strip under the
    // lines, a named dashed line and exact words under the pointer. Texts are [en, fa].
    property var parts: []                  // [{from, to, kind: "pause" / "wait", text}]
    property var events: []                 // [{at, kind: drop / heat / gap / mark, n, text}]
    property bool strip: false              // room for the icons, also when nothing happened
    property real span: 0                   // s of the whole width: the pointer reads "3:07" instead of "minute 3"
    // 1.47.0: when it was by the clock (s since 1970 at the left edge, 0 = not said). The width leaves out the time in which nothing was
    // recorded (gaps: {at, secs}), the clock went on meanwhile.
    property real began: 0
    function hms(s, after) {                // after: s is a gap itself, and its end is asked for
        var late = 0
        ;(gaps || []).forEach(function (g) { var d = s - g.at * span; if (d > 0.5 || after && d > -0.5) late += g.secs || 0 })
        return Qt.formatTime(new Date((began + s + late) * 1000), "HH:mm:ss")
    }
    function fromTo(a, b) { return a === b ? say(["At " + a, "ساعت " + a]) : say([a + " to " + b, "از " + a + " تا " + b]) }
    function whenPart(p) { return fromTo(hms(p.from * span), hms(p.to * span)) }
    function whenEvent(e) {                 // a drop and a slow-down have a length, a gap ends when the recording went on
        var s = e.at * span, d = e.kind === "drop" ? (drops || [])[e.n] : null, to = e.to !== undefined ? e.to * span : d && d.len ? Math.min(span, s + d.len * span) : s
        return fromTo(hms(s), hms(to, e.kind === "gap"))
    }
    property string levelText: ""           // the name of the dashed line
    signal picked(int n)                    // the icon of drop n was clicked
    onPartsChanged: cv.requestPaint()
    function say(pair) { return Tr.lang === "fa" ? Tr.line(pair[1]) : pair[0] }
    function clock(s) { s = Math.max(0, Math.round(s)); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + ":" + ("0" + m).slice(-2) : m) + ":" + ("0" + s % 60).slice(-2) }
    component Mark: Rectangle {             // one icon of the strip; the legend under the chart shows the same one
        property string kind: "drop"
        readonly property var looks: ({drop: [Tokens.danger, "bang"], heat: [Tokens.hot, "flame"], gap: [Tokens.sub, "power"], mark: [Tokens.accent, "star"], auto: [Tokens.good, "cool"]})
        width: 16; height: 16; radius: 8; color: looks[kind][0]
        Icon { anchors.centerIn: parent; name: parent.looks[parent.kind][1]; size: 10; stroke: 3.2; color: Tokens.light ? "#FFFFFF" : "#101216" }
    }
    // icons that would cover each other: the same kind becomes one with all their words, another kind moves a little to the side
    readonly property var icons: {
        var out = []
        ;(events || []).forEach(function (e) {
            var x = e.at * plotW, last = out[out.length - 1]
            if (last && e.kind === last.kind && x - last.x < 17) { last.all.push(e); return }
            out.push({x: Math.max(8, last ? Math.max(x, last.x + 17) : x), kind: e.kind, n: e.n, all: [e]})
        })
        for (var i = out.length - 1, most = plotW - 8; i >= 0; --i, most -= 17) if (out[i].x > most) out[i].x = most; else break
        return out
    }
    property real level: -1                 // < 0: no dashed line
    property color levelColor: Tokens.text
    // up to this many readings missing in a row (a program drew nothing new for a moment) are joined by
    // a dashed line over a lighter fill; a longer pause stays open. No value is made up for them.
    readonly property int bridge: 3
    function paused(a, b) { return (parts || []).some(function (p) { return p.kind === "pause" && p.from < b && p.to > a }) }
    readonly property real most: { var m = 0; (series || []).forEach(function (a) { (a || []).forEach(function (v) { if (v !== null && v > m) m = v }) }); return levelText !== "" ? Math.max(m, level) : m }
    // round numbers on the scale: three to five steps of 5, 10, 20, 25, 50, 100 ...
    readonly property real stepV: { if (hi > 0) return hi >= 3000 && hi % 1000 === 0 ? (hi > 5000 && hi % 2000 === 0 ? 2000 : 1000) : hi > 200 ? hi / 4 : 20; var c = [5, 10, 20, 25, 50, 100, 200, 500, 1000]; for (var i = 0; i < c.length; ++i) if (most * 1.03 / c[i] <= 5) return c[i]; return 2000 }
    readonly property real peak: hi > 0 ? hi : Math.max(stepV * 2, Math.ceil(most * 1.03 / stepV) * stepV)
    readonly property int divs: Math.round((peak - lo) / stepV)
    readonly property real plotW: bare ? width : width - 34
    readonly property real plotH: height - (strip ? 26 : phased ? 32 : (states || []).length ? 12 : 2)      // the lines stay above the strip / the states' edge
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
            model: root.bare ? 0 : root.ticks.length || root.divs + 1
            Item {
                readonly property real v: root.ticks.length ? root.ticks[index] : root.peak - (root.peak - root.lo) * index / root.divs
                y: Math.round(root.plotH * (root.peak - v) / Math.max(1, root.peak - root.lo)); width: root.width
                Rectangle { width: root.plotW; height: 1; color: Tokens.line }
                Text { x: root.plotW + 6; y: -7; text: Math.round(parent.v) + (root.unit.indexOf("°") >= 0 ? "°" : "")
                       color: root.phased ? Tokens.sub : Tokens.dim; font.family: Tokens.font; font.pointSize: root.phased ? 8.6 : 7.8 }
            }
        }
        Rectangle { visible: root.phased; y: root.plotH + 7; width: root.plotW; height: 3; radius: 1.5; color: Tokens.track; opacity: 0.6 }
        Repeater {                              // the time, under the lines
            model: root.phased ? Math.max(0, Math.ceil(root.span / 60 / root.tickEvery) - 1) : 0
            Text { readonly property real at: (index + 1) * root.tickEvery * 60
                   x: Math.round(root.plotW * at / root.span - width / 2); y: root.height - height + 2; visible: x + width < root.plotW
                   text: root.clock(at); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
        }
        Item { width: root.plotW * root.reveal; height: root.height; clip: root.reveal < 1
        Repeater {                              // the states: a faint wash over the height, solid along the bottom edge
            model: root.states || []
            Item { x: modelData[0] * root.plotW; width: Math.max(1, (modelData[1] - modelData[0]) * root.plotW); height: root.height
                   Rectangle { width: parent.width; height: root.phased ? root.plotH : parent.height - 8; color: modelData[2]; opacity: 0.13 * modelData[3] }
                   Rectangle { y: root.phased ? root.plotH + 7 : parent.height - 8; width: parent.width; height: root.phased ? 3 : 8; radius: root.phased ? 1.5 : 0; color: modelData[2]; opacity: root.phased ? 1 : modelData[3] } }
        } }
        Repeater {                              // the bands, behind the lines
            model: root.bands || []
            Rectangle { x: modelData[0] * root.plotW; width: Math.max(3, (modelData[1] - modelData[0]) * root.plotW); height: root.plotH
                        color: Qt.rgba(root.bandColor.r, root.bandColor.g, root.bandColor.b, 0.16)
                        Rectangle { width: parent.width; height: 3; radius: 1.5; color: root.bandColor } }
        }
        Item {                                  // reveal: a running test uncovers its line smoothly (1.41.1)
            width: root.plotW * root.reveal; height: root.height; clip: root.reveal < 1
            Canvas {
                id: cv
                // A page is built ahead, hidden: for a moment its width is below zero. A picture begun then is never finished and swallows
                // the next wish, so the chart stayed an empty block (1.44.0, seen by the user). No room = no picture, and one when it is seen.
                width: Math.max(0, root.plotW); height: root.height
                onWidthChanged: if (width > 0) requestPaint()
                onVisibleChanged: if (visible) requestPaint()
                onPaint: {
                    var c = getContext("2d"); c.reset()
                    var H = root.plotH
                    ;(root.parts || []).forEach(function (p) {        // not counted: hatched
                        var x0 = p.from * cv.width, x1 = Math.max(x0 + 2, p.to * cv.width), s = Tokens.text
                        c.save(); c.beginPath(); c.rect(x0, 0, x1 - x0, H); c.clip()
                        c.fillStyle = Qt.rgba(s.r, s.g, s.b, 0.04); c.fillRect(x0, 0, x1 - x0, H)
                        c.strokeStyle = Qt.rgba(s.r, s.g, s.b, 0.13); c.lineWidth = 1.4; c.beginPath()
                        for (var hx = Math.floor((x0 - H) / 8) * 8; hx < x1; hx += 8) { c.moveTo(hx, H); c.lineTo(hx + H, 0) }      // on one grid: two parts side by side meet
                        c.stroke(); c.restore()
                    })
                    ;(root.series || []).forEach(function (a, k) {
                        if (!a || a.length < 2) return
                        var X = function (i) { return root.pos(i, a.length) * cv.width }, col = root.colors[k] || Tokens.blue, open = false, x0 = 0, lastX = 0
                        function y(v) { return H - (v - root.lo) / Math.max(1, root.peak - root.lo) * H }
                        c.lineWidth = 1.8; c.lineJoin = "round"; c.strokeStyle = col
                        function end() {
                            c.stroke()
                            if (root.fill) { c.lineTo(lastX, H); c.lineTo(x0, H); c.closePath()
                                             var g = c.createLinearGradient(0, 0, 0, H)
                                             var f = root.phased ? 0.24 : root.series.length > 1 ? 0.34 : 0.44      // (lighter where a state is told by its tint)
                                             g.addColorStop(0, Qt.rgba(col.r, col.g, col.b, f)); g.addColorStop(0.6, Qt.rgba(col.r, col.g, col.b, f * 0.78))
                                             g.addColorStop(1, Qt.rgba(col.r, col.g, col.b, f * 0.34)); c.fillStyle = g; c.fill() }
                            open = false
                        }
                        for (var j = 1; j < a.length; ++j) {         // the short holes
                            if (a[j] !== null && a[j] !== undefined) continue
                            var b = j; while (b < a.length && (a[b] === null || a[b] === undefined)) ++b
                            if (b < a.length && b - j <= root.bridge && !root.paused(root.pos(j - 1, a.length), root.pos(b, a.length)) && a[j - 1] !== null && a[j - 1] !== undefined) {
                                var xa = X(j - 1), xb = X(b), ya = y(a[j - 1]), yb = y(a[b])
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
                            if (!open) { c.beginPath(); c.moveTo(X(i), y(a[i])); x0 = X(i); open = true } else c.lineTo(X(i), y(a[i]))
                            lastX = X(i)
                        }
                        if (open) end()
                    })
                    if (root.markTints.length === 2) (root.marks || []).forEach(function (m) {      // over / under the level of a mark
                        if (!(m.to > m.at)) return
                        (root.series || []).forEach(function (a) {
                            var v = root.valueAt(a, m.at); if (v === null) return
                            var Y = function (x) { return H - (x - root.lo) / Math.max(1, root.peak - root.lo) * H }, ly = Y(v), x = m.at * cv.width
                            var x1 = Math.min(m.to, root.pos(a.length - 1, a.length)) * cv.width, e = root.valueAt(a, x1 / cv.width)
                            for (var s = 0; s < 2; ++s) {
                                c.save(); c.beginPath(); c.rect(x, s ? ly : 0, Math.max(0, x1 - x), s ? H - ly : ly); c.clip()
                                c.beginPath(); c.moveTo(x, ly)
                                for (var i = 0; i < a.length; ++i) { var xi = root.pos(i, a.length) * cv.width; if (xi > x && xi < x1 && a[i] !== null && a[i] !== undefined) c.lineTo(xi, Y(a[i])) }
                                if (e !== null) c.lineTo(x1, Y(e))
                                c.lineTo(x1, ly); c.closePath()
                                var t = root.markTints[s]; c.fillStyle = Qt.rgba(t.r, t.g, t.b, 0.42); c.fill(); c.restore()
                            }
                        })
                    })
                    if (!root.phased && root.level >= root.lo && root.level <= root.peak) {      // the dashed level line
                        var ly = Math.round(H - (root.level - root.lo) / Math.max(1, root.peak - root.lo) * H) + 0.5
                        c.beginPath(); c.lineWidth = 1.3; c.strokeStyle = Qt.rgba(root.levelColor.r, root.levelColor.g, root.levelColor.b, root.levelText !== "" ? 0.42 : 0.75)
                        for (var dxl = 0; dxl < width; dxl += 9) { c.moveTo(dxl, ly); c.lineTo(Math.min(width, dxl + 5), ly) }
                        c.stroke()
                    }
                }
            }
        }
        Row {                                   // the same line where the states have names: over the whole width, also ahead of a running line
            visible: root.phased && root.level >= root.lo && root.level <= root.peak; opacity: 0.8; spacing: 4
            y: Math.round(root.plotH - (root.level - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH)
            Repeater { model: root.phased && root.level >= 0 ? Math.floor(root.plotW / 9) : 0; Rectangle { width: 5; height: 1; color: root.levelColor } }
        }
        Repeater {                              // the level of each mark: a dashed line from the graph's own point, in a colour no other line of the chart has
            model: (root.marks || []).length * (root.series || []).length
            Item {
                id: lev
                readonly property int n: Math.max(1, (root.series || []).length)
                readonly property int line: index % n
                readonly property int mi: Math.floor(index / n)
                readonly property var m: root.marks[mi] || ({at: 0})
                readonly property var a: root.series[line] || []
                readonly property var v: root.valueAt(a, m.at)
                readonly property real last: Math.min(m.to || 0, a.length ? root.pos(a.length - 1, a.length) : 0)
                readonly property var now: last > m.at ? root.valueAt(a, last) : null           // where the graph stands at the end of the line
                property real grow: 0           // it is drawn out from the mark once
                NumberAnimation on grow { from: 0; to: 1; duration: Motion.ms(450); easing.type: Easing.OutCubic }
                visible: m.to > m.at && v !== null && v >= root.lo && v <= root.peak
                x: m.at * root.plotW; width: visible ? (m.to - m.at) * root.plotW : 0; height: 2
                y: visible ? Math.round(root.plotH - (v - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH) - 1 : 0
                Item { width: parent.width * lev.grow; height: 2; clip: true
                    Row { spacing: 4
                          Repeater { model: lev.visible ? Math.ceil(lev.width / 10) : 0; Rectangle { width: 6; height: 2; color: Tokens.text } } } }
                Rectangle {                     // "88° → 83°": at the mark, and now. On the side of the line the graph is not on
                    id: tag
                    objectName: "markLevel"
                    readonly property string u: root.unit.indexOf("°") >= 0 ? "°" : ""
                    readonly property real room: { var to = 1; (root.marks || []).forEach(function (x) { if (x.at > lev.m.at && x.at < to) to = x.at }); return (to - lev.m.at) * root.plotW - 10 }
                    readonly property bool above: { if (lev.n > 1) { var o = root.valueAt(root.series[1 - lev.line], lev.m.at); return o === null || lev.v >= o } return lev.now === null || lev.now <= lev.v }
                    readonly property real gap: root.tellFrom > 0 && lev.now !== null ? Math.round(lev.now) - Math.round(lev.v) : 0
                    visible: lev.visible && tagT.implicitWidth + 12 <= room
                    width: tagRow.width + 12; height: 19; radius: 6; color: Tokens.bg0; border.width: 1; border.color: Tokens.fg(0.35); opacity: lev.grow
                    x: Math.min(6, root.plotW - lev.x - width); y: Math.max(16, Math.min(root.plotH - height, lev.y + (above ? -height - 5 : 7))) - lev.y
                    Row { id: tagRow; x: 6; anchors.verticalCenter: parent.verticalCenter; spacing: 5
                        Rectangle { visible: lev.n > 1; width: 7; height: 7; radius: 3.5; color: root.colors[lev.line] || Tokens.blue; anchors.verticalCenter: parent.verticalCenter }
                        Text { id: tagT; text: lev.v === null ? "" : Math.round(lev.v) + tag.u; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.Bold }
                        Text { visible: lev.now !== null && tagT.implicitWidth + implicitWidth + 30 <= tag.room
                               text: lev.now === null ? "" : "\u2192 " + Math.round(lev.now) + tag.u
                               color: tag.gap > root.tellFrom ? Tokens.warnText : tag.gap < -root.tellFrom ? Tokens.goodText : Tokens.text
                               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.Bold } }
                }
            }
        }
        Repeater {                              // the head of a running line: it moves smoothly between the pixels
            model: root.reveal < 1 ? (root.series || []).length : 0
            Rectangle {
                readonly property var a: (root.series || [])[index] || []
                readonly property real at: a.length > 1 ? root.spot(root.reveal, a.length) : 0
                readonly property var v0: a[Math.floor(at)]
                readonly property var v1: a[Math.ceil(at)]
                readonly property bool ok: a.length > 1 && v0 !== null && v0 !== undefined && v1 !== null && v1 !== undefined
                visible: ok; width: 8; height: 8; radius: 4; antialiasing: true; color: root.colors[index] || Tokens.blue
                x: root.plotW * root.reveal - 4
                y: ok ? root.plotH - (v0 + (v1 - v0) * (at - Math.floor(at)) - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH - 4 : 0
                Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: parent.color; opacity: 0.22 }
            }
        }
        Repeater {                              // the sharp drops: a thin line and a dot at the top
            model: root.drops || []
            Item {
                readonly property bool on: root.hot === index
                visible: !root.strip || on                      // with the icons under the chart only the one that is pointed out
                x: Math.round(modelData.at * root.plotW); width: 1; height: root.height; opacity: root.hot < 0 || on ? 1 : 0.35      // whole pixels: one colour for all
                Rectangle { visible: parent.on; readonly property real w: (modelData.len || 0) * root.plotW; x: w > 15 ? 0 : -7; width: w > 15 ? Math.min(w, root.plotW - parent.x) : 15; height: root.plotH;      // as long as it was slow
                            color: root.dropColor; opacity: 0.20 }
                Rectangle { x: parent.on ? -1 : 0; width: parent.on ? 3 : 1; height: parent.height; color: root.dropColor; opacity: parent.on ? 1 : 0.6 }
                Rectangle { x: -4; y: -4; width: 9; height: 9; radius: 4.5; color: root.dropColor; border.width: 2; border.color: Tokens.card }
            }
        }
        Repeater {                              // closed and opened again: a dashed line (the icon under it says for how long)
            model: root.gaps || []
            Column { x: Math.round(modelData.at * root.plotW); spacing: 4; Repeater { model: Math.ceil(Math.max(0, root.plotH) / 8); Rectangle { width: 1; height: 4; color: Tokens.sub } } }
        }
        Repeater {                              // "Paused" in a hatched part that has room for it
            model: root.reveal < 1 ? [] : (root.parts || []).filter(function (p) { return p.kind === "pause" })
            Text { readonly property real w: (modelData.to - modelData.from) * root.plotW
                   visible: w > implicitWidth + 12; x: modelData.from * root.plotW + (w - width) / 2; y: root.plotH - 22; text: Tr.t("Paused"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
        }
        Rectangle {                             // the name of the dashed line, over its end
            visible: root.levelText !== "" && root.level >= root.lo && root.level <= root.peak
            x: root.plotW - width - 4; width: lvT.implicitWidth + 14; height: 19; radius: 9; color: Tokens.tint(Tokens.menu, 0.88)
            y: { var ly = root.plotH - (root.level - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH; return ly > 24 ? ly - 23 : ly + 4 }
            Text { id: lvT; anchors.centerIn: parent; text: root.levelText; color: root.phased ? root.levelColor : Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
        }
        Repeater {                              // the marks: a dashed line and its icon at the top
            model: root.marks || []
            Item { objectName: "chartMark"; visible: modelData.at <= root.reveal + 0.001; x: Math.round(modelData.at * root.plotW)
                   Column { y: 14; spacing: 4; Repeater { model: Math.ceil(Math.max(0, root.plotH - 14) / 8); Rectangle { width: 1; height: 4; color: mk.color; opacity: 0.8 } } }
                   Mark { id: mk; x: -8; y: -4; kind: modelData.auto ? "auto" : "mark"; scale: ma.mark === index ? 1.25 : 1; Behavior on scale { NumberAnimation { duration: Motion.ms(120) } } } }
        }
        Item {                                  // the strip: what happened, and when
            visible: root.strip; y: root.height - 21; width: root.plotW; height: 20; opacity: root.reveal < 1 ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: Motion.ms(200) } }
            Repeater {
                model: root.icons
                Mark { objectName: "chartEvent"; x: modelData.x - 8; y: 3; kind: modelData.kind
                       scale: ma.icon === index || modelData.kind === "drop" && root.hot >= 0 && modelData.all.some(function (e) { return e.n === root.hot }) ? 1.25 : 1
                       Behavior on scale { NumberAnimation { duration: Motion.ms(120) } } }
            }
        }
        MouseArea {
            id: ma
            width: root.plotW; height: root.height; hoverEnabled: true; acceptedButtons: (root.strip ? Qt.LeftButton : Qt.NoButton) | (root.menus ? Qt.RightButton : Qt.NoButton)
            // the icon the pointer is at: on the strip the nearest one, over the lines only when it is right under it
            readonly property int icon: {
                if (!over || !root.strip) return -1
                var best = -1, d = mouseY > root.plotH ? 13 : 7
                for (var i = 0; i < root.icons.length; ++i) if (Math.abs(root.icons[i].x - mouseX) < d) { d = Math.abs(root.icons[i].x - mouseX); best = i }
                return best
            }
            readonly property int mark: {       // the mark the pointer is at
                var best = -1, d = 10
                if (over) for (var i = 0; i < (root.marks || []).length; ++i) { var w = Math.abs(root.marks[i].at * width - mouseX); if (w < d) { d = w; best = i } }
                return best
            }
            readonly property var part: { var f = mouseX / Math.max(1, width); return over ? (root.parts || []).filter(function (p) { return f >= p.from && f <= p.to })[0] || null : null }
            readonly property var v0: first[at]
            cursorShape: icon >= 0 && root.icons[icon].kind === "drop" ? Qt.PointingHandCursor : Qt.ArrowCursor
            onPressed: function (m) { if (m.button === Qt.RightButton && !over) m.accepted = false }
            onClicked: function (m) { if (m.button === Qt.RightButton) { var p = ma.mapToItem(root, m.x, m.y); root.asked(root.pos(at, first.length), mark, p.x, p.y) } else if (icon >= 0 && root.icons[icon].kind === "drop") root.picked(root.icons[icon].n) }
            readonly property var first: (root.series || []).filter(function (a) { return a && a.length > 1 })[0] || []     // (an older test may have no line here)
            readonly property int at: first.length > 1 ? Math.round(root.spot(mouseX / width, first.length)) : 0
            // only over what is drawn already: ahead of a running line there is nothing to read, and it jumped with every reading
            readonly property bool over: containsMouse && first.length > 1 && mouseX <= root.plotW * root.reveal
            readonly property real px: root.pos(at, first.length) * width
            readonly property int state: { var f = root.pos(at, first.length); if (over && root.phased) for (var i = root.states.length - 1; i >= 0; --i) if (f >= root.states[i][0]) return i; return -1 }
            Rectangle { visible: ma.over; x: ma.px; width: 1; height: root.strip || root.phased ? root.plotH : parent.height; color: Tokens.dim; opacity: 0.6 }
            Rectangle {                         // the point on the line
                visible: ma.over && root.strip && ma.v0 !== null && ma.v0 !== undefined
                x: ma.px - 5; y: root.plotH - ((ma.v0 || 0) - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH - 5
                width: 10; height: 10; radius: 5; color: root.colors[0] || Tokens.blue; border.width: 2; border.color: Tokens.light ? "#FFFFFF" : "#15181D"
            }
            Repeater {                          // ... on each line, where the states have names
                model: root.phased ? (root.series || []).length : 0
                Rectangle { readonly property var v: ((root.series || [])[index] || [])[ma.at]
                            visible: ma.over && v !== null && v !== undefined; x: ma.px - 5; y: root.plotH - ((v || 0) - root.lo) / Math.max(1, root.peak - root.lo) * root.plotH - 5
                            width: 10; height: 10; radius: 5; color: root.colors[index] || Tokens.blue; border.width: 2; border.color: Tokens.card }
            }
            Rectangle {
                visible: ma.over
                x: ma.px + 12 + width <= ma.width ? ma.px + 12 : Math.max(0, ma.px - width - 12); radius: 8
                y: { ma.mouseX; return ma.over && root.moment ? Math.min(beside ? 4 : ma.height + 6, root.mapFromItem(null, 0, (root.Window.height || 100000) - 10).y - height) : 4 }      // never under the edge of the window
                readonly property bool beside: ma.px + 12 + width <= ma.width || ma.px - 12 - width >= 0        // else it would lie on the line itself: then under the chart
                width: tip.width + 18; height: tip.height + 12; color: "transparent"
                Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
                Column { id: tip; x: 9; y: 6; spacing: root.phased ? 4 : 2
                         Row { visible: root.phased; spacing: 8
                               Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.line(Tr.t("minute ") + root.clock(root.pos(ma.at, ma.first.length) * root.span)); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                               Rectangle { objectName: "chartState"; visible: ma.state >= 0; width: stT.implicitWidth + 14; height: 20; radius: 6; color: Tokens.tint(ma.state >= 0 ? root.states[ma.state][2] : Tokens.sub, 0.16)
                                           Text { id: stT; anchors.centerIn: parent; text: ma.state >= 0 ? Tr.t(root.stateNames[ma.state] || "") : ""; color: ma.state >= 0 ? root.states[ma.state][2] : Tokens.sub
                                                  font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } } }
                         Text { objectName: "chartTime"; visible: !root.phased
                                readonly property real s: (ma.icon >= 0 ? root.icons[ma.icon].all[0].at : root.pos(ma.at, ma.first.length)) * root.span
                                text: root.span > 0 ? (root.began > 0 && !ma.part && ma.icon < 0 ? root.say([root.hms(s) + " · " + root.clock(s) + " from the start", "ساعت " + root.hms(s) + " · " + root.clock(s) + " از شروع"])      // (a pause or an icon says from - to itself)
                                       : "\u2066" + root.clock(s) + "\u2069")
                                      : Tr.line(Tr.t("minute ") + Math.round(root.pos(ma.at, ma.first.length) * root.minutes)); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                         Grid { id: momentGrid; objectName: "chartMoment"; visible: !!root.moment; columns: 1 + (root.moment ? root.moment.parts.length : 0); columnSpacing: 14; rowSpacing: 2; flow: Grid.LeftToRight
                                Repeater { model: !root.moment ? [] : [].concat.apply([], (root.moment.parts.length > 1 ? [[{t: "\u00a0"}].concat(root.moment.parts.map(function (p) { return {t: p[0], c: p[1]} }))] : [])
                                               .concat(root.moment.rows.map(function (r) { return [{t: r.label, now: r.now, label: true}].concat(r.vals.map(function (v) { var x = (v || [])[ma.at]
                                                       return {t: x === null || x === undefined ? "—" : "\u2066" + Math.round(x) + r.unit + "\u2069", now: r.now, v: true, hot: r.warn > 0 && x >= r.warn} })) })))
                                    Row { spacing: 5
                                          Rectangle { visible: !!modelData.c; width: 8; height: 8; radius: 4; color: modelData.c || "transparent"; anchors.verticalCenter: parent.verticalCenter }
                                          Text { text: modelData.t; color: modelData.hot ? Tokens.danger : modelData.v || modelData.now ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                                 font.weight: modelData.now ? Font.Bold : modelData.v ? Font.DemiBold : Font.Normal } } } }
                         Repeater { model: root.moment ? 0 : (root.series || []).length
                                    Row { spacing: 6; visible: !ma.part || ((root.series || [])[index] || [])[ma.at] != null
                                          Rectangle { width: 8; height: 8; radius: 4; color: root.colors[index] || Tokens.blue; anchors.verticalCenter: parent.verticalCenter }
                                          Text { visible: text !== ""; text: (root.names || [])[index] || ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                                          Text { readonly property var v: ((root.series || [])[index] || [])[ma.at]
                                                 text: v === null || v === undefined ? (root.unit === " FPS" ? Tr.t("no new picture here") : "—") : Math.round(v) + root.unit; color: Tokens.text
                                                 font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } } }
                         Text { visible: root.phased && root.warnFrom >= 0 && (root.series || []).some(function (a) { return a && a[ma.at] !== null && a[ma.at] >= root.warnFrom }); text: root.warnText; color: Tokens.danger; font.family: Tokens.font; font.pointSize: 9 }
                         Column { visible: ma.mark >= 0; readonly property var m: ma.mark >= 0 ? root.marks[ma.mark] : null; spacing: 1
                                  Rectangle { width: 230; height: 1; color: Tokens.line }
                                  Text { width: 230; wrapMode: Text.WordWrap; horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft; text: parent.m ? parent.m.title : ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                  Text { width: 230; wrapMode: Text.WordWrap; horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft; text: parent.m ? parent.m.text : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 } }
                         Text { objectName: "chartNote"; readonly property var note: ma.over ? (root.notes || [])[ma.at] : null
                                visible: !!note; width: Math.max(250, momentGrid.width); wrapMode: Text.WordWrap; horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft; text: !note ? "" : typeof note === "string" ? note : root.say(note); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8 }
                         Text { objectName: "chartPart"; visible: !!ma.part; width: Math.min(implicitWidth, 250); wrapMode: Text.WordWrap; text: ma.part ? (root.began > 0 ? root.whenPart(ma.part) + "\n" : "") + root.say(ma.part.text) + " · " + Tr.t("not counted") : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                         Repeater { model: ma.icon >= 0 ? root.icons[ma.icon].all.slice(0, 4) : []       // what happened here
                                    Text { objectName: "chartEvent"; width: Math.min(implicitWidth, 250); wrapMode: Text.WordWrap; text: (root.began > 0 ? root.whenEvent(modelData) + "\n" : "") + root.say(modelData.text); font.family: Tokens.font; font.pointSize: 8.6
                                           color: modelData.kind === "drop" || modelData.kind === "heat" ? Tokens.warnText : Tokens.text } } }
            }
        }
    }
}
