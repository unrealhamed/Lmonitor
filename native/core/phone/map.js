// The map of the PC on the phone: the shapes that the app read back from its own drawing (phone_map.json, lmonitor/qt/phonemap.py), the turning
// fans, the heat in the pipes and the warm air. The air is that of yourpc/parts/Wind.qml, the speeds and the estimate of the heatsink are those of
// yourpc/fmt.js (tests/test_phase130.py compares them). 30 pictures a second at most while nobody touches it, none while the page is hidden or animations are off.
"use strict"
const known = v => v !== null && v !== undefined && !isNaN(v)
const Rules = {
    limits: {cpu: [90, 85, 70], gpu: [80, 75, 65], hot: [105, 95, 85], drive: [75, 65, 55]},
    level(v, kind) { if (!known(v)) return ""; const l = this.limits[kind]; v = Math.round(v); return v >= l[0] ? "max" : v >= l[1] ? "hot" : v >= l[2] ? "warm" : "" },
    heatsink(cpuT, cpuW, gpuT, gpuW) {
        const a = known(cpuT) ? cpuT - (known(cpuW) ? cpuW * 0.32 : 0) : null, b = known(gpuT) ? gpuT - (known(gpuW) ? gpuW * 0.14 : 0) : null
        const v = a === null ? b : b === null ? a : Math.max(a, b)
        return v === null ? null : Math.round(v)
    },
    fanRps(rpm, full) { return !known(rpm) ? -1 : rpm <= 0 ? 0 : Math.max(0.08, 0.9 * Math.min(1, rpm / (full || 6000))) },
    // the colour of a temperature: it blends from calm to hot instead of jumping; the stops lie at the app's own limits
    heat(v, kind, light) { const l = this.limits[kind] || this.limits.cpu, at = [l[2] - 20, l[2] - 2, l[1] - 2, l[0] + 2], c = light ? ["#1F7F93", "#8F6700", "#B4500B", "#C9282C"] : ["#5FBED2", "#F2C24E", "#F58A3C", "#F05A5A"]; if (!known(v)) return ""; if (v <= at[0]) return c[0]; for (let i = 1; i < 4; ++i) if (v <= at[i]) return mix(c[i - 1], c[i], (v - at[i - 1]) / (at[i] - at[i - 1])); return c[3] },
    isHot(v, kind) { return known(v) && v >= (kind === "gpu" ? this.limits.gpu[0] : this.limits.cpu[1]) },      // the card, the map and the background get warm from here on
    drivePart(d) { return ({nvme: "nvme", sata_m2: "m2sata", sata_ssd: "ssd", hdd: "hdd"})[d.kind] || "drive" },
}
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))
const mix = (a, b, t) => { const x = rgb(a), y = rgb(b); return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("") }

class Air {                                     // parts/Wind.qml: the warm air on its lines
    static EACH = 10                            // comets a vent can have: two on a line
    static TAIL = 8                             // so many of the 40 steps the end of a comet is behind its head
    static pace(k) { return Math.max(0, Math.min(1, (k - 0.25) / 0.6)) }
    static high(v) { return v.k <= 0 ? 0 : v.reach * (0.45 + 0.55 * Air.pace(v.k)) }
    static lanes(v) { return Math.max(2, Math.min(v.dx ? 4 : 5, Math.round(v.len / 21))) }
    static off(f, i, n, side, m, reach, len) {
        const z = Math.max(0.6, Math.min(1.6, len / 112)), s = 0.67 * z * Math.min(1, reach / (88 * z)), k = (2.1 + i * 37 % 10 / 14) * (side ? 0.65 : 1)
        return Math.sin(f * k * Math.PI - i * 1.7 - m) * (1.5 + 7 * f) * (0.8 + i * 53 % 10 / 25) * s + ((i + 0.5) / n - 0.5) * 0.44 * len * f * f - (side ? 0.12 * reach * f * f : 0)
    }
    static level(temps) { let top = -9; for (const [t, kind] of temps) if (known(t)) { const l = Rules.limits[kind]; top = Math.max(top, Math.max(-2, Math.min(1, (t - l[2]) / (l[1] - l[2])))) } return top }
    static tint(t, light) {
        const c = light ? {heat: "#E08A1E", hot: "#E2562B", in: "#0B8577", text: "#1D2430"} : {heat: "#FFA94D", hot: "#FF7A45", in: "#3FD0C2", text: "#E8EBF0"}
        const way = [[-1, c.in], [-0.75, mix(c.in, c.text, 0.6)], [-0.5, mix(c.heat, c.text, 0.45)], [0, c.heat], [1, c.hot]]
        if (t < -2) return c.hot
        let i = 1; for (; i < way.length - 1 && t > way[i][0]; ++i);
        return mix(way[i - 1][1], way[i][1], Math.max(0, t - way[i - 1][0]) / (way[i][0] - way[i - 1][0]))
    }
    constructor() { this.live = []; this.p = []; this.far = []; this.color = ""; this.goal = this.shown = this.warmth = -9; this.cold = 0; this.fade = this.late = 0; this.art = null; this.lines = []; this.shape = ""; this.still = ""; this.fine = 2 }
    // three calm colours at the limits of the numbers, as in the window: a slow mean decides, the next one comes in softly (step)
    temps(list, light) {
        const t = Air.level(list)
        if (t < -2) { if (++this.cold > 4) this.warmth = this.goal = this.shown = -9 }
        else {
            this.cold = 0; this.warmth = this.warmth < -2 ? t : this.warmth + (t - this.warmth) * 0.06
            const to = this.warmth >= 0.95 ? 1 : this.warmth >= 0 ? 0 : -1; if (this.goal < -2 || to > this.goal || this.warmth < this.goal - 0.3) this.goal = to
            if (this.shown < -2 || this.calm) this.shown = this.goal
        }
        this.paint(light)
    }
    paint(light) {                              // qt/airart.py: a comet, and for each vent the light at its mouth with its lines. Only for a new colour or another map
        const color = Air.tint(this.shown, light), fresh = color !== this.color || light !== this.light || !this.art; if (!fresh && this.lines.length === this.live.length) return
        this.color = color; this.light = light; const [r, g, b] = rgb(color), heat = this.shown < -2 ? 0.5 : Math.max(0, Math.min(1, (this.shown + 1) / 2)), show = 0.55 + 0.45 * heat, col = a => `rgba(${r},${g},${b},${a})`
        const sheet = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")] }
        const [comet, x] = sheet(104, 16)
        for (let j = 2; j < 100; ++j) { const f = (j - 1) / 98, pale = light ? 0 : 0.3 * Math.max(0, 2 * f - 1), q = [r, g, b].map(v => Math.round(v + (255 - v) * pale)), h = (0.8 + 2.3 * f) * (j > 96 ? Math.sqrt(Math.max(0, 1 - ((j - 96.4) / 3.1) ** 2)) : 1); x.fillStyle = `rgba(${q},${f * show})`; x.fillRect(j, 8 - h, 1, 2 * h) }      // column by column: no seams
        const [glow, y] = sheet(64, 64), k = (light ? 0.26 : 0.2) * (0.5 + heat) * show, G = y.createRadialGradient(0, 32, 0, 0, 32, 32); for (let j = 0; j <= 8; ++j) { const d = j / 8; G.addColorStop(d, col(k * (1 - d) ** 2 * (1 + 2 * d))) }
        y.setTransform(2, 0, 0, 1, 0, 0); y.fillStyle = G; y.fillRect(0, 0, 32, 64); this.art = comet
        this.lines = this.live.map((v, m) => {
            const mg = Math.round(0.11 * v.len + 10), n = Air.lanes(v), [c, z] = sheet(Math.ceil(this.fine * v.reach), Math.ceil(this.fine * (v.len + 2 * mg))); z.scale(this.fine, this.fine); z.drawImage(glow, 0, mg - v.len * 0.125, v.len * 0.42, v.len * 1.25)      // one picture a vent
            for (let i = 0; i < n; ++i) for (let j = 0; j < 28; ++j) { const at = q => [q * v.reach, mg + 6 + (i + 0.5) / n * (v.len - 12) + Air.off(q, i, n, !!v.dx, m, v.reach, v.len)], q = (j + 1) / 28; z.strokeStyle = col((light ? 0.6 : 0.42) * show * (1 - q)); z.lineWidth = 1.15 - 0.45 * q; z.beginPath(); z.moveTo(...at(j / 28)); z.lineTo(...at(q)); z.stroke() }
            return {c, mg} })
    }
    // a comet's way in 40 steps of time, worked out once: [how far of the length, how far beside the vent's start]; it slows down on its way
    way(v, m, i) { const n = Air.lanes(v), out = []; for (let j = 0; j <= 41; ++j) { const f = 1 - Math.pow(1 - Math.min(1, j / 40), 1.8); out.push(f, 6 + (i + 0.5) / n * (v.len - 12) + Air.off(f, i, n, !!v.dx, m, v.reach, v.len)) } return out }
    set(vents, calm) {
        const shape = vents.map(v => [v.x, v.y, v.len, v.reach, v.dx, v.dy]).join(), look = calm ? vents.map(v => Math.round(Air.high(v))).join() : ""; this.live = vents; this.calm = calm
        if (shape !== this.shape) {
            this.shape = shape; this.lines = []; if (this.color) this.paint(this.light)
            this.p = vents.map((v, m) => Array.from({length: 2 * Air.lanes(v)}, (_, c) => { const l = c >> 1, wait = (l * 0.37 + m * 0.21 + (c % 2) * 0.5) % 1; return {way: this.way(v, m, l), sp: 0.85 + l * 29 % 10 / 30, wait, ph: Math.max(0.05, 1 - wait), on: v.k > 0} })); this.far = vents.map(Air.high)
        } else if (calm && look !== this.still) { this.far = vents.map(Air.high); this.p.forEach((l, m) => l.forEach(p => { p.on = vents[m].k > 0; p.ph = Math.max(0.05, 1 - p.wait) })) }
        this.still = look
    }
    step(dt) {                                  // 30 a second at most, also while a finger moves the page at 60
        this.late += dt; if (this.late < 0.0325) return; dt = Math.min(0.1, this.late); this.late = 0
        if (this.shown !== this.goal && (this.fade += dt) >= 0.09) { this.fade = 0; this.shown = Math.abs(this.goal - this.shown) <= 0.1 ? this.goal : Math.round((this.shown + (this.goal > this.shown ? 0.1 : -0.1)) * 10) / 10; this.paint(this.light) }
        for (let m = 0; m < this.live.length; ++m) {
            const v = this.live[m], go = dt * (0.45 + 1.1 * Air.pace(v.k)); let some = false
            for (const p of this.p[m]) {        // a fan that stops sends out no new ones; those on their way still finish it
                if (!p.on) { if (v.k <= 0) continue; p.on = true; p.ph = -p.wait }
                p.ph += go * p.sp; if (p.ph >= 1) { if (v.k > 0) p.ph -= 1; else p.on = false } else if (p.ph <= 0 && v.k <= 0) p.on = false
                some = some || p.on
            }
            const to = Air.high(v); if (to === 0 && some) continue
            this.far[m] += Math.abs(to - this.far[m]) < 0.3 ? to - this.far[m] : (to - this.far[m]) * Math.min(1, dt * 2)
        }
    }
    draw(x) {
        if (!this.art) return; const B = x.getTransform()
        for (let m = 0; m < this.live.length; ++m) {
            const v = this.live[m], far = this.far[m], side = v.dx !== 0; if (far <= 0.5) continue
            x.save(); x.translate(v.x + (side ? 0 : v.len / 2), v.y + (side ? v.len / 2 : 0)); if (!side) x.rotate(Math.PI / 2 * v.dy); else if (v.dx < 0) x.scale(-1, 1)
            const l = this.lines[m]; if (l) x.drawImage(l.c, 0, -v.len / 2 - l.mg, far, v.len + 2 * l.mg); x.restore()
            const thick = 7 * Math.max(0.8, Math.min(1.5, v.len / 112))
            for (const p of this.p[m]) {
                if (!p.on || p.ph <= 0) continue
                const a = p.way, h = p.ph * 40, e = Math.max(0, h - Air.TAIL), i = Math.floor(h), j = Math.floor(e), u = h - i, w = e - j
                const s1 = (a[2 * i] + (a[2 * i + 2] - a[2 * i]) * u) * far, o1 = a[2 * i + 1] + (a[2 * i + 3] - a[2 * i + 1]) * u, s0 = (a[2 * j] + (a[2 * j + 2] - a[2 * j]) * w) * far, o0 = a[2 * j + 1] + (a[2 * j + 3] - a[2 * j + 1]) * w
                const ds = s1 - s0, d0 = o1 - o0, long = Math.hypot(ds, d0) || 1, len = long + 1, tall = thick * (1 - 0.6 * p.ph) * Math.min(1, p.ph / 0.06, (1 - p.ph) / 0.2)
                const X = v.x + (side ? v.dx * s0 : o0), Y = v.y + (side ? o0 : v.dy * s0), c = (side ? v.dx * ds : d0) / long, s = (side ? d0 : v.dy * ds) / long       // (one matrix instead of save, turn and restore)
                x.setTransform(B.a * c + B.c * s, B.b * c + B.d * s, B.c * c - B.a * s, B.d * c - B.b * s, B.a * X + B.c * Y + B.e, B.b * X + B.d * Y + B.f); x.drawImage(this.art, 0, -tall / 2, len, tall)
            }
            x.setTransform(B)
        }
    }
}

class PcMap {
    // data: phone_map.json; host: the element it fills; o: {pick(part)}
    constructor(host, data, o) {
        this.host = host; this.d = data; this.o = o || {}; this.c = document.createElement("canvas"); this.c.className = "mapc"; host.appendChild(this.c); this.x = this.c.getContext("2d")
        this.sel = null; this.ups = []; this.zoom = 1; this.at = [0, 0]; this.ang = data.fans.map(() => 0); this.rps = data.fans.map(() => 0); this.now = data.fans.map(() => 0); this.t = 0; this.air = new Air(); this.live = null; this.layers = null; this.theme = {light: false, accent: "#5B8DEF"}; this.calm = false; this.paths = new Map(); this.warmth = {}
        this.view = PcMap.extent(data); const w0 = (data.wind || [])[0] || [0, 0]; this.vents = (data.vents || []).map(v => Object.assign({}, v, {x: v.x + w0[0], y: v.y + w0[1]}))
        this.hands(); this.size()
        this.eye = new ResizeObserver(() => { this.size(); this.draw() }); this.eye.observe(host)
    }
    end() { this.eye.disconnect(); this.c.remove() }
    static extent(d) {                          // the case and the air around it (without the app's own words beside the map)
        let a = [1e9, 1e9, -1e9, -1e9]; for (const n of d.n) if (n.k === "r" && n.w > 60) { const [p, q, r, s, e, f] = n.m; for (const [x, y] of [[0, 0], [n.w, 0], [0, n.h], [n.w, n.h]]) { const X = p * x + r * y + e, Y = q * x + s * y + f; a = [Math.min(a[0], X), Math.min(a[1], Y), Math.max(a[2], X), Math.max(a[3], Y)] } }
        const w = (d.wind || [])[0] || [0, 0], room = [8, 8, 8, 8]; for (const v of d.vents || []) { if (v.dx < 0) room[0] = v.reach + 2; if (v.dx > 0) room[2] = v.reach + 2; if (v.dy < 0) room[1] = v.reach + 2 }
        return [a[0] - room[0], a[1] - room[1], a[2] - a[0] + room[0] + room[2], a[3] - a[1] + room[1] + room[3]]
    }
    size() { const w = this.host.clientWidth, h = this.host.clientHeight, r = Math.min(3, window.devicePixelRatio || 1); if (!w || !h) return; if (this.c.width !== Math.round(w * r) || this.c.height !== Math.round(h * r)) { this.c.width = Math.round(w * r); this.c.height = Math.round(h * r); this.layers = null } this.r = r; this.w = w; this.h = h; this.fit = Math.min(w / this.view[2], h / this.view[3]); const fine = Math.max(1, Math.min(2.5, Math.ceil(this.fit * r * 4) / 4)); if (fine !== this.air.fine) { this.air.fine = fine; this.air.lines = []; if (this.air.color) this.air.paint(this.air.light) } this.hold() }
    // where the drawing lies on the screen now: scene -> css pixels
    place() { const k = this.fit * this.zoom; return [k, this.w / 2 - (this.view[0] + this.view[2] / 2) * k + this.at[0], this.h / 2 - (this.view[1] + this.view[3] / 2) * k + this.at[1]] }
    hold() { const mx = Math.max(0, (this.view[2] * this.fit * this.zoom - this.w) / 2 + (this.zoom > 1 ? 24 : 0)), my = Math.max(0, (this.view[3] * this.fit * this.zoom - this.h) / 2 + (this.zoom > 1 ? 24 : 0)); this.at = [Math.max(-mx, Math.min(mx, this.at[0])), Math.max(-my, Math.min(my, this.at[1]))]; this.c.style.touchAction = this.zoom > 1 ? "none" : "pan-y" }
    color(c) { if (!c) return "transparent"; const i = c.indexOf("|"); if (i > 0) c = this.theme.light ? c.slice(i + 1) : c.slice(0, i); return c[0] === "@" ? this.theme.accent + c.slice(1) : c }
    paint(x, g) { const s = g.c ? x.createRadialGradient(g.f[0], g.f[1], 0, g.c[0], g.c[1], g.c[2]) : x.createLinearGradient(...g.l); for (const [p, c] of g.s) s.addColorStop(p, this.color(c)); return s }
    path(n) { let p = this.paths.get(n.d); if (!p) this.paths.set(n.d, p = new Path2D(n.d)); return p }
    shape(x, n, lang) {
        x.save(); x.transform(...n.m); if (n.o !== undefined) x.globalAlpha *= n.o
        if (n.k === "r") {
            const b = n.b || 0, w = n.p === "battery" && n.f && n.f[0] === "@" ? n.w * Math.max(0, Math.min(100, this.charge())) / 100 : n.w; x.beginPath(); const q = Math.max(0, Math.min(n.q || 0, w / 2, n.h / 2) - b / 2); if (w > b && n.h > b) x.roundRect(b / 2, b / 2, w - b, n.h - b, q)
            if (n.g || n.f) { x.fillStyle = n.g ? this.paint(x, n.g) : this.color(n.f); x.fill() } if (b) { x.strokeStyle = this.color(n.s); x.lineWidth = b; x.stroke() }
        } else if (n.k === "p") {
            const p = this.path(n); if (n.g || n.f) { x.fillStyle = n.g ? this.paint(x, n.g) : this.color(n.f); x.fill(p) } if (n.s) { x.strokeStyle = this.color(n.s); x.lineWidth = n.w; x.lineCap = x.lineJoin = "round"; if (n.h) x.setLineDash(n.h.map(v => v * n.w)); x.stroke(p) }
        } else if (n.k === "t") {
            let s = (typeof n.t === "string" ? n.t : n.t[lang]).replace(/\u200f/g, ""); x.fillStyle = this.color(n.f); x.font = `${n.b ? 600 : 400} ${n.z}px system-ui, sans-serif`; x.textBaseline = "alphabetic"; x.direction = "ltr"; x.textAlign = n.a === 1 ? "center" : n.a === 2 ? "right" : "left"; if (!n.a && n.w && x.measureText(s).width > 1.15 * n.w) { while (s && x.measureText(s + "\u2026").width > n.w) s = s.slice(0, -1); s = s.trimEnd() + "\u2026" }      // shortened as on the PC
            x.fillText(s, n.a === 1 ? n.w / 2 : n.a === 2 ? n.w : 0, n.v || n.z)
        }
        x.restore()
    }
    charge() { const b = this.live && this.live.battery; return b ? b.pct : 0 }
    mine(p, sel) { return p === sel || (sel === "cpu" && p === "pipes" && !this.d.n.some(n => n.p === "cpu")) }      // a desktop's processor lies under its cooler: that lights up
    canvas(w, h) { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); return c }
    build() {                                   // everything that stands still, in as few pictures as the order of the drawing allows; as fine as the zoom needs
        const k = this.fit * Math.min(this.zoom, 3) * this.r, W = this.view[2] * k, H = this.view[3] * k, lang = this.theme.fa ? "fa" : "en"; this.k = k; this.layers = []; let cur = []
        const flat = nodes => { const c = this.canvas(W, H), x = c.getContext("2d"); x.setTransform(k, 0, 0, k, -this.view[0] * k, -this.view[1] * k); for (const n of nodes) { this.shape(x, n, lang) } return c }
        const flush = () => { if (cur.length) this.layers.push({c: flat(cur)}); cur = [] }
        for (const n of this.d.n) { if (n.k === "r" || n.k === "p" || n.k === "t") cur.push(n); else { flush(); this.layers.push(n.k === "f" ? {f: n.i, parts: this.fan(this.d.fans[n.i], k, lang)} : n) } } flush()
        this.warm = (this.d.glows || []).map(g => { const c = this.canvas(128, 128), x = c.getContext("2d"), s = x.createRadialGradient(64, 64, 0, 64, 64, 64), [r, gr, b] = rgb(this.color(g.c)); s.addColorStop(0, `rgba(${r},${gr},${b},.5)`); s.addColorStop(0.6, `rgba(${r},${gr},${b},.1)`); s.addColorStop(1, `rgba(${r},${gr},${b},0)`); x.fillStyle = s; x.fillRect(0, 0, 128, 128); return c })
    }
    fan(f, k, lang) {                           // standing and turning pictures of one fan, in their order
        const R = f.r * 1.25, out = []; let was = -1, x = null
        for (const n of f.n) { const r = n.r ? 1 : 0; if (r !== was) { was = r; const c = this.canvas(2 * R * k, 2 * R * k); x = c.getContext("2d"); x.setTransform(k, 0, 0, k, (R - f.x) * k, (R - f.y) * k); out.push({r, c}) } this.shape(x, n, lang) }
        return {R, list: out}
    }
    // new readings (the message of the core); fans: which reading turns which fan
    set(live, theme, calm) {
        const t = JSON.stringify([theme, live.battery && live.battery.pct]); if (t !== this.told) { this.told = t; this.theme = theme; this.layers = null } this.live = live; this.calm = calm
        const fans = live.fans || [], full = this.d.fan_full || 6000, by = r => fans.filter(f => r.test(f[0])).map(f => f[1]), avg = a => a.length ? a.reduce((s, v) => s + v, 0) / a.length : undefined
        const read = (f, i) => this.d.hw.kind === "laptop" ? (fans[i] || fans[0] || [])[1] : f.p === "gpu" ? by(/^GPU/)[0] : f.p === "cpu" || f.p === "pipes" ? by(/CPU/)[0] : f.p === "psu" ? undefined : avg(fans.filter(q => !/^(GPU|CPU)/.test(q[0])).map(q => q[1]))
        this.rps = this.d.fans.map((f, i) => { const v = Rules.fanRps(read(f, i), full); return v < 0 ? 0 : v }); this.air.temps([[live.cpu.temp, "cpu"], [live.gpu.temp, "gpu"]], theme.light)
        this.air.set(fans.length ? this.vents.map(v => Object.assign({}, v, {k: Math.max(0, Math.min(1, ((v.fan === undefined ? avg(fans.map(q => q[1])) : (fans[v.fan] || fans[0])[1]) || 0) / full))})) : [], calm)
        const s = (t, lo, no) => known(t) ? Math.max(lo, Math.min(1, (t - 30) / 55)) : no; this.heat = [s(live.cpu.temp, 0.25, 0.3), s(live.gpu.temp, 0.2, 0.25)]; this.temps = {cpu: live.cpu.temp, gpu: live.gpu.temp}; this.draw()
    }
    select(p) {                                 // a part comes off the map: it rises, its layers part a little and the rest steps back. The one before goes back to its place
        if (p === this.sel) return; this.sel = p; this.ups = this.calm ? [] : this.ups.filter(u => u.p !== p); for (const u of this.ups) u.to = 0
        if (p) this.ups.push({p, e: this.calm ? 1 : 0, to: 1, key: ""}); this.look()
    }
    raise(u) {                                  // the pictures of a part that is off the map: a soft shadow, its lower layer, what lies on it. Made once
        const z = Math.min(3, this.way ? this.way.z : this.zoom), k = this.fit * z * this.r, lang = this.theme.fa ? "fa" : "en", key = [k.toFixed(2), this.theme.light, this.theme.accent, lang, this.charge()].join(); if (u.key === key) return u; u.key = key
        const mine = this.d.n.filter(n => this.mine(n.p, u.p) && "rptf".includes(n.k)), area = n => n.k === "r" ? Math.abs((n.m[0] * n.m[3] - n.m[1] * n.m[2]) * n.w * n.h) : 0, big = Math.max(0, ...mine.map(area)), fans = mine.some(n => n.k === "f"), V = this.view, mid = n => { const u = (n.w || 0) / 2, v = n.k === "t" ? 0 : (n.h || 0) / 2; return [n.m[0] * u + n.m[2] * v + n.m[4], n.m[1] * u + n.m[3] * v + n.m[5]] }
        const under = mine.filter(n => area(n) >= 0.5 * big && big > 0).map(n => { const [X, Y] = mid(n), w = Math.abs(n.m[0] * n.w) / 2, h = Math.abs(n.m[3] * n.h) / 2; return [X - w, Y - h, X + w, Y + h] }), on = n => { if (n.k === "p") return false; const [X, Y] = mid(n); return under.some(b => X > b[0] && X < b[2] && Y > b[1] && Y < b[3]) }      // what lies beside it (memory chips) stays with the lower layer
        u.rise = Math.min(9, 0.18 * Math.min(...under.map(b => b[3] - b[1]), 50))
        if (!u.box) { const q = 0.5, c = this.canvas(V[2] * q, V[3] * q), x = c.getContext("2d", {willReadFrequently: true}); let a = [1e9, 1e9, -1e9, -1e9]; x.setTransform(q, 0, 0, q, -V[0] * q, -V[1] * q); for (const n of mine) if (n.k === "f") { const f = this.d.fans[n.i]; a = [Math.min(a[0], f.x - f.r), Math.min(a[1], f.y - f.r), Math.max(a[2], f.x + f.r), Math.max(a[3], f.y + f.r)] } else this.shape(x, n, lang)
            const d = x.getImageData(0, 0, c.width, c.height).data; for (let j = 0; j < c.height; ++j) for (let i = 0; i < c.width; ++i) if (d[4 * (j * c.width + i) + 3] > 20) { const X = i / q + V[0], Y = j / q + V[1]; a = [Math.min(a[0], X - 2), Math.min(a[1], Y - 2), Math.max(a[2], X + 4), Math.max(a[3], Y + 4)] } u.box = [a[0], a[1], a[2] - a[0], a[3] - a[1]] }
        const [bx, by, w, h] = u.box, o = 30, sheet = () => { const c = this.canvas((w + 2 * o) * k, (h + 2 * o) * k), x = c.getContext("2d"); x.setTransform(k, 0, 0, k, (o - bx) * k, (o - by) * k); return [c, x] }; u.at = [bx - o, by - o, w + 2 * o, h + 2 * o]; u.list = []; let was = null, x = null
        for (const n of mine) { if (n.k === "f") { was = null; u.list.push({f: n.i, parts: this.fan(this.d.fans[n.i], k, lang)}); continue } const top = !fans && big > 0 && area(n) < 0.5 * big && on(n); if (was !== top) { const [c, y] = sheet(); u.list.push({c, top}); was = top; x = y } this.shape(x, n, lang) }
        const [c, y] = sheet(); y.save(); y.setTransform(1, 0, 0, 1, 0, 0); const throw_ = (color, blur, down) => { y.shadowColor = color; y.shadowBlur = blur * k; y.shadowOffsetY = down * k; for (const l of u.list) if (l.c && !l.top) y.drawImage(l.c, 0, 0); else if (l.parts) { const f = this.d.fans[l.f]; y.fillStyle = "#000"; y.beginPath(); y.arc((f.x - bx + o) * k, (f.y - by + o) * k, f.r * 0.97 * k, 0, 7); y.fill() } }
        throw_(this.theme.light ? "rgba(30,41,59,.45)" : "rgba(0,0,0,.8)", 14, 8); throw_(this.theme.accent + "99", 5, 0); y.restore(); u.shade = c; return u
    }
    look() {                                    // a chosen part comes to the middle, a little nearer: what lies around it stays in sight
        const b = this.sel && this.d.boxes[this.sel]; if (!b) { this.go(1, [0, 0]); return }
        const z = Math.max(1, Math.min(1.9, 0.5 * Math.min(this.w / (b[2] * this.fit), this.h / (b[3] * this.fit)))), k = this.fit * z; this.go(z, [-(b[0] + b[2] / 2 - this.view[0] - this.view[2] / 2) * k, -(b[1] + b[3] / 2 - this.view[1] - this.view[3] / 2) * k])
    }
    go(z, at) { if (this.calm) { this.zoom = z; this.at = at; this.layers = null; this.hold(); this.draw(); return } this.way = {z0: this.zoom, a0: this.at, z, at, t: 0} }
    step(z) { this.go(Math.max(1, Math.min(4, z === 0 ? 1 : this.zoom * (z > 0 ? 1.5 : 1 / 1.5))), z === 0 ? [0, 0] : this.at.map(v => v * (z > 0 ? 1.5 : 1 / 1.5))) }
    beat(dt) {                                  // one picture further
        if (this.ups.length) this.ups = this.ups.filter(u => { u.e = u.to ? Math.min(1, u.e + dt / 0.42) : Math.max(0, u.e - dt / 0.26); return u.to || u.e > 0 })
        if (this.way) { const w = this.way; w.t = Math.min(1, w.t + dt / 0.46); const e = 1 - Math.pow(1 - w.t, 3); this.zoom = w.z0 + (w.z - w.z0) * e; this.at = [0, 1].map(i => w.a0[i] + (w.at[i] - w.a0[i]) * e); if (w.t >= 1) { this.way = null; this.layers = null } this.hold() }
        if (!this.calm) { this.t += dt; this.now = this.now.map((v, i) => { const q = v + (this.rps[i] - v) * Math.min(1, dt * 1.6); this.ang[i] = (this.ang[i] + q * dt * 2 * Math.PI) % (2 * Math.PI); return q }); this.air.step(dt) } this.draw()
    }
    draw() {
        if (!this.w || !this.live) return; if (!this.layers) this.build(); const x = this.x, [k, ox, oy] = this.place(), r = this.r, V = this.view; x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, this.c.width, this.c.height); x.setTransform(k * r, 0, 0, k * r, ox * r, oy * r)
        const fan = l => { const f = this.d.fans[l.f], {R, list} = l.parts; for (const q of list) if (q.r) { x.save(); x.translate(f.x, f.y); x.rotate(f.m * this.ang[l.f]); x.drawImage(q.c, -R, -R, 2 * R, 2 * R); x.restore() } else x.drawImage(q.c, f.x - R, f.y - R, 2 * R, 2 * R) }
        for (const l of this.layers) {
            x.globalAlpha = 1
            if (l.c) x.drawImage(l.c, V[0], V[1], l.c.width / this.k, l.c.height / this.k)
            else if (l.parts) fan(l)
            else if (l.k === "w") this.air.draw(x)
            else if (l.k === "g") { const g = this.d.glows[l.i], q = g.r * (1 + 0.04 * Math.sin(this.calm ? 0 : this.t / g.s * 2 * Math.PI)); x.globalAlpha = this.heat[l.i] || 0; x.drawImage(this.warm[l.i], g.x - q, g.y - q, 2 * q, 2 * q) }
            else if (l.k === "h" && !this.calm) { const h = this.d.heat[l.i]; x.save(); x.transform(...h.m); x.strokeStyle = this.color(h.c); x.lineWidth = h.w; x.lineCap = "round"; x.setLineDash([Math.max(0.05, h.on - h.w), h.off + h.w]); x.lineDashOffset = -this.t * h.v % (h.on + h.off); x.stroke(this.path(h)); x.restore() }
        }
        x.globalAlpha = 1; if (this.d.hw.kind === "laptop") for (const p of ["cpu", "gpu"]) this.tint(x, p)      // (a desktop's card and cooler are no single chip: the glow says it)
        if (!this.ups.length) return
        const ease = u => 1 - Math.pow(1 - u.e, 3); x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 0.66 * Math.max(...this.ups.map(ease)); x.fillStyle = this.theme.light ? "#EEF1F6" : "#0A0D13"; x.fillRect(0, 0, this.c.width, this.c.height); x.restore()
        for (const u of this.ups) {
            this.raise(u); const e = ease(u), [bx, by, w, h] = u.box, z = 1 + e * Math.min(0.14, 18 / Math.max(w, h)), up = u.rise * e
            const part = down => { x.save(); x.translate(bx + w / 2, by + h / 2 - down); x.scale(z, z); x.translate(-bx - w / 2, -by - h / 2) }
            part(0); x.globalAlpha = e; x.drawImage(u.shade, ...u.at); x.restore(); let told = false
            for (const l of u.list) { part(l.top ? 3 * e + up : 3 * e); if (l.c) x.drawImage(l.c, ...u.at); else fan(l); if (!told && l.c && this.d.hw.kind === "laptop" && (u.p === "cpu" || u.p === "gpu")) { told = true; this.tint(x, u.p) } x.restore() }
        }
    }
    tint(x, p) {                                // the chip takes the colour of its temperature, and glows when it is hot
        const n = this.d.n.find(n => n.k === "r" && n.p === p), t = this.temps && this.temps[p]; if (!n || !known(t)) return; let w = this.warmth[p]; w = this.warmth[p] = w === undefined || this.calm ? t : w + (t - w) * 0.06
        const c = Rules.heat(w, p, this.theme.light), q = Math.min(n.q || 0, n.h / 2); x.save(); x.transform(...n.m)
        if (Rules.isHot(t, p)) { const k = p + c + this.k.toFixed(2); if (!this.halo || !this.halo[p] || this.halo[p].k !== k) { const o = 26, z = Math.min(3, this.k), s = this.canvas((n.w + 2 * o) * z, (n.h + 2 * o) * z), y = s.getContext("2d"); y.scale(z, z); y.shadowColor = c; y.shadowBlur = 20 * z; y.fillStyle = c; y.beginPath(); y.roundRect(o, o, n.w, n.h, q); y.fill(); y.shadowColor = "transparent"; y.globalCompositeOperation = "destination-out"; y.fill(); (this.halo = this.halo || {})[p] = {k, s, o} } const h = this.halo[p]; x.drawImage(h.s, -h.o, -h.o, n.w + 2 * h.o, n.h + 2 * h.o) }
        x.fillStyle = c + "38"; x.strokeStyle = c; x.lineWidth = 1.6; x.beginPath(); x.roundRect(0.8, 0.8, n.w - 1.6, n.h - 1.6, q); x.fill(); x.stroke(); x.restore()
    }
    hit(px, py) {                               // what lies under a finger: the part drawn last there; a little beside it counts too
        const [k, ox, oy] = this.place(), X = (px - ox) / k, Y = (py - oy) / k, x = this.x, can = this.d.can
        for (const room of [0, 5, 11]) {
            for (let i = this.d.n.length - 1; i >= 0; --i) {
                const n = this.d.n[i]; if (!n.p || can.indexOf(n.p) < 0) continue
                if (n.k === "f") { const f = this.d.fans[n.i]; if (Math.hypot(X - f.x, Y - f.y) < f.r + room) return n.p; continue } if (n.k !== "r" && n.k !== "p") continue
                const m = new DOMMatrix(n.m).inverse(), u = m.a * X + m.c * Y + m.e, v = m.b * X + m.d * Y + m.f
                if (n.k === "r") { if (u > -room && v > -room && u < n.w + room && v < n.h + room) return n.p } else { x.save(); x.setTransform(1, 0, 0, 1, 0, 0); x.lineWidth = (n.w || 1) + 4 + 2 * room; const yes = (n.f || n.g) && x.isPointInPath(this.path(n), u, v) || x.isPointInStroke(this.path(n), u, v); x.restore(); if (yes) return n.p }
            }
        }
        return null
    }
    hands() {
        const on = new Map(), c = this.c; let was = null, moved = 0, last = 0, near = 1; const at = e => { const b = c.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top] }
        c.addEventListener("pointerdown", e => { on.set(e.pointerId, at(e)); if (on.size === 1) moved = 0; was = null; try { c.setPointerCapture(e.pointerId) } catch (_) {} })
        c.addEventListener("pointermove", e => { if (!on.has(e.pointerId)) return; const p = on.get(e.pointerId), q = at(e); on.set(e.pointerId, q); moved += Math.hypot(q[0] - p[0], q[1] - p[1])
            if (on.size === 2) { const [a, b] = [...on.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; if (was) { const z = Math.max(1, Math.min(4, this.zoom * d / was.d)), f = z / this.zoom; this.at = [0, 1].map(i => { const half = (i ? this.h : this.w) / 2; return mid[i] - half - (was.mid[i] - half - this.at[i]) * f }); this.zoom = z; this.way = null; this.hold(); this.draw() } was = {d, mid} }
            else if (this.zoom > 1 && moved > 6) { this.at = [this.at[0] + q[0] - p[0], this.at[1] + q[1] - p[1]]; this.way = null; this.hold(); this.draw() } })
        const up = e => { if (!on.delete(e.pointerId)) return; if (was) { was = null; moved = 99; this.layers = null; this.draw() } if (e.type === "pointerup" && !on.size && moved < 8) { const p = at(e), t = performance.now()
            if (t - last < 300) { last = 0; if (this.o.pick && this.sel) this.o.pick(null); if (near > 1.2) { this.go(1, [0, 0]) } else { const z = 2.2, k = z / this.zoom; this.go(z, [0, 1].map(i => { const d = p[i] - (i ? this.h : this.w) / 2; return d - (d - this.at[i]) * k })) } return }      // twice: nearer to that place, or back
            last = t; near = this.zoom; if (this.o.pick) this.o.pick(this.hit(p[0], p[1])) } }
        c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up)
    }
}
