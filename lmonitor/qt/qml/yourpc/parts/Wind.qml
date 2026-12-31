import QtQuick
import Lmonitor

// The warm air that leaves the PC (1.46.0: "flow on the lines"), drawn under the case: a soft light at the mouth of each vent, thin wavy lines
// that show the way the air takes, and bright comets that run out along them, fast at the vent and slower further out. How far and how fast =
// the fan's real speed; the colour and the strength of the light = the real temperature.
// Cheap on purpose. The light, the lines and a comet are ready pictures (qt/airart.py); what moves is a fixed set of small pictures on ways that
// are worked out beforehand, and Qt draws them in one go. No new objects while it runs, and each half of them takes its step on every other
// beat of the window (Motion): 30 a second at most. With animations off it is one still picture; a fan that stands still sends nothing
// out, and then nothing runs here either.
Item {
    id: w
    property var vents: []                  // {x, y: where the opening starts, len, dx, dy: the way out, reach, k: the fan's speed 0..1}
    readonly property color color: tint(shown)
    property real reveal: 1
    property var reading: null              // the readings `vents` come from: one that failed counts once, however often `vents` is worked out from it
    property int of: 0                      // which fan this is: the air of another one never stays
    readonly property int each: 10          // comets a vent can have: two on a line
    readonly property int count: live.length
    // a comet gets thinner and shorter until it is gone. Never by its opacity: Qt then sorts the whole map again for every step (measured:
    // four times the cost of the old dots)
    readonly property real gone: 0.001
    readonly property real heat: shown < -2 ? 0.5 : Math.max(0, Math.min(1, (shown + 1) / 2))       // cold air shows less
    visible: reveal > 0.004 && (busy || Motion.reduced)
    opacity: reveal
    property bool busy: false
    property var q: ({p: [], ways: [], far: [], late: [0, 1 / 60], miss: 0, cold: 0})

    // The colour turns at the limits of the numbers beside the map: teal, amber from "warm", orange from "hot". Amber is the colour the map
    // already gives to heat (the pipes): the numbers' pure yellow turns olive in a soft light (user, 2026-12-28). Between teal and amber it
    // goes over a pale peach, not through olive green.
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
        var way = [[-1, Tokens.ypIn], [-0.75, Motion.mix(Tokens.ypIn, Tokens.ypText, 0.6)], [-0.5, Motion.mix(Tokens.ypHeat, Tokens.ypText, 0.45)], [0, Tokens.ypHeat], [1, Tokens.ypHot]]
        if (t < -2) return Tokens.ypHot
        for (var i = 1; i < way.length - 1 && t > way[i][0]; ++i);
        return Motion.mix(way[i - 1][1], way[i][1], Math.max(0, t - way[i - 1][0]) / (way[i][0] - way[i - 1][0]))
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
    function high(v) { return v.k <= 0 ? 0 : v.reach * (0.45 + 0.55 * pace(v.k)) }          // how far the lines reach
    function lanes(v) { return Math.max(2, Math.min(v.dx ? 4 : 5, Math.round(v.len / 21))) }
    function wanted(v) { return v.k <= 0 ? 0 : 2 * lanes(v) }
    function blows() { return live.some(function (v) { return v.k > 0 }) }
    // how far a way lies beside its straight line at the part f of its length: the same as in airart.py, where the lines are drawn
    function off(f, i, n, side, m, reach, len) {
        var z = Math.max(0.6, Math.min(1.6, len / 112)), s = 0.67 * z * Math.min(1, reach / (88 * z)), k = (2.1 + i * 37 % 10 / 14) * (side ? 0.65 : 1)
        return Math.sin(f * k * Math.PI - i * 1.7 - m) * (1.5 + 7 * f) * (0.8 + i * 53 % 10 / 25) * s + ((i + 0.5) / n - 0.5) * 0.44 * len * f * f
               - (side ? 0.12 * reach * f * f : 0)          // warm air that leaves at the side rises a little
    }
    // A comet's way in 40 steps of time, worked out once: [how far of the length, how far beside the vent's start]. It slows down on its way.
    function way(v, m, i) {
        var out = [], n = lanes(v)
        for (var j = 0; j <= 41; ++j) { var f = 1 - Math.pow(1 - Math.min(1, j / 40), 1.8); out.push(f, 6 + (i + 0.5) / n * (v.len - 12) + off(f, i, n, v.dx !== 0, m, v.reach, v.len)) }
        return out
    }
    readonly property real tail: 0.2 * 40  // so many steps its end is behind its head
    // where a comet is now depends on its time alone: from the end to the head, both on its line
    function put(p, v, far) {
        var r = p.it, a = p.way, h = p.ph * 40, e = Math.max(0, h - tail), i = Math.floor(h), j = Math.floor(e), u = h - i, w0 = e - j
        i *= 2; j *= 2
        var s1 = (a[i] + (a[i + 2] - a[i]) * u) * far, o1 = a[i + 1] + (a[i + 3] - a[i + 1]) * u
        var s0 = (a[j] + (a[j + 2] - a[j]) * w0) * far, o0 = a[j + 1] + (a[j + 3] - a[j + 1]) * w0
        var ds = s1 - s0, d0 = o1 - o0, len = Math.sqrt(ds * ds + d0 * d0) + 1, side = v.dx !== 0
        var tall = p.tall * (1 - 0.6 * p.ph) * Math.min(1, p.ph / 0.06, (1 - p.ph) / 0.2)
        r.width = len; r.height = tall
        r.x = v.x + (side ? v.dx * (s0 + s1) : o0 + o1) / 2 - len / 2
        r.y = v.y + (side ? o0 + o1 : v.dy * (s0 + s1)) / 2 - tall / 2
        r.rotation = Math.atan2(side ? d0 : v.dy * ds, side ? v.dx * ds : d0) * 57.2958
        if (r.scale !== 1) r.scale = 1
    }
    function step(half, dt) {
        var some = false
        for (var i = half; i < q.p.length; i += 2) {
            var p = q.p[i], m = Math.floor(i / each), v = live[m]
            if (!p || !v || (!p.on && (v.k <= 0 || i % each >= 2 * q.n[m]))) continue
            if (!p.on) { p.on = true; p.ph = -p.wait }
            p.ph += dt * p.sp * (0.45 + 1.1 * pace(v.k))
            if (p.ph >= 1) { if (v.k > 0) p.ph -= 1; else { p.on = false; p.it.scale = gone; continue } }
            if (p.ph > 0) put(p, v, q.far[m]); else if (v.k <= 0) p.on = false
            some = true
        }
        q.on[half] = some
        if (half) return
        var rises = rise(dt)
        if (shown !== goal) turnTo(dt)
        if (!q.on[0] && !q.on[1] && !rises && !blows()) busy = false           // (the lines sink softly, too)
    }
    function look() { return live.map(function (v) { return [v.x, v.y, v.k > 0, Math.round(high(v))] }).join() }
    // The lines follow the fan softly; a picture that stands still has them at once. When a fan stops, the last comets run out first.
    function rise(dt) {
        var some = false
        for (var m = 0; m < air.count; ++m) {
            var h = air.itemAt(m), v = live[m], to = v ? high(v) : 0, was = q.far[m] || 0
            if (!h) continue
            if (dt && v && to === 0 && q.p.slice(m * each, (m + 1) * each).some(function (p) { return p && p.on })) { some = true; continue }
            q.far[m] = !dt || Math.abs(to - was) < 0.3 ? to : was + (to - was) * Math.min(1, dt * 2)
            h.high = q.far[m]
            some = some || q.far[m] !== to
        }
        return some
    }
    function fill() {                       // spread over their ways, as if the air had been moving for a while
        q.n = live.map(lanes); q.on = [true, true]; q.far = live.map(high)
        for (var i = 0; i < count * each; ++i) {
            var c = i % each, m = Math.floor(i / each), l = c >> 1, it = pool.itemAt(i), v = live[m]
            if (!it || !v) return
            var p = q.p[i] || (q.p[i] = {})
            p.it = it; p.on = false; it.scale = gone
            if (l >= q.n[m]) continue
            var key = [v.len, v.reach, v.dx, v.dy, m].join()
            if (p.key !== key) { p.key = key; p.way = way(v, m, l); p.sp = 0.85 + l * 29 % 10 / 30; p.tall = 7 * Math.max(0.8, Math.min(1.5, v.len / 112)); p.wait = (l * 0.37 + m * 0.21 + (c % 2) * 0.5) % 1 }
            if (v.k > 0) { p.on = true; p.ph = Math.max(0.05, 1 - p.wait); put(p, v, q.far[m]) }
        }
        q.p.length = count * each
        rise(0)
        busy = blows()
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
    onLiveChanged: {                        // new readings: the comets on their way go on and take the new speed
        if (pool.count !== count * each) return
        var was = q.still, now = Motion.reduced || Motion.resting ? look() : ""      // resting: another program is in front, often the one that sets the fans
        q.still = now
        if (q.p.length !== count * each || (now && now !== was)) { fill(); return }
        if (now) return                     // nothing moves: the same picture stays until the air really changes
        if (!busy && blows()) busy = true
    }
    Connections { target: Motion; enabled: w.visible
                  function onReducedChanged() { w.fill() }
                  function onRestingChanged() { w.q.still = Motion.resting ? w.look() : "" }
                  function onStepped(dt) {
                      var late = w.q.late
                      w.q.t += dt; late[0] += dt; late[1] += dt
                      for (var h = 0; h < 2; ++h) if (late[h] >= 0.0325) { w.step(h, Math.min(0.1, late[h])); late[h] = 0 }
                  } }

    // The pictures (qt/airart.py). Another colour = other pictures: the old ones stay until those are there (retainWhileLoading), or the air is
    // gone for a moment each time (user, 2026-12-28). Never painted here: a Canvas held the whole window up for a moment with every new
    // colour, and the fans stuttered.
    function art(what, full) { return "image://air/" + what + "/" + String(color).slice(-6) + "/" + Math.round(full * (0.55 + 0.45 * heat)) }
    Repeater {
        id: air
        model: w.count
        onCountChanged: w.rise(0)           // also when nothing moves: there is no later step that would show it
        Item {
            id: vent
            readonly property var v: w.live[index] || ({x: 0, y: 0, len: 10, dx: 1, dy: 0, reach: 10, k: 0})
            property real high: 0
            readonly property int room: Math.round(0.11 * Math.round(v.len) + 10)      // airart.py margin()
            x: v.x + (v.dx ? 0 : v.len / 2); y: v.y + (v.dx ? v.len / 2 : 0); visible: high > 0.5
            rotation: v.dx ? 0 : 90 * v.dy; transformOrigin: Item.TopLeft
            Image {                         // painted as if it went to the right; to the left it is mirrored, so that it still rises
                width: Math.min(vent.high, vent.v.len * 0.42); height: vent.v.len * 1.25; x: vent.v.dx < 0 ? -width : 0; y: -height / 2
                mirror: vent.v.dx < 0; smooth: true; retainWhileLoading: true; source: w.art("glow", (Tokens.light ? 26 : 20) * (0.5 + w.heat))
            }
            Image {
                width: vent.high; height: vent.v.len + 2 * vent.room; x: vent.v.dx < 0 ? -width : 0; y: -height / 2
                mirror: vent.v.dx < 0; smooth: true; retainWhileLoading: true
                source: w.art("lines-" + Math.round(vent.v.reach) + "-" + Math.round(vent.v.len) + "-" + (vent.v.dx ? 1 : 0) + "-" + index, Tokens.light ? 60 : 42)
            }
        }
    }
    Repeater {
        id: pool
        model: w.count * w.each
        onCountChanged: w.fill()
        Image { width: 20; height: 5; scale: w.gone; smooth: true; retainWhileLoading: true; source: w.art(Tokens.light ? "streak" : "comet", 100) }
    }
}
