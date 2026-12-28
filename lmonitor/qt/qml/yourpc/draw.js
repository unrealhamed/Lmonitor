.pragma library
// Path strings for the Your PC drawing (SVG path syntax, read by QtQuick.Shapes PathSvg).
// Everything is built once per part (not per frame).

function f(v) { return Math.round(v * 10) / 10 }

// fan blades around (cx, cy): thin swept blades like a real laptop / graphics card fan. Each
// blade follows a curved center line from the hub to the rim; it is widest near the hub and
// its leading edge is rounder than its trailing edge.
function blades(cx, cy, r, n) { return blade(cx, cy, r, n, false) }
// ... only their leading edges, where the light falls
function bladeEdges(cx, cy, r, n) { return blade(cx, cy, r, n, true) }
function blade(cx, cy, r, n, edge) {
    var hub = 0.34, tip = 0.965, sweep = 0.62, steps = 16
    function f(v) { return Math.round(v * 100) / 100 }          // finer than elsewhere: these lines turn, a corner in them is seen
    var out = ""
    for (var k = 0; k < n; ++k) {
        var base = k * 2 * Math.PI / n
        var lead = [], trail = []
        for (var i = 0; i <= steps; ++i) {
            var t = i / steps
            var rr = hub + (tip - hub) * t
            var th = base + sweep * Math.pow(t, 1.25)
            var w = (0.40 / n * 2 * Math.PI) * (1 - 0.45 * t) * (0.55 + 0.45 * Math.sin(Math.PI * Math.min(1, t * 1.15 + 0.1)))
            lead.push([th + w * 0.55, rr])
            trail.push([th - w * 0.45, rr])
        }
        function pt(q) {                       // angle 0 = straight up, turning clockwise
            return f(cx + Math.sin(q[0]) * q[1] * r) + "," + f(cy - Math.cos(q[0]) * q[1] * r)
        }
        if (edge) { out += "M" + lead.slice(1, -1).map(pt).join(" L") + " "; continue }
        out += "M" + pt(trail[0])
        for (var a = 0; a < lead.length; ++a) out += " L" + pt(lead[a])
        out += " Q" + pt([base + sweep + 0.02, tip + 0.035]) + " " + pt(trail[trail.length - 1])
        for (var b = trail.length - 2; b >= 0; --b) out += " L" + pt(trail[b])
        out += " Z "
    }
    return out
}

// circuit traces in tiles of `step` inside (x, y, w, h); inside(tx, ty, step) can drop tiles
function traces(x, y, w, h, step, inside) {
    var out = "", k = step / 24
    for (var ty = y; ty + step <= y + h + 0.1; ty += step)
        for (var tx = x; tx + step <= x + w + 0.1; tx += step) {
            if (inside && !inside(tx, ty, step)) continue
            out += "M" + f(tx) + "," + f(ty + 6 * k) + " H" + f(tx + 10 * k) + " L" + f(tx + 14 * k) + "," + f(ty + 10 * k)
                 + " H" + f(tx + step) + " M" + f(tx + 6 * k) + "," + f(ty) + " V" + f(ty + 8 * k)
                 + " L" + f(tx + 10 * k) + "," + f(ty + 12 * k) + " V" + f(ty + step) + " "
        }
    return out
}

// a field of small round holes (fan mesh, PSU grille)
function dots(x, y, w, h, step, r) {
    var out = ""
    for (var cy = y + step / 2; cy < y + h; cy += step)
        for (var cx = x + step / 2; cx < x + w; cx += step)
            out += "M" + f(cx + r) + "," + f(cy) + " A" + r + "," + r + " 0 1 0 " + f(cx - r) + "," + f(cy)
                 + " A" + r + "," + r + " 0 1 0 " + f(cx + r) + "," + f(cy) + " Z "
    return out
}

// ---- a fan taken apart (details/FanOpen.qml), drawn around (0, 0)
function polar(r, a) { return f(r * Math.cos(a)) + "," + f(r * Math.sin(a)) }
// three curved openings around the motor
function eyes() {
    for (var i = 0, s = ""; i < 3; ++i) { var a = i * 2 * Math.PI / 3 - 0.5
        s += "M" + polar(73, a) + " A73,73 0 0 1 " + polar(73, a + 1.62) + " L" + polar(42, a + 1.38) + " A42,42 0 0 0 " + polar(42, a - 0.12) + " Z " }
    return s
}
// rows of rounded slots in a round field: the air intake most laptops share
function slots() {
    for (var y = -64, s = ""; y <= 64; y += 16) { var w = Math.sqrt(76 * 76 - y * y)
        ;[[-w, -27], [-21, 21], [27, w]].forEach(function (q) { var l = q[1] - q[0] - 8.4; if (l > 0.6)
            s += "M" + f(q[0] + 4.2) + "," + f(y - 4.2) + " h" + f(l) + " a4.2,4.2 0 0 1 0,8.4 h" + f(-l) + " a4.2,4.2 0 0 1 0,-8.4 Z " }) }
    return s
}
// n boxes with cut corners (c) around the middle; the thin lines of the copper wire on them
function spokes(n, x, y, w, h, c) {
    var p = [[x + c, y], [x + w - c, y], [x + w, y + c], [x + w, y + h - c], [x + w - c, y + h], [x + c, y + h], [x, y + h - c], [x, y + c]]
    for (var i = 0, s = ""; i < n; ++i) s += poly(p.map(turn(i * 2 * Math.PI / n))) + " "
    return s
}
function turn(a) { return function (q) { return [f(q[0] * Math.cos(a) - q[1] * Math.sin(a)), f(q[0] * Math.sin(a) + q[1] * Math.cos(a))] } }
function windings(n) {
    for (var i = 0, s = ""; i < n; ++i) for (var y = -31, t = turn(i * 2 * Math.PI / n); y < -19; y += 3.4) s += "M" + t([-7, y]) + " L" + t([7, y]) + " "
    return s
}
// an arc of `len` degrees from `from` (0 = to the right, clockwise)
function arc(r, from, len) {
    if (len < 0.5) return ""
    var k = Math.PI / 180, b = from + Math.min(359.9, len)
    return "M" + polar(r, from * k) + " A" + r + "," + r + " 0 " + (len > 180 ? 1 : 0) + " 1 " + polar(r, b * k)
}
// slanted lines (x + y = constant) every `step`, cut to a convex polygon
function hatch(p, step) {
    var sums = p.map(function (q) { return q[0] + q[1] }), out = ""
    for (var d = Math.ceil(Math.min.apply(null, sums) / step) * step; d < Math.max.apply(null, sums); d += step) {
        var hit = []
        for (var i = 0; i < p.length; ++i) { var a = p[i], b = p[(i + 1) % p.length], u = a[0] + a[1] - d, v = b[0] + b[1] - d
            if ((u < 0) !== (v < 0)) hit.push([f(a[0] + (b[0] - a[0]) * u / (u - v)), f(a[1] + (b[1] - a[1]) * u / (u - v))]) }
        if (hit.length === 2) out += "M" + hit[0] + " L" + hit[1] + " "
    }
    return out
}

// cooling fins: thin bars every `step` (vertical bars when vertical, else horizontal)
function fins(x, y, w, h, step, t, vertical) {
    var out = ""
    if (vertical) for (var i = x; i + t <= x + w; i += step) out += rect(i, y, t, h)
    else for (var j = y; j + t <= y + h; j += step) out += rect(x, j, w, t)
    return out
}

// where bars that repeat every `step` start, so that they lie even in a length w (the same gap at both ends)
function evenly(w, step, t) { return (w - Math.floor((w - t) / step + 1e-6) * step - t) / 2 }

// a small circle (pipe ends): a closed path of two arcs
function circle(cx, cy, r) {
    return "M" + f(cx - r) + "," + f(cy) + " a" + f(r) + "," + f(r) + " 0 1,0 " + f(2 * r) + ",0 a" + f(r) + "," + f(r) + " 0 1,0 " + f(-2 * r) + ",0 Z "
}
// a path (M L H V C Q, absolute or not) as its separate lines: [{d, len, pts: [[x, y], ...]}]
function lines(d) {
    var tok = String(d).match(/[a-zA-Z]|-?\d*\.?\d+/g) || [], out = [], cur = null, i = 0, x = 0, y = 0, cmd = ""
    function num() { return +tok[i++] }
    function to(px, py) { cur.len += Math.hypot(px - x, py - y); x = px; y = py; cur.pts.push([x, y]) }
    while (i < tok.length) {
        if (/[a-zA-Z]/.test(tok[i])) cmd = tok[i++]
        var rel = cmd === cmd.toLowerCase(), C = cmd.toUpperCase(), ox = rel ? x : 0, oy = rel ? y : 0, from = i
        if (C === "Z" || i >= tok.length) { if (C !== "Z") break; continue }
        if (C === "M") { x = ox + num(); y = oy + num(); cur = {d: "M" + x + "," + y, len: 0, pts: [[x, y]]}; out.push(cur); cmd = rel ? "l" : "L"; continue }
        var sx = x, sy = y, q = [], k, n = {L: 2, H: 1, V: 1, C: 6, Q: 4}[C]
        if (!n || !cur) return out
        for (k = 0; k < n; ++k) q.push(num())
        if (C === "H") q = [ox + q[0], y]; else if (C === "V") q = [x, oy + q[0]]
        else q = q.map(function (v, j) { return v + (j % 2 ? oy : ox) })
        if (q.length === 2) { to(q[0], q[1]); cur.d += " L" + q.join(",") }
        else {
            for (k = 1; k <= 12; ++k) { var t = k / 12, u = 1 - t
                if (C === "Q") to(u * u * sx + 2 * u * t * q[0] + t * t * q[2], u * u * sy + 2 * u * t * q[1] + t * t * q[3])
                else to(u * u * u * sx + 3 * u * u * t * q[0] + 3 * u * t * t * q[2] + t * t * t * q[4],
                        u * u * u * sy + 3 * u * u * t * q[1] + 3 * u * t * t * q[3] + t * t * t * q[5]) }
            cur.d += " " + C + q.join(",")
        }
    }
    return out
}
// the dashes of these lines (D.lines), each one short line or, in a bend, one curve: `on` long, one every `period`, the first `from`
// units along. (Qt cuts a dashed line by itself too, but a cut on the end of a bend can leave a crumb that lies across the line.)
function dashes(ls, on, period, from) {
    var out = ""
    ls.forEach(function (l) {
        var p = l.pts, len = [0], i, j = 1
        for (i = 1; i < p.length; ++i) len.push(len[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]))
        function at(s) { while (j > 1 && len[j - 1] > s) --j; while (j < p.length - 1 && len[j] < s) ++j
                         var k = (s - len[j - 1]) / Math.max(1e-6, len[j] - len[j - 1])
                         return [p[j - 1][0] + (p[j][0] - p[j - 1][0]) * k, p[j - 1][1] + (p[j][1] - p[j - 1][1]) * k] }
        var all = len[len.length - 1]
        for (var s = from % period - period; s < all && p.length > 1; s += period) {
            var t = Math.max(0, s), e = Math.min(all, s + on)
            if (e <= t) continue
            var a = at(t), m = at((t + e) / 2), b = at(e), cx = 2 * m[0] - (a[0] + b[0]) / 2, cy = 2 * m[1] - (a[1] + b[1]) / 2
            out += "M" + a[0].toFixed(2) + "," + a[1].toFixed(2)
                 + (Math.hypot(m[0] - (a[0] + b[0]) / 2, m[1] - (a[1] + b[1]) / 2) > 0.04 ? "Q" + cx.toFixed(2) + "," + cy.toFixed(2) + " " : "L")
                 + b[0].toFixed(2) + "," + b[1].toFixed(2)
        }
    })
    return out
}
// n + 1 points at even distances along a path; reach > 0: only its last part, from `reach` units (as the crow flies) before its end
function even(d, n, reach) {
    var p = [], out = [], len = [0], i, j
    lines(d).forEach(function (l) { p = p.concat(l.pts) })
    if (p.length < 2) return []
    for (i = 1; i < p.length; ++i) len.push(len[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]))
    function at(s) { for (j = 1; j < p.length - 1 && len[j] < s; ++j) ; var k = (s - len[j - 1]) / Math.max(1e-6, len[j] - len[j - 1])
                     return [p[j - 1][0] + (p[j][0] - p[j - 1][0]) * k, p[j - 1][1] + (p[j][1] - p[j - 1][1]) * k] }
    var all = len[len.length - 1], from = 0, e = p[p.length - 1]
    if (reach > 0) for (from = all; from > 0; from -= all / 50) { var q = at(from); if (Math.hypot(q[0] - e[0], q[1] - e[1]) >= reach) break }
    from = Math.max(0, from)
    for (i = 0; i <= n; ++i) out.push(at(from + (all - from) * i / n))
    return out
}
// is (x, y) closer than r to one of these lines?
function near(ls, x, y, r) {
    for (var a = 0; a < ls.length; ++a) for (var b = 1, p = ls[a].pts; b < p.length; ++b) {
        var dx = p[b][0] - p[b - 1][0], dy = p[b][1] - p[b - 1][1], L = dx * dx + dy * dy
        var t = L > 0 ? Math.max(0, Math.min(1, ((x - p[b - 1][0]) * dx + (y - p[b - 1][1]) * dy) / L)) : 0
        if (Math.hypot(x - p[b - 1][0] - t * dx, y - p[b - 1][1] - t * dy) <= r) return true
    }
    return false
}
// the two ends of a path ("M x,y ... L x,y"): [[x, y], [x, y]]
function ends(d) {
    var n = String(d).match(/-?\d+(?:\.\d+)?/g) || []
    return n.length < 4 ? [] : [[+n[0], +n[1]], [+n[n.length - 2], +n[n.length - 1]]]
}
// where pipes really end (two halves that meet in the middle go on)
function tips(ds) {
    var all = []
    ds.forEach(function (d) { all = all.concat(ends(d)) })
    return all.filter(function (a, i) { return !all.some(function (b, j) { return i !== j && Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.5 }) })
}
function rect(x, y, w, h) {
    return "M" + f(x) + "," + f(y) + " h" + f(w) + " v" + f(h) + " h" + f(-w) + " Z "
}

// is the tile fully inside a polygon (list of [x, y])?
function inPoly(poly, x, y) {
    var c = false
    for (var i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        var xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1]
        if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c
    }
    return c
}
function tileIn(poly) {
    return function (tx, ty, s) { return inPoly(poly, tx + 0.5, ty + 0.5) && inPoly(poly, tx + s - 0.5, ty + 0.5)
                                         && inPoly(poly, tx + 0.5, ty + s - 0.5) && inPoly(poly, tx + s - 0.5, ty + s - 0.5) }
}
function poly(points) {
    return "M" + points.map(function (p) { return p[0] + "," + p[1] }).join(" L") + " Z"
}

// labels of one column: keep each near its part, never closer than `gap`, inside [top, bottom]
function spread(wanted, gap, top, bottom) {
    var idx = wanted.map(function (v, i) { return i }).sort(function (a, b) { return wanted[a] - wanted[b] })
    var y = idx.map(function (i) { return wanted[i] })
    for (var i = 0; i < y.length; ++i) y[i] = Math.max(y[i], i ? y[i - 1] + gap : top)
    var over = y.length ? y[y.length - 1] - bottom : 0
    if (over > 0) {
        y[y.length - 1] -= over
        for (var k = y.length - 2; k >= 0; --k) y[k] = Math.min(y[k], y[k + 1] - gap)
    }
    var out = []
    idx.forEach(function (i, n) { out[i] = y[n] })
    return out
}

// ---- a lifted part (parts/Lift.qml)
// what of these lines (D.lines) lies inside a box, as paths again
function clip(ls, x, y, w, h) {
    var out = []
    ls.forEach(function (l) {
        var run = []
        function done() { if (run.length > 3) out.push("M" + run.join(" L")); run = [] }
        for (var i = 1, p = l.pts; i < p.length; ++i) {
            var dx = p[i][0] - p[i - 1][0], dy = p[i][1] - p[i - 1][1], n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / 2.5))
            for (var j = 0; j < n; ++j) { var a = p[i - 1][0] + dx * j / n, b = p[i - 1][1] + dy * j / n
                if (a > x && a < x + w && b > y && b < y + h) run.push(f(a) + "," + f(b)); else done() }
        }
        done()
    })
    return out
}
// the paste on a chip: an uneven rounded square, and the marks on it
function blob(cx, cy, w, h) {
    function soft(v) { return Math.pow(Math.abs(v), 0.42) * (v < 0 ? -1 : 1) }
    for (var i = 0, s = "M"; i < 48; ++i) { var t = i / 24 * Math.PI, q = 1 + 0.03 * Math.sin(t * 5 + 1) + 0.025 * Math.sin(t * 9)
        s += (i ? " L" : "") + f(cx + soft(Math.cos(t)) * w * q) + "," + f(cy + soft(Math.sin(t)) * h * q) }
    return s + " Z"
}
function smears(cx, cy, w, h) {
    for (var i = Math.ceil(-w / 5.4) + 1, s = ""; i < w / 5.4 - 1; ++i) { var x = cx + i * 5.4, k = h * 0.82
        s += "M" + f(x - 3) + "," + f(cy - k) + " C" + f(x + 4) + "," + f(cy - k * 0.3) + " " + f(x - 6) + "," + f(cy + k * 0.3) + " " + f(x + 2) + "," + f(cy + k) + " " }
    return s
}
// the contacts of a socket: small dots in rows, free in the middle when `hole`
function pins(x, y, w, h, step, r, hole) {
    for (var a = x + step, s = ""; a < x + w - step / 2; a += step) for (var b = y + step; b < y + h - step / 2; b += step)
        if (!hole || Math.abs(a - x - w / 2) > hole || Math.abs(b - y - h / 2) > hole) s += circle(a, b, r)
    return s
}

// ---- a graphics card (parts/CardCover.qml): k = its box, n = its fans [[x, y, r], ...]
function between(n) { for (var i = 1, a = []; i < n.length; ++i) a.push((n[i][0] + n[i - 1][0]) / 2); return a }
// a cover cut open between the fans
function cutCover(k, n) {
    var x = k[0], y = k[1], w = k[2], h = k[3], m = between(n), q = [[x + 13, y]]
    m.forEach(function (c) { q.push([c - 21, y], [c - 9, y + 13], [c + 9, y + 13], [c + 21, y]) })
    q.push([x + w - 9, y], [x + w, y + 9], [x + w, y + h - 9], [x + w - 9, y + h])
    m.reverse().forEach(function (c) { q.push([c + 21, y + h], [c + 9, y + h - 13], [c - 9, y + h - 13], [c - 21, y + h]) })
    q.push([x + 13, y + h], [x, y + h - 15], [x, y + 15])
    return poly(q)
}
// the light in those cuts
function cutLight(k, n) {
    var y = k[1], b = k[1] + k[3]
    return between(n).map(function (c) { return "M" + (c - 20) + "," + (y + 1.5) + " L" + (c - 8.4) + "," + (y + 14.4) + " L" + (c + 8.4) + "," + (y + 14.4) + " L" + (c + 20) + "," + (y + 1.5)
        + " M" + (c - 20) + "," + (b - 1.5) + " L" + (c - 8.4) + "," + (b - 14.4) + " L" + (c + 8.4) + "," + (b - 14.4) + " L" + (c + 20) + "," + (b - 1.5) }).join(" ")
}
// its edges around each fan
function facets(k, n) {
    var y = k[1], h = k[3], s = ""
    n.forEach(function (f0) { [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (d) {
        var x2 = Math.max(k[0] + 2, Math.min(k[0] + k[2] - 2, f0[0] + d[0] * (f0[2] + 9)))
        s += "M" + f(f0[0] + d[0] * f0[2] * 0.62) + "," + (d[1] < 0 ? y + 1 : y + h - 1) + " L" + f(x2) + "," + f(y + h / 2 + d[1] * f0[2] * 0.42) + " " }) })
    return s
}
// contacts in a row or a column: n of them every `step`, without number `gap`
function row(x, y, w, h, n, step, down, gap) {
    for (var i = 0, s = ""; i < n; ++i) if (i !== gap) s += rect(x + (down ? 0 : i * step), y + (down ? i * step : 0), w, h)
    return s
}
