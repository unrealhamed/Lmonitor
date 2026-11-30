.pragma library
// The 3D view's plans, in millimetres, from what Windows reports (hardware_layout.py) and the
// family layouts in lmonitor/data/chassis.json. x right, y up, z toward the viewer.
// Laptop: seen from below with the bottom cover off (rear edge at -z).
// Desktop: the tower from its open side (front of the case at -x, the board on the far wall).

var TWO_FAN = {case: [20, 40, 560, 380, 26], thick: 22, fans: [[118, 140, 52], [482, 140, 52]], fins: [[66, 74, 104, 14], [430, 74, 104, 14]],
               cpu: [222, 122, 56, 62], gpu: [318, 118, 66, 70], ram: [[180, 212, 110, 20], [180, 236, 110, 20]],
               m2: [[320, 222, 100, 16], [320, 250, 100, 16]], battery: [100, 312, 400, 84], cells: 4,
               speakers: [[40, 320, 44, 70], [516, 320, 44, 70]], name: "Two fans, rear vents"}

function clamp(v, a, b) { return Math.max(a, Math.min(b, v)) }

// ---------------------------------------------------------------- laptop
function laptop(hw) {
    hw = hw || {}
    var t = hw.chassis && hw.chassis.laptop ? hw.chassis.laptop : TWO_FAN
    var cs = t["case"], k = 0.632                       // 560 drawing units = 354 mm (a 15.6" laptop)
    var cx = cs[0] + cs[2] / 2, cz = cs[1] + cs[3] / 2
    function X(v) { return (v - cx) * k }
    function Z(v) { return (v - cz) * k }
    var W = cs[2] * k, D = cs[3] * k
    var p = {name: t.name || "", W: W, D: D, R: cs[4] * k, H: Math.max(13, (t.thick || 22) * 0.72)}
    var gpu = hw.gpu || {}
    var hasGpu = gpu.discrete === true

    // fin stacks, pushed against the wall they blow through
    p.fins = (t.fins || []).map(function (f) {
        var along = f[2] >= f[3] ? "x" : "z"
        var len = (along === "x" ? f[2] : f[3]) * k, dep = Math.max(8, (along === "x" ? f[3] : f[2]) * k)
        var x = X(f[0] + f[2] / 2), z = Z(f[1] + f[3] / 2)
        if (along === "x" && z < 0) z = -D / 2 + 2.2 + dep / 2
        if (along === "z") x = x < 0 ? -W / 2 + 2.2 + dep / 2 : W / 2 - 2.2 - dep / 2
        return {x: x, z: z, len: len, dep: dep, axis: along, n: Math.max(12, Math.round(len / 1.3))}
    })
    // fans: the wall is open toward the fin stacks next to each fan
    p.fans = (t.fans || []).map(function (f) {
        var x = X(f[0]), z = Z(f[1]), R = clamp(f[2] * k * 1.2, 22, 46)
        var outs = []
        p.fins.forEach(function (s) {
            var dx = s.x - x, dz = s.z - z
            if (Math.hypot(dx, dz) < R + s.len * 0.5 + 18) outs.push(Math.atan2(dz, dx) * 180 / Math.PI)
        })
        var a0 = 30, a1 = 300
        if (outs.length === 1) { a0 = outs[0] + 55; a1 = outs[0] + 305 }
        else if (outs.length >= 2) {
            var d = ((outs[1] - outs[0]) % 360 + 540) % 360 - 180          // the short way round
            var lo = d >= 0 ? outs[0] : outs[1], hi = lo + Math.abs(d)
            a0 = hi + 50; a1 = lo - 50 + 360
        }
        return {x: x, z: z, R: R, a0: a0, a1: a1}
    })
    // the chips (packages) and the copper plates on them
    function center(r) { return {x: X(r[0] + r[2] / 2), z: Z(r[1] + r[3] / 2)} }
    p.cpu = center(t.cpu)
    p.cpu.plate = {x: p.cpu.x, z: p.cpu.z, w: 44, d: 30}
    p.gpu = hasGpu ? center(t.gpu) : null
    if (p.gpu) {
        p.gpu.vram = [[29, -9], [29, 9], [-9, -30], [9, -30]]
        p.gpu.plate = {x: p.gpu.x + 4, z: p.gpu.z - 6, w: 64, d: 52}
    }
    var chips = [p.cpu].concat(p.gpu ? [p.gpu] : []).sort(function (a, b) { return a.x - b.x })
    var Y = 9.7                                           // pipe centre height (on the plates)

    // heat pipes: chip plates -> fin stacks (pairs left / right go across, single ones go out)
    var pipes = []
    var rear = p.fins.filter(function (s) { return s.axis === "x" }).sort(function (a, b) { return a.x - b.x })
    var side = p.fins.filter(function (s) { return s.axis === "z" }).sort(function (a, b) { return a.x - b.x })
    function across(L, R, offs, front) {
        offs.forEach(function (o) {
            var pts = []
            if (L.axis === "x") pts.push([L.x - L.len / 2, Y, L.z + o], [L.x + L.len / 2 - 4, Y, L.z + o])
            else pts.push([L.x, Y, L.z - L.len / 2], [L.x, Y, L.z + L.len / 2], [L.x + 14, Y, front])
            chips.forEach(function (c, i) {
                if (L.axis === "z" && i === 0) pts.push([c.x - 22, Y, front])
                pts.push([c.x - 12, Y, c.z + o * 1.6 + (L.axis === "z" ? 9 : 0)], [c.x + 12, Y, c.z + o * 1.6 + (L.axis === "z" ? 9 : 0)])
                if (L.axis === "z" && i === chips.length - 1) pts.push([c.x + 22, Y, front])
            })
            if (R.axis === "x") pts.push([R.x - R.len / 2 + 4, Y, R.z + o], [R.x + R.len / 2, Y, R.z + o])
            else pts.push([R.x - 14, Y, front], [R.x, Y, R.z + R.len / 2], [R.x, Y, R.z - R.len / 2])
            pipes.push(pts)
        })
    }
    function single(S, offs) {
        var mx = chips.reduce(function (a, c) { return a + c.x }, 0) / chips.length
        var inner = S.axis === "x" ? (S.x > mx ? S.x - S.len / 2 : S.x + S.len / 2) : S.z + S.len / 2
        var outer = S.axis === "x" ? (S.x > mx ? S.x + S.len / 2 : S.x - S.len / 2) : S.z - S.len / 2
        var order = chips.slice().sort(function (a, b) { return Math.abs(b.x - S.x) - Math.abs(a.x - S.x) })
        offs.forEach(function (o) {
            var pts = order.map(function (c) { return [c.x, Y, c.z + o * 1.6] })
            if (S.axis === "x") pts.push([inner, Y, S.z + o], [outer, Y, S.z + o])
            else pts.push([S.x, Y, inner], [S.x, Y, outer])
            pipes.push(pts)
        })
    }
    var frontZ = p.fans.reduce(function (a, f) { return Math.max(a, f.z + f.R) }, -1e9) + 6
    if (rear.length >= 2 && rear[0].x < 0 && rear[rear.length - 1].x > 0) {
        across(rear[0], rear[rear.length - 1], [-3, 3], frontZ)
        rear.slice(1, rear.length - 1).forEach(function (s) { single(s, [0]) })
    } else rear.forEach(function (s) { single(s, [-3, 3]) })
    if (side.length >= 2 && side[0].x < 0 && side[side.length - 1].x > 0) across(side[0], side[side.length - 1], [0], frontZ)
    else side.forEach(function (s) { single(s, [0]) })
    p.pipes = pipes

    // the board, RAM, M.2, the 2.5" bay, Wi-Fi, battery, speakers
    var sticks = hw.ram ? (hw.ram.sticks || []) : []
    var nslots = hw.ram ? Math.min(t.ram.length, Math.max(hw.ram.slots || 0, sticks.length)) : 0
    p.ram = []
    for (var i = 0; i < nslots; ++i) {
        var r = t.ram[i]
        p.ram.push({x: X(r[0] + r[2] / 2), z: Z(r[1]) + 6, level: i, stick: i < sticks.length ? sticks[i] : null})
    }
    var drives = (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    var nvme = drives.filter(function (d) { return d.kind === "nvme" })
    var sata = drives.filter(function (d) { return d.kind === "ssd" || d.kind === "hdd" })
    p.m2 = []
    for (var j = 0; j < (t.m2 || []).length; ++j) {
        var m = t.m2[j]
        var z0 = Z(t.m2[0][1] + t.m2[0][3] / 2)
        p.m2.push({x: X(m[0] + m[2] / 2), z: z0 + j * 27, drive: j < nvme.length ? nvme[j] : null})
    }
    var b = t.battery
    p.battery = {x: X(b[0] + b[2] / 2), z: Z(b[1] + b[3] / 2), w: b[2] * k, d: b[3] * k, cells: t.cells || 4}
    p.sata = null
    if (sata.length) {                                    // a 2.5" drive takes the battery's right end
        p.battery.w -= 112; p.battery.x -= 56
        p.sata = {x: p.battery.x + p.battery.w / 2 + 60, z: p.battery.z, drive: sata[0]}
    }
    p.speakers = (t.speakers || []).map(function (s) { return {x: X(s[0] + s[2] / 2), z: Z(s[1] + s[3] / 2), w: s[2] * k, d: s[3] * k} })
    var ramLeft = p.ram.length ? p.ram[0].x - 37 : p.cpu.x - 40
    p.wifi = {x: ramLeft - 20, z: p.ram.length ? p.ram[0].z + 10 : 10}
    p.board = {x: 0, z0: -D / 2 + 6, z1: p.battery.z - p.battery.d / 2 - 4, w: W - 28}
    p.board.z = (p.board.z0 + p.board.z1) / 2
    p.board.d = p.board.z1 - p.board.z0
    return p
}

// ---------------------------------------------------------------- desktop
var CASES = {   // mm: depth (front -> back), height, width (side), board w x h, front fans
    atx: {D: 440, H: 470, W: 215, bw: 244, bh: 305, front: 3, name: "ATX mid tower"},
    matx: {D: 400, H: 410, W: 205, bw: 244, bh: 244, front: 2, name: "Micro-ATX tower"},
    itx: {D: 340, H: 330, W: 190, bw: 170, bh: 170, front: 1, name: "Mini-ITX case"}
}

function desktop(hw) {
    hw = hw || {}
    var key = hw.chassis && CASES[hw.chassis.key] ? hw.chassis.key : "atx"       // from the board's size
    var tpl = hw.chassis && hw.chassis.desktop ? hw.chassis.desktop : null
    var c = CASES[key] || CASES.atx
    var p = {key: key, name: c.name, D: c.D, H: c.H, W: c.W}
    var tray = -c.W / 2 + 22                              // the motherboard tray (far wall)
    p.tray = tray
    // the board: top-rear corner, its I/O at the back
    var bx1 = c.D / 2 - 20, by1 = c.H - 28
    p.board = {x: bx1 - c.bw / 2, y: by1 - c.bh / 2, w: c.bw, h: c.bh, z: tray + 5}
    // the CPU socket and its tower cooler
    p.cpu = {x: bx1 - 92, y: by1 - 80}
    // DIMM slots to the front of the socket
    var sticks = hw.ram ? (hw.ram.sticks || []) : []
    var nslots = hw.ram ? Math.max(hw.ram.slots || 0, sticks.length) : 2
    nslots = key === "itx" ? Math.min(2, Math.max(nslots, 2)) : (nslots > 2 ? 4 : Math.max(2, nslots))
    // which slots hold sticks: A2 + B2 first (the board manual's order)
    var order = nslots === 4 ? [1, 3, 0, 2] : [0, 1]
    p.ram = []
    for (var i = 0; i < nslots; ++i) p.ram.push({x: p.cpu.x - 62 - i * 9.5, y: p.cpu.y + 5, stick: null})
    for (var s = 0; s < Math.min(sticks.length, nslots); ++s) p.ram[order[s]].stick = sticks[s]
    // the graphics card in the top x16 slot, toward the front
    var gpu = hw.gpu || {}
    var spec = gpu.spec || {}
    p.slotY = by1 - (key === "itx" ? 150 : 158)
    p.gpu = gpu.discrete === true ? {len: Math.min(c.D - 60, spec.length || 280), slots: spec.slots || 2.5, fans: spec.fans || 2,
                                     name: gpu.name || "", y: p.slotY} : null
    // drives
    var drives = (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    p.nvme = drives.filter(function (d) { return d.kind === "nvme" }).slice(0, key === "itx" ? 1 : 3).map(function (d, i) {
        return {drive: d, x: bx1 - 120 + i * 10, y: (i === 0 ? p.slotY + 26 : p.slotY - 60 - (i - 1) * 50)} })
    var sata = drives.filter(function (d) { return d.kind === "ssd" || d.kind === "hdd" })
    p.sata = sata.slice(0, 3).map(function (d, i) { return {drive: d, hdd: d.kind === "hdd", i: i} })
    // power supply under the shroud at the back; fans at the front and the back
    p.shroudH = key === "itx" ? 0 : 92
    p.psu = {x: c.D / 2 - 95, y: 48, w: 150, h: 86}
    var nf = tpl && tpl.front_fans ? tpl.front_fans : c.front
    p.front = []
    var span = c.H - p.shroudH - 30, size = key === "itx" ? 140 : 120
    for (var f = 0; f < nf; ++f) p.front.push({y: c.H - 25 - size / 2 - f * (size + 8), size: size})
    p.rear = {y: p.cpu.y, size: key === "itx" ? 92 : 120}
    return p
}
