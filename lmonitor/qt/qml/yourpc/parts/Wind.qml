import QtQuick
import Lmonitor

// The warm air that leaves the PC (1.44.0, approved picture "2" of docs/PROPOSALS.md P20), drawn under the case: a soft warm haze behind each
// vent and long bent wisps that rise through it. How far, how many and how fast = the fan's real speed; the colour = the real temperature.
// Cheap on purpose. The haze and three wisps are painted once (again only for another colour); what moves is a fixed set of these
// small pictures, which Qt draws in one go. No new objects while it runs, and each half of them takes its step on every other beat
// of the window (Motion): 30 a second at most. With animations off it is one still picture; a fan that stands still sends nothing
// out, and then nothing runs here either.
Item {
    id: w
    property var vents: []                  // {x, y: where the opening starts, len, dx, dy: the way out, reach, k: the fan's speed 0..1, deep: how much of a wisp the case can hide}
    readonly property color color: tint(shown)
    property real reveal: 1
    readonly property int each: 13          // wisps a vent can have
    readonly property int kinds: 3
    readonly property real wl: 52           // the longest wisp, and how wide its bend is
    readonly property real ww: 14
    readonly property int count: live.length
    // a wisp gets thinner and shorter until it is gone. Never by its opacity: Qt then sorts the whole map again for every step (measured:
    // four times the cost of the old dots; like this it is less than theirs)
    readonly property real gone: 0.001
    visible: reveal > 0.004 && (busy || Motion.reduced)
    opacity: reveal
    property bool busy: false
    property var q: ({p: [], late: [0, 1 / 60], t: 0, want: [], miss: 0, cold: 0})

    // The colour starts to turn at the limits of the numbers beside the map: amber from "warm", red from "hot", orange half way. Amber is the
    // colour the map already gives to heat (the pipes): the numbers' pure yellow turns olive in a soft haze (user, 2026-12-28).
    // Below "warm" it goes over a pale peach, not through olive green, to teal and further down to blue.
    function level(temps) {                 // [[°C, kind], ...]: the hottest part by its own limits, -2..1 (0 = warm, 1 = hot); -9 = unknown
        var top = -9
        ;(temps || []).forEach(function (a) {
            if (a[0] === null || a[0] === undefined || isNaN(a[0])) return
            var l = Tokens.tempLimits[a[1]]
            top = Math.max(top, Math.max(-2, Math.min(1, (a[0] - l[2]) / (l[1] - l[2]))))
        })
        return top
    }
    function tint(t) {
        var way = [[-2, Tokens.ypRead], [-1, Tokens.ypIn], [-0.75, Motion.mix(Tokens.ypIn, Tokens.ypText, 0.6)], [-0.5, Motion.mix(Tokens.ypHeat, Tokens.ypText, 0.45)], [0, Tokens.ypHeat], [0.5, Tokens.ypHot], [1, Tokens.tempHot]]
        if (t < -2) return Tokens.ypHot
        for (var i = 1; i < way.length - 1 && t > way[i][0]; ++i);
        return Motion.mix(way[i - 1][1], way[i][1], (t - way[i - 1][0]) / (way[i][0] - way[i - 1][0]))
    }
    // a processor jumps by ten degrees and back within a second: the air follows over a few readings, and is painted again only for a visible step
    property var temps: []
    property real warmth: -9
    property real shown: -9
    onTempsChanged: {
        var t = level(temps)
        if (t < -2) { if (++q.cold > 4) warmth = shown = -9; return }
        q.cold = 0
        warmth = warmth < -2 ? t : warmth + (t - warmth) * 0.3
        if (shown < -2 || Math.abs(warmth - shown) >= 0.1) shown = warmth
    }
    // the part of the full speed fans really work in (25 to 85 %), spread over the whole effect: 2800 and 3600 rpm must look different
    function pace(k) { return Math.max(0, Math.min(1, (k - 0.25) / 0.6)) }
    function high(v) { return v.k <= 0 ? 0 : v.reach * (0.22 + 0.78 * pace(v.k)) }          // how far the haze reaches
    function wanted(v) { return v.k <= 0 ? 0 : Math.max(1, Math.round((4 + (each - 4) * pace(v.k)) * Math.min(1, v.len / 100))) }
    // a new wisp: where along the opening, how far it gets and how long that takes
    function born(p, v, n, age) {
        var f = pace(v.k)
        p.u = ((n * 5 + 2) % each + 0.2 + 0.6 * Math.random()) / each - 0.5
        p.far = high(v) * (0.85 + 0.25 * Math.random())
        p.v = 12 + 100 * f
        p.len = Math.min(wl, p.far * (0.55 + 0.2 * Math.random())); p.it.width = p.len
        p.life = p.far / (0.8 * p.v)
        p.age = age * p.life; p.turn = 6.28 * Math.random(); p.on = true
    }
    // where it is now depends on its age alone: it slows down on its way, leans outwards and sways. Its head starts at the opening
    // (what is still behind it lies under the case) and has gone before it gets to the end of the vent's reach.
    function put(p, v, t) {
        var r = p.it, k = p.age / p.life
        var s = p.far * (k - 0.2 * k * k) / 0.8, sway = Math.sin(p.turn + t * 2.2 + s * 0.06) * Math.min(1, s / 14)
        var len = v.deep === undefined ? p.len : Math.max(1, Math.min(p.len, s + v.deep))      // it grows out of a shallow opening
        if (r.width !== len) r.width = len
        var out = s - len / 2, side = (p.u + 0.5) * (v.len - 12) + 6 + p.u * 0.3 * s + 2 * sway, lean = (p.u * 0.3 + 0.12 * sway) * 57.3
        var turn = v.dx > 0 ? lean : v.dx < 0 ? 180 - lean : lean - 90
        r.x = v.x + (v.dx ? v.dx * out : side) - len / 2; r.y = v.y + (v.dx ? side : v.dy * out) - 16
        if (Math.abs(r.rotation - turn) > 1.5) r.rotation = turn
        var z = Math.min(1, 1.9 * (1 - k)); r.scale = z < 0.2 ? gone : z          // smaller, it is only a dot
    }
    function step(half, dt) {
        var some = false
        for (var i = 0; i < q.p.length; ++i) {
            var p = q.p[i], m = Math.floor(i / each), v = live[m], n = i % each
            if (!p || !v) continue
            if (n % 2 === half) {
                if (!p.on) { if (n >= q.want[m]) continue; born(p, v, n, 0) }
                p.age += dt
                if (p.age >= p.life) { p.on = false; p.it.scale = gone; some = some || n < q.want[m]; continue }
                put(p, v, q.t)
            }
            some = some || p.on
        }
        if (half === 0 && rise(dt)) some = true
        if (!some) busy = false
    }
    function look() { return live.map(function (v) { return [v.x, v.y, wanted(v), Math.round(high(v))] }).join() }
    // the haze follows the fan softly; a picture that stands still has it at once
    function rise(dt) {
        var some = false
        for (var m = 0; m < haze.count; ++m) {
            var h = haze.itemAt(m), to = live[m] ? high(live[m]) : 0
            if (!h) continue
            h.high = !dt || Math.abs(to - h.high) < 0.3 ? to : h.high + (to - h.high) * Math.min(1, dt * 2)
            some = some || h.high !== to
        }
        return some
    }
    function fill() {                       // spread over the way, as if the air had been moving for a while
        q.want = live.map(wanted)
        for (var i = 0; i < count * each; ++i) {
            var n = i % each, m = Math.floor(i / each), it = pool.itemAt(i), v = live[m]
            if (!it || !v) return
            var p = q.p[i] || (q.p[i] = {})
            p.it = it
            if (n < q.want[m]) { born(p, v, n, (n + 0.6) / q.want[m]); put(p, v, 0) } else { p.on = false; it.scale = gone }
        }
        q.p.length = count * each
        rise(0)
        busy = q.want.some(function (c) { return c > 0 })
    }
    // one reading of the fans that fails is not a fan that stops: the air stays as it was for up to four readings
    property var live: []
    onVentsChanged: {
        if (!vents.length && live.length && ++q.miss <= 4) return
        q.miss = 0; live = vents
    }
    onLiveChanged: {                        // new readings: the wisps on their way go on, the next ones follow the new speed
        if (pool.count !== count * each) return
        var was = q.still, now = Motion.reduced || Motion.resting ? look() : ""      // resting: another program is in front, often the one that sets the fans
        q.still = now
        if (q.p.length !== count * each || (now && now !== was)) { fill(); return }
        if (now) return                     // nothing moves: the same picture stays until the air really changes
        q.want = live.map(wanted)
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

    // the painted wisps, and the haze as the last one. Another colour = new pictures: the old ones stay until those are there (retainWhileLoading),
    // or the air is gone for a moment each time (user, 2026-12-28)
    property var art: []
    Canvas {
        id: brush
        width: 2 * w.wl; height: 64; opacity: 0; renderStrategy: Canvas.Immediate
        readonly property color ink: w.color
        onInkChanged: requestPaint()
        onAvailableChanged: requestPaint()
        onPaint: {
            var c = getContext("2d"), out = [], ww = 2 * w.ww
            ;[[1, 0], [-1, 0.5], [0.8, 1.1]].forEach(function (a) {           // one soft bend each: thin at its end, full in the middle, thin at its head
                c.reset(); c.lineCap = "round"
                var n = 30, was = null
                for (var j = 0; j <= n; ++j) {
                    var f = j / n, x = 4 + (width - 8) * f, y = 32 + a[0] * 0.3 * ww * Math.sin(f * 3.8 + a[1])
                    if (was) { var b = Math.sin(3.1416 * Math.min(1, 0.06 + 0.94 * f)); c.lineWidth = 1.2 + 3 * b
                               c.strokeStyle = Qt.rgba(ink.r, ink.g, ink.b, Math.min(1, 1.5 * b)); c.beginPath(); c.moveTo(was[0], was[1]); c.lineTo(x, y); c.stroke() }
                    was = [x, y]
                }
                out.push(toDataURL("image/png"))
            })
            c.reset()                       // the haze: strong at the vent (left), nothing at its far end and softer to both sides
            var top = Tokens.light ? 0.4 : 0.36
            for (var i = 0; i < width; i += 2) for (var k = 0; k < 64; k += 2) {
                var u = 1 - (i + 1) / width, e = Math.min(1, Math.min(k + 1, 63 - k) / (4 + 12 * (1 - u)))
                c.fillStyle = Qt.rgba(ink.r, ink.g, ink.b, top * u * u * e * e * (3 - 2 * e)); c.fillRect(i, k, 2, 2)
            }
            out.push(toDataURL("image/png"))
            c.reset(); w.art = out
        }
    }
    Repeater {
        id: haze
        model: w.count
        onCountChanged: w.rise(0)           // also when nothing moves: there is no later step that would show it
        Image {                             // painted as if it went to the right; turned the way out of its vent
            readonly property var v: w.live[index] || ({x: 0, y: 0, len: 0, dx: 1, dy: 0})
            property real high: 0
            width: high; height: v.len + 8; visible: high > 0.5; smooth: true; retainWhileLoading: true; source: w.art[w.kinds] || ""
            x: v.x + (v.dx ? 0 : v.len / 2); y: v.y + (v.dx ? v.len / 2 : 0) - height / 2
            transformOrigin: Item.Left; rotation: v.dx > 0 ? 0 : v.dx < 0 ? 180 : 90 * v.dy
        }
    }
    Repeater {
        id: pool
        model: w.count * w.each
        onCountChanged: w.fill()
        Image { width: w.wl; height: 32; scale: w.gone; smooth: true; retainWhileLoading: true; source: w.art[index % w.kinds] || "" }
    }
}
