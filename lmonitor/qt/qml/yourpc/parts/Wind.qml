import QtQuick
import Lmonitor

// The warm air that leaves the PC (1.44.0), drawn under the case: a soft warm haze behind each
// vent and long bent wisps that rise through it. How far, how many and how fast = the fan's real speed; the colour = the real temperature.
// Cheap on purpose. The haze and three wisps are ready pictures (qt/airart.py); what moves is a fixed set of these
// small pictures, which Qt draws in one go. No new objects while it runs, and each half of them takes its step on every other beat
// of the window (Motion): 30 a second at most. With animations off it is one still picture; a fan that stands still sends nothing
// out, and then nothing runs here either.
Item {
    id: w
    property var vents: []                  // {x, y: where the opening starts, len, dx, dy: the way out, reach, k: the fan's speed 0..1, deep: how much of a wisp the case can hide}
    readonly property color color: tint(shown)
    property real reveal: 1
    property var reading: null              // the readings `vents` come from: one that failed counts once, however often `vents` is worked out from it
    property int of: 0                      // which fan this is: the air of another one never stays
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
    // Three calm colours, the same limits as the numbers: cool, warm, hot (1.46.0). Before, the colour followed every reading and a processor
    // jumps all the time: 11 to 14 other colours a minute in the author's own games. Now a slow mean decides, a colour is left only when it is
    // clearly cooler again, and the next one comes in within a second.
    property var temps: []
    property real warmth: -9
    property real goal: -9                  // the colour it goes to: -1 cool, 0 warm, 1 hot
    property real shown: -9
    onTempsChanged: {
        var t = level(temps)
        if (t < -2) { if (++q.cold > 4) warmth = goal = shown = -9; return }
        q.cold = 0
        warmth = warmth < -2 ? t : warmth + (t - warmth) * 0.06
        var to = warmth >= 0.95 ? 1 : warmth >= 0 ? 0 : -1
        if (goal < -2 || to > goal || warmth < goal - 0.3) goal = to
        if (shown < -2 || !busy || !Motion.moving) shown = goal
    }
    function turnTo(dt) { q.fade = (q.fade || 0) + dt; if (q.fade < 0.09) return; q.fade = 0
                          shown = Math.abs(goal - shown) <= 0.1 ? goal : Math.round((shown + (goal > shown ? 0.1 : -0.1)) * 10) / 10 }
    // the part of the full speed fans really work in (25 to 85 %), spread over the whole effect: 2800 and 3600 rpm must look different
    function pace(k) { return Math.max(0, Math.min(1, (k - 0.25) / 0.6)) }
    function high(v) { return v.k <= 0 ? 0 : v.reach * (0.22 + 0.78 * pace(v.k)) }          // how far the haze reaches
    function wanted(v) { return v.k <= 0 ? 0 : Math.max(1, Math.round((4 + (each - 4) * pace(v.k)) * Math.min(1, v.len / 100))) }
    // by chance; in a picture that stands still always the same, or its wisps would jump about with every reading
    function some(n, i) { return Motion.reduced || Motion.resting ? (n * 7 + i * 3) % 10 / 10 : Math.random() }
    // a new wisp: where along the opening, how far it gets and how long that takes
    function born(p, v, n, age) {
        var f = pace(v.k)
        p.u = ((n * 5 + 2) % each + 0.2 + 0.6 * some(n, 0)) / each - 0.5
        p.far = high(v) * (0.85 + 0.25 * some(n, 1))
        p.v = 10 + 46 * f
        p.len = Math.min(wl, p.far * (0.62 + 0.2 * some(n, 2))); p.it.width = p.len
        p.life = p.far / (0.8 * p.v)
        p.age = age * p.life; p.turn = 6.28 * some(n, 3); p.on = true
    }
    // where it is now depends on its age alone: it slows down on its way, leans outwards and sways. Its head starts at the opening
    // (what is still behind it lies under the case) and has gone before it gets to the end of the vent's reach.
    function put(p, v, t) {
        var r = p.it, k = p.age / p.life
        var s = p.far * (k - 0.2 * k * k) / 0.8, sway = Math.sin(p.turn + t * 2.2 + s * 0.06) * Math.min(1, s / 14)
        var len = v.deep === undefined ? p.len : Math.max(1, Math.min(p.len, s + v.deep))      // it grows out of a shallow opening
        // its bend shrinks with its length: before (1.44.0) a short one kept the whole bend and looked like a worm (1.46.0)
        var tall = 5 + 27 * p.len / wl
        if (r.width !== len) r.width = len
        if (r.height !== tall) r.height = tall
        var out = s - len / 2, side = (p.u + 0.5) * (v.len - 12) + 6 + p.u * 0.3 * s + 2 * sway, lean = (p.u * 0.3 + 0.12 * sway) * 57.3
        var turn = v.dx > 0 ? lean : v.dx < 0 ? 180 - lean : lean - 90
        r.x = v.x + (v.dx ? v.dx * out : side) - len / 2; r.y = v.y + (v.dx ? side : v.dy * out) - tall / 2
        r.rotation = turn                   // every step: in steps of its own its ends jumped (1.46.0)
        var z = Math.min(1, 2.4 * (1 - k)); r.scale = z < 0.2 ? gone : z          // smaller, it is only a dot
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
        if (half === 0 && shown !== goal) turnTo(dt)
        if (!some && half === 0) busy = false           // (only this half looks at the haze: it sinks softly, too)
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
        if (!vents.length && live.length) {
            if (reading === null || q.seen !== reading) ++q.miss
            q.seen = reading
            if (q.miss <= 4) return
        }
        q.miss = 0; live = vents
    }
    onOfChanged: { q.miss = 4; q.seen = null; if (!vents.length) live = vents }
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

    // The pictures (qt/airart.py): the wisps, and the haze as the last one. Another colour = other pictures: the old ones stay until those are
    // there (retainWhileLoading), or the air is gone for a moment each time (user, 2026-12-28). Never painted here: a Canvas held the whole
    // window up for a moment with every new colour, and the fans stuttered.
    function art(n) { return "image://air/" + n + "/" + String(color).slice(-6) + "/" + (n < kinds ? Tokens.light ? 75 : 62 : Tokens.light ? 40 : 36) }
    Repeater {
        id: haze
        model: w.count
        onCountChanged: w.rise(0)           // also when nothing moves: there is no later step that would show it
        Image {                             // painted as if it went to the right; turned the way out of its vent
            readonly property var v: w.live[index] || ({x: 0, y: 0, len: 0, dx: 1, dy: 0})
            property real high: 0
            width: high; height: v.len + 8; visible: high > 0.5; smooth: true; retainWhileLoading: true; source: w.art(w.kinds)
            x: v.x + (v.dx ? 0 : v.len / 2); y: v.y + (v.dx ? v.len / 2 : 0) - height / 2
            transformOrigin: Item.Left; rotation: v.dx > 0 ? 0 : v.dx < 0 ? 180 : 90 * v.dy
        }
    }
    Repeater {
        id: pool
        model: w.count * w.each
        onCountChanged: w.fill()
        Image { width: w.wl; height: 32; scale: w.gone; smooth: true; retainWhileLoading: true; source: w.art(index % w.kinds) }
    }
}
