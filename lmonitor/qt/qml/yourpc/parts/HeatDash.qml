import QtQuick
import Lmonitor
import "../draw.js" as D

// Short bright dashes running along a line: heat moving through a pipe, air pushed by a fan. d may hold several lines.
// 1.43.0: the dashed line is cut a few times ahead of time, each time a little further along; what moves is only which of these
// still pictures is seen, one fading into the next. (Before, each of ~95 dashes was moved and turned by itself, step by step.)
Item {
    id: h
    property string d: ""
    property color color: Tokens.ypDash
    property real sw: 2
    property real dashLen: 5
    property real gapLen: 15
    property real speed: 36                 // units a second
    readonly property real period: dashLen + gapLen
    readonly property int cuts: Math.max(4, Math.round(period / Math.max(1.4, dashLen / 3)))
    property real run: 0                    // how far everything has moved, 0 .. cuts
    readonly property bool on: !Motion.reduced && d !== ""      // off = the dashes are not even made
    readonly property var ways: on ? D.lines(d) : []           // cut by our own D.dashes: Qt's dashes left a white crumb beside a bend
    property int seen: -1
    visible: on
    function put() {
        var n = Math.floor(run) % cuts, k = run - Math.floor(run), a = still.itemAt(n), b = still.itemAt((n + 1) % cuts), i, s
        if (!a || !b) return
        if (n !== seen) { seen = n; for (i = 0; i < still.count; ++i) { s = still.itemAt(i); if (s && s !== a && s !== b) s.opacity = 0 } }
        a.opacity = Math.min(1, 2 * (1 - k)); b.opacity = Math.min(1, 2 * k)
    }
    Connections { target: Motion; enabled: h.visible
                  function onStepped(dt) { h.run = (h.run + dt * h.speed * h.cuts / h.period) % h.cuts; h.put() } }
    onCutsChanged: seen = -1
    Repeater {
        id: still
        model: h.on ? h.cuts : 0
        onItemAdded: h.seen = -1
        Sketch { d: D.dashes(h.ways, Math.max(0.05, h.dashLen - h.sw), h.period, index * h.period / h.cuts); stroke: h.color; sw: h.sw; opacity: 0; visible: opacity > 0 }
    }
}
