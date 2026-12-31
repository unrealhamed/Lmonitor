import QtQuick
import Lmonitor

// Reads a drawn map (yourpc/LaptopScene.qml or DesktopScene.qml) back as plain shapes, for the page on the phone (lmonitor/qt/phonemap.py):
// one source for both, nothing is drawn a second time by hand. Names of the words, the lit and the moving parts stay behind: the phone shows
// its own words, and gets each fan with its blades apart, each glow, and the lines on which heat moves.
QtObject {
    id: out
    readonly property var skip: ["LeaderLabel", "Reading", "DriveReading", "DLabel", "QQuickMouseArea", "IdleDots", "Tag", "DriveLed", "HoverHandler", "QQuickLoader"]
    function kind(it) { var s = String(it); return s.slice(0, s.search(/_QML|\(|_QMLTYPE/)) }
    function r2(v) { return Math.round(v * 100) / 100 }
    function hex(c) { var n = function (v) { return ("0" + Math.round(v * 255).toString(16)).slice(-2) }; return "#" + n(c.r) + n(c.g) + n(c.b) + (c.a < 0.999 ? n(c.a) : "") }
    function matrix(it, root) {            // item -> scene: [a, b, c, d, e, f]
        var o = it.mapToItem(root, 0, 0), x = it.mapToItem(root, 100, 0), y = it.mapToItem(root, 0, 100)
        return [r2((x.x - o.x) / 100), r2((x.y - o.y) / 100), r2((y.x - o.x) / 100), r2((y.y - o.y) / 100), r2(o.x), r2(o.y)]
    }
    function shade(g) {
        var s = [], l = g.stops
        for (var i = 0; i < l.length; ++i) s.push([r2(l[i].position), hex(l[i].color)])
        return g.centerX !== undefined ? {c: [r2(g.centerX), r2(g.centerY), r2(g.centerRadius)], f: [r2(g.focalX), r2(g.focalY)], s: s} : {l: [r2(g.x1), r2(g.y1), r2(g.x2), r2(g.y2)], s: s}
    }
    function walk(it, st) {
        if (!it.visible && it !== st.root) return
        var k = kind(it), o = st.o * it.opacity, part = it.part !== undefined && it.box !== undefined ? String(it.part || "") : it.of && it.of.part !== undefined ? String(it.of.part) : st.part
        if (o < 0.004 || it.objectName === "beside" || skip.indexOf(k) >= 0) return
        var add = function (n) { n.m = matrix(it, st.root); if (o < 0.996) n.o = r2(o); if (part) n.p = part; if (st.spin && st.spin.has(it)) n.r = 1; st.to.push(n) }
        if (k === "Wind") { var w0 = it.mapToItem(st.root, 0, 0); st.wind.push([r2(w0.x), r2(w0.y)]); st.to.push({k: "w"}); return }
        if (k === "Glow") { var c = it.mapToItem(st.root, it.radius, it.radius); st.glows.push({x: r2(c.x), y: r2(c.y), r: it.radius, c: hex(it.color), s: it.period / 1000}); st.to.push({k: "g", i: st.glows.length - 1}); return }
        if (k === "HeatDash") { if (it.d) st.heat.push({d: it.d, m: matrix(it, st.root), c: hex(it.color), w: it.sw, on: it.dashLen, off: it.gapLen, v: it.speed}); if (it.d) st.to.push({k: "h", i: st.heat.length - 1, p: part || undefined}); return }
        var to = {root: st.root, o: o, part: part, to: st.to, spin: st.spin, glows: st.glows, heat: st.heat, fans: st.fans, wind: st.wind, note: st.note}
        if (it.blades !== undefined && it.rps !== undefined && it.fr !== undefined) {          // a fan: what turns with it is asked for with a turn nobody else has, then read without it
            var mid = it.mapToItem(st.root, it.fr, it.fr), turning = new Set(), was = it.angle, find = function (q, yes) { yes = yes || Math.abs(q.rotation - 37.125) < 0.001; if (yes) turning.add(q); for (var i = 0; i < q.children.length; ++i) find(q.children[i], yes) }
            it.angle = 37.125; find(it, false); it.angle = 0
            var f = {x: r2(mid.x), y: r2(mid.y), r: r2(it.r), m: it.mapToItem(st.root, 100, 0).x < it.mapToItem(st.root, 0, 0).x ? -1 : 1, p: part, n: []}
            to.to = f.n; to.spin = turning; st.fans.push(f); st.to.push({k: "f", i: st.fans.length - 1, p: part || undefined})
        }
        if (it.d !== undefined && it.fill !== undefined && it.sw !== undefined) {
            if (it.d) { var p = {k: "p", d: it.d}; if (it.shade) p.g = shade(it.shade); else if (it.fill.a > 0.004) p.f = hex(it.fill); if (it.stroke.a > 0.004) { p.s = hex(it.stroke); p.w = r2(it.sw); if (it.dash.length) p.h = it.dash } add(p) }       // also one with no colour: the other look may have one (phonemap.py leaves out what neither draws)
        } else if (it.radius !== undefined && it.border !== undefined) {
            var q = {k: "r", w: r2(it.width), h: r2(it.height)}; if (it.radius) q.q = r2(it.radius)
            if (it.gradient && it.gradient.stops) { var g = it.gradient, s = []; for (var i = 0; i < g.stops.length; ++i) s.push([r2(g.stops[i].position), hex(g.stops[i].color)]); q.g = {l: g.orientation === Gradient.Horizontal ? [0, 0, q.w, 0] : [0, 0, 0, q.h], s: s} } else if (it.color.a > 0.004) q.f = hex(it.color)
            if (it.border.width > 0 && it.border.color.a > 0.004 && k !== "") { q.s = hex(it.border.color); q.b = r2(it.border.width) }
            if (q.w > 0 && q.h > 0) add(q)
        } else if (it.paintedWidth !== undefined && it.text !== undefined) {
            if (it.text && it.width > 300) st.note.push(it.text)          // the line under the drawing: how sure it is
            else if (it.text) add({k: "t", t: it.text, z: it.font.pixelSize, b: it.font.weight >= 600 ? 1 : 0, f: hex(it.color), w: r2(it.width), h: r2(it.height), a: it.horizontalAlignment === Text.AlignHCenter ? 1 : it.horizontalAlignment === Text.AlignRight ? 2 : 0, v: r2(it.baselineOffset)})
        }
        var kids = []
        for (var c2 = 0; c2 < it.children.length; ++c2) kids.push([it.children[c2].z, c2, it.children[c2]])
        kids.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1] })
        kids.forEach(function (e) { walk(e[2], to) })
    }
    function read(root) {
        var o = {n: [], fans: [], glows: [], heat: [], wind: [], note: []}
        walk(root, {root: root, o: 1, part: "", to: o.n, spin: null, glows: o.glows, heat: o.heat, fans: o.fans, wind: o.wind, note: o.note})
        o.bounds = root.bounds; o.boxes = root.boxes; o.vents = root.ventsOut || root.wind || []
        o.can = Object.keys(root.boxes).filter(function (p) { return root.canOpen(p) }); o.level = root.level || ""; o.neutral = root.neutral === true
        return JSON.stringify(o)
    }
    function theme(c, accent) { for (var k in c) if (Tokens[k] !== undefined) Tokens[k] = c[k]; Tokens.accent = accent }
    function words(lang) { Tr.lang = lang }
}
