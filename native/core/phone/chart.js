// The readings of the last five minutes and the lines drawn from them.
// Store is the only place they are kept: no page owns any, so changing the tab, turning the phone or losing the connection takes nothing away. The PC keeps
// the same five minutes (native/core/phone.h, Past) and sends what is missing with every answer; a line has a hole only where the PC itself read nothing.
"use strict"
const Store = {
    KEYS: ["fps", "low", "ms", "ct", "cu", "cp", "gt", "gh", "gu", "gp", "fan", "at"], SPAN: 300, GAP: 6, seq: 0, t: [], v: {},
    take(seq, rows) {
        if (rows.length) {
            const from = rows[0][0] - 0.01; let n = this.t.length; while (n && this.t[n - 1] >= from) --n
            this.t.length = n; for (const k of this.KEYS) this.v[k].length = n
            for (const r of rows) { this.t.push(r[0]); this.KEYS.forEach((k, i) => this.v[k].push(r[i + 1])) }
            const old = this.t[this.t.length - 1] - this.SPAN - 5; let d = 0; while (this.t[d] < old) ++d
            if (d) { this.t.splice(0, d); for (const k of this.KEYS) this.v[k].splice(0, d) }
        }
        this.seq = seq
    },
    find(t) { let a = 0, b = this.t.length; while (a < b) { const m = a + b >> 1; if (this.t[m] < t) a = m + 1; else b = m } return a },      // the first reading at t or later
    last(k) { const v = this.v[k]; return v.length ? v[v.length - 1] : null },
    recent(k, secs) { const n = this.t.length; return n ? this.v[k].slice(this.find(this.t[n - 1] - secs)).filter(known) : [] },
}
for (const k of Store.KEYS) Store.v[k] = []

// A scale that fits what is drawn: never flatter than minSpan (a quiet line stays quiet), never under 0, whole steps
function niceRange(min, max, minSpan, top) {
    if (max - min < minSpan) { const mid = (min + max) / 2; min = mid - minSpan / 2; max = mid + minSpan / 2 }
    const pad = (max - min) * 0.08; let lo = min - pad, hi = max + pad
    if (top !== undefined && hi > top) { lo = Math.min(lo, Math.max(0, top - minSpan)); hi = top } if (lo < 0) { hi = Math.max(hi, Math.min(minSpan, top || minSpan)); lo = 0 }
    const step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000].find(s => (hi - lo) / s <= 4.5) || 2000
    return {lo: Math.floor(lo / step) * step, hi: Math.ceil(hi / step) * step, step}
}

class Chart {
    // o: {data (Store when left out), keys, cols: () => [colour], win: () => seconds, bare, minSpan, top, bad, fill, ref: () => a dashed line, marks: () => [moment], unit, group, now: the word at the right end}
    static scrub = {}                           // group -> where the finger is, 0 .. 1 of the width: every chart of the group shows the same moment
    constructor(cv, o) {
        Object.assign(this, {cv, o, x: cv.getContext("2d"), w: 0, h: 0, r: 1, range: null, seen: true, d: o.data || Store}); this.group = o.group || this
        this.eye = new ResizeObserver(() => this.size()); this.eye.observe(cv); this.see = new IntersectionObserver(e => { this.seen = e[e.length - 1].isIntersecting }); this.see.observe(cv); if (!o.bare) this.hands()
    }
    size() { const w = this.cv.clientWidth, h = this.cv.clientHeight, r = Math.min(2.5, window.devicePixelRatio || 1); if (!w || !h) return false; this.w = w; this.h = h; if (this.cv.width !== Math.round(w * r) || this.cv.height !== Math.round(h * r)) { this.cv.width = Math.round(w * r); this.cv.height = Math.round(h * r) } this.r = r; return true }
    get left() { return this.o.bare ? 0 : 34 }
    get right() { return this.w - (this.o.bare ? 5 : 8) }
    hands() {
        const c = this.cv, put = e => { const b = c.getBoundingClientRect(); Chart.scrub[this.key] = {f: Math.max(0, Math.min(1, (e.clientX - b.left - this.left) / (this.right - this.left))), by: this} }, off = () => { delete Chart.scrub[this.key]; if (this.o.touched) this.o.touched() }
        c.addEventListener("pointerdown", e => { try { c.setPointerCapture(e.pointerId) } catch (_) {} this.on = true; put(e); if (this.o.touched) this.o.touched() }); c.addEventListener("pointermove", e => { if (this.on) { put(e); if (this.o.touched) this.o.touched() } })
        for (const w of ["pointerup", "pointercancel", "lostpointercapture"]) c.addEventListener(w, () => { if (this.on) { this.on = false; off() } })
    }
    get key() { return this.o.group || (this.id = this.id || "chart" + Math.random()) }
    span(head) { return this.o.whole ? this.o.whole : [head - this.o.win(), head] }
    // [from, to) of the readings that are seen, the lowest and the highest of them
    window(t0, t1, keys) {
        const {t, v} = this.d; let a = 0; while (a < t.length && t[a] < t0) ++a; let b = t.length; while (b > a && t[b - 1] > t1 + 0.001) --b
        let min = Infinity, max = -Infinity, sum = 0, n = 0; for (const k of keys) for (let i = a; i < b; ++i) { const y = v[k][i]; if (!known(y)) continue; if (y < min) min = y; if (y > max) max = y; sum += y; ++n } return {a, b, min, max, avg: n ? sum / n : null, n}
    }
    draw(head, ms, calm) {
        if (!this.seen || (!this.w && !this.size())) return; const {o, x, w, h} = this, {t, v} = this.d, [t0, t1] = this.span(head), L = this.left, R = this.right, T = o.bare ? 5 : o.marks ? 18 : 9, B = h - (o.bare ? 4 : 20), seen = this.window(t0, t1, o.keys)
        x.setTransform(this.r, 0, 0, this.r, 0, 0); x.clearRect(0, 0, w, h); x.direction = "ltr"; this.points = null; if (!seen.n) { this.range = null; return }
        const ref = o.ref && o.ref(), to = niceRange(Math.min(seen.min, ref || Infinity), Math.max(seen.max, ref || -Infinity), o.minSpan || 10, o.top), q = this.range
        if (!q || calm) this.range = to; else { const e = (to.hi - to.lo) * 0.003, near = (a, b) => Math.abs(b - a) < e ? b : a + (b - a) * 0.12; this.range = {lo: near(q.lo, to.lo), hi: near(q.hi, to.hi), step: to.step} }      // it glides to its new place
        const {lo, hi, step} = this.range, X = s => L + (s - t0) / Math.max(1, t1 - t0) * (R - L), Y = y => B - (y - lo) / (hi - lo) * (B - T), tx3 = css("--tx3"); this.Y = Y
        if (!o.bare) {
            x.font = "11px " + FONT; x.textBaseline = "alphabetic"; x.lineWidth = 1; x.textAlign = "right"
            for (let y = Math.ceil(lo / step - 0.001) * step; y <= hi + 0.01; y += step) { const p = Y(y); if (p < T - 3 || p > B + 3) continue; x.strokeStyle = css("--grid"); x.beginPath(); x.moveTo(L, Math.round(p) + 0.5); x.lineTo(R, Math.round(p) + 0.5); x.stroke(); x.fillStyle = tx3; x.fillText(Math.round(y), L - 7, p + 4) }
            x.fillStyle = tx3
            if (o.whole) { x.textAlign = "left"; x.fillText("0:00", L, h - 4); x.textAlign = "right"; x.fillText(minutes(t1 - t0), R, h - 4) }
            else for (let s = 0, one = t1 - t0 > 90 ? 60 : t1 - t0 > 60 ? 30 : 15; s < t1 - t0; s += one) { const p = X(t1 - s); if (p < L + 12) break; x.textAlign = s ? "center" : "right"; if (!s) x.direction = fa ? "rtl" : "ltr"; x.fillText(s ? s >= 60 ? "-" + s / 60 + "m" : "-" + s + "s" : o.now(), p, h - 4); x.direction = "ltr" }
        }
        if (ref) { x.strokeStyle = tx3; x.globalAlpha = 0.7; x.setLineDash([4, 4]); x.beginPath(); x.moveTo(L, Y(ref)); x.lineTo(R, Y(ref)); x.stroke(); x.setLineDash([]); x.globalAlpha = 1 }
        const cols = o.cols(), a = Math.max(0, seen.a - 3), dots = [], gap = o.whole ? Infinity : Store.GAP
        x.save(); x.beginPath(); x.rect(L, 0, R - L, h); x.clip(); x.lineJoin = x.lineCap = "round"
        for (let k = o.keys.length - 1; k >= 0; --k) {
            const y = v[o.keys[k]], runs = []; let run = null
            for (let i = a; i < t.length && (i < seen.b || t[i - 1] < t1); ++i) { if (!known(y[i])) { run = null; continue } if (!run || t[i] - run[run.length - 1][2] > gap) runs.push(run = []); run.push([X(t[i]), Y(y[i]), t[i]]) }
            const line = new Path2D(), under = new Path2D(); let end = null
            for (const p of runs) { const m = slopes(p); line.moveTo(p[0][0], p[0][1]); under.moveTo(p[0][0], B); under.lineTo(p[0][0], p[0][1]); if (p.length === 1) line.lineTo(p[0][0] + 0.1, p[0][1])
                for (let i = 1; i < p.length; ++i) { const [x0, y0] = p[i - 1], [x1, y1] = p[i], d = (x1 - x0) / 3, c = [x0 + d, y0 + m[i - 1] * d, x1 - d, y1 - m[i] * d, x1, y1]; line.bezierCurveTo(...c); under.bezierCurveTo(...c); if (x1 >= R && x0 <= R) { const u = (R - x0) / Math.max(0.001, x1 - x0), w = 1 - u; end = [R, w * w * w * y0 + 3 * w * w * u * c[1] + 3 * w * u * u * c[3] + u * u * u * y1] } }
                under.lineTo(p[p.length - 1][0], B); under.closePath() }
            const back = runs.length ? runs[runs.length - 1] : null; if (back && !end) end = back[back.length - 1]
            if (o.fill && !k) { const g = x.createLinearGradient(0, T, 0, B); g.addColorStop(0, cols[k] + "50"); g.addColorStop(1, cols[k] + "00"); x.fillStyle = g; x.fill(under) }
            x.strokeStyle = cols[k]; x.lineWidth = o.bare ? 2 : 2.2; x.stroke(line)
            if (o.bad && seen.min < o.bad) { x.save(); x.beginPath(); x.rect(0, Y(o.bad), w, h); x.clip(); x.strokeStyle = css("--hot"); x.lineWidth = o.bare ? 2.6 : 3; x.stroke(line); x.restore() }      // exactly the part of the line that lies under it
            if (end && !o.whole && known(y[t.length - 1])) dots.push([end, o.bad && end[1] > Y(o.bad) + 0.5 ? css("--hot") : cols[k]])
        }
        x.restore()
        for (const [p, c] of dots) { x.fillStyle = c; x.beginPath(); x.arc(p[0], p[1], 3.2, 0, 7); x.fill(); if (!o.still) { x.globalAlpha = 0.2; x.beginPath(); x.arc(p[0], p[1], 6 + (calm ? 0 : 1.4 * Math.sin(ms / 320)), 0, 7); x.fill(); x.globalAlpha = 1 } }
        for (const m of o.marks ? o.marks() : []) { if (m < t0) continue; const p = Math.min(R - 1, X(m)); x.strokeStyle = x.fillStyle = css("--warm"); x.setLineDash([3, 3]); x.lineWidth = 1; x.beginPath(); x.moveTo(p, T + 1); x.lineTo(p, B); x.stroke(); x.setLineDash([]); x.textAlign = "center"; x.font = "14px sans-serif"; x.fillText("⚑", Math.max(L + 6, Math.min(R - 5, p)), 14) }
        const s = Chart.scrub[this.key]; if (s) this.tip(t0 + s.f * (t1 - t0), s.by === this, seen, t1, X, Y, T, B, L, R, cols)
    }
    tip(at, mine, seen, t1, X, Y, T, B, L, R, cols) {
        const {o, x} = this, {t, v} = this.d; let i = seen.a; while (i < seen.b - 1 && t[i + 1] - at < at - t[i]) ++i; if (!known(t[i])) return
        if (mine && this.was !== i) { this.was = i; tick_(3) } this.points = {t: t[i], v: o.keys.map(k => v[k][i])}; const p = Math.max(L, Math.min(R, X(t[i]))), rows = o.keys.map((k, j) => [cols[j], known(v[k][i]) ? Math.round(v[k][i]) + (o.unit || "") : "—", v[k][i]])
        x.strokeStyle = css("--tx3"); x.globalAlpha = 0.7; x.lineWidth = 1; x.beginPath(); x.moveTo(p, T); x.lineTo(p, B); x.stroke(); x.globalAlpha = 1
        for (const [c, , y] of rows) if (known(y)) { x.fillStyle = c; x.strokeStyle = css("--bg0"); x.lineWidth = 2; x.beginPath(); x.arc(p, Y(y), 4.6, 0, 7); x.fill(); x.stroke() }
        const W = 78, H = 21 + rows.length * 18, q = p + 10 + W > R ? p - 10 - W : p + 10, ago = Math.round(t1 - t[i]); x.fillStyle = css("--sheet"); x.strokeStyle = css("--line"); x.lineWidth = 1; x.beginPath(); x.roundRect(q, T, W, H, 10); x.fill(); x.stroke()
        x.textAlign = "left"; x.font = "11px " + FONT; x.fillStyle = css("--tx3"); x.fillText(o.whole ? minutes(t[i]) : ago > 0 ? ago >= 60 ? "-" + minutes(ago) : "-" + ago + "s" : "0s", q + 9, T + 15)
        rows.forEach(([c, s], j) => { x.fillStyle = c; x.beginPath(); x.arc(q + 13, T + 30 + j * 18, 3.6, 0, 7); x.fill(); x.fillStyle = css("--tx"); x.font = "700 13px " + FONT; x.fillText(s, q + 22, T + 34.5 + j * 18) })
    }
    end() { this.eye.disconnect(); this.see.disconnect() }
}
// A smooth line that goes through every reading and never over one (monotone cubic): a drop is drawn as deep as it was
function slopes(p) {
    const m = p.map(() => 0); for (let i = 1; i < p.length - 1; ++i) { const h0 = p[i][0] - p[i - 1][0] || 1, h1 = p[i + 1][0] - p[i][0] || 1, s0 = (p[i][1] - p[i - 1][1]) / h0, s1 = (p[i + 1][1] - p[i][1]) / h1; if (s0 * s1 > 0) m[i] = Math.sign(s0) * 2 * Math.min(Math.abs(s0), Math.abs(s1), Math.abs(s0 * h1 + s1 * h0) / (h0 + h1) / 2) } return m
}
const minutes = s => Math.floor(s / 60) + ":" + String(Math.floor(s) % 60).padStart(2, "0")
