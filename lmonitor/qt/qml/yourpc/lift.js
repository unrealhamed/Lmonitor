.pragma library
// Where the picture is looked at from while a part is lifted out of the map (parts/Lift.qml). t: 0 = the map, 1 = the cooler or
// the graphics card is lifted, 2 = one part in its layers (RAM, a drive, the battery and the power supply go there in one movement). The map only leans back (heights x FLAT), it is never turned: what
// opens still looks like the map.
var FLAT = 0.74, UP = 0.67
function cl(v, a, b) { return Math.max(a === undefined ? 0 : a, Math.min(b === undefined ? 1 : b, v)) }
function mix(a, b, k) { return a + (b - a) * k }
function io(v) { v = cl(v); return v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2 }
function out(v) { return 1 - Math.pow(1 - cl(v), 3.2) }
function mid(r) { return [r[0] + r[2] / 2, r[1] + r[3] / 2] }
// the paste holds the cooler for a moment, then lets go
function stick(u) { u = cl(u); return 0.045 * out(u / 0.3) + 0.955 * io((u - 0.22) / 0.78) }

// one look: the point (fx, fy) of the map is at (X, Y), s = size, f = how flat, k = 0..1 leaned back, z = 0..1 at the layers,
// lift = 0..1 off its place, b = 0..1 the second step, dy = how far each layer is from where it lies
function look(t, home, s1, y1, focus, s2, y2) {
    var A = cl(t), B = cl(t - 1), k = io(A / 0.6), z = io(B / 0.8)
    return {t: t, k: k, z: z, b: B, f: mix(1, FLAT, k), s: mix(mix(1, s1, k), s2, z), fx: mix(home[0], focus[0], z), fy: mix(home[1], focus[1], z),
            X: home[0], Y: mix(mix(home[1], y1, k), y2, z), up: UP * k, lift: 0, dy: [0, 0, 0, 0, 0], sway: [0, 0, 0, 0, 0]}
}
// a point of a layer, `h` over it, on the picture
function pt(c, i, x, y, h) { return [c.X + (x - c.fx) * c.s, c.Y + (y - c.fy) * c.s * c.f - (h || 0) * c.s * c.up + c.dy[i]] }

// the laptop: 0 the cooler, 1 the paste, 2 the chip, 3 what stays in the laptop
function laptop(t, r) {
    var c = look(t, [300, 230], 0.92, 329, mid(r), 109 / Math.max(r[2], r[3]), 249), to = mix(0, 134, c.z)
    c.lift = stick((cl(t) - 0.4) / 0.6)
    c.sway = [c.lift, c.z, c.z, 0, 0]                 // what hangs in the air moves a little
    c.dy = [mix(-165 * c.lift, -166, c.z), mix(to, -69, io((c.b - 0.3) / 0.55)), mix(to, 14, io((c.b - 0.42) / 0.58)), to, to]
    return c
}
// a desktop's processor: 0 the cooler, 1 the paste, 2 the lid, 3 the chip, 4 what stays in the case
function processor(t, r) {
    var c = look(t, [290, 304], 0.9, 404, mid(r), 1.75, 330), to = mix(0, 176, c.z), u = -176
    c.lift = stick((cl(t) - 0.4) / 0.6)
    c.sway = [c.lift, c.z, c.z, c.z, 0]
    c.dy = [mix(u * c.lift, -214, io((c.b - 0.05) / 0.6)), mix(to, -98, io((c.b - 0.25) / 0.6)), mix(to, -26, io((c.b - 0.32) / 0.6)),
            mix(to, 66, io((c.b - 0.4) / 0.6)), to]
    return c
}
// its graphics card: 0 the cover with the fans, 1 the heatsink, 2 the board, 3 the back plate, 4 what stays in the case
function card(t, r) {
    var c = look(t, [290, 304], 0.9, 404, mid(r), Math.min(1.6, 460 / r[2]), 330), u, i
    c.lift = io((cl(t) - 0.32) / 0.68); u = -262 * c.lift
    c.dy = [[-206, 0.05], [-74, 0.12], [58, 0.2], [190, 0.28]].map(function (q) { return mix(u, q[0], io((c.b - q[1]) / 0.6)) })
    c.dy.push(mix(0, 240, c.z)); c.sway = [c.lift, c.lift, c.lift, c.lift, 0]
    return c
}

// RAM, a drive, the battery, the power supply: the map leans back, goes close and the part comes out of its place, in one
// movement (0..2). 0 = its cover, 1 = the part itself, 4 = its place in the PC
var PARTS = {
    desktop: {home: [290, 304], s: 0.9, y: 360, to: 322, zoom: {ram: 1.78, psu: 1.5, m2: 4.1, box: 288},
              dy: {ram: [-250, -112, 128], psu: [-184, 2, 182], m2: [-168, -10, 150], box: [-184, -4, 172]}},
    laptop: {home: [300, 230], s: 0.94, y: 245, to: 247, zoom: {ram: 4.15, battery: 456, m2: 4.2, box: 293},
             dy: {ram: [-92, -92, 112], battery: [-150, -2, 150], m2: [-150, -12, 140], box: [-150, -5, 138]}}}
function kindOf(p) { return p === "nvme" || p === "m2sata" ? "m2" : p === "ssd" || p === "hdd" || p === "drive" ? "box" : p }
function part(t, pc, p, r) {
    var q = PARTS[pc], n = kindOf(p), A = cl(t / 2), k = io(A / 0.42), z = io((A - 0.08) / 0.6), o = stick((A - 0.42) / 0.58), c = mid(r), d = q.dy[n]
    var zoom = q.zoom[n] > 9 ? q.zoom[n] / r[2] : q.zoom[n]
    return {t: t, k: k, z: z, b: 0, f: mix(1, FLAT, k), s: mix(mix(1, q.s, k), zoom, z), fx: mix(q.home[0], c[0], z), fy: mix(q.home[1], c[1], z),
            X: mix(q.home[0], 290, k), Y: mix(mix(q.home[1], q.y, k), q.to, z), up: UP * k, lift: o, sway: [o, o, 0, 0, 0],
            dy: [d[0] * o, d[1] * o, 0, 0, d[2] * o], far: 1 - io((z - 0.2) / 0.55)}
}
