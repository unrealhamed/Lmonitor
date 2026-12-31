// The small things beside the five pages: the settings of this phone, the night mode, the last minute of a number under the finger, a new record, and how the page gets
// onto a phone (the app for Android, the Home Screen of an iPhone). Inside the app (android/, window.Shell) the same page does what a browser may not.
"use strict"
const Opt = Object.assign({night: false, sync: true, light: false, accent: "blue", clock: true, record: true}, store.get("opt", {}))
const setOpt = (k, v) => { Opt[k] = v; store.set("opt", Opt); if (dress() && now) frame(); if (window.Shell) { Shell.look(Opt); Shell.alerts() } poke() }
const DEVICE = (() => { const u = navigator.userAgent; return /Android/.test(u) ? "android" : /iPhone|iPad|iPod/.test(u) || (/Macintosh/.test(u) && navigator.maxTouchPoints > 1) ? "ios" : "other" })()
const LOGO = '<path d="M6 5V18.5H9.2L11.4 13L13.8 18.5L15.6 15.5H19.5"/>', logo = size => { const e = $("span", {className: "logo"}, pic(LOGO, "0 0 24 24")); e.style.width = e.style.height = size + "px"; return e }

// ---- what the PC itself notices (native/core/guard.h): a finished download, a cooled PC, the battery, a long game. Asked for only when its count has moved on
const NEWS = Object.assign({down: true, cool: true, batt: true, brk: false}, store.get("news", {}))
const newsMask = () => (NEWS.down ? 8 : 0) | (NEWS.cool ? 16 : 0) | (NEWS.batt ? 32 : 0) | (NEWS.brk ? 64 : 0), LmMask = () => (alerts.heat ? 1 : 0) | (alerts.drop ? 2 : 0) | (alerts.unplug ? 4 : 0) | newsMask() | (Opt.record ? 128 : 0)
const News = {
    es: null,
    look() { const e = now.es, from = this.es, m = newsMask(); if (!known(e)) return; this.es = e; if (from !== null && e > from && m) Link.ask("watch", {m, e: from, q: 1}).then(a => { for (const v of a.ev) this.tell(v) }, () => {}) },
    tell({k, a, b}) { const gb = known(a) ? a >= 10 ? Math.round(a) : a.toFixed(1) : ""; if (k === "down") alarm("⬇️ " + T("downT"), T("downE", gb + " GB")); if (k === "cool") alarm("❄️ " + T("coolT"), T("coolE", Math.round(b), Math.round(a))); if (k === "batt") alarm("🔋 " + T("battE", Math.round(a) + "%"), T("battE2")); if (k === "brk") alarm("☕ " + T("brkE", Math.round(a)), T("brkE2")) },
}

// ---- a row with a picture, and the page of the settings
function small(emoji, title, sub, on, go_) { const e = toggle(title, sub, on, (v, q) => { setOn(q, v); go_(v, q) }); e.prepend($("span", {className: "em"}, emoji)); return e }
const More = {
    e: null,
    open() {
        if (this.e) return; const body = $("div", {className: "obody"}), e = this.e = $("div", {className: "over", role: "dialog", "aria-label": T("settings")}, $("div", {className: "ohd"}, $("button", {className: "back", "aria-label": T("back"), on: () => this.close()}, pic('<path d="M15 5l-7 7 7 7"/>', "0 0 24 24")), $("b", {}, T("settings"))), body)
        this.fill(body); app.append(e); if (!calm) e.animate([{opacity: 0, transform: `translateX(${fa ? -36 : 36}px)`}, {}], {duration: 320, easing: EASE})
    },
    fill(b) {
        const app_ = window.Shell ? Shell.settings(small, () => this.fill(b)) : {last: []}, news = (e, k, t, s) => small(e, T(t), T(s), NEWS[k], v => { NEWS[k] = v; store.set("news", NEWS); if (window.Shell) Shell.alerts() }), at = b.scrollTop, group = (t, ...k) => [$("div", {className: "gl"}, t), $("section", {className: "card list"}, ...k)], again = () => this.fill(b), L = Rules.limits
        const al = (e, k, s) => small(e, T(k), s, alerts[k], v => { alerts[k] = v; store.set("alerts", alerts); if (window.Shell) Shell.alerts() }), laptop = now && now.battery      // a PC without a battery has nothing to say about one
        const own = Opt.sync ? [] : [$("div", {className: "li col"}, seg([["d", T("darkM")], ["l", T("lightM")]], Opt.light ? "l" : "d", k => setOpt("light", k === "l")), $("div", {className: "accs"}, Object.keys(ACC).map(k => { const c = $("button", {"aria-label": k, "aria-pressed": String(Opt.accent === k), on: () => { setOpt("accent", k); again() }}); c.style.background = ACC[k][light ? 1 : 0]; return c })))]
        b.replaceChildren(...[...group(T("alerts"), app_.first, al("🌡️", "heat", T("heatS", L.cpu[0], L.gpu[0])), al("📉", "drop", T("dropS")), laptop && al("🔌", "unplug", T("unplugS"))), ...group(T("newsT"), news("⬇️", "down", "downT", "downS"), news("❄️", "cool", "coolT", "coolS"), laptop && news("🔋", "batt", "battT", "battS"), ...app_.last, news("☕", "brk", "brkT", "brkS")), $("button", {className: "btn", on: () => alarm(T("aTry"), T("aTryS"))}, T("tryIt")), window.Shell || navigator.vibrate ? null : note(T("noVib")), note(T(window.Shell ? "alsoClosed" : "onlyOpen")), ...group(T("smallT"), small("🌙", T("night"), T("nightS"), Opt.night, v => setOpt("night", v)), small("🎨", T("syncT"), T("syncS"), Opt.sync, v => { setOpt("sync", v); again() }), ...own, small("🕐", T("clockT"), T("clockS"), Opt.clock, v => setOpt("clock", v)), small("🏆", T("recT"), T("recS"), Opt.record, v => { setOpt("record", v); if (v) toast("🏆 " + T("recNew", "Roblox"), T("recNewS", 54)) })), note(T("holdS")), ...(window.Shell ? Shell.about() : [])].filter(Boolean)); b.scrollTop = at
    },
    again() { if (this.e) { const b = this.e.querySelector(".obody"), at = b.scrollTop; this.e.remove(); this.e = null; const c = calm; calm = true; this.open(); calm = c; this.e.querySelector(".obody").scrollTop = at } },
    close() { const e = this.e; if (!e) return false; this.e = null; if (calm) e.remove(); else e.animate([{}, {opacity: 0, transform: `translateX(${fa ? -36 : 36}px)`}], {duration: 200, easing: "ease-in"}).onfinish = () => e.remove(); return true },
}

// ---- a finger that rests on a number: its last minute
const SERIES = {fps: ["FPS", "", "--fps", 20, 0], low: ["1% Low", "", "--fps", 20, 0], ms: ["Frame time", " ms", "--fps", 6, 1], ct: ["cpu", "°", "--cpu", 12, 0], gt: ["gpu", "°", "--gpu", 12, 0], gh: ["Hotspot", "°", "--gpu", 12, 0], cu: ["cpu", "%", "--cpu", 30, 0], gu: ["gpu", "%", "--gpu", 30, 0], cp: ["cpu", " W", "--cpu", 20, 0], gp: ["gpu", " W", "--gpu", 20, 0], fan: ["fans", " rpm", "--acc", 600, 0]}
const Peek = {
    e: null, c: null, wait: 0, at: null,
    open(k) {
        this.close(); const s = SERIES[k], name = WORDS[s[0]] ? T(s[0]) : un(s[0]), v = $("b", {className: "n"}), cv = $("canvas", {className: "ch h140"}); this.k = k; this.v = v; this.c = new Chart(cv, {keys: [k], cols: () => [css(s[2])], win: () => 60, fill: true, minSpan: s[3], touched: poke, now: () => T("nowW")})
        this.e = $("div", {className: "peek"}, $("section", {className: "card"}, $("div", {className: "chhd"}, $("b", {}, name), $("span", {className: "lbl"}, T("lastMin")), $("span", {className: "end"}, v)), cv)); this.e.onclick = e => { if (e.target === this.e) this.close() }
        app.append(this.e); if (!calm) this.e.firstChild.animate([{opacity: 0, transform: "scale(.94)"}, {}], {duration: 260, easing: EASE}); tick_(12); this.up(); poke()
    },
    up() { if (!this.e) return; const y = Store.last(this.k), s = SERIES[this.k]; put(this.v, known(y) ? y.toFixed(s[4]) + s[1] : "—") },
    close() { if (!this.e) return false; this.c.end(); this.e.remove(); this.e = this.c = null; return true },
}
addEventListener("pointerdown", e => { clearTimeout(Peek.wait); const n = now && !Peek.e && e.target.closest && e.target.closest("[data-s]"); if (!n) return; Peek.at = [e.clientX, e.clientY]; Peek.wait = setTimeout(() => { Peek.held = true; Peek.open(n.dataset.s) }, 480) }, {passive: true})
addEventListener("pointermove", e => { if (Peek.at && Math.hypot(e.clientX - Peek.at[0], e.clientY - Peek.at[1]) > 9) clearTimeout(Peek.wait) }, {passive: true})
for (const w of ["pointerup", "pointercancel"]) addEventListener(w, () => clearTimeout(Peek.wait), {passive: true})
addEventListener("click", e => { if (Peek.held) { Peek.held = false; e.stopPropagation(); e.preventDefault() } }, true)      // the finger that opened it opens nothing else when it is lifted
addEventListener("contextmenu", e => { if (e.target.closest && !e.target.closest(".shot")) e.preventDefault() })

// ---- the smoothest session of a game so far (lmonitor/jobs.py: the best 1% Low of at least three earlier ones)
function record(s) {
    if (!s || !s.record || !Opt.record || store.get("rec", 0) === s.end || Date.now() / 1000 - s.end > 43200) return; store.set("rec", s.end); toast("🏆 " + T("recNew", gameName(s.game)), T("recNewS", s.low)); tick_([20, 40, 20, 40, 60]); if (!calm) confetti()
}
function confetti() {
    const cv = $("canvas", {className: "conf"}), w = innerWidth, h = innerHeight, x = cv.getContext("2d"), cols = ["#2DD4A0", "#3AB0FF", "#E8A33D", "#A594F0", "#F0879C"]; cv.width = w; cv.height = h; app.append(cv); const p = Array.from({length: 70}, (_, i) => ({x: w / 2, y: h * 0.16, a: Math.random() * 6.3, u: (Math.random() - 0.5) * w * 1.5, v: -Math.random() * h * 0.5, r: Math.random() * 9 - 4.5, c: cols[i % 5], s: 5 + Math.random() * 5})), t0 = performance.now()
    const step = t => { const k = (t - t0) / 1000; if (k > 2.4 || document.hidden) { cv.remove(); return } x.clearRect(0, 0, w, h); x.globalAlpha = Math.min(1, (2.4 - k) * 1.6); for (const q of p) { x.save(); x.translate(q.x + q.u * k * (1 - 0.22 * k), q.y + q.v * k + h * 0.55 * k * k); x.rotate(q.a + q.r * k); x.fillStyle = q.c; x.fillRect(-q.s / 2, -q.s / 3.4, q.s, q.s / 1.7); x.restore() } requestAnimationFrame(step) }; requestAnimationFrame(step)
}

// ---- how it gets onto a phone (browsers only)
function installPage() {                        // Android: the app comes straight from this PC
    dress(); const b = $("a", {className: "btn pri", href: "/lmonitor.apk", download: "Lmonitor.apk"}, "⬇ " + T("getApp")), row = (e, t, s) => $("div", {className: "li"}, $("span", {className: "em"}, e), $("div", {className: "grow"}, $("b", {}, t), $("small", {}, s))), then = $("div", {className: "note"})
    b.onclick = () => put(then, T("getThen")); app.className = ""; app.replaceChildren($("div", {className: "full inst"}, logo(72), $("h1", {}, T("instT")), $("p", {}, T(DEVICE === "ios" ? "instIos" : "instS")), ...(DEVICE === "ios" ? [] : [b, then, $("section", {className: "card list"}, row("⚠️", T("unkT"), T("unkS")), row("📷", T("nextT"), T("nextS")))])))
    fetch("/app.json").then(r => r.json()).then(a => { if (a.size) put(b, "⬇ " + T("getApp") + " · " + un(Math.max(1, Math.round(a.size / 1e6)) + " MB")); else { b.remove(); put(then, T("noApp")) } }).catch(() => {})
}
function offer(e) {                             // once, on the home page: what makes it handier on this phone
    if (window.Shell || matchMedia("(display-mode: standalone)").matches || navigator.standalone || store.get("added", false)) return
    if (DEVICE === "android") { const c = card($("div", {className: "row"}, logo(34), $("div", {className: "grow"}, $("b", {className: "h"}, T("appT")), $("div", {className: "lbl"}, T("appS"))), $("button", {className: "go", on: installPage}, T("inst")), $("button", {className: "x", "aria-label": T("close"), on: () => { store.set("added", true); c.remove() }}, "✕"))); c.classList.add("getapp"); e.splice(1, 0, c); return }
    if (DEVICE === "ios") { if (!offer.shown) { offer.shown = true; setTimeout(guide, 900) } return }
    const c = card($("b", {className: "h"}, T("add")), $("div", {className: "sub", style: "margin:4px 0 10px"}, T("addS")), $("button", {className: "btn", style: "margin:0", on: () => { store.set("added", true); c.remove() }}, T("ok"))); e.push(c)
}
function guide() {                              // iPhone, the first time: how the page stays at hand
    if (app.querySelector(".ios")) return; const st = (i, t) => $("div", {className: "st"}, $("i", {}, i), t), share = pic('<path d="M12 15V4M8 7.5L12 3.5L16 7.5M7 11H5.5V20.5H18.5V11H17"/>', "0 0 24 24")
    const e = $("div", {className: "ios", role: "dialog"}, $("b", {}, T("iosT")), $("p", {}, T("iosS")), st(share, T("ios1")), st("＋", T("ios2")), st("✓", T("ios3")), $("button", {className: "btn", on: () => { store.set("added", true); e.remove(); a.remove() }}, T("ok"))), a = $("span", {className: "arr"}, "↓"); app.append(e, a); if (!calm) e.animate([{transform: "translateY(100%)"}, {}], {duration: 450, easing: EASE})
}
window.Shell ? Shell.begin() : begin()
