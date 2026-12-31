// "Lmonitor on your phone": the page. It asks the PC once a second while it is on the screen, and not at all while it is hidden. Everything it says and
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
let fa = store.get("fa", /^fa/i.test(navigator.language || "")), light = store.get("light", false), calm = matchMedia("(prefers-reduced-motion: reduce)").matches
const T = (k, ...v) => { let i = 0; return WORDS[k][fa ? 1 : 0].replace(/\{\}/g, () => un(v[Math.min(i++, v.length - 1)])) }
const gameName = g => g ? last && last.names && last.names[g.toLowerCase()] || g.replace(/\.exe$/i, "") : ""      // the player's own name for it, as in the app
const show = (v, unit) => known(v) ? un(Math.round(v) + (unit || "")) : "—"
const clock = s => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), p = n => String(n).padStart(2, "0"); return un((h ? h + ":" + p(Math.floor(s / 60) % 60) : Math.floor(s / 60)) + ":" + p(s % 60)) }
const FONT = 'system-ui, "Segoe UI", Roboto, sans-serif'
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
        if (window.Shell) return unseal(await Shell.post(body), key);      // inside the app: the same letter, carried by the app
        const stop = new AbortController(), t = setTimeout(() => stop.abort(), 5000)
        try { const r = await fetch("/api", {method: "POST", body, signal: stop.signal, headers: {"Content-Type": "application/octet-stream"}}); if (r.status === 403) throw new Error(await r.text() === "old" ? "old" : "no"); if (!r.ok) throw new Error("net"); return unseal(new Uint8Array(await r.arrayBuffer()), key) } finally { clearTimeout(t) }
    },
    take(k) { if (!/^[0-9a-f]{80}$/.test(k || "")) return false; this.id = un16(k.slice(0, 16)); this.key = un16(k.slice(16)); this.sid = null; if (window.Shell) return true; store.set("k", k); try { history.replaceState(null, "", "/#k=" + k) } catch (_) {} return true },
    async pair(secret) {
        const key = un16(secret), r = to16(nacl.randomBytes(8)), a = await this.post(join(enc.encode("P"), seal({r, name: phoneName(), was: window.Shell ? Shell.ids() : [store.get("k", "").slice(0, 16)].filter(Boolean)}, key)), key)
        if (a.r !== r) throw new Error("seal"); if (a.full) throw new Error("full"); this.take(a.id + a.key); return a.id + a.key
    },
    send(o) { return this.post(join(enc.encode("D"), this.id, seal(o, this.key)), this.key) },
    async hello() { const r = to16(nacl.randomBytes(8)), a = await this.send({c: "hello", r}); if (a.r !== r) throw new Error("seal"); this.sid = a.s; this.n = 0 },
    ask(c, more) { const go = async () => { for (let i = 0; i < 2; ++i) { if (!this.sid) await this.hello(); const n = ++this.n, a = await this.send(Object.assign({c, s: this.sid, n}, more)); if (a.again) { this.sid = null; continue } if (a.n !== n || a.s !== this.sid.slice(0, 8)) throw new Error("seal"); return a } throw new Error("net") }; const p = this.line.then(go, go); this.line = p.catch(() => {}); return p },
}
function phoneName() { if (window.Shell) return Shell.model; const u = navigator.userAgent, m = /Android[^;)]*;\s*([^;)]+?)(?:\s+Build|\)|;)/.exec(u), s = /iPhone/.test(u) ? "iPhone" : /iPad/.test(u) ? "iPad" : m && m[1].length > 1 ? m[1] : /Android/.test(u) ? "Android" : /Windows/.test(u) ? "Windows" : "Phone"; return s.replace(/[^\w .()-]/g, "").slice(0, 36) || "Phone" }

// ---- what is known now
let now = null, bad = 0, tab = "home", view = null, pcMap = null, mapData = null, mapState = "", mapNo = 0, last = null, lastState = "", sheetPart = null, glance = null, glanceNo = false, ended = 0
// The lines move all the time, not only when a reading comes: their right edge is the PC's clock a moment ago (LAG), when the next reading is always there already
const LAG = 1.6; let ahead = null, span = store.get("span", 60) === 300 ? 300 : 60
const head = () => { const t = Store.t.length ? Store.t[Store.t.length - 1] : 0; return calm || ahead === null ? t : Math.min(t, performance.now() / 1000 + ahead - LAG) }
const alerts = Object.assign({heat: true, drop: true, unplug: false}, store.get("alerts", {}))
const theme = () => ({light, fa, accent: css("--acc")})
const ACC = {blue: ["#5B8DEF", "#2C5FDB"], violet: ["#A594F0", "#7B68CF"], pink: ["#F0879C", "#D65A75"], orange: ["#E8946B", "#C7663F"], mint: ["#4FD1B0", "#17A084"], slate: ["#5FAFC0", "#256F82"]}
function dress() {                              // language, light / dark and accent are those of the app
    const f = now ? now.fa : fa, l = Opt.night ? false : !Opt.sync ? Opt.light : now ? !now.dark : store.get("light", false), a = !Opt.sync ? Opt.accent : now ? now.accent : store.get("accent", "blue"), tag = [f, l, a, Opt.night].join(); calm = matchMedia("(prefers-reduced-motion: reduce)").matches || !!(now && now.calm) || !!(window.Shell && Shell.saver); root.classList.toggle("night", Opt.night); root.classList.toggle("calm", calm)
    const hw = mapData && mapData.hw, brand = s => /intel/i.test(s) ? "intel" : /nvidia/i.test(s) ? "nvidia" : /amd|ryzen|radeon/i.test(s) ? "amd" : "", c = hw && hw.cpu ? brand(hw.cpu.name) : "", g = hw && hw.gpu ? brand(hw.gpu.vendor || hw.gpu.name) : ""
    const all = tag + c + g; if (all === dress.was) return false; dress.was = all; for (const k in colours) delete colours[k]
    root.dataset.cpu = c; root.dataset.gpu = g; if (c && c === g) root.dataset.same = "1"; else delete root.dataset.same
    fa = f; light = l; store.set("fa", fa); if (Opt.sync && !Opt.night) { store.set("light", light); store.set("accent", a) } root.lang = fa ? "fa" : "en"; root.dir = fa ? "rtl" : "ltr"; if (l) root.dataset.light = "1"; else delete root.dataset.light
    root.style.setProperty("--acc", (ACC[a] || ACC.blue)[l ? 1 : 0]); document.querySelector("meta[name=theme-color]").content = css("--bg0"); if (window.Shell) Shell.look(Opt); return true
}

// ---- small pieces
const tick_ = p => { if (navigator.vibrate) navigator.vibrate(p) }, clamp = (v, a, b) => Math.max(a, Math.min(b, v))
const pic = (inner, box, cls) => { const d = document.createElement("div"); d.innerHTML = `<svg viewBox="${box}" aria-hidden="true"${cls ? ` class="${cls}"` : ""}>${inner}</svg>`; return d.firstChild }      // (only shapes written here)
const card = (...k) => $("section", {className: "card"}, ...k), note = s => $("div", {className: "note"}, s), chip = (l, b) => $("div", {className: "chip"}, l, b)
const link = (k, ...kids) => { const e = card(...kids); e.classList.add("tap"); e.setAttribute("role", "button"); e.tabIndex = 0; e.onclick = () => go(k); e.onkeydown = v => { if (v.key === "Enter" || v.key === " ") { v.preventDefault(); go(k) } }; return e }
function toggle(title, sub, on, go_, off) { const e = $("button", {className: "li", role: "switch", disabled: !!off}, $("div", {className: "grow"}, $("b", {}, title), sub ? $("small", {}, sub) : null), $("span", {className: "tg"})); setOn(e, on); e.onclick = () => { tick_(8); go_(e.getAttribute("aria-checked") !== "true", e) }; return e }
const setOn = (e, v) => { v = String(!!v); if (e.getAttribute("aria-checked") !== v) e.setAttribute("aria-checked", v) }
function seg(items, on, go_, off) {             // [[key, text]]: one of a few; what is chosen slides there
    const e = $("div", {className: "seg", role: "group"}, $("i", {className: "pill"})), b = items.map(([k, t]) => $("button", {disabled: !!off, on: () => { tick_(6); e.set(k); go_(k) }}, t)); e.append(...b); e.style.setProperty("--n", items.length)
    e.set = k => { const i = Math.max(0, items.findIndex(q => q[0] === k)); e.style.setProperty("--i", i); b.forEach((x, j) => { x.classList.toggle("on", j === i); x.setAttribute("aria-pressed", String(j === i)) }) }; e.set(on); return e
}
addEventListener("pointerdown", e => {          // every button answers at once: a ring from where the finger is
    const b = !calm && e.target.closest && e.target.closest(".btn"); if (!b || b.disabled) return; const r = b.getBoundingClientRect(), d = Math.max(r.width, r.height) * 2.2, s = $("span", {className: "rip"}); s.style.cssText = `width:${d}px;height:${d}px;left:${e.clientX - r.left - d / 2}px;top:${e.clientY - r.top - d / 2}px`; b.append(s); setTimeout(() => s.remove(), 700)
}, {passive: true})
// A number glides to its new value. e.paint: what follows it (the arc and the colour of a temperature)
const moving = new Map(); let fresh = false      // fresh: the first readings count up from 0
function num(e, v, f) {
    if (!known(v)) { e.at = undefined; moving.delete(e); put(e, "—"); if (e.paint) e.paint(null); return }
    const from = e.at === undefined ? fresh && !calm ? 0 : v : e.at; if (e.to === v && e.at === v) return; e.to = v; e.f = f || Math.round
    if (from === v || calm || document.hidden) { moving.delete(e); paint1(e, v); return } moving.set(e, {from, t: performance.now()}); if (e.at === undefined) paint1(e, from)
}
const paint1 = (e, v) => { e.at = v; put(e, e.f(v)); if (e.paint) e.paint(v) }
function glide(t) { for (const [e, m] of moving) { const k = clamp((t - m.t) / 600, 0, 1); paint1(e, k >= 1 ? e.to : m.from + (e.to - m.from) * (1 - Math.pow(1 - k, 3))); if (k >= 1) moving.delete(e) } }
const deg = v => Math.round(v) + "°", N = c => $("b", {className: "n" + (c ? " " + c : "")}, "—"), heated = (e, kind, dark) => { e.paint = v => { e.style.color = v === null ? "" : Rules.heat(v, kind, light && !dark) }; return e }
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
        if (window.Shell) { this.want = true; this.lock = this.lock || Shell.awake(); this.say(); return }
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
const share = m => known(m.used) && m.total ? 100 * m.used / m.total : null
const topFan = () => { const f = now.fans.map(q => q[1]).filter(known); return f.length ? Math.max(...f) : null }

// ---- how it goes right now, in one sentence and one word
const Mood = {
    hotC: false, hotG: false,
    look() {                                    // very hot: on at the app's own limit, off 3 degrees lower, so that it does not flicker
        const c = now.cpu.temp, g = now.gpu.temp, [lc, lg] = [Rules.limits.cpu[0], Rules.limits.gpu[0]]; this.hotC = c >= (this.hotC ? lc - 3 : lc); this.hotG = g >= (this.hotG ? lg - 3 : lg); app.classList.toggle("hotmode", Rules.isHot(c, "cpu") || Rules.isHot(g, "gpu"))
        const all = Store.recent("fps", Store.SPAN).sort((a, b) => a - b), usual = all.length > 9 ? all[all.length >> 1] : null; this.dips = usual === null || !now.game ? 0 : Store.recent("fps", 30).filter(f => f < 45 && f < 0.85 * usual).length
        const low = now.fps.low; this.lag = !!now.game && (this.dips > 2 || known(low) && low < 40 && usual !== null && low < 0.75 * usual || usual !== null && usual < 29)      // a game that is locked to 30 FPS is not laggy
    },
    words() { return this.hotC ? [T("hotC"), true] : this.hotG ? [T("hotG"), true] : this.dips > 2 || this.lag && this.dips ? [T("dips"), true] : this.lag ? [T("lagNow"), true] : [T(now.game && known(now.fps.now) ? "smooth" : "fine"), false] },
}
// Why it lagged at a mark: worked out by the PC (native/core/causes.h, the same rules as "Why was it like this?" in Sessions)
const REASON = {thermal_drv: "rGpuHeat", thermal_cpu: "rCpuHeat", battery: "rBattery", power_drv: "rPower", ram: "rRam", win: "rWin", stream: "rStream", vram: "rVram", cpu: "rCpu", gpu: "rGpu", unknown: "rUnknown", pause: "rPause", none: "rNone", blind: "rBlind", wait: "rWait"}
const reason = m => m.kind === "fps" || m.kind === "pause" && m.why && m.why !== "unknown" ? m.why === "bg" ? un(m.app.replace(/\.exe$/i, "")) : T(REASON[m.why] || "rUnknown") : T(REASON[m.kind] || "rUnknown")

// ---- the pages: each is built once and stays; {e, up: new readings, beat: one more picture, end}
const legend = (...k) => $("div", {className: "key"}, k.map(c => $("span", {className: "c-" + c}, $("i"), $("span", {}, T(c))))), chart = (cls, o) => { const cv = $("canvas", {className: "ch " + cls}); return new Chart(cv, Object.assign({touched: poke, now: () => T("nowW")}, o)) }
const fpsCol = () => [css("--fps")], twoCols = () => [css("--cpu"), css("--gpu")]
const PAGES = {
    home() {
        const say = $("span", {}, T("connecting")), sign = $("span", {className: "ic"}), status = $("div", {className: "status", role: "status"}, now ? sign : $("i", {className: "wait"}), say); let said = null
        const tell = ([s, warn]) => { if (s === said) return; const first = said === null; said = s; put(say, s); status.classList.toggle("warn", warn); sign.replaceChildren(pic(warn ? '<path d="M12 5v9M12 19h.01"/>' : '<path d="M5 12l5 5 9-10"/>', "0 0 24 24")); if (!first && !calm) status.animate([{opacity: 0.2}, {}], {duration: 450, easing: EASE}) }
        const dot = $("i", {className: "dot"}, $("u")), name = $("b", {className: "name cut", style: "display:block"}), sub = $("div", {className: "lbl"}), time = $("b", {className: "end n time"})
        const fps = $("b", {}, "—"), low = N(), ms = N(), spark = chart("spark", {bare: true, keys: ["fps"], cols: fpsCol, win: () => 60, fill: true, minSpan: 14, bad: 45}), noFps = $("div", {className: "sub"}, T("noFps"))
        const heroIn = $("div", {className: "hero"}, $("div", {className: "fpsbig"}, fps, $("small", {}, "FPS")), $("div", {className: "meta"}, $("div", {className: "kv"}, $("span", {className: "n"}, "1% Low"), low), $("div", {className: "kv"}, $("span", {className: "n"}, "Frame time"), ms), spark.cv)), lag = lagButton(spark.cv, null, () => toast(T("markOk"), T("markOkS"))); lag.hidden = true; lag.classList.add("lite")      // one tap from the first page: in a game nobody looks for it
        const gauge = k => { const arc = '<path d="M14 58A46 46 0 1 1 106 58"/>', s = pic(arc + arc.replace("<path", '<path pathLength="100"'), "0 0 120 82"), a = s.lastChild, t = N(), u = N(), w = N(), hot = $("span"); a.setAttribute("stroke-dasharray", "0 200")
            t.paint = v => { const c = v === null ? "" : Rules.heat(v, k, light); a.setAttribute("stroke-dasharray", (v === null ? 0 : clamp(v, 0, 100)) + " 200"); a.style.stroke = c || "transparent"; t.style.color = c }
            const e = card($("div", {className: "ttl c-" + k}, $("i"), $("span", {className: "cut"}, T(k))), $("div", {className: "gauge"}, s, $("div", {className: "c"}, t, $("small", {}, hot))), $("div", {className: "mini"}, $("span", {}, T("use")), u), $("div", {className: "mini"}, $("span", {}, T("power")), w)); return {e, t, u, w, hot} }, C = gauge("cpu"), G = gauge("gpu")
        const cell = (k, s) => { const v = N(), e = chip(k === "fans" ? T(k) + " · " + un("rpm") : T(k), v); if (s) v.dataset.s = s; return {e, v} }, ram = cell("ram"), rpm = cell("fans", "fan"), vram = cell("vram"), batt = cell("battery")      // the rest of the PC in one line; the map has its own page
        const e = [link("sess", $("div", {className: "row"}, dot, $("div", {className: "grow"}, name, sub), time), heroIn, noFps), lag, $("div", {className: "two"}, C.e, G.e), link("map", $("div", {className: "chips four"}, ram.e, vram.e, rpm.e, batt.e)), $("button", {className: "btn", on: () => openGlance(true)}, "▭ " + T("second") + " · " + T("bigNums"))]
        Object.assign(fps.dataset, {s: "fps"}); low.dataset.s = "low"; ms.dataset.s = "ms"; for (const [q, k] of [[C, "c"], [G, "g"]]) { q.t.dataset.s = k + "t"; q.u.dataset.s = k + "u"; q.w.dataset.s = k + "p" } G.hot.dataset.s = "gh"
        offer(e)
        return {e, head: status, charts: [spark], up() {      // (how it goes, in a word or two, beside the title)
            const n = now, r = n.rec; if (!sign.parentNode) status.firstChild.replaceWith(sign); tell(Mood.words()); dot.className = "dot" + (r && !r.paused ? " rec" : ""); put(name, n.game ? un(gameName(n.game)) : T("nogame")); put(sub, r ? T(r.paused ? "paused" : "recording") : n.stopped ? T("stopped") : n.game ? "" : T("nogameS")); put(time, r ? clock(r.secs) : "")
            heroIn.hidden = !n.game || !n.fps.reads; noFps.hidden = !n.game || !!n.fps.reads; lag.hidden = !r || !n.ctl; num(fps, n.fps.now); num(low, n.fps.low); num(ms, n.fps.ms, v => v.toFixed(1) + " ms"); low.classList.toggle("warm", Mood.lag)
            for (const [q, v, k] of [[C, n.cpu, "cpu"], [G, n.gpu, "gpu"]]) { num(q.t, v.temp, deg); num(q.u, v.use, v => Math.round(v) + "%"); num(q.w, v.pow, v => Math.round(v) + " W"); q.e.classList.toggle("hot", Rules.isHot(v.temp, k)); put(q.hot, known(v.hot) ? un("Hotspot " + deg(v.hot)) : known(v.temp) ? T("of100", "100°") : "") }
            const f = topFan(), b = n.battery, part = (q, there, v, say) => { q.e.hidden = !there; if (there) num(q.v, v, say) }, pct = v => Math.round(v) + "%"; part(ram, true, share(n.ram), pct); part(vram, known(share(n.gpu)), share(n.gpu), pct); part(rpm, f !== null, f, v => v ? Math.round(v) : T("off")); part(batt, !!b, b && b.pct, v => (b.plugged ? "⚡" : "") + pct(v))
        }, beat(dt, t) { breathe(dot, t) }}
    },
    map() {
        if (!mapData || mapData.unknown) return {e: [card(note(T(mapWord())))], up() {}}
        const box = $("div", {className: "mapbox big"}), rows = {}, list = $("section", {className: "card parts"}), about = $("section", {className: "card about", hidden: true}), order = ["pipes", "fans", "cpu", "gpu", "nvme", "m2sata", "ssd", "hdd", "drive", "ram", "battery", "board", "psu"].filter(p => mapData.can.indexOf(p) >= 0 && partInfo(p))
        for (const p of order) { const d = $("i"), b = $("span", {}), s = $("small", {className: "cut"}), v = $("b", {className: "end"}); rows[p] = {e: $("button", {className: "part", on: () => { pick(sheetPart === p ? null : p); if (sheetPart) P.map.scrollTo({top: 0, behavior: calm ? "auto" : "smooth"}) }}, d, $("div", {className: "grow"}, b, s), v), b, s, v, d}; if (p === "cpu" || p === "gpu") v.dataset.s = p[0] + "t"; if (p === "fans") v.dataset.s = "fan"; list.append(rows[p].e) }
        const V_ = PcMap.extent(mapData); box.style.setProperty("--ar", (V_[2] / V_[3]).toFixed(3)); const map = new PcMap(box, mapData, {pick: p => pick(p === sheetPart ? null : p)}), z = (s, v, l) => $("button", {on: () => map.step(v), "aria-label": l}, s)
        return {e: [$("div", {className: "mapcol"}, $("section", {className: "card mapcard"}, box, $("div", {className: "under"}, note(T("mapTip")), $("div", {className: "zoom"}, z("+", 1, "+"), z("−", -1, "−"), z("⤢", 0, "1:1")))), list, about)], map, list, about, order, up() { for (const p in rows) { const i = partInfo(p), r = rows[p]; if (!i) continue; put(r.b, i.name); put(r.s, i.sub); put(r.v, i.value); if (i.tone) tone(r.v, ...i.tone); r.e.classList.toggle("on", sheetPart === p); r.d.className = p === "cpu" || p === "gpu" ? "c-" + p : "" } if (sheetPart) fillPart() }}
    },
    sess() {
        if (!now.rec) return summary()
        const dot = $("i", {className: "dot"}, $("u")), time = $("b", {className: "end n time"}), avg = N("big"), low = N("big"), top_ = N("big"), wait_ = note(T("chartWait")), can = now.ctl, usual = () => last && last.usuals && last.usuals[(now.game || "").toLowerCase()], dash = $("span", {className: "lbl"}), list = $("section", {className: "card", style: "padding:6px 16px"}), rows = new Map(); let sure = 0, flying = 0
        const marks = () => (now.rec ? now.rec.marks : []).filter(m => !flying || m.e < flying - 2).map(m => m.e), long = () => clamp(now.rec ? now.rec.secs + 5 : 300, 90, 300), C = chart("h180", {keys: ["fps"], cols: fpsCol, win: long,      // a young session is not squeezed into a corner
             fill: true, minSpan: 20, bad: 45, ref: usual, marks})
        const lag = lagButton(C.cv, v => { flying = v }, async () => { await tick(true) }, () => { if (view === V.sess && now.rec) V.sess.up() }); lag.disabled = !can
        const pause = $("button", {className: "btn", on: () => order(now.rec && now.rec.paused ? "resume" : "pause")}), end = $("button", {className: "btn stop", on: () => { if (!sure) { sure = setTimeout(() => { sure = 0; put(end, "■ " + T("end")) }, 3500); put(end, T("endSure")); return } clearTimeout(sure); sure = 0; order("stop"); ended = Date.now() }}, "■ " + T("end"))
        const e = [card($("div", {className: "row"}, dot, $("b", {className: "name cut"}, un(gameName(now.game))), time), $("div", {className: "chips"}, chip(T("avg"), avg), chip(un("1% Low"), low), chip(T("top"), top_))), card($("div", {className: "chhd"}, $("b", {}, "FPS"), dash), C.cv, wait_), lag, note(T(can ? "lagS" : "viewOnly")), list, can ? $("div", {className: "two"}, pause, end) : null, earlier(0)]
        return {e, charts: [C], up() {
            const r = now.rec; if (!r) return; put(time, clock(r.secs)); dot.className = "dot" + (r.paused ? "" : " rec"); num(avg, now.fps.avg); num(low, now.fps.low); top_.paint = v => { top_.style.color = v === null ? "" : Rules.heat(v, r.topKind, light) }; num(top_, r.top, deg); put(pause, r.paused ? "▶ " + T("resume") : "⏸ " + T("pause"))
            const some = Store.recent("fps", 300).length > 2; C.cv.hidden = !some; wait_.hidden = some; put(wait_, T(now.fps.reads ? "chartWait" : "noFps")); put(dash, [long() < 300 ? "" : T("last5"), usual() ? T("usual") : ""].filter(Boolean).join(" · "))
            for (const m of r.marks) { if (flying && m.e >= flying - 2) continue; let q = rows.get(m.at); if (!q) { const c = $("span", {className: "cause"}), s = $("small"), d = new Date(m.e * 1000), p = v => String(v).padStart(2, "0"); q = {c, s, e: $("div", {className: "mk"}, $("span", {className: "f"}, "⚑"), $("div", {}, $("span", {className: "n"}, d.getHours() + ":" + p(d.getMinutes()) + ":" + p(d.getSeconds())), s), c)}; rows.set(m.at, q); list.prepend(q.e); if (!calm) q.e.animate([{opacity: 0, transform: "translateY(-8px)"}, {}], {duration: 500, easing: EASE}) }
                const i = Store.find(m.e - 14), j = Store.find(m.e + 1), near = Store.v.fps.slice(i, j).filter(known), f = known(m.low) ? m.low : near.length ? Math.min(...near) : null; put(q.s, [known(f) ? "FPS " + un(Math.round(f)) : "", known(m.cpu) ? T("cpu") + " " + un(deg(m.cpu)) : ""].filter(Boolean).join(" · ")); put(q.c, reason(m)); q.c.classList.toggle("calmly", m.kind === "wait" || m.kind === "none" || m.kind === "blind") }
            list.hidden = !rows.size
        }, beat(dt, t) { breathe(dot, t) }}
    },
    ovl() {
        const can = now.ctl, over = toggle(T("inGame"), T("inGameS"), now.overlay.on, (v, e) => { setOn(e, v); hold = Date.now(); order("overlay", {on: v}) }, !can); let hold = 0
        const {stage, set, fill} = preview(), looks = seg(["minimal", "custom", "card", "graph"].map(k => [k, T(k)]), now.overlay.look, k => { hold = Date.now(); set(k); order("look", {key: k}) }, !can); over.classList.add("first"); set(now.overlay.look)
        const e = [stage, card(over, $("div", {className: "lbl", style: "margin:4px 0 8px"}, T("look")), looks), can ? null : note(T("viewOnly")), card($("b", {}, T("second")), $("div", {className: "lbl"}, T("secondS")), $("button", {className: "btn", style: "margin:12px 0 0", on: () => openGlance(true)}, "▭ " + T("bigNums")))]      // the other way to see the numbers in a game
        return {e, up() { fill(); if (Date.now() - hold < 4000) return; setOn(over, now.overlay.on); looks.set(now.overlay.look); set(now.overlay.look) }}
    },
    chart() {
        const win = () => span, now_ = N("end h"), lo = N(), mid = N(), hi = N(), F = chart("h140", {keys: ["fps"], cols: fpsCol, win, fill: true, minSpan: 20, bad: 45, group: "all"}), H = chart("h140", {keys: ["ct", "gt"], cols: twoCols, win, minSpan: 20, unit: "°", group: "all"}), U = chart("h120", {keys: ["cu", "gu"], cols: twoCols, win, minSpan: 40, top: 100, unit: "%", group: "all"})
        const title = (t, x) => $("div", {className: "chhd"}, $("b", {}, t), x), fc = card(title("FPS", now_), F.cv, $("div", {className: "chips"}, chip(T("least"), lo), chip(T("avg"), mid), chip(T("most"), hi)))
        const up = () => { const w = F.window(head() - span, head(), ["fps"]); fc.hidden = !w.n; num(now_, now.fps.now); for (const [b, v, d] of [[lo, w.min, 0], [mid, w.avg, 1], [hi, w.max, 0]]) put(b, w.n ? v.toFixed(d) : "—") }
        return {e: [seg([[60, T("minute")], [300, T("minutes")]], span, s => { span = s; store.set("span", s); up(); poke() }), fc, card(title(T("temps"), $("span", {className: "lbl n"}, "°C")), H.cv, legend("cpu", "gpu")), card(title(T("loads"), $("span", {className: "lbl n"}, "%")), U.cv, legend("cpu", "gpu"))], charts: [F, H, U], up}
    },
}
const EASE = "cubic-bezier(.22,1,.36,1)"
const breathe = (dot, t) => { const u = dot.firstChild; if (!dot.classList.contains("rec")) return; const k = t % 2200 / 1540; u.style.transform = `scale(${0.4 + 0.85 * Math.min(1, k)})`; u.style.opacity = k >= 1 ? 0 : 0.45 * (1 - k) }
function lagButton(cv, flying, done, after) {   // "I just had lag": a mark on the session, from Home and from Session
    const lag = $("button", {className: "btn lag", on: async e => {
        tick_([30, 40, 30]); const key = e.detail === 0, b = lag.getBoundingClientRect(), x = key ? b.left + b.width / 2 : e.clientX, y = key ? b.top + b.height / 2 : e.clientY; if (flying) flying(now.t); const fly = fling(x, y, cv), ok = order("mark"); await fly; if (flying) flying(0); if (await ok) await done(); else toast(T("markNo")); if (after) after()
    }}, "⚑ " + T("lag")); return lag
}
function fling(x, y, cv) {                      // the flag goes from the finger to its place on the chart
    if (calm || cv.hidden) return Promise.resolve(); const b = cv.getBoundingClientRect(), f = $("span", {className: "flag"}, "⚑"); f.style.left = x - 9 + "px"; f.style.top = y - 14 + "px"; app.append(f)
    return f.animate([{transform: "none", opacity: 1}, {transform: `translate(${b.right - 22 - x + 9}px,${b.top - y + 14}px) scale(.8)`, opacity: 0.15}], {duration: 750, easing: "cubic-bezier(.5,-.35,.3,1)", fill: "forwards"}).finished.catch(() => {}).then(() => f.remove())
}
function preview() {                            // the four looks as they are over a game, with the numbers of now
    const looks = {}, look = (k, ...e) => looks[k] = $("div", {className: "look"}, ...e), val = () => $("b"), cap = $("span", {className: "cap", dir: "auto"}), white = "#fff", H = v => Rules.level(v, "cpu"), colour = (v, kind) => ({warm: "#FFD400", hot: "#FF3B30", max: "#FF5A6E"})[Rules.level(v, kind)] || white
    const sf = val(), sl = val(), rows = $("div", {className: "glass rows"}), cf = $("span"), ring = [40, 31, 22].map(r => `<circle cx="46" cy="46" r="${r}"/><circle cx="46" cy="46" r="${r}" pathLength="100" stroke-dasharray="0 200"/>`).join(""), dial = pic(ring, "0 0 92 92"), arcs = [1, 3, 5].map(i => dial.children[i]), cells = ["GPU", "CPU", "RAM"].map(n => ({i: $("i"), u: $("span"), t: $("span"), n}))
    const wave = (l, c) => { const s = pic('<polyline points=""/>', "0 0 78 18"), v = val(); s.firstChild.style.stroke = c; return {e: $("div", {className: "glass"}, $("span", {}, l), s, v), s: s.firstChild, v} }, w1 = wave("FPS", "#3AB0FF"), w2 = wave("CPU temp", "#E8A33D")
    const stage = $("div", {className: "ovp"}, look("minimal", $("div", {className: "glass bar"}, $("em", {}, "FPS"), sf, $("em", {}, "1% Low"), sl)), look("custom", rows), look("card", $("div", {className: "glass dash"}, dial, $("div", {}, $("div", {className: "f"}, cf, $("small", {}, "FPS")), $("div", {className: "r"}, cells.flatMap(c => [c.i, $("span", {}, c.n), c.u, c.t]))))), look("graph", $("div", {className: "caps"}, w1.e, w2.e)), cap)
    let items = store.get("items", ["fps", "low", "g_use", "g_temp", "c_use", "c_temp", "r_use"])
    const set = k => { for (const q in looks) looks[q].classList.toggle("on", q === k) }, line = (s, k, lo) => { const v = Store.recent(k, 40), a = Math.min(...v), b = Math.max(a + lo, ...v); s.setAttribute("points", v.map((y, i) => `${(i / Math.max(1, v.length - 1) * 78).toFixed(1)},${(16 - (y - a) / (b - a) * 13).toFixed(1)}`).join(" ")) }
    const fill = () => {
        const n = now, real = known(n.fps.now), f = real ? n.fps : {now: 60, low: 51, avg: 60, ms: 16.7}, c = n.cpu, g = n.gpu, r = n.ram, use = known(r.used) ? 100 * r.used / r.total : null, col = {FPS: "rgba(255,255,255,.78)", GPU: darkCol("gpu"), CPU: darkCol("cpu"), RAM: "#B9BDC6", FAN: "#4FD1C5"}, i = (v, u) => known(v) ? Math.round(v) + (u || "") : "—"; put(cap, T(real ? "preview" : "sample")); put(sf, i(f.now)); put(sl, i(f.low))
        if (n.overlay.look === "custom" && n.overlay.items && n.overlay.items.length && n.overlay.items.join() !== items.join()) store.set("items", items = n.overlay.items)
        const one = {fps: () => [i(f.now)], avg: () => ["avg " + i(f.avg)], low: () => ["1% Low " + i(f.low)], ft: () => [known(f.ms) ? f.ms.toFixed(1) + " ms" : "—"], g_use: () => [i(g.use, "%")], g_temp: () => [i(g.temp, "°C"), colour(g.temp, "gpu")], g_hot: () => ["hot " + i(g.hot, "°C"), colour(g.hot, "hot")], g_pow: () => [i(g.pow, "W")], g_clk: () => [i(g.clk, "MHz")], g_mem: () => [known(g.used) && known(g.total) ? g.used.toFixed(1) + "/" + Math.round(g.total) + "GB" : "—"], c_use: () => [i(c.use, "%")], c_temp: () => [i(c.temp, "°C"), colour(c.temp, "cpu")], c_pow: () => [i(c.pow, "W")], c_clk: () => [i(c.clk, "MHz")], r_use: () => [i(use, "%")], r_amt: () => [known(r.used) ? r.used.toFixed(1) + "/" + Math.round(r.total) + "GB" : "—"], fans: () => [n.fans.map(q => q[1]).join(" · ") + " rpm"]}
        rows.replaceChildren(...[["FPS", /^(fps|avg|low|ft)$/], ["GPU", /^g_/], ["CPU", /^c_/], ["RAM", /^r_/], ["FAN", /^fans$/]].flatMap(([k, re]) => { const its = items.filter(q => re.test(q) && one[q]); if (!its.length) return []; const h = $("span", {}, k); h.style.color = col[k]; return [h, $("span", {}, its.slice(0, 4).map(q => { const [s, c_] = one[q](), e = $("b", {}, s + " "); e.style.color = c_ || white; return e }))] }))
        put(cf, i(f.now)); [[g.use, g.temp, "gpu", col.GPU], [c.use, c.temp, "cpu", col.CPU], [use, null, "", "#B9BDC6"]].forEach(([u, t, k, q], j) => { arcs[j].setAttribute("stroke-dasharray", (known(u) ? u : 0) + " 200"); arcs[j].style.stroke = q; cells[j].i.style.background = q; put(cells[j].u, i(u, "%")); put(cells[j].t, k ? i(t, "°C") : ""); cells[j].t.style.color = k ? colour(t, k) : "" })
        put(w1.v, i(f.now)); put(w2.v, i(c.temp, "°C")); if (real) line(w1.s, "fps", 12); else w1.s.setAttribute("points", "0,8 10,7 20,8 30,3 40,9 50,7 60,8 78,7"); line(w2.s, "ct", 12)
    }
    return {stage, set, fill}
}
const darkCol = k => ({intel: "#2A9DF4", nvidia: "#76B900", amd: "#FF5C62"})[root.dataset[k]] || (k === "cpu" ? "#5FB0FF" : "#7EE36A")      // the colours of the overlay itself (native/core/looks.h)
function summary() {                            // the last finished session
    const s = last, late = ended && Date.now() - ended < 60000 && !(s && s.end * 1000 > ended - 15000), only = t => ({e: [card(note(t))], up() {}})
    if (lastState === "wait" || late || !lastState) return only(T("working")); if (lastState === "failed") return only(T("failed")); if (!s || !s.game) return only(T("noLast"))
    const p = s.chart || [], cell = (l, v, c) => $("div", {}, l, $("b", {className: c || ""}, v)), vs = s.vs, L = fa ? "fa" : "en", C = p.length > 2 ? chart("h140", {data: {t: p.map(q => q[0]), v: {fps: p.map(q => q[1])}}, whole: [0, s.secs], keys: ["fps"], cols: fpsCol, fill: true, minSpan: 20, bad: 45, ref: () => s.usual, marks: () => s.marks}) : null
    return {e: [note(T("summary")), $("section", {className: "card sumcard"}, $("div", {className: "row"}, $("h2", {className: "cut"}, un(gameName(s.game))), $("span", {className: "end n sub"}, clock(s.secs))), $("div", {className: "grid"}, cell(T("avgFps"), show(s.avg)), cell(un("1% Low"), show(s.low)), cell(T("vs"), !known(vs) ? "—" : un((vs > 0 ? "+" : "") + vs + "%"), known(vs) && Math.abs(vs) >= 5 ? vs > 0 ? "good" : "bad" : ""), cell(T("top"), show(s.top, "°C"), Rules.level(s.top, s.topKind || "cpu"))), s.record ? $("div", {className: "rec1"}, "🏆 ", T("recSum", s.low, s.best)) : null, C && C.cv, s.marks.length ? $("div", {className: "sub"}, "⚑ ", T("marks"), ": ", un(s.marks.length)) : null),
        s.why && s.why.length ? $("section", {className: "card why"}, $("b", {className: "h"}, T("why")), $("ul", {}, s.why.map(w => $("li", {}, w[L])))) : null, $("button", {className: "btn pri", on: () => picture(s)}, T("save")), note(T("saveS")), now.stopped && now.ctl ? $("button", {className: "btn", on: () => { ended = 0; order("resume") }}, T("again")) : null, earlier(1)], charts: C ? [C] : [], up() {}}
}
function earlier(from) {                        // the sessions before, newest first: enough to see how it went lately
    const s = ((last && last.recent) || []).slice(from), day = e => { const d = new Date(e * 1000), t = new Date(), p = v => String(v).padStart(2, "0"), y = new Date(t - 864e5); return (d.toDateString() === t.toDateString() ? T("today") : d.toDateString() === y.toDateString() ? T("yesterday") : new Intl.DateTimeFormat(fa ? "fa-IR-u-ca-gregory-nu-latn" : "en-GB", {day: "numeric", month: "long"}).format(d)) + " · " + un(d.getHours() + ":" + p(d.getMinutes())) }
    return s.length ? $("section", {className: "card past"}, $("b", {className: "h"}, T("before")), s.map(q => $("div", {className: "ps"}, $("div", {className: "grow"}, $("b", {className: "cut"}, un(gameName(q.game))), $("small", {}, day(q.end) + " · " + clock(q.secs))), $("div", {className: "end"}, $("b", {className: "n"}, un(q.avg + " FPS")), $("small", {className: "n"}, known(q.low) ? un("1% Low " + q.low) : ""))))) : null
}
function picture(s) {                           // the summary as a picture, made on the phone
    const W = 1080, H = 1080, c = $("canvas", {width: W, height: H}), x = c.getContext("2d"), side = fa ? W - 80 : 80, other = W - side, a1 = fa ? "right" : "left", a2 = fa ? "left" : "right", F = (z, b) => `${b || 400} ${z}px system-ui, "Segoe UI", sans-serif`, txt = (t, X, Y, z, b, col, al) => { x.font = F(z, b); x.fillStyle = col; x.textAlign = al || a1; x.fillText(t, X, Y, W - 160) }
    x.direction = fa ? "rtl" : "ltr"; x.fillStyle = css("--bg0"); x.fillRect(0, 0, W, H); const g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, css("--g1") + "33"); g.addColorStop(0.6, css("--g2") + "14"); g.addColorStop(1, css("--g2") + "00"); x.fillStyle = g; x.fillRect(0, 0, W, H); const [t1, t2] = [css("--tx"), css("--tx3")]
    let z = 60; x.font = F(z, 700); while (z > 30 && x.measureText(gameName(s.game)).width > W - 380) x.font = F(z -= 2, 700); txt(un(gameName(s.game)), side, 130, z, 700, t1); txt(clock(s.secs), other, 130, 40, 600, t2, a2)
    const cells = [[T("avgFps"), show(s.avg)], [un("1% Low"), show(s.low)], [T("vs"), known(s.vs) ? un((s.vs > 0 ? "+" : "") + s.vs + "%") : "—"], [T("top"), show(s.top, "°C")]]; cells.forEach(([l, v], i) => { const X = i % 2 ? W / 2 + (fa ? -40 : 40) : side, Y = 260 + 190 * Math.floor(i / 2); txt(l, X, Y, 32, 400, t2); txt(v, X, Y + 86, 82, 700, t1) })
    const p = (s.chart || []).filter(q => known(q[1])); if (p.length > 2) { const top = Math.max(s.usual || 0, ...p.map(q => q[1])) * 1.1, X = t => 80 + t / Math.max(1, s.secs) * (W - 160), Y = v => 960 - v / top * 280; x.lineWidth = 5; x.lineJoin = "round"; x.strokeStyle = css("--fps"); x.beginPath(); p.forEach((q, i) => i ? x.lineTo(X(q[0]), Y(q[1])) : x.moveTo(X(q[0]), Y(q[1]))); x.stroke(); if (s.usual) { x.strokeStyle = t2; x.lineWidth = 2; x.setLineDash([12, 12]); x.beginPath(); x.moveTo(80, Y(s.usual)); x.lineTo(W - 80, Y(s.usual)); x.stroke(); x.setLineDash([]) } for (const m of s.marks) { x.fillStyle = css("--warm"); x.beginPath(); x.moveTo(X(m) - 13, 640); x.lineTo(X(m) + 13, 640); x.lineTo(X(m), 662); x.fill() } }
    x.direction = "ltr"; txt("Lmonitor", side, 1030, 32, 700, t2)
    if (window.Shell) { Shell.save(c.toDataURL("image/png")); return }      // (toBlob waits until the page has nothing else to do: 10 s on a slow phone)
    c.toBlob(b => { const u = URL.createObjectURL(b), name = "Lmonitor.png", over = $("div", {className: "shot"}, $("img", {src: u, alt: T("summary")}), $("a", {href: u, download: name, className: "btn pri", style: "text-decoration:none"}, T("save")), $("div", {className: "note"}, T("saveHold")), $("button", {className: "btn", on: () => { over.remove(); URL.revokeObjectURL(u) }}, T("close"))); app.append(over) }, "image/png")
}
function pick(p) { if (p && !partInfo(p)) p = null; sheetPart = p; Tops.of(p); if (pcMap) pcMap.select(p); showPart(); if (view) view.up(); poke() }
// What the chosen part says, in the place of the list right under the map: nothing lies over anything, and the next part is one tap away.
function showPart() {
    const m = V.map; if (!m || !m.about) return; const {about, list} = m, was = about.hidden, p = sheetPart; about.hidden = !p; list.hidden = !!p; if (p) fillPart(true)
    const come = (e, y, wait) => e.animate([{opacity: 0, transform: `translateY(${y}px)`}, {opacity: 1, transform: "none"}], {duration: 300, delay: wait || 0, easing: EASE, fill: "backwards"}); if (calm) return
    if (!p && !was) come(list, -8); else if (p) [...about.children].forEach((e, i) => { if (was || i < about.children.length - 1) come(e, 12, 40 * i) })
}
// The programs that use the most of the chosen part: asked for only while it is open, every two seconds (native/core/top.h). It stands under the
// other parts, so that nothing above moves when it comes.
const APPS = {"dwm.exe": "pDesk", "explorer.exe": "pExp", "svchost.exe": "pSvc", "wmiprvse.exe": "pSvc", "system": "pSys", "csrss.exe": "pSys", "msmpeng.exe": "pDef", "searchindexer.exe": "pSearch", "searchhost.exe": "pSearch"}
const NAMES = {"msedge.exe": "Edge", "msedgewebview2.exe": "Edge WebView", "firefox.exe": "Firefox", "steamwebhelper.exe": "Steam", "code.exe": "VS Code", "ms-teams.exe": "Teams", "lmonitorcore.exe": "Lmonitor", "obs64.exe": "OBS", "vlc.exe": "VLC", "taskmgr.exe": "Task Manager"}
const appName = s => { const k = s.toLowerCase(), n = NAMES[k] || (last && last.names && last.names[k]); if (APPS[k]) return T(APPS[k]); if (n) return un(n); const b = s.replace(/\.exe$/i, ""); return un(b === b.toLowerCase() ? b.charAt(0).toUpperCase() + b.slice(1) : b) }
const Tops = {
    part: null, kind: "gpu", e: null, a: null, timer: 0, run: 0,
    key() { return this.part === "gpu" ? this.kind : this.part },
    of(p) { p = p === "cpu" || p === "gpu" || p === "ram" ? p : null; if (p === this.part) return; this.part = p; this.a = null; this.go() },
    go() { clearTimeout(this.timer); const run = ++this.run; if (this.part) this.ask(run) },
    async ask(run) {
        let next = 2000; if (!document.hidden && tab === "map" && !glance) { try { const a = await Link.ask("top", {p: this.key()}); if (run !== this.run) return; if (!a.wait || !this.a) this.a = a; if (a.wait) next = 500; else if (a.off || a.none) next = 5000; this.fill() } catch (_) {} } else this.a = null
        if (run === this.run) this.timer = setTimeout(() => this.ask(run), next)
    },
    box() {
        if (!this.part) return null; const gpu = this.part === "gpu", s = gpu ? seg([["gpu", T("byLoad")], ["vram", T("vram")]], this.kind, k => { this.kind = k; this.a = null; this.fill(); this.go() }) : null
        this.rows = $("div", {className: "tops"}); this.head = $("h3", {}); this.e = $("div", {className: "topbox"}, $("div", {className: "row"}, this.head, s), this.rows); this.fill(); return this.e
    },
    fill() {
        if (!this.e || !this.part) return; const a = this.a, k = this.key(), off = !!a && !!a.off, pc = k === "cpu" || k === "gpu"; this.e.classList.toggle("off", off); put(this.head, T(k === "ram" ? "topRam" : k === "cpu" ? "topCpu" : "topGpu"))
        const t = !a || a.wait ? "topWait" : off ? "topOff" : a.hush ? "topHush" : a.none ? "topNone" : !(a.top || []).length ? "topLow" : null
        if (t) { if (this.say !== t + fa || !this.rows.firstChild) { this.say = t + fa; this.rows.replaceChildren($("div", {className: "sub"}, T(t))) } return }
        const same = this.say === "rows" + k + fa + a.top.length && this.rows.firstChild; if (!same) { this.say = "rows" + k + fa + a.top.length; this.rows.replaceChildren(...a.top.map(() => $("div", {className: "tp"}, $("span", {className: "cut"}), $("b", {className: "n"}), $("div", {className: "track"}, $("i")))), ...(k === "gpu" || k === "vram" ? [$("div", {className: "sub"}, T("topGuess"))] : [])) }
        const most = pc ? 100 : a.top[0][1]; a.top.forEach(([n, v], i) => { const [b, w, r] = this.rows.children[i].children; put(b, appName(n)); put(w, un(pc ? (v < 10 ? v.toFixed(1) : Math.round(v)) + "%" : v >= 1000 ? (v / 1024).toFixed(1) + " GB" : Math.round(v) + " MB")); r.firstChild.style.transform = `scaleX(${clamp(v / most, 0, 1)})` })
    },
}
const LOAD = {cpu: () => now.cpu.use, gpu: () => now.gpu.use, ram: () => share(now.ram), battery: () => now.battery && now.battery.pct}, CURVE = {cpu: "ct", gpu: "gt"}
function fillPart(fresh) {
    const m = V.map, i = sheetPart && partInfo(sheetPart); if (!m || !m.about || !i) return; const s = m.about, sig = sheetPart + fa + i.more.length
    if (fresh || s.sig !== sig) {
        s.sig = sig; const v = $("b", {className: "v n"}), sub = $("div", {className: "sub cut"}), bar = $("i"), line = CURVE[sheetPart] ? pic('<polyline points=""/>', "0 0 100 30", "curve") : null, cells = i.more.filter(([l]) => !(LOAD[sheetPart] && l === T("use"))).map(([l]) => $("div", {}, $("span", {}, l), $("b", {className: "n"}))), rail = $("div", {className: "rail"}, m.order.map(q => $("button", {className: q === sheetPart ? "on" : "", on: () => { if (q !== sheetPart) pick(q) }}, partInfo(q).name)))
        if (line) line.setAttribute("preserveAspectRatio", "none")
        s.replaceChildren(...[$("div", {className: "row"}, $("button", {className: "x", "aria-label": T("allParts"), on: () => pick(null)}, pic('<path d="M15 5l-7 7 7 7"/>', "0 0 24 24")), $("div", {className: "grow"}, $("h2", {}, i.name), sub), v), LOAD[sheetPart] ? $("div", {className: "load"}, sheetPart === "cpu" || sheetPart === "gpu" ? $("span", {}, T("use")) : null, $("div", {className: "track"}, bar), sheetPart === "cpu" || sheetPart === "gpu" ? $("b", {className: "n"}) : null) : null, line ? $("div", {className: "trail"}, line, $("small", {}, T("tempMin"))) : null, cells.length ? $("div", {className: "tiles" + (cells.length === 4 ? " two" : "")}, cells) : null, i.note ? $("div", {className: "sub"}, i.note) : null, rail, Tops.box()].filter(Boolean))
        s.parts = {v, sub, cells, bar, line, pct: s.querySelector(".load b")}; const on = rail.querySelector(".on"); if (on) rail.scrollLeft = on.offsetLeft - rail.offsetLeft - (rail.clientWidth - on.offsetWidth) / 2
    }
    const q = s.parts; put(q.v, i.value); if (i.tone) { tone(q.v, ...i.tone); q.v.classList.add("v", "n") } put(q.sub, i.sub)
    const rest = i.more.filter(([l]) => !(LOAD[sheetPart] && l === T("use"))); rest.forEach((m, k) => { put(q.cells[k].firstChild, m[0]); put(q.cells[k].lastChild, m[1]) })
    if (LOAD[sheetPart]) { const u = LOAD[sheetPart](); q.bar.style.transform = `scaleX(${known(u) ? clamp(u, 0, 100) / 100 : 0})`; if (q.pct) put(q.pct, show(u, "%")) }
    if (q.line) { const w = Store.recent(CURVE[sheetPart], 60), a = Math.min(...w), b = Math.max(a + 8, ...w); q.line.parentNode.hidden = w.length < 5; if (w.length > 4) q.line.firstChild.setAttribute("points", w.map((y, n) => `${(n / (w.length - 1) * 100).toFixed(1)},${(27 - (y - a) / (b - a) * 24).toFixed(1)}`).join(" ")) }
}

// ---- the second screen
function openGlance(byHand) {
    if (glance || !now) return; const f = $("b", {className: "gb n"}), l = N(), c = heated(N(), "cpu", true), g = heated(N(), "gpu", true), dot = $("i", {className: "dot"}, $("u")), name = $("span", {className: "cut"}), time = $("span", {className: "n"}), tip = $("div", {className: "tip"}), hour = $("div", {className: "hour n"}), one = (k, b) => $("div", {}, b, $("small", {}, T(k)))
    const e = $("div", {className: "glance"}, $("div", {className: "gf"}, f, $("div", {dir: "ltr"}, "FPS · 1% Low ", l)), hour, $("div", {className: "gl"}, one("cpu", c), one("gpu", g)), $("div", {className: "info"}, dot, name, time), tip, $("button", {className: "gx", on: closeGlance}, T("close")))
    f.dataset.s = "fps"; l.dataset.s = "low"; c.dataset.s = "ct"; g.dataset.s = "gt"
    glance = {e, tip, byHand, up() { const n = now, r = n.rec, d = new Date(); hour.hidden = !Opt.clock; put(hour, d.getHours() + ":" + String(d.getMinutes()).padStart(2, "0")); num(f, n.fps.now); num(l, n.fps.low); num(c, n.cpu.temp, deg); num(g, n.gpu.temp, deg); dot.hidden = !r; dot.className = "dot" + (r && !r.paused ? " rec" : ""); put(name, n.game ? un(gameName(n.game)) : T("nogame")); put(time, r ? clock(r.secs) : "") }, beat(dt, t) { breathe(dot, t) }}
    app.append(e); glance.up(); if (!calm) e.animate([{opacity: 0, transform: "scale(1.04)"}, {}], {duration: 380, easing: EASE}); Awake.say(); if (byHand || window.Shell) Awake.on(); poke()
}
function closeGlance() { if (!glance) return; const e = glance.e; glance = null; glanceNo = true; Awake.off(); if (calm) e.remove(); else { e.style.pointerEvents = "none"; e.animate([{}, {opacity: 0, transform: "scale(1.04)"}], {duration: 220}).onfinish = () => e.remove() } if (view) view.up(); poke() }
const wide = matchMedia("(orientation: landscape) and (max-height: 560px)")
function turned() { if (!wide.matches) { glanceNo = false; if (glance && !glance.byHand) { closeGlance(); glanceNo = false } } else if (tab === "home" && now && !glanceNo && !bad) openGlance(false); if (view && now) view.up() }
wide.addEventListener("change", turned)

// ---- the frame around them: it is built once and stays, and so do the five pages in it. A page is only built again when what it is about changes (sig)
const P = {}, V = {}; let bar = null
const mapWord = () => mapState === "failed" || mapState === "later" ? mapState : mapState === "none" || mapData ? "noMapS" : "noMap"
const sig = k => [fa, k === "map" ? mapNo + mapWord() : k === "sess" ? now && now.rec ? "live" + now.ctl + now.game + (last ? last.end : "") : [lastState, last ? last.end : "", now && now.stopped, !!ended && Date.now() - ended < 60000].join() : k === "ovl" ? now && now.ctl : ""].join("|")
function page(k) {                              // the page k, new if it has to be
    const s = sig(k); if (V[k] && V[k].sig === s) return V[k]; const p = P[k], at = p.scrollTop; drop(k); const v = V[k] = PAGES[k](); v.sig = s; v.page = p; p.replaceChildren($("div", {className: "top"}, $("h2", {className: "lt"}, T(k)), v.head), $("div", {className: "in"}, v.e)); p.scrollTop = at; return v
}
function drop(k) { const v = V[k]; if (!v) return; if (v.map) v.map.end(); for (const c of v.charts || []) c.end(); delete V[k] }
function frame() {                              // everything new: the first time, and when the language changes
    for (const k in V) drop(k); const scroll = Object.fromEntries(Object.keys(P).map(k => [k, P[k].scrollTop])); for (const e of app.querySelectorAll(".amb,.hdr,.banner,.page,.tabs,.full")) e.remove(); app.classList.toggle("map-on", tab === "map"); app.classList.toggle("sk", !now)
    const lights = [0, 1, 2].map(() => $("i")), title = $("span", {className: "htl"}), pc = $("span"), ms = $("b"), conn = $(window.Shell ? "button" : "div", {className: "conn"}, $("i"), pc, ms), gear = $("button", {className: "gear", "aria-label": T("settings"), on: () => { if (now) { tick_(6); More.open() } }}, pic('<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>', "0 0 24 24")), hdr = $("header", {className: "hdr"}, $("img", {src: "/icon.png", alt: ""}), title, conn, gear), banner = $("div", {className: "banner", role: "status"}, $("i", {className: "wait"}), T("again1"))
    const act = $("i", {className: "act"}), tabs = $("nav", {className: "tabs"}, act, Object.keys(ICONS).map(k => $("button", {on: () => go(k)}, SVG(ICONS[k]), T(k)))); if (window.Shell) conn.onclick = () => Shell.list(); bar = {lights, title, pc, ms, conn, hdr, banner, act, tabs}
    for (const k in ICONS) { const p = P[k] = $("section", {className: "page", hidden: k !== tab}); p.dataset.p = k; p.addEventListener("scroll", () => { if (k === tab) under() }, {passive: true}) } app.prepend($("div", {className: "amb"}, lights), hdr, banner, ...Object.values(P), tabs); choose(); view = page(tab); pcMap = view.map || null; for (const k in scroll) P[k].scrollTop = scroll[k]; under()
    if (now) { view.up(); if (pcMap) pcMap.set(now, theme(), calm) } if (glance) { const h = glance.byHand; glance.e.remove(); glance = null; openGlance(h) } More.again(); poke()
}
function choose() { bar.act.style.setProperty("--i", Object.keys(ICONS).indexOf(tab)); [...bar.tabs.children].slice(1).forEach((b, i) => { const on = Object.keys(ICONS)[i] === tab; b.classList.toggle("on", on); b.setAttribute("aria-current", on ? "page" : "false") }); put(bar.title, T(tab)) }
function under() { const p = P[tab], y = Math.max(0, p.scrollTop), k = Math.min(1, y / 40), t = p.querySelector(".lt"); bar.hdr.classList.toggle("sc", y > 24); if (t) { t.style.opacity = 1 - k; t.style.transform = calm ? "" : `scale(${1 - 0.15 * k})` } }      // the big title shrinks into the header
function go(k) {
    if (k === tab) { P[k].scrollTo({top: 0, behavior: calm ? "auto" : "smooth"}); return } if (!now) return; if (sheetPart) pick(null); const keys = Object.keys(ICONS), way = (keys.indexOf(k) > keys.indexOf(tab) ? 1 : -1) * (fa ? -1 : 1), A = P[tab], B = P[k]; tick_(6); tab = k; app.classList.toggle("map-on", k === "map")
    for (const p of Object.values(P)) { p.getAnimations().forEach(a => a.cancel()); p.classList.remove("out"); if (p !== A && p !== B) p.hidden = true } B.hidden = false; view = page(k); pcMap = view.map || null; view.up(); if (pcMap) pcMap.set(now, theme(), calm); choose(); under()
    if (calm) A.hidden = true; else { A.classList.add("out"); B.animate([{transform: `translateX(${way * 36}px) scale(.985)`, opacity: 0}, {}], {duration: 380, easing: EASE}); A.animate([{}, {transform: `translateX(${-way * 36}px) scale(.985)`, opacity: 0}], {duration: 220, easing: "ease-in", fill: "forwards"}).onfinish = a => { A.hidden = true; A.classList.remove("out"); a.target.cancel() } }
    if (k === "sess") want("last"); poke()
}
const lostHelp = () => $("section", {className: "card list help"}, [["🖥️", "ask1", "ask1S"], ["📶", "ask2", "ask2S"], ["🔒", "ask3", "ask3S"]].map(([e, t, m]) => $("div", {className: "li"}, $("span", {className: "em"}, e), $("div", {className: "grow"}, $("b", {}, T(t)), $("small", {}, T(m))))))      // what is in the way most often
function full(title, text, note_, spin, ...more) { if (full.is === title + text && app.querySelector(".full")) return; full.is = title + text; if (glance) closeGlance(); for (const k in V) drop(k); view = pcMap = bar = null; const v = Awake.v; app.className = ""; app.replaceChildren($("div", {className: "full"}, $("img", {src: "/icon.png", alt: ""}), $("h1", {}, title), text ? $("p", {}, text) : null, note_ ? $("p", {className: "note"}, note_) : null, spin ? $("div", {className: "wait"}) : null, ...more)); if (v) app.append(v) }
async function order(c, more) { try { const a = await Link.ask(c, more); if (a.no) { toast(T("viewOnly")); return false } setTimeout(() => tick(true), 250); return !!a.ok } catch (_) { return false } }
const again = {}                                // when to ask once more for what the PC could not make
async function want(c) {                        // the map and the last session: files the PC may have to make first
    if (want[c]) return; want[c] = true; try { for (let i = 0; i < 40; ++i) { const a = await Link.ask(c); if (a.wait) { if (c === "map") mapState = "wait"; else lastState = "wait"; await new Promise(r => setTimeout(r, 1500)); continue } if (c === "map") { mapData = a.file || null; ++mapNo; mapState = a.file ? "file" : a.failed ? "failed" : a.later ? "later" : "none"; dress() } else { last = a.file || null; lastState = a.file ? "file" : a.failed ? "failed" : "none"; record(last) } again[c] = a.failed || a.later ? Date.now() + 60000 : 0; fresher(); break } } catch (_) {} want[c] = false
}
function fresher() { if (!view || !now) return; const was = view; view = page(tab); pcMap = view.map || null; view.up(); if (pcMap) { if (was !== view && sheetPart) pcMap.select(sheetPart); pcMap.set(now, theme(), calm) } if (glance) glance.up(); under(); if (calm || (!raf && !idle)) poke() }

// ---- the readings: once a second, asked for just after new ones are there, so that none comes late, twice or never. With them comes what this phone has missed
const EVERY = 1; let timer = 0, busy = false, dead = false, wait = EVERY, took = null
async function tick(soon) {
    if (busy || dead || document.hidden) return; busy = true; clearTimeout(timer)
    try {
        const t0 = performance.now(), a = await Link.ask("now", {h: Store.seq}), ms = performance.now() - t0; took = took === null || ms < took ? ms : took + (ms - took) * 0.2; if (dead) { busy = false; return } if (a.hist) Store.take(a.hn, a.hist)
        if (a.now && window.Shell && Shell.other(a.now)) { busy = false; dead = true; return }      // the app and the PC must be the same version
        if (a.now) {
            const was = now, back = bad; bad = 0; now = a.now; const ab = now.t + a.age - performance.now() / 1000; ahead = ahead === null || Math.abs(ab - ahead) > 1 ? ab : ahead + (ab - ahead) * 0.1; wait = a.age < EVERY ? EVERY - a.age + 0.03 : 0.15
            if (was && was.rec && !now.rec) { ended = Date.now(); setTimeout(() => want("last"), 2500) } fresh = !was; const other = dress(); Mood.look(); if (!was || other || !view) { full.is = ""; if (!view) app.replaceChildren(...(Awake.v ? [Awake.v] : [])); frame(); if (!was) { enter(); turned() } } else fresher(); fresh = false; if (back) offline(false)
            put(bar.pc, now.pc || "PC"); put(bar.ms, "· " + Math.max(1, Math.round(took)) + " ms"); Watch.look(); News.look(); Peek.up(); if (!mapData && mapState !== "none" && !(Date.now() < again.map)) want("map"); if (!lastState || (lastState === "failed" && Date.now() > again.last)) want("last")
        }
    } catch (e) {
        if (dead) { busy = false; return }      // another screen is there since
        if (e.message === "no") { dead = true; if (window.Shell) return Shell.removed(); store.drop("k"); try { history.replaceState(null, "", "/") } catch (_) {} full(T("removed"), T("removedS")) } else if (++bad >= 2) { Link.sid = null; if (now && bad > 14 && !glance) now = null; if (now) { offline(true); if (window.Shell && bad > 5) Shell.seek() } else if (window.Shell) Shell.lost(); else full(T("lost"), T("lostS"), T("lostN"), true, lostHelp()) } else if (bar) bar.conn.classList.add("off")
    }
    busy = false; if (!bad && bar) bar.conn.classList.remove("off"); if (!dead) timer = setTimeout(tick, bad ? bad < 2 ? 600 : 2000 : wait * 1000)
}
function offline(yes) { if (!bar) return; bar.conn.classList.toggle("off", yes); bar.banner.classList.toggle("show", yes); app.classList.toggle("offline", yes); if (yes) put(bar.ms, "") }
function enter() { if (calm) return; [...P[tab].lastChild.children].forEach((e, i) => e.animate([{opacity: 0, transform: "translateY(16px) scale(.985)"}, {}], {duration: 650, delay: i * 75, easing: EASE, fill: "backwards"})) }      // the first readings are there: the cards come in one after the other, this once

// ---- one loop for everything that moves: 60 pictures a second at most while somebody touches the page or it moves, 30 while it is only looked at, none while it is hidden or animations are off
let raf = 0, idle = 0, beat = 0, touched = 0, drift = 0
function poke() { touched = performance.now(); if (calm) { draw(0, touched); return } if (idle) { clearTimeout(idle); idle = 0 } if (!raf && !document.hidden) raf = requestAnimationFrame(loop) }
for (const w of ["pointerdown", "pointermove", "wheel", "scroll"]) addEventListener(w, () => { if (!calm) poke() }, {passive: true, capture: true})
function loop(t) {
    raf = 0; if (document.hidden || dead) return; const busy_ = t - touched < 2500 || (pcMap && pcMap.way), least = busy_ ? 15 : 31; if (t - beat >= least) { const dt = Math.min(0.1, (t - beat) / 1000); beat = t; draw(dt, t) }
    if (calm && !(pcMap && pcMap.way)) return; if (busy_) raf = requestAnimationFrame(loop); else idle = setTimeout(() => { idle = 0; raf = requestAnimationFrame(loop) }, 20)
}
function draw(dt, t) {
    glide(t); if (!now || !view || document.hidden) return; if (Peek.c) Peek.c.draw(head(), t, calm); if (More.e) return; if (glance) { if (glance.beat && !calm) glance.beat(dt, t); return } const h = head(); for (const c of view.charts || []) c.draw(h, t, calm)
    if (!calm) { if (view.beat) view.beat(dt, t); if (t - drift > 64 && bar) { drift = t; const [a, w, b] = bar.lights, s = Math.sin(t / 5700), c = Math.cos(t / 7000); a.style.transform = w.style.transform = `translate3d(${(-14 + 14 * s).toFixed(2)}%,${(12 + 12 * c).toFixed(2)}%,0)`; b.style.transform = `translate3d(${(16 - 16 * c).toFixed(2)}%,${(-10 - 10 * s).toFixed(2)}%,0)` } }
    if (pcMap && (!calm || pcMap.way)) { const b = pcMap.host.getBoundingClientRect(); if (b.bottom > 0 && b.top < innerHeight) pcMap.beat(dt) }
}
document.addEventListener("visibilitychange", () => { if (document.hidden) { clearTimeout(timer); clearTimeout(idle); cancelAnimationFrame(raf); idle = raf = 0; return } beat = performance.now(); poke(); if (Awake.want && !Awake.v) { Awake.want = false; if (glance) Awake.on() } else if (Awake.v) Awake.v.play().catch(() => {}); if (!dead && Link.key) tick(true) })
addEventListener("resize", () => { if (view && now) { view.up(); under() } poke() })
addEventListener("hashchange", () => { if (/^#p=/.test(location.hash)) location.reload() })
async function begin() {
    if (location.pathname === "/app" || (DEVICE === "android" && /^#p=/.test(location.hash))) return installPage()      // the big code works only inside the app; it stays unused
    dress(); const h = location.hash, p = /^#p=([0-9a-f]{64})$/.exec(h), k = /^#k=([0-9a-f]{80})$/.exec(h)
    if (p) { full(T("pairing"), "", "", true); try { history.replaceState(null, "", "/") } catch (_) {} try { await Link.pair(p[1]) } catch (e) { if (e.message === "full") return full(T("full"), T("fullS")); if (!Link.take(store.get("k", ""))) return e.message === "old" || e.message === "no" ? full(T("old"), T("oldS")) : full(T("lost"), T("lostS")) } }
    else if (!Link.take(k ? k[1] : store.get("k", ""))) return full(T("scan"), T("scanS"))
    app.replaceChildren(); frame(); tick()
}
