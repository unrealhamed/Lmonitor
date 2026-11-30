.pragma library
// The launch intro's timing, the same as CSS: cubic-bezier easing curves and keyframes.
// Everything in the intro is a function of one clock t (seconds since the start).

function clamp(x, a, b) { return Math.max(a, Math.min(b, x)) }

// CSS cubic-bezier(x1, y1, x2, y2) at progress p (0..1)
function bezier(x1, y1, x2, y2, p) {
    if (p <= 0) return 0
    if (p >= 1) return 1
    var t = p
    for (var i = 0; i < 8; ++i) {                    // solve x(t) = p (Newton)
        var x = ((1 - 3 * x2 + 3 * x1) * t + (3 * x2 - 6 * x1)) * t * t + 3 * x1 * t
        var dx = (3 * (1 - 3 * x2 + 3 * x1) * t + 2 * (3 * x2 - 6 * x1)) * t + 3 * x1
        if (Math.abs(dx) < 1e-6) break
        t -= (x - p) / dx
        t = clamp(t, 0, 1)
    }
    return ((1 - 3 * y2 + 3 * y1) * t + (3 * y2 - 6 * y1)) * t * t + 3 * y1 * t
}
// named curves of the reference
var C = {
    out:    [0.2, 0.85, 0.25, 1],   // cubic-bezier(.2,.85,.25,1)
    pop:    [0.2, 1.5, 0.4, 1],
    inout:  [0.6, 0, 0.4, 1],
    letter: [0.2, 0.9, 0.3, 1.2],
    line:   [0.6, 0, 0.2, 1],
    fly:    [0.16, 1, 0.3, 1],
    view:   [0.55, 0, 0.25, 1],
    open:   [0.45, 0, 0.25, 1],
    ring:   [0.2, 0.7, 0.3, 1],
    kfly:   [0.35, 0, 0.6, 1],
    keyoff: [0.5, 0, 0.75, 0],
    scan:   [0.5, 0, 0.3, 1],
    cam:    [0.65, 0, 0.35, 1],
    ease:   [0.25, 0.1, 0.25, 1],   // CSS "ease"
    easeout:[0, 0, 0.58, 1]
}
function ez(name, p) { var c = C[name]; return bezier(c[0], c[1], c[2], c[3], p) }
// progress (0..1) of an animation that starts at `start` and lasts `dur`, eased
function prog(t, start, dur, name) { var p = clamp((t - start) / dur, 0, 1); return name ? ez(name, p) : p }
function lerp(a, b, k) { return a + (b - a) * k }
// keyframes [[0, v0], [0.42, v1], ...] (offset 0..1); the curve applies inside each segment, like CSS
function frames(kf, p, name) {
    p = clamp(p, 0, 1)
    for (var i = 1; i < kf.length; ++i) {
        if (p <= kf[i][0]) {
            var a = kf[i - 1], b = kf[i], k = (p - a[0]) / Math.max(1e-6, b[0] - a[0])
            if (name) k = ez(name, k)
            if (typeof a[1] === "number") return lerp(a[1], b[1], k)
            var out = []
            for (var j = 0; j < a[1].length; ++j) out.push(lerp(a[1][j], b[1][j], k))
            return out
        }
    }
    return kf[kf.length - 1][1]
}
