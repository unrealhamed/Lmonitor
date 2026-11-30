.pragma library
// Path strings for the Your PC drawing (SVG path syntax, read by QtQuick.Shapes PathSvg).
// Everything is built once per part (not per frame).

function f(v) { return Math.round(v * 10) / 10 }

// fan blades around (cx, cy): thin swept blades like a real laptop / graphics card fan. Each
// blade follows a curved center line from the hub to the rim; it is widest near the hub and
// its leading edge is rounder than its trailing edge.
function blades(cx, cy, r, n) {
    var hub = 0.34, tip = 0.95, sweep = 0.62, steps = 9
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

// cooling fins: thin bars every `step` (vertical bars when vertical, else horizontal)
function fins(x, y, w, h, step, t, vertical) {
    var out = ""
    if (vertical) for (var i = x; i + t <= x + w; i += step) out += rect(i, y, t, h)
    else for (var j = y; j + t <= y + h; j += step) out += rect(x, j, w, t)
    return out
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
