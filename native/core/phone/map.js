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

class Air {                                     // parts/Wind.qml
    static EACH = 13
    static pace(k) { return Math.max(0, Math.min(1, (k - 0.25) / 0.6)) }
    static high(v) { return v.k <= 0 ? 0 : v.reach * (0.22 + 0.78 * Air.pace(v.k)) }
    static wanted(v) { return v.k <= 0 ? 0 : Math.max(1, Math.round((4 + (Air.EACH - 4) * Air.pace(v.k)) * Math.min(1, v.len / 100))) }
    static level(temps) { let top = -9; for (const [t, kind] of temps) if (known(t)) { const l = Rules.limits[kind]; top = Math.max(top, Math.max(-2, Math.min(1, (t - l[2]) / (l[1] - l[2])))) } return top }
    static tint(t, light) {
        const c = light ? {heat: "#E08A1E", hot: "#E2562B", read: "#1F86D6", in: "#0B8577", text: "#1D2430", max: "#D92D20"} : {heat: "#FFA94D", hot: "#FF7A45", read: "#5AB8FF", in: "#3FD0C2", text: "#E8EBF0", max: "#FF3B30"}
        const way = [[-2, c.read], [-1, c.in], [-0.75, mix(c.in, c.text, 0.6)], [-0.5, mix(c.heat, c.text, 0.45)], [0, c.heat], [0.5, c.hot], [1, c.max]]
        if (t < -2) return c.hot
        let i = 1; for (; i < way.length - 1 && t > way[i][0]; ++i);
        return mix(way[i - 1][1], way[i][1], (t - way[i - 1][0]) / (way[i][0] - way[i - 1][0]))
    }
    constructor() { this.live = []; this.p = []; this.want = []; this.haze = []; this.t = 0; this.color = ""; this.shown = this.warmth = -9; this.cold = 0; this.art = []; this.still = "" }
    temps(list, light) {
        const t = Air.level(list)
        if (t < -2) { if (++this.cold > 4) this.warmth = this.shown = -9 }
        else { this.cold = 0; this.warmth = this.warmth < -2 ? t : this.warmth + (t - this.warmth) * 0.4; if (this.shown < -2 || Math.abs(this.warmth - this.shown) >= 0.1) this.shown = Math.round(this.warmth * 10) / 10 }
        const c = Air.tint(this.shown, light); if (c !== this.color || light !== this.light) { this.color = c; this.light = light; this.paint() }
    }
    paint() {                                   // qt/airart.py: three wisps and the haze, at twice their size
        const [r, g, b] = rgb(this.color), W = 104, H = 64, col = a => `rgba(${r},${g},${b},${a})`
        this.art = [[1, 0], [-1, 0.5], [0.8, 1.1]].map(([way, start]) => {
            const c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d"); x.lineCap = "round"; let was = null
            for (let j = 0; j <= 30; ++j) { const f = j / 30, at = [4 + (W - 8) * f, H / 2 + way * 8.4 * Math.sin(f * 3.8 + start)]
                if (was) { const s = Math.max(0, Math.sin(Math.PI * Math.min(1, 0.06 + 0.94 * f))); x.strokeStyle = col(Math.min(1, 1.5 * s)); x.lineWidth = 1.2 + 3 * s; x.beginPath(); x.moveTo(...was); x.lineTo(...at); x.stroke() } was = at }
            return c })
        const c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d"), d = x.createImageData(W, H), k = this.light ? 0.4 : 0.36
        for (let i = 0; i < W; ++i) { const u = 1 - (i + 0.5) / W; for (let j = 0; j < H; ++j) { const e = Math.min(1, Math.min(j + 0.5, H - 0.5 - j) / (4 + 12 * (1 - u))), q = 4 * (j * W + i); d.data[q] = r; d.data[q + 1] = g; d.data[q + 2] = b; d.data[q + 3] = Math.round(255 * k * u * u * e * e * (3 - 2 * e)) } }
        x.putImageData(d, 0, 0); this.art.push(c)
    }
    some(n, i) { return this.calm ? (n * 7 + i * 3) % 10 / 10 : Math.random() }
    born(p, v, n, age) { const f = Air.pace(v.k); p.u = ((n * 5 + 2) % 13 + 0.2 + 0.6 * this.some(n, 0)) / 13 - 0.5; p.far = Air.high(v) * (0.85 + 0.25 * this.some(n, 1)); p.v = 12 + 100 * f; p.len = Math.min(52, p.far * (0.55 + 0.2 * this.some(n, 2))); p.life = p.far / (0.8 * p.v); p.age = age * p.life; p.turn = 6.28 * this.some(n, 3); p.on = true }
    set(vents, calm) {
        this.calm = calm; const same = vents.length === this.live.length; this.live = vents; this.want = vents.map(Air.wanted); const look = vents.map(v => [Air.wanted(v), Math.round(Air.high(v))]).join()
        if (!same || (calm && this.still !== look)) { this.p = vents.map((v, m) => Array.from({length: 13}, (_, n) => { const p = {on: false}; if (n < this.want[m]) this.born(p, v, n, (n + 0.6) / this.want[m]); return p })); this.haze = vents.map(Air.high) }
        this.still = calm ? look : ""
    }
    step(dt) {
        this.t += dt
        this.live.forEach((v, m) => { const to = Air.high(v); this.haze[m] += Math.abs(to - this.haze[m]) < 0.3 ? to - this.haze[m] : (to - this.haze[m]) * Math.min(1, dt * 2)
            this.p[m].forEach((p, n) => { if (!p.on) { if (n >= this.want[m]) return; this.born(p, v, n, 0) } p.age += dt; if (p.age >= p.life) p.on = false }) })
    }
    draw(x) {
        this.live.forEach((v, m) => {
            const h = this.haze[m]; if (h > 0.5) { x.save(); x.translate(v.x + (v.dx ? 0 : v.len / 2), v.y + (v.dx ? v.len / 2 : 0)); x.rotate(v.dx > 0 ? 0 : v.dx < 0 ? Math.PI : Math.PI / 2 * v.dy); x.drawImage(this.art[3], 0, -(v.len + 8) / 2, h, v.len + 8); x.restore() }
            this.p[m].forEach((p, n) => { if (!p.on) return
                const k = p.age / p.life, s = p.far * (k - 0.2 * k * k) / 0.8, sway = Math.sin(p.turn + this.t * 2.2 + s * 0.06) * Math.min(1, s / 14), len = p.len, z = Math.min(1, 1.9 * (1 - k)); if (z < 0.2) return
                const out = s - len / 2, side = (p.u + 0.5) * (v.len - 12) + 6 + p.u * 0.3 * s + 2 * sway, lean = p.u * 0.3 + 0.12 * sway
                x.save(); x.translate(v.x + (v.dx ? v.dx * out : side), v.y + (v.dx ? side : v.dy * out)); x.rotate(v.dx > 0 ? lean : v.dx < 0 ? Math.PI - lean : lean - Math.PI / 2); x.scale(z, z); x.drawImage(this.art[n % 3], -len / 2, -16, len, 32); x.restore() })
        })
    }
}

class PcMap {
    // data: phone_map.json; host: the element it fills; o: {touch, pick(part)}
    constructor(host, data, o) {
        this.host = host; this.d = data; this.o = o || {}; this.c = document.createElement("canvas"); this.c.className = "mapc"; host.appendChild(this.c); this.x = this.c.getContext("2d")
        this.sel = null; this.zoom = 1; this.at = [0, 0]; this.ang = data.fans.map(() => 0); this.rps = data.fans.map(() => 0); this.now = data.fans.map(() => 0); this.t = 0; this.air = new Air(); this.live = null; this.layers = null; this.theme = {light: false, accent: "#5B8DEF"}; this.calm = false; this.paths = new Map(); this.warmth = {}
        this.view = PcMap.extent(data); const w0 = (data.wind || [])[0] || [0, 0]; this.vents = (data.vents || []).map(v => Object.assign({}, v, {x: v.x + w0[0], y: v.y + w0[1]}))
        if (this.o.touch) this.hands(); this.size()
        this.eye = new ResizeObserver(() => { this.size(); this.draw() }); this.eye.observe(host)
    }
    end() { this.eye.disconnect(); this.c.remove() }
    static extent(d) {                          // the case and the air around it (without the app's own words beside the map)
        let a = [1e9, 1e9, -1e9, -1e9]; for (const n of d.n) if (n.k === "r" && n.w > 60) { const [p, q, r, s, e, f] = n.m; for (const [x, y] of [[0, 0], [n.w, 0], [0, n.h], [n.w, n.h]]) { const X = p * x + r * y + e, Y = q * x + s * y + f; a = [Math.min(a[0], X), Math.min(a[1], Y), Math.max(a[2], X), Math.max(a[3], Y)] } }
        const w = (d.wind || [])[0] || [0, 0], room = [8, 8, 8, 8]; for (const v of d.vents || []) { if (v.dx < 0) room[0] = v.reach + 2; if (v.dx > 0) room[2] = v.reach + 2; if (v.dy < 0) room[1] = Math.min(64, v.reach) }
        return [a[0] - room[0], a[1] - room[1], a[2] - a[0] + room[0] + room[2], a[3] - a[1] + room[1] + room[3]]
    }
    size() { const w = this.host.clientWidth, h = this.host.clientHeight, r = Math.min(3, window.devicePixelRatio || 1); if (!w || !h) return; if (this.c.width !== Math.round(w * r) || this.c.height !== Math.round(h * r)) { this.c.width = Math.round(w * r); this.c.height = Math.round(h * r); this.layers = null } this.r = r; this.w = w; this.h = h; this.fit = Math.min(w / this.view[2], h / this.view[3]); this.hold() }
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
    mine(p) { return p === this.sel || (this.sel === "cpu" && p === "pipes" && !this.d.n.some(n => n.p === "cpu")) }      // a desktop's processor lies under its cooler: that lights up
    lit(p) { return !this.sel || this.mine(p) }
    canvas(w, h) { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w)); c.height = Math.max(1, Math.ceil(h)); return c }
    build() {                                   // everything that stands still, in as few pictures as the order of the drawing allows; as fine as the zoom needs
        const k = this.fit * Math.min(this.zoom, 3) * this.r, W = this.view[2] * k, H = this.view[3] * k, lang = this.theme.fa ? "fa" : "en"; this.k = k; this.layers = []; let cur = null
        const flat = (nodes, only) => { const c = this.canvas(W, H), x = c.getContext("2d"); x.setTransform(k, 0, 0, k, -this.view[0] * k, -this.view[1] * k); for (const n of nodes) { x.globalAlpha = only || this.lit(n.p) ? 1 : 0.42; this.shape(x, n, lang) } return c }
        const flush = () => { if (cur && cur.length) { const mine = this.sel ? cur.filter(n => this.mine(n.p)) : []; this.layers.push({c: flat(cur), glow: mine.length ? flat(mine, true) : null}) } cur = [] }; cur = []
        for (const n of this.d.n) { if (n.k === "r" || n.k === "p" || n.k === "t") cur.push(n); else { flush(); this.layers.push(n.k === "f" ? {f: n.i, parts: this.fan(this.d.fans[n.i], k, lang), dim: !this.lit(n.p)} : n) } } flush()
        for (const l of this.layers) if (l.glow) { const c = this.canvas(l.c.width, l.c.height), x = c.getContext("2d"); x.shadowColor = this.theme.accent; x.shadowBlur = 9 * k; x.drawImage(l.glow, 0, 0); x.shadowBlur = 4 * k; x.drawImage(l.glow, 0, 0); x.shadowBlur = 0; x.drawImage(l.c, 0, 0); l.c = c; l.glow = null }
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
    select(p) { if (p === this.sel) return; this.sel = p; this.layers = null; this.look() }
    look() {                                    // a chosen part comes to the middle, nearer when it is small
        const b = this.sel && this.d.boxes[this.sel]; if (!b) { this.go(1, [0, 0]); return }
        const z = Math.max(1, Math.min(2.4, 0.62 * Math.min(this.w / (b[2] * this.fit), this.h / (b[3] * this.fit)))), k = this.fit * z; this.go(z, [-(b[0] + b[2] / 2 - this.view[0] - this.view[2] / 2) * k, -(b[1] + b[3] / 2 - this.view[1] - this.view[3] / 2) * k])
    }
    go(z, at) { if (this.calm) { this.zoom = z; this.at = at; this.layers = null; this.hold(); this.draw(); return } this.way = {z0: this.zoom, a0: this.at, z, at, t: 0} }
    step(z) { this.go(Math.max(1, Math.min(4, z === 0 ? 1 : this.zoom * (z > 0 ? 1.5 : 1 / 1.5))), z === 0 ? [0, 0] : this.at.map(v => v * (z > 0 ? 1.5 : 1 / 1.5))) }
    beat(dt) {                                  // one picture further
        if (this.way) { const w = this.way; w.t = Math.min(1, w.t + dt / 0.5); const u = w.t - 1, e = 1 + 2.1 * u * u * u + 1.1 * u * u; this.zoom = w.z0 + (w.z - w.z0) * e; this.at = [0, 1].map(i => w.a0[i] + (w.at[i] - w.a0[i]) * e); if (w.t >= 1) { this.way = null; this.layers = null } this.hold() }
        if (!this.calm) { this.t += dt; this.now = this.now.map((v, i) => { const q = v + (this.rps[i] - v) * Math.min(1, dt * 1.6); this.ang[i] = (this.ang[i] + q * dt * 2 * Math.PI) % (2 * Math.PI); return q }); this.air.step(dt) } this.draw()
    }
    draw() {
        if (!this.w || !this.live) return; if (!this.layers) this.build(); const x = this.x, [k, ox, oy] = this.place(), r = this.r, V = this.view; x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, this.c.width, this.c.height); x.setTransform(k * r, 0, 0, k * r, ox * r, oy * r); const dim = this.sel ? 0.42 : 1
        for (const l of this.layers) {
            x.globalAlpha = 1
            if (l.c) x.drawImage(l.c, V[0], V[1], l.c.width / this.k, l.c.height / this.k)
            else if (l.parts) { const f = this.d.fans[l.f], {R, list} = l.parts; x.globalAlpha = l.dim ? 0.42 : 1; if (this.sel && !l.dim) { x.save(); x.shadowColor = this.theme.accent; x.shadowBlur = 12 * k * r; x.fillStyle = this.theme.accent; x.beginPath(); x.arc(f.x, f.y, f.r * 0.98, 0, 7); x.fill(); x.restore() }
                for (const q of list) { if (q.r) { x.save(); x.translate(f.x, f.y); x.rotate(f.m * this.ang[l.f]); x.drawImage(q.c, -R, -R, 2 * R, 2 * R); x.restore() } else x.drawImage(q.c, f.x - R, f.y - R, 2 * R, 2 * R) } }
            else if (l.k === "w") { x.globalAlpha = dim; this.air.draw(x) }
            else if (l.k === "g") { const g = this.d.glows[l.i], q = g.r * (1 + 0.04 * Math.sin(this.calm ? 0 : this.t / g.s * 2 * Math.PI)); x.globalAlpha = dim * (this.heat[l.i] || 0); x.drawImage(this.warm[l.i], g.x - q, g.y - q, 2 * q, 2 * q) }
            else if (l.k === "h" && !this.calm) { const h = this.d.heat[l.i]; x.save(); x.globalAlpha = this.lit(l.p || "pipes") ? 1 : 0.42; x.transform(...h.m); x.strokeStyle = this.color(h.c); x.lineWidth = h.w; x.lineCap = "round"; x.setLineDash([Math.max(0.05, h.on - h.w), h.off + h.w]); x.lineDashOffset = -this.t * h.v % (h.on + h.off); x.stroke(this.path(h)); x.restore() }
        }
        for (const p of ["cpu", "gpu"]) this.tint(x, p, dim)
        x.globalAlpha = 1
    }
    tint(x, p, dim) {                           // the chip takes the colour of its temperature, and glows when it is hot
        const n = this.d.n.find(n => n.k === "r" && n.p === p), t = this.temps && this.temps[p]; if (!n || !known(t)) return; let w = this.warmth[p]; w = this.warmth[p] = w === undefined || this.calm ? t : w + (t - w) * 0.06
        const c = Rules.heat(w, p, this.theme.light), q = Math.min(n.q || 0, n.h / 2); x.globalAlpha = this.lit(p) ? 1 : dim; x.save(); x.transform(...n.m)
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
