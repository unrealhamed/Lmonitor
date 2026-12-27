import QtQuick
import Lmonitor

// The warm air that leaves the PC (1.44.0, approved picture "D"), drawn under the case: short bent streaks come out of each vent, drift a little to the
// side and thin out a short way behind it. How many, how fast and how far = the fan's real speed; the colour = the real temperature.
// Cheap on purpose. A few wisps of streaks are painted once (again only for another colour); what moves is a fixed set of these
// small pictures, which Qt draws in one go. No new objects while it runs, and each half of them takes its step on every other beat
// of the window (Motion): 30 a second at most. With animations off it is one still picture; a fan that stands still sends nothing
// out, and then nothing runs here either.
Item {
    id: w
    property var vents: []                  // {x, y: where the opening starts, len, dx, dy: the way out, reach, k: the fan's speed 0..1}
    property color color: Tokens.ypHot
    property real reveal: 1
    readonly property int each: 7           // wisps a vent can have
    readonly property int kinds: 3
    readonly property real wl: 34           // a wisp: so long, so wide
    readonly property real ww: 24
    readonly property int count: vents.length
    // a wisp gets thinner and shorter until it is gone. Never by its opacity: Qt then sorts the whole map again for every step (measured:
    // four times the cost of the old dots; like this it is less than theirs)
    readonly property real gone: 0.001
    visible: reveal > 0.004 && (busy || Motion.reduced)
    opacity: reveal
    property bool busy: false
    property var q: ({p: [], late: [0, 1 / 60], t: 0, want: []})

    // the same colours as the numbers beside the map, at the same limits: yellow from "warm", red from "hot", orange half way.
    // Below "warm" it goes over to teal, which it is from as far below as "hot" lies above
    function heat(temps) {                  // [[°C, kind], ...]: the hottest part, measured by its own limits; unknown = the plain hot colour
        var top = -9
        temps.forEach(function (a) {
            if (a[0] === null || a[0] === undefined || isNaN(a[0])) return
            var l = Tokens.tempLimits[a[1]]
            top = Math.max(top, Math.max(-1, Math.min(1, (a[0] - l[2]) / (l[1] - l[2]))))
        })
        if (top < -1) return Tokens.ypHot
        top = Math.round(top * 10) / 10     // small steps: the wisps are not painted again for every tenth of a degree
        return top <= 0 ? Motion.mix(Tokens.ypIn, Tokens.tempWarm, top + 1)
             : top <= 0.5 ? Motion.mix(Tokens.tempWarm, Tokens.ypHot, 2 * top) : Motion.mix(Tokens.ypHot, Tokens.tempHot, 2 * top - 1)
    }
    // the part of the full speed fans really work in (15 to 85 %), spread over the whole effect: 2000 and 4000 rpm must look different
    function pace(k) { return Math.max(0, Math.min(1, (k - 0.15) / 0.7)) }
    function wanted(v) { return v.k <= 0 ? 0 : Math.max(1, Math.round((1 + (each - 1) * pace(v.k)) * Math.min(1, v.len / 80))) }
    // a new wisp: where along the opening, how far it gets and how long that takes
    function born(p, v, n, age) {
        var f = pace(v.k)
        p.u = (n * 3 % each + Math.random()) / each - 0.5
        p.far = v.reach * (0.4 + 0.6 * f) * (0.85 + 0.15 * Math.random())
        p.v = 13 + 62 * f
        p.life = p.far / (0.8 * p.v)
        p.age = age * p.life; p.turn = 6.28 * Math.random(); p.on = true
    }
    // where it is now depends on its age alone: it slows down on its way, leans outwards and sways. Its head starts at the opening
    // (what is still behind it lies under the case) and has gone before it gets to the end of the vent's reach.
    function put(p, v, t) {
        var r = p.it, k = p.age / p.life
        var s = p.far * (k - 0.2 * k * k) / 0.8, sway = Math.sin(p.turn + t * 2.2 + s * 0.06) * Math.min(1, s / 14)
        var out = s - wl / 2, side = (p.u + 0.5) * (v.len - 12) + 6 + p.u * 0.42 * s + 2.5 * sway, lean = (p.u * 0.42 + 0.16 * sway) * 57.3
        var turn = v.dx > 0 ? lean : v.dx < 0 ? 180 - lean : lean - 90
        r.x = v.x + (v.dx ? v.dx * out : side) - wl / 2; r.y = v.y + (v.dx ? side : v.dy * out) - ww / 2
        if (Math.abs(r.rotation - turn) > 1.5) r.rotation = turn
        r.scale = Math.max(gone, Math.min(1, 1.9 * (1 - k)))
    }
    function step(half, dt) {
        var some = false
        for (var i = 0; i < q.p.length; ++i) {
            var p = q.p[i], m = Math.floor(i / each), v = vents[m], n = i % each
            if (!p || !v) continue
            if (n % 2 === half) {
                if (!p.on) { if (n >= q.want[m]) continue; born(p, v, n, 0) }
                p.age += dt
                if (p.age >= p.life) { p.on = false; p.it.scale = gone; some = some || n < q.want[m]; continue }
                put(p, v, q.t)
            }
            some = some || p.on
        }
        if (!some) busy = false
    }
    function look() { return vents.map(function (v) { return [v.x, v.y, wanted(v)] }).join() }
    function fill() {                       // spread over the way, as if the air had been moving for a while
        q.want = vents.map(wanted)
        for (var i = 0; i < count * each; ++i) {
            var n = i % each, m = Math.floor(i / each), it = pool.itemAt(i), v = vents[m]
            if (!it || !v) return
            var p = q.p[i] || (q.p[i] = {})
            p.it = it
            if (n < q.want[m]) { born(p, v, n, (n + 0.6) / q.want[m]); put(p, v, 0) } else { p.on = false; it.scale = gone }
        }
        q.p.length = count * each
        busy = q.want.some(function (c) { return c > 0 })
    }
    onVentsChanged: {                       // new readings: the wisps on their way go on, the next ones follow the new speed
        if (pool.count !== count * each) return
        var was = q.still, now = Motion.reduced || Motion.resting ? look() : ""      // resting: another program is in front, often the one that sets the fans
        q.still = now
        if (q.p.length !== count * each || (now && now !== was)) { fill(); return }
        if (now) return                     // nothing moves: the same picture stays until the air really changes
        q.want = vents.map(wanted)
        if (!busy && q.want.some(function (c) { return c > 0 })) busy = true
    }
    Connections { target: Motion; enabled: w.visible
                  function onReducedChanged() { w.fill() }
                  function onRestingChanged() { w.q.still = Motion.resting ? w.look() : "" }
                  function onStepped(dt) {
                      var late = w.q.late
                      w.q.t += dt; late[0] += dt; late[1] += dt
                      for (var h = 0; h < 2; ++h) if (late[h] >= 0.0325) { w.step(h, Math.min(0.1, late[h])); late[h] = 0 }
                  } }

    property var art: []                    // the painted wisps
    Canvas {
        id: brush
        width: 2 * w.wl; height: 2 * w.ww; opacity: 0; renderStrategy: Canvas.Immediate
        readonly property color ink: w.color
        onInkChanged: requestPaint()
        onAvailableChanged: requestPaint()
        // each streak: from, to, the bend, how strong. One side of the middle, the other, near it
        readonly property var way: [[[1, 4, 24, 5, 0.9, 1], [10, 12, 33, 12, -1.1, 0.85], [0, 19, 19, 20, 0.7, 0.6]],
                                    [[4, 7, 29, 5, -0.9, 0.9], [0, 14, 20, 15, 1, 0.65], [12, 20, 33, 19, -0.8, 1]],
                                    [[8, 3, 28, 3, 0.8, 0.6], [2, 11, 27, 12, 1.2, 1], [9, 20, 31, 21, -0.8, 0.75]]]
        onPaint: {
            var c = getContext("2d"), out = []
            for (var i = 0; i < w.kinds; ++i) {
                c.reset(); c.lineWidth = 3.2
                way[i].forEach(function (a) {
                    var n = 14, x0 = 2 * a[0], y0 = 2 * a[1]
                    for (var j = 1; j <= n; ++j) {      // clear at its end, full at its head
                        var f = j / n, x = 2 * (a[0] + (a[2] - a[0]) * f), y = 2 * (a[1] + (a[3] - a[1]) * f + a[4] * Math.sin(f * 3.14))
                        c.strokeStyle = Qt.rgba(ink.r, ink.g, ink.b, a[5] * f * Math.sqrt(f)); c.beginPath(); c.moveTo(x0, y0); c.lineTo(x, y); c.stroke(); x0 = x; y0 = y
                    }
                })
                out.push(toDataURL("image/png"))
            }
            c.reset(); w.art = out
        }
    }
    Repeater {
        id: pool
        model: w.count * w.each
        onCountChanged: w.fill()
        Image { width: w.wl; height: w.ww; scale: w.gone; smooth: true; source: w.art[index % w.kinds] || "" }
    }
}
