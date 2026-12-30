// "Lmonitor on your phone": the page. It asks the PC twice a second while it is on the screen, and not at all while it is hidden. Everything it says and
// hears is sealed with the key of this phone (nacl.js, native/core/phone.h). It opens no other address and stores only the key and its own switches.
"use strict"
const $ = (tag, props, ...kids) => {
    const e = document.createElement(tag)
    for (const k in props || {}) { const v = props[k]; if (k === "on") e.onclick = v; else if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v) }
    e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false)); return e
}
const SVG = (d, box) => { const n = "http://www.w3.org/2000/svg", s = document.createElementNS(n, "svg"), p = document.createElementNS(n, "path"); s.setAttribute("viewBox", box || "0 0 24 24"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", d); s.append(p); return s }
const ICONS = {home: "M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z", map: "M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4", sess: "M12 7v5l3 2M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18z", ovl: "M3 5h18v14H3zM6 8.5h7", chart: "M4 19h16M5 15l4-5 4 3 6-7"}
const root = document.documentElement, app = document.getElementById("app"), un = s => "\u2066" + s + "\u2069"
const put = (e, s) => { s = String(s); if (e.textContent !== s) e.textContent = s }
const store = { get(k, d) { try { const v = localStorage.getItem("lm." + k); return v === null ? d : JSON.parse(v) } catch (_) { return d } }, set(k, v) { try { localStorage.setItem("lm." + k, JSON.stringify(v)) } catch (_) {} }, drop(k) { try { localStorage.removeItem("lm." + k) } catch (_) {} } }
let fa = store.get("fa", /^fa/i.test(navigator.language || "")), light = false, calm = matchMedia("(prefers-reduced-motion: reduce)").matches
const T = (k, ...v) => { let i = 0; return WORDS[k][fa ? 1 : 0].replace(/\{\}/g, () => un(v[Math.min(i++, v.length - 1)])) }
const gameName = g => g ? last && last.names && last.names[g.toLowerCase()] || g.replace(/\.exe$/i, "") : ""      // the player's own name for it, as in the app
const show = (v, unit) => known(v) ? un(Math.round(v) + (unit || "")) : "—"
const clock = s => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), p = n => String(n).padStart(2, "0"); return un((h ? h + ":" + p(Math.floor(s / 60) % 60) : Math.floor(s / 60)) + ":" + p(s % 60)) }
const colours = {}, css = v => colours[v] || (colours[v] = getComputedStyle(root).getPropertyValue(v).trim())      // (forgotten in dress())
const tone = (e, v, kind) => { const l = Rules.level(v, kind); for (const c of ["warm", "hot", "max"]) e.classList.toggle(c, c === l) }

// ---- the sealed talk with the PC
const enc = new TextEncoder(), dec = new TextDecoder(), un16 = s => Uint8Array.from(s.match(/../g) || [], h => parseInt(h, 16)), to16 = b => Array.from(b, v => v.toString(16).padStart(2, "0")).join("")
const join = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length } return o }
const seal = (o, key) => { const n = nacl.randomBytes(24); return join(n, nacl.secretbox(enc.encode(">" + JSON.stringify(o)), n, key)) }
const unseal = (b, key) => { const t = b.length > 40 && nacl.secretbox.open(b.subarray(24), b.subarray(0, 24), key); if (!t || t[0] !== 60) throw new Error("seal"); return JSON.parse(dec.decode(t.subarray(1))) }
const Link = {
    id: null, key: null, sid: null, n: 0, line: Promise.resolve(),
    async post(body, key) {
        const stop = new AbortController(), t = setTimeout(() => stop.abort(), 5000)
        try { const r = await fetch("/api", {method: "POST", body, signal: stop.signal, headers: {"Content-Type": "application/octet-stream"}}); if (r.status === 403) throw new Error(await r.text() === "old" ? "old" : "no"); if (!r.ok) throw new Error("net"); return unseal(new Uint8Array(await r.arrayBuffer()), key) } finally { clearTimeout(t) }
    },
    take(k) { if (!/^[0-9a-f]{80}$/.test(k || "")) return false; this.id = un16(k.slice(0, 16)); this.key = un16(k.slice(16)); this.sid = null; store.set("k", k); try { history.replaceState(null, "", "/#k=" + k) } catch (_) {} return true },
    async pair(secret) {
        const key = un16(secret), r = to16(nacl.randomBytes(8)), a = await this.post(join(enc.encode("P"), seal({r, name: phoneName()}, key)), key)
        if (a.r !== r) throw new Error("seal"); if (a.full) throw new Error("full"); this.take(a.id + a.key)
    },
    send(o) { return this.post(join(enc.encode("D"), this.id, seal(o, this.key)), this.key) },
    async hello() { const r = to16(nacl.randomBytes(8)), a = await this.send({c: "hello", r}); if (a.r !== r) throw new Error("seal"); this.sid = a.s; this.n = 0 },
    ask(c, more) { const go = async () => { for (let i = 0; i < 2; ++i) { if (!this.sid) await this.hello(); const n = ++this.n, a = await this.send(Object.assign({c, s: this.sid, n}, more)); if (a.again) { this.sid = null; continue } if (a.n !== n || a.s !== this.sid.slice(0, 8)) throw new Error("seal"); return a } throw new Error("net") }; const p = this.line.then(go, go); this.line = p.catch(() => {}); return p },
}
function phoneName() { const u = navigator.userAgent, m = /Android[^;)]*;\s*([^;)]+?)(?:\s+Build|\)|;)/.exec(u), s = /iPhone/.test(u) ? "iPhone" : /iPad/.test(u) ? "iPad" : m && m[1].length > 1 ? m[1] : /Android/.test(u) ? "Android" : /Windows/.test(u) ? "Windows" : "Phone"; return s.replace(/[^\w .()-]/g, "").slice(0, 36) || "Phone" }

// ---- what is known now
let now = null, bad = 0, tab = "home", view = null, pcMap = null, mapData = null, mapState = "", last = null, lastState = "", chart = null, chartN = -1, sheetPart = null, glance = null, glanceNo = false, ended = 0
const past = []                                 // [s, fps, 1% low, cpu, gpu, cpu load, gpu load, seconds of the session] of the last five minutes
// The lines move all the time, not only when a reading comes: their right edge is the PC's clock a moment ago (LAG), when the next reading is always there already
const LAG = 0.8, SPAN = 300; let ahead = null, span = store.get("span", 60) === SPAN ? SPAN : 60
const head = () => calm || ahead === null ? now.t : Math.min(now.t, performance.now() / 1000 + ahead - LAG)
const alerts = Object.assign({heat: true, drop: true, unplug: false}, store.get("alerts", {}))
const theme = () => ({light, fa, accent: css("--acc")})
const ACC = {blue: ["#5B8DEF", "#2C5FDB"], violet: ["#A594F0", "#7B68CF"], pink: ["#F0879C", "#D65A75"], orange: ["#E8946B", "#C7663F"], mint: ["#4FD1B0", "#17A084"], slate: ["#5FAFC0", "#256F82"]}
function dress() {                              // language, light / dark and accent are those of the app
    for (const k in colours) delete colours[k]; const f = now ? now.fa : fa, l = now ? !now.dark : light, a = now ? now.accent : "blue", tag = [f, l, a].join(); calm = matchMedia("(prefers-reduced-motion: reduce)").matches || !!(now && now.calm); root.classList.toggle("calm", calm)
    const hw = mapData && mapData.hw, brand = s => /intel/i.test(s) ? "intel" : /nvidia/i.test(s) ? "nvidia" : /amd|ryzen|radeon/i.test(s) ? "amd" : "", c = hw && hw.cpu ? brand(hw.cpu.name) : "", g = hw && hw.gpu ? brand(hw.gpu.vendor || hw.gpu.name) : ""
    root.dataset.cpu = c; root.dataset.gpu = g; if (c && c === g) root.dataset.same = "1"; else delete root.dataset.same
    if (tag === dress.was) return false; dress.was = tag; fa = f; light = l; store.set("fa", fa); root.lang = fa ? "fa" : "en"; root.dir = fa ? "rtl" : "ltr"; if (l) root.dataset.light = "1"; else delete root.dataset.light
    root.style.setProperty("--acc", (ACC[a] || ACC.blue)[l ? 1 : 0]); document.querySelector("meta[name=theme-color]").content = css("--bg"); return true
}

// ---- drawing of lines
function plot(cv, o) {
    const w = cv.clientWidth, h = cv.clientHeight, r = Math.min(3, devicePixelRatio || 1); if (!w || !h) return; if (cv.width !== Math.round(w * r) || cv.height !== Math.round(h * r)) { cv.width = Math.round(w * r); cv.height = Math.round(h * r) }
    const x = cv.getContext("2d"), L = o.bare ? 1 : 30, B = o.bare ? 2 : 6, top = o.marks && o.marks.length ? 16 : 6, all = o.lines.flatMap(l => l.p.map(q => q[1])).filter(known); if (o.dash) all.push(o.dash); if (!all.length) { x.clearRect(0, 0, cv.width, cv.height); cv.key = ""; return }
    let lo = o.min !== undefined ? o.min : Math.min(...all), hi = o.max !== undefined ? o.max : Math.max(...all); if (hi - lo < 10) { hi += 5; lo = Math.max(0, lo - 5) } const step = [5, 10, 20, 25, 50, 100, 200].find(s => (hi - lo) / s <= 4) || 500; if (!o.bare) { lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step }
    if (calm || cv.lo === undefined || o.min !== undefined && o.max !== undefined) { cv.lo = lo; cv.hi = hi } else { const e = (hi - lo) * 0.004; cv.lo = Math.abs(lo - cv.lo) < e ? lo : cv.lo + (lo - cv.lo) * 0.2; cv.hi = Math.abs(hi - cv.hi) < e ? hi : cv.hi + (hi - cv.hi) * 0.2 }      // the scale glides to its new place
    const key = [Math.floor(o.t1 / Math.max(1, o.t1 - o.t0) * w * r * 2), cv.lo, cv.hi, lo, hi, w, h, r, css("--line"), o.lines.map(l => l.c + l.p.length), (o.marks || []).length, o.dash].join(); if (key === cv.key) return; cv.key = key; const from = lo; lo = cv.lo; hi = cv.hi      // nothing moved by half a point: not drawn again
    x.setTransform(r, 0, 0, r, 0, 0); x.clearRect(0, 0, w, h)
    const X = t => L + (t - o.t0) / Math.max(1, o.t1 - o.t0) * (w - L - 4), Y = v => h - B - (v - lo) / (hi - lo) * (h - B - top)
    if (!o.bare) { x.font = "11px system-ui, sans-serif"; x.textAlign = "right"; x.textBaseline = "middle"; for (let v = from; v <= hi + 0.1; v += step) { if (v < lo - 0.1) continue; x.strokeStyle = css("--line"); x.lineWidth = 1; x.beginPath(); x.moveTo(L, Math.round(Y(v)) + 0.5); x.lineTo(w, Math.round(Y(v)) + 0.5); x.stroke(); x.fillStyle = css("--tx3"); x.fillText(Math.round(v), L - 6, Math.min(h - 7, Math.max(7, Y(v)))) } }
    if (o.dash) { x.strokeStyle = css("--tx3"); x.setLineDash([5, 5]); x.beginPath(); x.moveTo(L, Y(o.dash)); x.lineTo(w, Y(o.dash)); x.stroke(); x.setLineDash([]) }
    x.save(); x.beginPath(); x.rect(L, 0, X(o.t1) - L + 1, h); x.clip()
    for (const l of o.lines) { x.strokeStyle = l.c; x.lineWidth = 2; x.lineJoin = "round"; x.beginPath(); let on = false, was = 0; for (const [t, v] of l.p) { if (!known(v) || t - was > (o.gap || 1e9)) on = false; was = t; if (!known(v)) continue; if (on) x.lineTo(X(t), Y(v)); else x.moveTo(X(t), Y(v)); on = true } x.stroke() }
    x.restore()
    for (const m of o.marks || []) { const u = X(m); x.fillStyle = x.strokeStyle = css("--mark"); x.lineWidth = 1; x.globalAlpha = 0.6; x.beginPath(); x.moveTo(u, 12); x.lineTo(u, h - B); x.stroke(); x.globalAlpha = 1; x.beginPath(); x.moveTo(u - 5, 2); x.lineTo(u + 5, 2); x.lineTo(u, 11); x.fill() }
}

// ---- small pieces
const lab = s => $("div", {className: "lab"}, s), card = (...k) => $("section", {className: "card"}, ...k)
function toggle(title, sub, on, go, off) { const e = $("button", {className: "set", role: "switch", disabled: !!off}, $("div", {className: "grow"}, title, sub ? $("small", {}, sub) : null), $("span", {className: "sw"})); e.setAttribute("aria-checked", String(!!on)); e.onclick = () => go(e.getAttribute("aria-checked") !== "true", e); return e }
const setOn = (e, v) => { v = String(!!v); if (e.getAttribute("aria-checked") !== v) e.setAttribute("aria-checked", v) }
let toastT = 0
function toast(title, text) { const was = app.querySelector(".toast"); if (was) was.remove(); const e = $("div", {className: "toast", role: "status"}, $("b", {}, title), text || null); e.onclick = () => e.remove(); app.append(e); clearTimeout(toastT); toastT = setTimeout(() => e.remove(), 6000) }
let sound = null
addEventListener("pointerup", () => { if (!sound && !navigator.vibrate) try { sound = new (window.AudioContext || window.webkitAudioContext)() } catch (_) {} if (sound && sound.state === "suspended") sound.resume(); if (glance) Awake.on() })
function alarm(title, text) {                   // vibration; where the browser has none: a flash and two short tones
    toast(title, text); if (navigator.vibrate && navigator.vibrate([180, 90, 180])) return
    const f = $("div", {className: "flash"}); app.append(f); setTimeout(() => f.remove(), 1600)
    if (sound) for (const d of [0, 0.25]) try { const o = sound.createOscillator(), g = sound.createGain(), t = sound.currentTime + d; o.frequency.value = 880; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.25, t + 0.02); g.gain.linearRampToValueAtTime(0, t + 0.18); o.connect(g).connect(sound.destination); o.start(t); o.stop(t + 0.2) } catch (_) {}
}
const Watch = {                                 // the alerts: only for something that lasts, and not again at once
    since: {}, told: {}, good: 0, game: null, plug: null,
    lasts(k, yes, secs, again) { const t = now.t; if (!yes) { this.since[k] = 0; return false } if (!this.since[k]) this.since[k] = t; if (t - this.since[k] < secs || t - (this.told[k] || -1e9) < again) return false; this.told[k] = t; return true },
    look() {
        const c = now.cpu.temp, g = now.gpu.temp, f = now.fps.now, b = now.battery, [lc, lg] = [Rules.limits.cpu[0], Rules.limits.gpu[0]]; if (now.game !== this.game) { this.game = now.game; this.good = 0 }
        if (known(f) && f >= 40) ++this.good
        if (alerts.heat && this.lasts("c", c >= lc, 10, 180)) alarm(T("aHeatC", c), T("aHeatS")); if (alerts.heat && this.lasts("g", g >= lg, 10, 180)) alarm(T("aHeatG", g), T("aHeatS"))
        if (alerts.drop && this.lasts("f", known(f) && f < 40 && this.good >= 10 && now.rec && !now.rec.paused, 5.5, 90)) alarm(T("aDrop", Math.round(f)), T("aDropS"))
        if (b) { if (alerts.unplug && this.plug === true && !b.plugged) alarm(T("aPlug"), T("aPlugS", b.pct)); this.plug = b.plugged }
    },
}
const Awake = {                                 // the screen stays on: Wake Lock where the browser gives it to a page like this, else a silent video that plays unseen
    v: null, lock: null, want: false,
    async on() {
        if (this.want && (this.lock || this.v)) return; this.want = true
        if (navigator.wakeLock) try { this.lock = await navigator.wakeLock.request("screen"); this.lock.addEventListener("release", () => { this.lock = null }); this.say(); return } catch (_) {}
        if (this.v || !window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) return
        try {
            const c = $("canvas", {width: 64, height: 64}), x = c.getContext("2d"), s = c.captureStream(10), v = $("video", {className: "awake", playsInline: true, controls: false}); let i = 0; const beat = setInterval(() => { x.fillStyle = ++i % 2 ? "#000" : "#010101"; x.fillRect(0, 0, 64, 64) }, 100); x.fillRect(0, 0, 64, 64)
            const A = window.AudioContext || window.webkitAudioContext, a = A ? new A() : null; if (a) { const o = a.createOscillator(), g = a.createGain(), d = a.createMediaStreamDestination(); g.gain.value = 0; o.connect(g).connect(d); o.start(); s.addTrack(d.stream.getAudioTracks()[0]) }
            this.v = v; v.setAttribute("playsinline", ""); app.append(v); v.srcObject = s; await v.play(); const rec = new MediaRecorder(s), got = []; rec.ondataavailable = e => got.push(e.data)
            rec.onstop = () => { clearInterval(beat); s.getTracks().forEach(t => t.stop()); if (a) a.close(); if (this.v !== v) return; v.srcObject = null; v.src = URL.createObjectURL(new Blob(got, {type: rec.mimeType})); v.ontimeupdate = () => { if (v.currentTime > 2) v.currentTime = 0.1 }; v.onended = () => { v.currentTime = 0; v.play().catch(() => {}) }; v.play().then(() => this.say(), () => this.off()) }; rec.start(); setTimeout(() => rec.stop(), 3000); this.say()
        } catch (_) { this.off() }
    },
    off() { this.want = false; if (this.lock) this.lock.release().catch(() => {}); this.lock = null; if (this.v) { this.v.pause(); if (this.v.src) URL.revokeObjectURL(this.v.src); this.v.remove(); this.v = null } this.say() },
    say() { if (glance) put(glance.tip, T(this.lock || this.v ? "awake" : "tapAwake")) },
}

// ---- the parts of the map in words
const partName = p => ({cpu: "cpu", gpu: "gpu", ram: "ram", battery: "battery", fans: "fans", pipes: "pipes", board: "board", psu: "psu"})[p] ? T(({pipes: "pipes"})[p] || p) : null
function drivesOf(p) { return ((mapData && mapData.hw.drives) || []).filter(d => Rules.drivePart(d) === p) }
function partInfo(p) {                          // {name, sub, value, tone, more: [[label, text]], note}
    const hw = mapData.hw, n = now, c = n.cpu, g = n.gpu, power = v => known(v) ? un(Math.round(v) + " W") : "—", mhz = v => known(v) ? un(v + " MHz") : "—", gb = v => known(v) ? un((Math.round(v * 10) / 10) + " GB") : "—"
    if (p === "cpu") return {name: T("cpu"), sub: hw.cpu && (hw.cpu.model || hw.cpu.name) || "", value: show(c.temp, "°C"), tone: [c.temp, "cpu"], more: [[T("use"), show(c.use, "%")], [T("power"), power(c.pow)], [T("clock"), mhz(c.clk)]]}
    if (p === "gpu") return {name: T("gpu"), sub: hw.gpu && hw.gpu.name.replace(/^(NVIDIA|AMD|Intel)\s+/, "") || "", value: show(g.temp, "°C"), tone: [g.temp, "gpu"], more: [[T("use"), show(g.use, "%")], [T("power"), power(g.pow)], [T("clock"), mhz(g.clk)], [T("hotspot"), show(g.hot, "°C")], [T("vram"), known(g.used) && known(g.total) ? un(g.used.toFixed(1) + " / " + Math.round(g.total) + " GB") : "—"]]}
    if (p === "pipes") { const v = Rules.heatsink(c.temp, c.pow, g.temp, g.pow); return {name: T("pipes"), sub: T("estimated"), value: v === null ? "—" : un("≈ " + v + "°C"), more: [[T("cpu"), show(c.temp, "°C")], [T("gpu"), show(g.temp, "°C")]], note: T("guess")} }
    if (p === "fans") { const f = n.fans.map(q => q[1]).filter(known); return {name: T("fans"), sub: "", value: f.length ? un(Math.max(...f) + " RPM") : "—", more: n.fans.map(q => [fanName(q[0]), un(q[1] + " RPM")])} }
    if (p === "ram") { const s = hw.ram.sticks || [], pct = Math.round(n.ram.used / n.ram.total * 100); return {name: "RAM", sub: s.length ? un(s.length > 1 && s.every(v => v === s[0]) ? s.length + " × " + s[0] + " GB" : s.join(" + ") + " GB") : "", value: un(pct + "%"), more: [[T("used"), gb(n.ram.used)], [T("total"), gb(n.ram.total)], ...(s.length ? [[T("sticks"), un(s.join(" + ") + " GB")]] : [])]} }
    if (p === "battery") { const b = n.battery; return {name: T("battery"), sub: b ? T(b.plugged ? "plugged" : "onbat") : "", value: b ? un(b.pct + "%") : "—", more: [...(b ? [[T("state"), T(b.plugged ? "plugged" : "onbat")]] : []), ...(hw.battery && known(hw.battery.health) ? [[T("health"), un(Math.round(hw.battery.health) + "%")]] : [])]} }
    const d = drivesOf(p)
    if (d.length) { const r = q => n.drives[q.id] || {}, f = v => !known(v) ? "—" : un(v >= 1000 ? (v / 1024).toFixed(1) + " TB" : Math.round(v) + " GB"), a = d[0], many = d.length > 1; return {name: T("drive"), sub: un((a.kind === "nvme" ? "NVMe " : a.kind === "hdd" ? "HDD " : "SSD ") + d.flatMap(q => q.letters || []).join(" ")), value: known(r(a).temp) ? show(r(a).temp, "°C") : T("freeS", f(r(a).free).replace(/[\u2066\u2069]/g, "")), tone: [r(a).temp, "drive"], more: d.flatMap(q => [[(many ? un((q.letters || []).join(" ")) + " · " : "") + T("free"), f(r(q).free)], [T("size"), f(q.size_gb)]])} }
    if (p === "board") return {name: T("board"), sub: hw.board ? un(hw.board) : "", value: "", more: hw.board ? [[T("model"), un(hw.board)]] : []}
    if (p === "psu") return {name: T("psu"), sub: hw.psu ? un(hw.psu) : "", value: "", more: hw.psu ? [[T("model"), un(hw.psu)]] : []}
    return null
}
const fanName = s => /GPU/i.test(s) ? T("gpu") : /CPU/i.test(s) ? T("cpu") : un(s)
const topFan = () => { const f = now.fans.map(q => q[1]).filter(known); return f.length ? un(Math.max(...f) + " RPM") : null }

// ---- the pages: each builds itself once and hands back what to do with new readings
function mapHere(box, touch, pick) { if (pcMap) { pcMap.end(); pcMap = null } if (mapData && !mapData.unknown) { pcMap = new PcMap(box, mapData, {touch, pick}); if (now) pcMap.set(now, theme(), calm) } }
const PAGES = {
    home() {
        const dot = $("i", {className: "dot"}), name = $("b", {className: "cut"}), sub = $("div", {className: "sub"}), time = $("b", {className: "end n"}), fps = $("span", {}), low = $("span", {}), cv = $("canvas"), fpsBox = $("div", {className: "row"}, $("div", {}, lab("FPS"), $("div", {className: "big"}, fps), $("div", {className: "sub"}, un("1% Low"), " ", low)), $("div", {className: "spark", dir: "ltr"}, cv)), noFps = $("div", {className: "sub"}, T("noFps"))
        const chip = k => { const t = $("span", {}), u = $("b", {}), w = $("b", {}); return {t, u, w, e: card($("div", {className: "unit c-" + k}, $("span", {}, T(k))), $("div", {className: "big"}, t), $("div", {className: "pairs"}, $("span", {}, T("use")), u), $("div", {className: "pairs"}, $("span", {}, T("power")), w))} }, C = chip("cpu"), G = chip("gpu")
        const box = $("div", {className: "mapbox mini"}), fan = $("span", {className: "end sub"}), wait = $("div", {className: "note"})
        const mapCard = $("button", {className: "card", on: () => go("map")}, $("div", {className: "row"}, $("b", {}, T("map")), fan), box, wait, $("div", {className: "note"}, T("tapMap")))
        const fpsCard = card(fpsBox, noFps)
        const col = $("div", {className: "col"}, card($("div", {className: "row"}, dot, $("div", {className: "grow"}, $("div", {className: "cut"}, name), sub), time)), fpsCard, $("div", {className: "two"}, C.e, G.e), mapCard, $("button", {className: "btn", on: () => openGlance(true)}, T("second")), $("div", {className: "note"}, T("secondS")))
        if (!store.get("added", false) && !matchMedia("(display-mode: standalone)").matches && !navigator.standalone) { const e = card($("b", {}, T("add")), $("div", {className: "sub"}, T("addS")), $("button", {className: "btn", on: () => { store.set("added", true); e.remove() }}, T("ok"))); col.append(e) }
        mapHere(box, false)
        return {e: col, draw() { if (now.game) { const t = head(); plot(cv, {bare: true, t0: t - 60, t1: t, gap: 5, lines: [{c: css("--fps"), p: past.filter(p => p[0] > t - 63)}]}) } }, up() {
            const n = now, r = n.rec; dot.className = "dot" + (r && !r.paused ? " rec" : ""); put(name, n.game ? un(gameName(n.game)) : T("nogame")); put(sub, r ? T(r.paused ? "paused" : "recording") : n.stopped ? T("stopped") : n.game ? "" : T("nogameS")); put(time, r ? clock(r.secs) : "")
            fpsCard.hidden = !n.game; fpsBox.hidden = !n.fps.reads; noFps.hidden = n.fps.reads; put(fps, show(n.fps.now)); put(low, show(n.fps.low));
            for (const [q, v, k] of [[C, n.cpu, "cpu"], [G, n.gpu, "gpu"]]) { put(q.t, show(v.temp, "°")); tone(q.t.parentNode, v.temp, k); put(q.u, show(v.use, "%")); put(q.w, show(v.pow, " W")) }
            put(fan, topFan() || ""); box.hidden = !mapData || !!mapData.unknown; wait.hidden = !!mapData && !mapData.unknown; put(wait, T(mapWord()))
        }}
    },
    map() {
        if (!mapData || mapData.unknown) return {e: $("div", {className: "col"}, card($("div", {className: "note"}, T(mapWord())))), up() {}}
        const box = $("div", {className: "mapbox full"}), rows = {}, list = $("section", {className: "card tight parts"}), order = ["pipes", "fans", "cpu", "gpu", "nvme", "m2sata", "ssd", "hdd", "drive", "ram", "battery", "board", "psu"].filter(p => mapData.can.indexOf(p) >= 0 && partInfo(p))
        for (const p of order) { const d = $("i"), b = $("span", {}), s = $("small", {className: "cut"}), v = $("b", {className: "end"}); rows[p] = {e: $("button", {className: "part", on: () => pick(sheetPart === p ? null : p)}, d, $("div", {className: "grow"}, b, s), v), b, s, v, d}; list.append(rows[p].e) }
        const z = (s, v, l) => $("button", {on: () => pcMap && pcMap.step(v), "aria-label": l}, s)
        const e = $("div", {className: "col"}, $("section", {className: "card tight mapcard"}, $("div", {className: "mapbox full", style: ""}, box, $("div", {className: "zoom"}, z("+", 1, "+"), z("−", -1, "−"), z("⤢", 0, "1:1"))), $("div", {className: "note maptip"}, T("mapTip"))), list)
        box.className = ""; box.style.cssText = "position:absolute;inset:0"; setTimeout(() => { mapHere(box, true, p => pick(p === sheetPart ? null : p)); if (sheetPart && pcMap) pcMap.select(sheetPart) })
        return {e, up() { for (const p in rows) { const i = partInfo(p), r = rows[p]; if (!i) continue; put(r.b, i.name); put(r.s, i.sub); put(r.v, i.value); if (i.tone) tone(r.v, ...i.tone); r.e.classList.toggle("on", sheetPart === p); r.d.className = p === "cpu" || p === "gpu" ? "c-" + p : ""; r.d.style.background = r.d.className ? "currentColor" : "" } if (sheetPart) fillSheet() }}
    },
    sess() {
        if (!now.rec) return summary()
        const time = $("span", {className: "end n"}), avg = $("b", {}), low = $("b", {}), top = $("b", {}), cv = $("canvas"), wait = $("div", {className: "note"}, T("chartWait")), dash = $("span", {}, "- - ", T("usual").replace(/^[^:]*:\s*/, "")), pause = $("button", {className: "btn", on: () => order(now.rec && now.rec.paused ? "resume" : "pause")}), can = now.ctl; let sure = 0, hot = null
        const mark = $("button", {className: "btn mark", disabled: !can, on: async () => { if (await order("mark")) { mark.classList.add("done"); put(mark, "⚑ " + T("marked")); if (navigator.vibrate) navigator.vibrate(30); setTimeout(() => { mark.classList.remove("done"); put(mark, "⚑ " + T("lag")) }, 1500) } }}, "⚑ " + T("lag"))
        const end = $("button", {className: "btn stop", on: () => { if (!sure) { sure = setTimeout(() => { sure = 0; put(end, "■ " + T("end")) }, 3500); put(end, T("endSure")); return } clearTimeout(sure); sure = 0; order("stop"); ended = Date.now() }}, "■ " + T("end"))
        const stat = (l, b) => $("div", {className: "grow"}, lab(l), $("div", {className: "big", style: "font-size:24px"}, b))
        const e = $("div", {className: "col"}, card($("div", {className: "row"}, $("i", {className: "dot rec"}), $("b", {className: "cut"}, un(gameName(now.game))), time)), card($("div", {className: "row"}, stat(T("avg"), avg), stat(un(T("low")), low), stat(T("top"), top))), card(lab("FPS"), $("div", {className: "plot"}, cv), wait, $("div", {className: "key"}, dash)), mark, $("div", {className: "note"}, T(can ? "lagS" : "viewOnly")), can ? $("div", {className: "two"}, pause, end) : null)
        let line = [], us = 0
        return {e, draw() { const r = now.rec; if (r && line.length > 2) plot(cv, {t0: 0, t1: Math.max(1, r.paused ? r.secs : r.secs - (now.t - head())), marks: r.marks, dash: us, min: 0, lines: [{c: css("--fps"), p: line}]}) }, up() {
            const n = now, r = n.rec; if (!r) return; put(time, clock(r.secs)); put(avg, show(n.fps.avg)); put(low, show(n.fps.low)); const p = chart && chart.p || []; hot = p.reduce((m, q) => { for (const [v, k] of [[q[2], "cpu"], [q[3], "gpu"]]) if (known(v) && (!m || v > m[0])) m = [v, k]; return m }, null); put(top, hot ? show(hot[0], "°") : "—"); if (hot) tone(top, ...hot)
            put(pause, r.paused ? "▶ " + T("resume") : "⏸ " + T("pause")); e.querySelector(".dot").className = "dot" + (r.paused ? "" : " rec"); const to = p.length ? p[p.length - 1][0] : 0; line = p.concat(past.filter(q => q[7] > to).map(q => [q[7], q[1]])); const fps = line.filter(q => known(q[1])); us = last && last.usuals && last.usuals[(n.game || "").toLowerCase()]; wait.hidden = fps.length > 2; if (!n.fps.reads) put(wait, T("noFps")); dash.hidden = !us || fps.length <= 2; cv.parentNode.hidden = fps.length <= 2
            if (fps.length <= 2) line = []
        }}
    },
    ovl() {
        const can = now.ctl, over = toggle(T("inGame"), T("inGameS"), now.overlay.on, (v, e) => { setOn(e, v); hold = Date.now(); order("overlay", {on: v}) }, !can), chips = {}; let hold = 0
        const looks = $("div", {className: "chips"}, ["minimal", "custom", "card", "graph"].map(k => chips[k] = $("button", {className: "chip", disabled: !can, on: () => { hold = Date.now(); for (const q in chips) chips[q].classList.toggle("on", q === k); order("look", {key: k}) }}, T(k))))
        const al = (k, a, b) => toggle(T(a), b, alerts[k], (v, e) => { alerts[k] = v; setOn(e, v); store.set("alerts", alerts) }), L = Rules.limits
        const e = $("div", {className: "col"}, card(over, $("div", {style: "padding:6px 0 4px"}, lab(T("look")), looks)), can ? null : $("div", {className: "note"}, T("viewOnly")), card($("b", {}, T("alerts")), al("heat", "heat", T("heatS", L.cpu[0], L.gpu[0])), al("drop", "drop", T("dropS")), al("unplug", "unplug", T("unplugS")), $("button", {className: "btn", on: () => alarm(T("aTry"), T("aTryS"))}, T("tryIt"))), $("div", {className: "note"}, T("onlyOpen")), navigator.vibrate ? null : $("div", {className: "note"}, T("noVib")))
        return {e, up() { if (Date.now() - hold < 4000) return; setOn(over, now.overlay.on); for (const q in chips) chips[q].classList.toggle("on", q === now.overlay.look) }}
    },
    chart() {
        const one = (title, lines, o) => { const cv = $("canvas"); return {cv, lines, o, e: card($("b", {}, title), $("div", {className: "plot"}, cv), $("div", {className: "key"}, lines.map(l => $("span", {className: l.k}, $("i"), $("span", {style: "color:var(--tx2)"}, l.t)))))} }
        const F = one("FPS", [{k: "c-fps", i: 1, t: "FPS"}], {min: 0}), H = one(T("temps") + " · " + un("°C"), [{k: "c-cpu", i: 3, t: T("cpu")}, {k: "c-gpu", i: 4, t: T("gpu")}], {}), U = one(T("loads") + " · " + un("%"), [{k: "c-cpu", i: 5, t: T("cpu")}, {k: "c-gpu", i: 6, t: T("gpu")}], {min: 0, max: 100})
        F.e.querySelector(".key").remove(); const both = [60, SPAN].map(s => $("button", {className: "chip" + (s === span ? " on" : ""), on: () => { span = s; store.set("span", s); both.forEach((b, i) => b.classList.toggle("on", s === [60, SPAN][i])); this.shown.draw() }}, T(s === 60 ? "minute" : "minutes")))
        const page = this.shown = {e: $("div", {className: "col"}, $("div", {className: "chips two"}, both), F.e, H.e, U.e, $("div", {className: "note"}, T("minutesS"))), up() { F.e.hidden = !past.some(p => known(p[1])) }, draw() { const t = head(), old = past.filter(p => p[0] > t - span - 3), col = {"c-fps": css("--fps"), "c-cpu": css("--cpu"), "c-gpu": css("--gpu")}; for (const q of [F, H, U]) if (!q.e.hidden) plot(q.cv, Object.assign({t0: t - span, t1: t, gap: 5, lines: q.lines.map(l => ({c: col[l.k], p: old.map(p => [p[0], p[l.i]])}))}, q.o)) }}; return page
    },
}
function summary() {                            // the last finished session
    const wait = s => $("div", {className: "col"}, card($("div", {className: "note"}, s))), s = last, fresh = ended && Date.now() - ended < 60000 && !(s && s.end * 1000 > ended - 15000)
    if (lastState === "wait" || fresh || !lastState) return {e: wait(T("working")), up() {}}
    if (lastState === "failed") return {e: wait(T("failed")), up() {}}
    if (!s || !s.game) return {e: wait(T("noLast")), up() {}}
    const cv = $("canvas"), cell = (l, v, c) => $("div", {}, l, $("b", {className: c || ""}, v)), vs = s.vs, L = fa ? "fa" : "en"
    const e = $("div", {className: "col"}, $("div", {className: "note"}, T("summary")), $("section", {className: "card sumcard"}, $("div", {className: "row"}, $("h2", {className: "cut"}, un(gameName(s.game))), $("span", {className: "end n sub"}, clock(s.secs))), $("div", {className: "grid"}, cell(T("avgFps"), show(s.avg)), cell(un("1% Low"), show(s.low)), cell(T("vs"), !known(vs) ? "—" : un((vs > 0 ? "+" : "") + vs + "%"), known(vs) && Math.abs(vs) >= 5 ? vs > 0 ? "good" : "bad" : ""), cell(T("top"), show(s.top, "°C"), Rules.level(s.top, s.topKind || "cpu"))), s.chart && s.chart.length > 2 ? $("div", {className: "plot", style: "margin-top:12px"}, cv) : null, s.marks.length ? $("div", {className: "sub"}, "⚑ ", T("marks"), ": ", un(s.marks.length)) : null),
        s.why && s.why.length ? $("section", {className: "card why"}, $("b", {}, T("why")), $("ul", {}, s.why.map(w => $("li", {}, w[L])))) : null, $("button", {className: "btn pri", on: () => picture(s)}, T("save")), $("div", {className: "note"}, T("saveS")), now.stopped && now.ctl ? $("button", {className: "btn", on: () => { ended = 0; order("resume") }}, T("again")) : null)
    return {e, up() { plot(cv, {t0: 0, t1: s.secs, min: 0, marks: s.marks, dash: s.usual, lines: [{c: css("--fps"), p: (s.chart || []).map(q => [q[0], q[1]])}]}) }}
}
function picture(s) {                           // the summary as a picture, made on the phone
    const W = 1080, H = 1080, c = $("canvas", {width: W, height: H}), x = c.getContext("2d"), side = fa ? W - 80 : 80, other = W - side, a1 = fa ? "right" : "left", a2 = fa ? "left" : "right", F = (z, b) => `${b || 400} ${z}px system-ui, "Segoe UI", sans-serif`, txt = (t, X, Y, z, b, col, al) => { x.font = F(z, b); x.fillStyle = col; x.textAlign = al || a1; x.fillText(t, X, Y, W - 160) }
    x.direction = fa ? "rtl" : "ltr"; x.fillStyle = css("--bg"); x.fillRect(0, 0, W, H); const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, css("--g1") + "33"); g.addColorStop(0.6, css("--g2") + "14"); g.addColorStop(1, css("--g2") + "00"); x.fillStyle = g; x.fillRect(0, 0, W, H); const [t1, t2] = [css("--tx"), css("--tx3")]
    let z = 60; x.font = F(z, 700); while (z > 30 && x.measureText(gameName(s.game)).width > W - 380) x.font = F(z -= 2, 700); txt(un(gameName(s.game)), side, 130, z, 700, t1); txt(clock(s.secs), other, 130, 40, 600, t2, a2)
    const cells = [[T("avgFps"), show(s.avg)], [un("1% Low"), show(s.low)], [T("vs"), known(s.vs) ? un((s.vs > 0 ? "+" : "") + s.vs + "%") : "—"], [T("top"), show(s.top, "°C")]]; cells.forEach(([l, v], i) => { const X = i % 2 ? W / 2 + (fa ? -40 : 40) : side, Y = 260 + 190 * Math.floor(i / 2); txt(l, X, Y, 32, 400, t2); txt(v, X, Y + 86, 82, 700, t1) })
    const p = (s.chart || []).filter(q => known(q[1])); if (p.length > 2) { const top = Math.max(s.usual || 0, ...p.map(q => q[1])) * 1.1, X = t => 80 + t / Math.max(1, s.secs) * (W - 160), Y = v => 960 - v / top * 280; x.lineWidth = 5; x.lineJoin = "round"; x.strokeStyle = css("--fps"); x.beginPath(); p.forEach((q, i) => i ? x.lineTo(X(q[0]), Y(q[1])) : x.moveTo(X(q[0]), Y(q[1]))); x.stroke(); if (s.usual) { x.strokeStyle = t2; x.lineWidth = 2; x.setLineDash([12, 12]); x.beginPath(); x.moveTo(80, Y(s.usual)); x.lineTo(W - 80, Y(s.usual)); x.stroke(); x.setLineDash([]) } for (const m of s.marks) { x.fillStyle = css("--mark"); x.beginPath(); x.moveTo(X(m) - 13, 640); x.lineTo(X(m) + 13, 640); x.lineTo(X(m), 662); x.fill() } }
    x.direction = "ltr"; txt("Lmonitor", side, 1030, 32, 700, t2)
    c.toBlob(b => { const u = URL.createObjectURL(b), name = "Lmonitor.png", over = $("div", {className: "shot"}, $("img", {src: u, alt: T("summary")}), $("a", {href: u, download: name, className: "btn pri", style: "text-decoration:none"}, T("save")), $("div", {className: "note"}, T("saveHold")), $("button", {className: "btn", on: () => { over.remove(); URL.revokeObjectURL(u) }}, T("close"))); app.append(over) }, "image/png")
}
function pick(p) { if (p && !partInfo(p)) p = null; sheetPart = p; if (pcMap) pcMap.select(p); fillSheet(); if (view) view.up() }
function fillSheet() {
    let s = app.querySelector(".sheet"); if (!sheetPart) { if (s) s.classList.remove("open"); return } if (!s) { s = $("div", {className: "sheet"}); app.append(s); s.offsetHeight }
    const i = partInfo(sheetPart), sig = sheetPart + fa + i.more.length; if (s.sig !== sig) { s.sig = sig; const v = $("div", {className: "big"}), sub = $("div", {className: "sub"}), cells = i.more.map(([l]) => $("div", {}, l, $("b"))); s.replaceChildren($("div", {className: "grab"}), $("div", {className: "row"}, $("div", {className: "grow"}, $("h2", {}, i.name), sub), $("button", {className: "x", "aria-label": T("close"), on: () => pick(null)}, "✕")), v, $("div", {className: "grid"}, cells), i.note ? $("div", {className: "sub", style: "margin-top:10px"}, i.note) : ""); s.parts = {v, sub, cells} }
    put(s.parts.v, i.value); s.parts.v.hidden = !i.value; if (i.tone) tone(s.parts.v, ...i.tone); put(s.parts.sub, i.sub); i.more.forEach((m, k) => { const c = s.parts.cells[k]; if (c.firstChild.data !== m[0]) c.firstChild.data = m[0]; put(c.lastChild, m[1]) }); s.classList.add("open")
}

// ---- the second screen
function openGlance(byHand) {
    if (glance || !now) return; const f = $("b"), l = $("span"), c = $("b"), g = $("b"), info = $("div", {className: "box info"}), tip = $("div", {className: "tip"}); const t = (k, b) => $("div", {className: "t"}, $("div", {className: "unit c-" + k, style: "justify-content:center"}, $("span", {}, T(k))), b)
    const e = $("div", {className: "glance"}, $("div", {className: "box fps"}, f, $("div", {className: "sub"}, un("FPS"), " · ", l)), $("div", {className: "right"}, $("div", {className: "box"}, t("cpu", c), t("gpu", g)), info), tip, $("button", {className: "x", "aria-label": T("close"), on: closeGlance}, "✕")); glance = {e, tip, byHand, up() {
        const n = now; put(f, show(n.fps.now)); put(l, un("1% Low " + (known(n.fps.low) ? Math.round(n.fps.low) : "—"))); put(c, show(n.cpu.temp, "°")); tone(c, n.cpu.temp, "cpu"); put(g, show(n.gpu.temp, "°")); tone(g, n.gpu.temp, "gpu"); const fan = topFan(); info.replaceChildren(...[n.rec ? $("i", {className: "dot" + (n.rec.paused ? "" : " rec")}) : "", $("span", {className: "cut"}, n.game ? un(gameName(n.game)) : T("nogame")), n.rec ? $("span", {className: "time"}, clock(n.rec.secs)) : "", fan ? $("span", {className: "sub"}, T("fan") + " " + fan) : ""].filter(Boolean))
    }}; app.append(e); glance.up(); Awake.say(); if (byHand) Awake.on()
}
function closeGlance() { if (!glance) return; glance.e.remove(); glance = null; glanceNo = true; Awake.off(); if (view) view.up() }
const wide = matchMedia("(orientation: landscape) and (max-height: 560px)")
function turned() { if (!wide.matches) { glanceNo = false; if (glance && !glance.byHand) { closeGlance(); glanceNo = false } } else if (tab === "home" && now && !glanceNo && !bad) openGlance(false); if (view && now) view.up() }
wide.addEventListener("change", turned)

// ---- the frame around them
function frame() {
    if (pcMap) { pcMap.end(); pcMap = null } for (const e of app.querySelectorAll(".top,main,.tabs,.sheet,.full")) e.remove(); app.classList.toggle("map-on", tab === "map"); view = PAGES[tab](); frame.live = !!now.rec; frame.sum = lastState + (last ? last.end : "") + now.stopped
    app.prepend($("header", {className: "top"}, $("img", {src: "/icon.png", alt: ""}), $("h1", {}, tab === "sess" && now.rec ? T("live") : T(tab)), $("div", {className: "who"}, $("i"), $("span", {}, un(now.pc || "")))), $("main", {}, view.e), $("nav", {className: "tabs"}, Object.keys(ICONS).map(k => $("button", {className: k === tab ? "on" : "", on: () => go(k), "aria-current": k === tab ? "page" : "false"}, SVG(ICONS[k]), T(k))))); view.up(); if (view.draw) view.draw(); if (glance) { const h = glance.byHand; glance.e.remove(); glance = null; openGlance(h) }
}
const mapWord = () => mapState === "failed" || mapState === "later" ? mapState : mapState === "none" || mapData ? "noMapS" : "noMap"
function go(k) { sheetPart = null; tab = k; chartN = -1; frame(); if (k === "sess") want("last"); tick(true) }
function full(title, text, note, spin) { if (full.is === title + text && app.querySelector(".full")) return; full.is = title + text; if (glance) closeGlance(); if (pcMap) { pcMap.end(); pcMap = null } view = null; const v = Awake.v; app.replaceChildren($("div", {className: "full"}, $("img", {src: "/icon.png", alt: ""}), $("h1", {}, title), text ? $("p", {}, text) : null, note ? $("p", {className: "note"}, note) : null, spin ? $("div", {className: "wait"}) : null)); if (v) app.append(v) }
async function order(c, more) { try { const a = await Link.ask(c, more); if (a.no) { toast(T("viewOnly")); return false } setTimeout(() => tick(true), 250); return !!a.ok } catch (_) { return false } }
const again = {}                                // when to ask once more for what the PC could not make
async function want(c) {                        // the map and the last session: files the PC may have to make first
    if (want[c]) return; want[c] = true; try { for (let i = 0; i < 40; ++i) { const a = await Link.ask(c); if (a.wait) { if (c === "map") mapState = "wait"; else lastState = "wait"; await new Promise(r => setTimeout(r, 1500)); continue } if (c === "map") { mapData = a.file || null; mapState = a.file ? "file" : a.failed ? "failed" : a.later ? "later" : "none"; dress() } else { last = a.file || null; lastState = a.file ? "file" : a.failed ? "failed" : "none" } again[c] = a.failed || a.later ? Date.now() + 60000 : 0; if (view && (c === "map" ? tab === "home" || tab === "map" : tab === "sess" && !now.rec)) frame(); break } } catch (_) {} want[c] = false
}
const EVERY = 0.5                               // the PC's readings: asked for just after new ones are there, so that none comes late, twice or never
let timer = 0, busy = false, dead = false, wait = EVERY
async function tick(soon) {
    if (busy || dead || document.hidden) return; busy = true; clearTimeout(timer)
    try {
        const a = await Link.ask("now", tab === "sess" ? {ch: chartN} : null); if (a.chn !== undefined) { chartN = a.chn; chart = a.chart }
        if (a.now) {
            const first = !now || bad, was = now; bad = 0; now = a.now; full.is = ""; if (!was || now.t !== was.t) past.push([now.t, now.game ? now.fps.now : null, now.fps.low, now.cpu.temp, now.gpu.temp, now.cpu.use, now.gpu.use, now.rec && !now.rec.paused ? now.rec.secs : null]); const ab = now.t + a.age - performance.now() / 1000; ahead = ahead === null || Math.abs(ab - ahead) > 1 ? ab : ahead + (ab - ahead) * 0.1; wait = a.age < EVERY ? EVERY - a.age + 0.03 : 0.15; while (past.length && past[0][0] < now.t - SPAN - 5) past.shift()
            if (was && was.rec && !now.rec) { ended = Date.now(); setTimeout(() => want("last"), 2500) } if (dress() || first || !view || (tab === "sess" && (frame.live !== !!now.rec || (!now.rec && frame.sum !== lastState + (last ? last.end : "") + now.stopped)))) { if (first) app.replaceChildren(...(Awake.v ? [Awake.v] : [])); frame(); if (first) turned() } else { view.up(); if (calm && view.draw) view.draw(); if (glance) glance.up() }
            if (pcMap) pcMap.set(now, theme(), calm); Watch.look(); if (!mapData && mapState !== "none" && !(Date.now() < again.map)) want("map"); if (!lastState || (lastState === "failed" && Date.now() > again.last)) want("last")
        }
    } catch (e) {
        if (e.message === "no") { dead = true; store.drop("k"); try { history.replaceState(null, "", "/") } catch (_) {} full(T("removed"), T("removedS")) } else if (++bad >= 3 || !now) { Link.sid = null; full(T("lost"), T("lostS"), T("lostN"), true) } else { const w = app.querySelector(".who"); if (w) w.classList.add("bad") }
    }
    if (!bad) { const w = app.querySelector(".who"); if (w) w.classList.remove("bad") } busy = false; if (!dead) timer = setTimeout(tick, bad ? 2000 : wait * 1000)
}
let beat = 0                                    // the lines and the moving map: 30 pictures a second at most, and only while it is on the screen
function draw(t) { requestAnimationFrame(draw); if (document.hidden || glance || t - beat < 30) return; if (view && view.draw && now && !calm) view.draw(); if (!pcMap) { beat = t; return } const dt = Math.min(0.1, (t - beat) / 1000); beat = t; if (calm && !pcMap.way) return; const b = pcMap.host.getBoundingClientRect(); if (b.bottom < 0 || b.top > innerHeight) return; pcMap.beat(dt) }
document.addEventListener("visibilitychange", () => { if (document.hidden) { clearTimeout(timer); return } beat = performance.now(); if (Awake.want && !Awake.v) { Awake.want = false; if (glance) Awake.on() } else if (Awake.v) Awake.v.play().catch(() => {}); if (!dead && Link.key) tick(true) })
addEventListener("resize", () => { if (view && now) { view.up(); if (view.draw) view.draw() } })
addEventListener("hashchange", () => { if (/^#p=/.test(location.hash)) location.reload() })
async function begin() {
    dress(); const h = location.hash, p = /^#p=([0-9a-f]{64})$/.exec(h), k = /^#k=([0-9a-f]{80})$/.exec(h)
    if (p) { full(T("pairing"), "", "", true); try { history.replaceState(null, "", "/") } catch (_) {} try { await Link.pair(p[1]) } catch (e) { if (e.message === "full") return full(T("full"), T("fullS")); if (!Link.take(store.get("k", ""))) return e.message === "old" || e.message === "no" ? full(T("old"), T("oldS")) : full(T("lost"), T("lostS")) } }
    else if (!Link.take(k ? k[1] : store.get("k", ""))) return full(T("scan"), T("scanS"))
    full(T("connecting"), "", "", true); tick(); requestAnimationFrame(draw)
}
begin()
