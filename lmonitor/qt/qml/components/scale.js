.pragma library
// The scale of a live chart (1.41.1): round, different numbers on its lines, all in one unit that fits the
// readings (B/s, KB/s, MB/s; bits: Kbps, Mbps). It wrote "1, 1, 0, 0 KB/s" before: 0.75 and 0.5 rounded.

function unitOf(top, unit) {                 // {k: how much one unit is in bytes a second, n: its name}
    if (unit === "bits") {
        var b = top * 8
        return b >= 1e6 ? {k: 1e6 / 8, n: "Mbps"} : b >= 1e3 ? {k: 1e3 / 8, n: "Kbps"} : {k: 1 / 8, n: "bps"}
    }
    return top >= 1048576 ? {k: 1048576, n: "MB/s"} : top >= 1024 ? {k: 1024, n: "KB/s"} : {k: 1, n: "B/s"}
}
// the smallest round step (1, 2, 2.5, 5 x 10^n) that needs at most `parts` parts
function step(span, parts, least) {
    var raw = Math.max(span / Math.max(1, parts), least || 0), p = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10))
    var set = [1, 2, 2.5, 5, 10]
    for (var i = 0; i < set.length; ++i) {
        var s = set[i] * p
        if (s >= raw * 0.999999 && !(least >= 1 && Math.abs(s - Math.round(s)) > 1e-9)) return s
    }
    return 10 * p
}
function decimals(s) { for (var d = 0; d < 3; ++d) if (Math.abs(s * Math.pow(10, d) - Math.round(s * Math.pow(10, d))) < 1e-6) return d; return 3 }
// lo / hi: what has to fit. o: {parts, kind: "net" / "", unit: "bytes" / "bits", suffix, least (smallest step), fixed}
// -> {lo, hi, ticks: [{v, t}]} from the bottom up
function nice(lo, hi, o) {
    var u = o.kind === "net" ? unitOf(hi, o.unit) : {k: 1, n: ""}
    var a = lo / u.k, b = hi / u.k
    if (!(b - a > 1e-6)) b = a + (o.kind === "net" ? 4 : 1)                      // nothing moves (an idle network): still a real scale
    var s = step(b - a, o.parts || 4, Math.max(o.least || 0, o.kind === "net" && u.k <= 1 ? 1 : 0))
    var from = Math.floor(a / s + 1e-9), to = Math.max(from + 1, o.fixed ? Math.round(b / s) : Math.ceil(b / s - 1e-9)), d = decimals(s), out = []
    for (var i = from; i <= to; ++i) out.push({v: i * s * u.k, t: (i * s).toFixed(d) + (o.kind === "net" ? " " + u.n : o.suffix || "")})
    return {lo: from * s * u.k, hi: to * s * u.k, ticks: out}
}
// one reading in its own unit: "640 B/s", "3.4 KB/s", "340 KB/s", "1.2 MB/s"
function net(v, unit) {
    var u = unitOf(v, unit), x = v / u.k
    return (x > 0 && x < 10 && u.k > 1 ? x.toFixed(1) : String(Math.round(x))) + " " + u.n
}
