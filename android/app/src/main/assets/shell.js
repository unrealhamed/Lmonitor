// The app for Android around the page of native/core/phone (window.Shell): the first screens, the camera, the list of PCs, the version lock and what only an app may do.
// The page itself has one source and is the same in a browser; this file is only in the app (MainActivity.kt puts it into the page, LmNative is Bridge.kt).
"use strict"
Object.assign(WORDS, {
    in1: ["Your PC on your phone", "کامپیوترت روی گوشی"], in1S: ["FPS, temperatures and the map of your PC, beside you while you play.", "FPS، دماها و نقشه‌ی کامپیوترت، کنار دستت وقتی بازی می‌کنی."], in2: ["It tells you when it matters", "وقتی لازم است خبرت می‌کند"], in2S: ["Too hot, a drop in FPS, a finished download. Also while the app is closed.", "داغ شدن، افت FPS، تمام شدن دانلود. با اپ بسته هم می‌رسد."],
    in3: ["It stays at home", "همه‌چیز در خانه می‌ماند"], in3S: ["The phone talks straight to your PC over the Wi-Fi. Nothing goes to the internet.", "گوشی مستقیم از راه وای‌فای با کامپیوترت حرف می‌زند. هیچ چیز به اینترنت نمی‌رود."], next: ["Next", "بعدی"], start: ["Start", "شروع"], skip: ["Skip", "رد کردن"],
    welS: ["See how your PC is doing while you play, without Alt+Tab.", "حال کامپیوترت را موقع بازی روی گوشی ببین، بدون Alt+Tab."], welQ: ["Connect with a QR code", "با کد QR وصل شو"], welQS: ["The big code in Settings > Phone in Lmonitor on the PC", "کد بزرگ در «تنظیمات > گوشی» در Lmonitor روی کامپیوتر"], welH: ["Only your home Wi-Fi", "فقط وای‌فای خانه"], welHS: ["Nothing goes to the internet", "هیچ داده‌ای به اینترنت نمی‌رود"],
    scanQ: ["Scan QR code", "اسکن کد QR"], scanTip: ["Hold the big code of the “Phone” page of Lmonitor on the PC inside the frame", "کد بزرگ صفحه‌ی «گوشی» در Lmonitor روی کامپیوتر را داخل کادر بگیر"], torch: ["Light", "چراغ قوه"], scanSmall: ["That is the small code, for getting the app. Scan the big one.", "این کد کوچک برای گرفتن اپ است. کد بزرگ را اسکن کن."], scanOther: ["This is not a code of Lmonitor.", "این کد QR مال Lmonitor نیست."],
    camNo: ["Lmonitor needs the camera to read the code. It is used only for that.", "Lmonitor برای خواندن کد به دوربین نیاز دارد. فقط برای همین کار."], camNone: ["No camera could be opened. Close other apps that use it and try again.", "دوربینی باز نشد. اپ‌های دیگری را که از دوربین استفاده می‌کنند ببند و دوباره امتحان کن."], openSet: ["Open the phone's settings", "باز کردن تنظیمات گوشی"],
    away: ["Not on the same Wi-Fi", "روی یک وای‌فای نیستید"], awayS: ["Connect the phone to the PC's Wi-Fi, or the PC to the phone's hotspot. Then try again.", "گوشی را به وای‌فای کامپیوتر وصل کن، یا کامپیوتر را به هات‌اسپات گوشی. بعد دوباره امتحان کن."], vpn: ["The phone's VPN blocks the way to your PC", "VPN گوشی راه رسیدن به کامپیوتر را بسته"], vpnS: ["In the VPN app's settings, put Lmonitor on the list of apps that work without the VPN. The other apps keep the VPN. Or turn the VPN off for a moment. Then try again.", "در تنظیمات اپ VPN، ‏Lmonitor را در فهرست اپ‌هایی بگذار که بدون VPN کار می‌کنند. بقیه‌ی اپ‌ها VPN را نگه می‌دارند. یا VPN را کمی خاموش کن. بعد دوباره امتحان کن."], tryAgain: ["Try again", "دوباره امتحان کن"],
    okT: ["Connected", "وصل شد"], okS: ["to {} on this Wi-Fi", "به {} روی همین وای‌فای"], nameT: ["Name of this PC", "اسم این کامپیوتر"], emoT: ["Choose an emoji", "یک ایموجی انتخاب کن"], goOn: ["Continue", "ادامه"], done: ["Done", "تمام"],
    pcsT: ["PCs", "کامپیوترها"], looking: ["Looking…", "در حال دیدن…"], isOff: ["Off, or on another Wi-Fi", "خاموش یا روی وای‌فای دیگر"], isOn: ["On", "روشن"], playing: ["Playing · {}", "در حال بازی · {}"], addPc: ["Add a PC with a QR code", "افزودن کامپیوتر با کد QR"], myPcs: ["My PCs", "کامپیوترهای من"], edit: ["Change", "ویرایش"], forget: ["Remove from this phone", "حذف از این گوشی"], forgetSure: ["Tap again to remove it", "برای حذف دوباره بزن"], findT: ["Looking for its new address on this Wi-Fi…", "در حال پیدا کردن آدرس تازه‌اش روی همین وای‌فای…"],
    timerT: ["Game timer", "تایمر بازی"], timerS: ["Set a time before you play; the phone vibrates at the end", "قبل از بازی زمان بگذار؛ آخرش گوشی می‌لرزد"], timerLeft: ["{} minutes left", "{} دقیقه مانده"], timerEnd: ["Game time is over", "زمان بازی تمام شد"], m30: ["30 min", "30 دقیقه"], h1: ["1 hour", "1 ساعت"], h2: ["2 hours", "2 ساعت"], h3: ["3 hours", "3 ساعت"],
    notesT: ["Notifications are off", "اعلان‌ها خاموش است"], notesS: ["Without them nothing can reach you while the app is closed. Tap to turn them on.", "بدون آن‌ها با اپ بسته چیزی به تو نمی‌رسد. بزن تا روشن شود."], savedT: ["Saved in the gallery", "در گالری ذخیره شد"], saveNo: ["It could not be saved. Try again.", "ذخیره نشد. دوباره امتحان کن."], aboutV: ["Lmonitor for Android {} · beta", "\u2066Lmonitor\u2069 برای اندروید {} · آزمایشی"],
    upReq: ["Required update", "آپدیت لازم است"], upT: ["Update the app to keep using it", "برای ادامه، اپ را آپدیت کن"], upS: ["Lmonitor on {} was updated. The app on the phone must have the same version.", "Lmonitor روی {} آپدیت شده. اپ گوشی هم باید با آن هم‌نسخه باشد."], upKeep: ["The app connects again after the update. Your settings and PCs stay.", "اپ بعد از آپدیت دوباره وصل می‌شود. تنظیمات و کامپیوترهایت سر جایشان می‌مانند."], upNow: ["Update now", "آپدیت کن"], upGet: ["Getting it from the PC…", "در حال گرفتن از کامپیوتر…"], upSlow: ["This is slow. Go nearer to the router, or get the file in the phone's browser.", "کند پیش می‌رود. به مودم نزدیک‌تر شو، یا فایل را در مرورگر گوشی بگیر."], upWeb: ["Get it in the browser", "گرفتن در مرورگر"],
    upAsk: ["Android asks once. Tap “Update” there.", "اندروید یک بار می‌پرسد. آنجا «Update» یا «به‌روزرسانی» را بزن."], upWhy: ["Android wants this tap from you for every app that does not come from its own store. Lmonitor cannot skip it.", "اندروید این یک تأیید را برای هر اپی که از فروشگاه خودش نیامده از تو می‌خواهد. Lmonitor نمی‌تواند ردش کند."], upReady: ["The new version is ready.", "نسخه‌ی تازه آماده است."], upInstall: ["Install", "نصب"], upAllow: ["Once only: turn on “Allow from this source” for Lmonitor, then come back.", "فقط یک بار: برای Lmonitor گزینه‌ی «اجازه از این منبع» را روشن کن و برگرد."], upAllowB: ["Open that setting", "باز کردن آن تنظیم"],
    upNet: ["The connection broke while the file was coming.", "وسط گرفتن فایل اتصال قطع شد."], upSum: ["The file did not arrive whole. Nothing was installed.", "فایل سالم نرسید. چیزی نصب نشد."], upFile: ["The PC does not have the app's file. Install Lmonitor on the PC again.", "فایل اپ روی کامپیوتر نیست. Lmonitor را روی کامپیوتر دوباره نصب کن."], upInst: ["Android did not install it. Get the file in the browser and open it.", "اندروید نصبش نکرد. فایل را در مرورگر بگیر و باز کن."], upStay: ["Your current version is still there.", "نسخه‌ی فعلی‌ات سر جایش است."],
    oldT: ["Lmonitor on the PC is older", "Lmonitor روی کامپیوتر قدیمی‌تر است"], oldPc: ["The app on this phone is newer than Lmonitor on {}. Update Lmonitor on {}, then connect again.", "اپ گوشی جدیدتر از Lmonitor روی {} است. Lmonitor را روی {} آپدیت کن، بعد دوباره وصل شو."], onPc: ["PC", "کامپیوتر"], onPhone: ["phone", "گوشی"], older: ["older", "قدیمی‌تر"],
})
const Shell = window.Shell = {
    n: 0, waits: new Map(), at: null, screen: "", pcs: [], notesOn: true, armed: "",
    get pc() { return this.pcs.find(p => p.k === this.at) || null },
    called(p) { return p ? p.name || p.pc || "PC" : "PC" },
    keep() { LmNative.keep(JSON.stringify(this.pcs)) },
    ids() { return this.pcs.map(p => p.k.slice(0, 16)) },
    get model() { return (this.info.model || "Android").replace(/[^\w .()-]/g, "").slice(0, 36) || "Android" },

    // ---- the start
    begin() {
        this.info = JSON.parse(LmNative.info()); this.pcs = this.info.pcs; this.timerAt = this.info.timer; this.notesOn = this.info.notes; this.saver = this.info.saver; root.classList.add("shell"); dress(); this.look(Opt); this.alerts(); addEventListener("online", () => poke())
        const k = store.get("at", ""), p = this.pcs.find(q => q.k === k) || this.pcs[0]; if (!p) return store.get("intro", false) ? this.welcome() : this.intro(0); this.enter(p)
    },
    enter(p) { this.unlook(); this.at = p.k; store.set("at", p.k); this.base = `http://${p.ip}:${p.port}`; Link.take(p.k); this.screen = ""; full(T("connecting"), un(this.called(p)), "", true, this.mine()); dead = false; tick() },
    mine() { return $("button", {className: "btn", on: () => this.list()}, T("myPcs")) },
    unlook() { clearInterval(this.seeing); this.seeing = 0 },                  // the list is closed: nobody asks every PC any more
    show(name, cls, ...k) { clearTimeout(timer); this.unlook(); dead = true; busy = false; this.screen = name; for (const q in V) drop(q); if (glance) closeGlance(); view = pcMap = bar = null; now = null; More.e = null; Peek.close(); full.is = ""; app.className = ""; const e = $("div", {className: "sh " + cls}, ...k); app.replaceChildren(e); if (!calm) e.animate([{opacity: 0, transform: "translateY(10px)"}, {}], {duration: 320, easing: EASE}); this.tellArmed(false); return e },
    row(e, t, s) { return $("div", {className: "li"}, $("span", {className: "em"}, e), $("div", {className: "grow"}, $("b", {}, t), $("small", {}, s))) },
    intro(i) {
        const pages = [["🖥️", "in1", "in1S"], ["🔔", "in2", "in2S"], ["🏠", "in3", "in3S"]], [e, t, s] = pages[i], end = () => { store.set("intro", true); this.welcome() }
        this.show("intro", "mid", $("button", {className: "skip", on: end}, T("skip")), $("div", {className: "bigem"}, e), $("h1", {}, T(t)), $("p", {}, T(s)), $("div", {className: "dots", "aria-hidden": "true"}, pages.map((_, j) => $("i", {className: j === i ? "on" : ""}))), $("button", {className: "btn pri", on: () => i < 2 ? this.intro(i + 1) : end()}, T(i < 2 ? "next" : "start"))); this.step = i
    },
    welcome() { this.show("welcome", "mid", logo(84), $("h1", {}, "Lmonitor"), $("p", {}, T("welS")), $("section", {className: "card list"}, this.row("📷", T("welQ"), T("welQS")), this.row("🏠", T("welH"), T("welHS"))), $("button", {className: "btn pri", on: () => this.scan()}, "📷 " + T("scanQ"))) },

    // ---- the camera: the app shows its picture behind this page
    scan() {
        const tip = $("div", {className: "tip", role: "status"}, T("scanTip")), torch = $("button", {className: "ic", "aria-label": T("torch"), "aria-pressed": "false", style: "visibility:hidden", on: () => { const on = torch.getAttribute("aria-pressed") !== "true"; torch.setAttribute("aria-pressed", String(on)); LmNative.torch(on) }}, "⚡")
        const e = this.show("scan", "cam", $("div", {className: "vf"}, $("i"), $("i"), $("i"), $("i"), $("div", {className: "laser"})), $("div", {className: "ctop"}, $("button", {className: "ic", "aria-label": T("close"), on: () => this.back()}, "✕"), $("b", {}, T("scanQ")), torch), tip); this.tip = tip; this.torch = torch; this.camera = e; root.classList.add("camera"); this.got_ = false; LmNative.scan()
    },
    cam(s) { if (this.screen !== "scan") return; this.torch.style.visibility = s === "torch" ? "" : "hidden"; if (s === "denied" || s === "none") this.tip.replaceChildren(T(s === "none" ? "camNone" : "camNo"), $("button", {className: "btn", on: () => { if (s === "none") { this.closeCam(); this.scan() } else LmNative.openApp() }}, T(s === "none" ? "tryAgain" : "openSet"))) },
    closeCam() { root.classList.remove("camera"); LmNative.stopScan() },
    async scanned(t) {
        if (this.screen !== "scan" || this.got_) return; const m = /^http:\/\/(\d+\.\d+\.\d+\.\d+):(\d+)\/#p=([0-9a-f]{64})$/.exec(t); if (!m) { put(this.tip, T(/^http:\/\/[\d.]+:\d+\/app$/.test(t) ? "scanSmall" : "scanOther")); tick_(30); return }
        this.got_ = true; tick_([20, 40, 20]); this.camera.classList.add("hit"); this.closeCam(); this.base = `http://${m[1]}:${m[2]}`; full(T("pairing"), "", "", true)
        try {
            const k = await Link.pair(m[3]); let a = await Link.ask("now"); for (let i = 0; i < 8 && !a.now; ++i) { await new Promise(r => setTimeout(r, 400)); a = await Link.ask("now") }      // the PC starts to read when the first phone comes
            const n = a.now || {}, was = this.pcs.find(p => n.pc ? p.pc === n.pc : p.ip === m[1] && p.port === +m[2]), known_ = was || store.get("names", {})[n.pc], p = {k, ip: m[1], port: +m[2], pc: n.pc || "PC", name: known_ ? known_.name : "", emoji: known_ ? known_.emoji : "🖥️"}
            this.pcs = this.pcs.filter(q => q !== was).concat(p); this.keep(); this.at = k; store.set("at", k); store.set("intro", true); if (a.now) { now = n; dress(); this.alerts(); if (this.other(n)) return } if (known_) this.enter(p); else this.named(p, true)      // a PC it knows: its name and emoji stay
        } catch (e) { const w = e.message, back = $("button", {className: "btn pri", on: () => this.scan()}, T("tryAgain")); full.is = ""; full(...(w === "full" ? [T("full"), T("fullS")] : w === "old" || w === "no" ? [T("old"), T("oldS")] : w === "away" || w === "vpn" ? [T(w), T(w + "S")] : [T("lost"), T("lostS")]), "", false, back, this.pcs.length ? this.mine() : null); this.screen = "failed" }
    },
    named(p, first) {
        const field = $("input", {className: "field", value: this.called(p), maxLength: 24, "aria-label": T("nameT"), dir: "auto"}), emo = $("div", {className: "emo"}, ["🖥️", "🔥", "💻", "🎮", "⚡", "🌙"].map(c => $("button", {"aria-label": c, "aria-pressed": String(p.emoji === c), on: e => { p.emoji = c; for (const b of emo.children) b.setAttribute("aria-pressed", String(b === e.currentTarget)) }}, c)))
        const ok = async () => { const v = field.value.trim(); p.name = v === p.pc ? "" : v; this.keep(); store.set("names", Object.assign(store.get("names", {}), {[p.pc]: {name: p.name, emoji: p.emoji}})); if (!first) return this.list(); if (!this.notesOn && LmMask()) LmNative.askNotes(); this.enter(p) }; let sure = 0; field.onkeydown = e => { if (e.key === "Enter") field.blur() }
        this.show("named", "", first ? $("div", {className: "okc"}, pic('<path d="M5 12.5l4.5 4.5L19 7.5"/>', "0 0 24 24")) : null, first ? $("div", {className: "ctr"}, $("h1", {}, T("okT")), $("p", {}, T("okS", p.pc))) : $("h1", {}, un(this.called(p))), $("div", {className: "gl"}, T("nameT")), field, $("div", {className: "gl"}, T("emoT")), emo, $("div", {className: "grow"}),
            first ? null : $("button", {className: "btn stop", on: e => { if (!sure) { sure = 1; put(e.currentTarget, T("forgetSure")); return } this.pcs = this.pcs.filter(q => q !== p); this.keep(); this.pcs.length ? this.list() : this.welcome() }}, T("forget")), $("button", {className: "btn pri", on: ok}, T(first ? "goOn" : "done")))
    },

    // ---- the PCs of this phone
    list() {
        const rows = this.rows = new Map(), left = this.left(), e = this.show("list", "", $("h1", {}, T("pcsT")), this.pcs.map(p => { const s = $("small", {}, T("looking")), d = $("i", {className: "on1"}), q = $("div", {className: "pc"}, $("button", {className: "pcb", on: () => { this.enter(p) }}, $("span", {className: "em2"}, p.emoji), $("span", {className: "grow"}, $("b", {className: "cut"}, un(this.called(p))), s), d), $("button", {className: "x", "aria-label": T("edit"), on: () => this.named(p, false)}, "⋯")); rows.set(p.k, {s, d}); return q }), $("button", {className: "btn", on: () => this.scan()}, "＋ " + T("addPc")), $("div", {className: "grow"}), left ? $("div", {className: "card row"}, $("span", {className: "em"}, "⏱"), $("div", {}, $("b", {}, T("timerT")), $("div", {className: "lbl"}, T("timerLeft", left)))) : null)
        const see = () => { if (!document.hidden) for (const p of this.pcs) LmNative.look(p.k) }; see(); this.seeing = setInterval(see, 3000)
    },
    seen(k, j) { const r = this.screen === "list" && this.rows.get(k); if (!r) return; const o = j && JSON.parse(j); r.d.classList.toggle("yes", !!o); put(r.s, !o ? T("isOff") : o.game ? T("playing", o.game.replace(/\.exe$/i, "")) + (known(o.fps) ? " · " + un(Math.round(o.fps) + " FPS") : "") : T("isOn")) },
    lost() {                                    // it does not answer: once it is looked for at other addresses of this Wi-Fi, for routers that give new ones
        if (this.why === "vpn") return full(T(this.why), T(this.why + "S"), "", true, this.mine()); this.seek(); if (this.why === "away" && !this.seeking) return full(T("away"), T("awayS"), "", true, this.mine()); full(T("lost"), T("lostS"), T("findT"), true, lostHelp(), this.mine()); const n = app.querySelector(".full .note"); if (n) put(n, T(this.seeking ? "findT" : "lostN"))
    },
    seek() { if (this.seeking || this.looked === this.at && Date.now() - this.lookedAt < 90000) return; this.seeking = this.looked = this.at; this.lookedAt = Date.now(); LmNative.find(this.at) },
    found(k, base) { this.seeking = null; const p = this.pcs.find(q => q.k === k), m = base && /^http:\/\/([\d.]+):(\d+)$/.exec(base); if (p && m) { p.ip = m[1]; p.port = +m[2]; this.keep(); if (this.at === k && !this.screen) this.base = base } },
    removed() { this.pcs = this.pcs.filter(p => p.k !== this.at); this.keep(); busy = false; this.tellArmed(false); full(T("removed"), T("removedS"), "", false, $("button", {className: "btn pri", on: () => this.scan()}, "📷 " + T("scanQ")), this.pcs.length ? this.mine() : null); this.screen = "failed" },

    // ---- one version for both
    newer(a, b) { const x = (a || "0").split("."), y = (b || "0").split("."); for (let i = 0; i < 3; ++i) if ((+x[i] || 0) !== (+y[i] || 0)) return (+x[i] || 0) > (+y[i] || 0) ? 1 : -1; return 0 },
    other(n) { const d = this.newer(n.ver, this.info.ver), p = this.pc; if (p && n.pc && p.pc !== n.pc) { p.pc = n.pc; this.keep() } if (!d) { this.tellArmed(this.worth(n.live), n.es); return false } this.fa_(n); d > 0 ? this.update(n.ver) : this.older(n.ver); return true },
    fa_(n) { now = n; dress() },
    vers(a, b) { return $("div", {className: "vv n"}, $("span", {}, a), $("i", {}, "→"), $("span", {className: "new"}, b)) },
    update(v) {
        const name = this.called(this.pc), line = $("div", {className: "pbar"}, $("u")), what = $("span"), size = $("span", {className: "n"}), say = $("p", {className: "why", role: "status"}), go = $("button", {className: "btn pri", on: () => this.get()}, T("upNow")), web = $("button", {className: "btn", hidden: true, on: () => LmNative.browser(this.base)}, T("upWeb")), prog = $("div", {className: "prog", hidden: true}, line, $("div", {className: "row"}, what, $("span", {className: "end"}, size)))
        this.show("update", "mid upd", logo(72), $("div", {className: "warnw"}, T("upReq")), $("h1", {}, T("upT")), $("p", {}, T("upS", name)), this.vers(this.info.ver, v), prog, say, go, web, $("p", {className: "note"}, T("upKeep")), this.pcs.length > 1 ? this.mine() : null); this.up = {v, line: line.firstChild, what, size, say, go, web, prog}
    },
    async get() {
        const u = this.up; u.go.disabled = true; u.go.hidden = false; u.web.hidden = true; put(u.say, ""); u.prog.hidden = false; u.line.style.width = "0"; put(u.what, T("upGet")); put(u.size, ""); u.t0 = performance.now(); u.g0 = 0; clearTimeout(u.slow); u.slow = setTimeout(() => this.slow(), 12000)
        try { const a = await Link.ask("app"); if (!a.app) return this.upd('{"state":"failed","why":"file"}'); LmNative.update(this.base, a.app.ver, a.app.size, a.app.sha) } catch (e) { this.upd('{"state":"failed","why":"net"}') }
    },
    slow() { const u = this.up; if (!u.go.disabled || u.got) return; put(u.say, T("upSlow")); u.web.hidden = false },
    upd(j) {                                    // what the app says about the download and the installation
        const o = JSON.parse(j), u = this.up; if (this.screen !== "update" || !u) return; const mb = b => (b / 1e6).toFixed(1)
        if (o.state === "get") { u.line.style.width = 100 * o.got / o.all + "%"; put(u.size, mb(o.got) + " / " + mb(o.all) + " MB"); if (o.got >= o.all) { u.got = true; clearTimeout(u.slow) } return }
        clearTimeout(u.slow); u.got = false; const button = (t, f) => { u.go.disabled = false; put(u.go, T(t)); u.go.onclick = f }; u.web.hidden = true; u.say.classList.toggle("bad", o.state === "failed")
        if (o.state === "ask") { put(u.what, T("upReady")); put(u.say, T("upAsk") + " " + T("upWhy")); button("upInstall", () => LmNative.install()) }
        else if (o.state === "ready") { put(u.what, T("upReady")); put(u.say, T("upAsk") + " " + T("upWhy")); button("upInstall", () => LmNative.install()) }
        else if (o.state === "allow") { put(u.what, T("upReady")); put(u.say, T("upAllow") + " " + T("upWhy")); button("upAllowB", () => { this.allowing = true; LmNative.allow() }) }
        else { u.prog.hidden = true; put(u.say, T({net: "upNet", away: "awayS", vpn: "vpnS", sum: "upSum", size: "upSum", file: "upFile", install: "upInst"}[o.why] || "upNet") + " " + T("upStay")); button("tryAgain", () => this.get()); u.web.hidden = o.why === "file" }
    },
    older(v) { const name = this.called(this.pc); this.show("older", "mid upd", $("div", {className: "bigem small"}, "🖥️"), $("h1", {}, T("oldT")), $("p", {}, T("oldPc", name)), $("div", {className: "vv n"}, $("span", {}, T("onPc") + " " + un(v || T("older"))), $("span", {className: "new"}, T("onPhone") + " " + un(this.info.ver))), $("button", {className: "btn pri", on: () => this.enter(this.pc)}, T("tryAgain")), this.mine()) },

    // ---- while the app is closed: what is wanted, and whether anything goes on that is worth waiting for (Guard::worth, native/core/guard.h)
    alerts() { LmNative.want(LmMask(), fa); if (now && !this.screen) this.tellArmed(this.worth(now.live), now.es) },
    worth(live) { const w = LmMask(); return !!((live & 1) && (w & 215) || (live & 2) && (w & 8) || (live & 4) && (w & 16) || (live & 8) && (w & 32)) },
    tellArmed(on, es) { const s = on ? this.at + es : ""; if (s === this.armed) return; this.armed = s; LmNative.armed(this.at || "", !!on, es || 0) },
    notes(ok) { this.notesOn = ok; More.again() },
    shown(ok, saver) { this.notesOn = ok; if (saver !== this.saver) { this.saver = saver; dress(); poke() } const t = JSON.parse(LmNative.info()).timer; if (t !== this.timerAt) this.timerAt = t; if (this.allowing) { this.allowing = false; LmNative.install() } More.again() },
    left() { return this.timerAt > Date.now() ? Math.max(1, Math.ceil((this.timerAt - Date.now()) / 60000)) : 0 },
    rang() { this.timerAt = 0; if (!document.hidden) { alarm("⏱ " + T("timerEnd")); More.again() } },
    settings(small, again) {                    // the rows only the app has: they go into "Alerts and reminders"
        const left = this.left(), set = m => { this.timerAt = m ? Date.now() + m * 60000 : 0; LmNative.timer(this.timerAt); again() }, ask = this.notesOn ? null : $("button", {className: "li", on: () => LmNative.openNotes()}, $("span", {className: "em"}, "🔕"), $("div", {className: "grow"}, $("b", {className: "warm"}, T("notesT")), $("small", {}, T("notesS"))))
        return {first: ask, last: [small("⏱", T("timerT"), left ? T("timerLeft", left) : T("timerS"), !!left, v => { store.set("mins", store.get("mins", 60)); set(v ? store.get("mins", 60) : 0) }), left ? $("div", {className: "li col"}, seg([[30, T("m30")], [60, T("h1")], [120, T("h2")], [180, T("h3")]], store.get("mins", 60), m => { store.set("mins", m); set(m) })) : null]}
    },
    about() { return [$("div", {className: "note"}, T("aboutV", this.info.ver))] },

    // ---- the things a browser does another way
    post(body) { const id = ++this.n; let s = ""; for (const b of body) s += String.fromCharCode(b); return new Promise((ok, no) => { const t = setTimeout(() => { this.waits.delete(id); no(new Error("net")) }, 9000); this.waits.set(id, (st, d) => { clearTimeout(t); st === 200 ? ok(Uint8Array.from(atob(d), c => c.charCodeAt(0))) : no(new Error(d)) }); LmNative.post(id, this.base, btoa(s)) }) },
    got(id, st, d) { const w = this.waits.get(id); this.waits.delete(id); this.why = st === 200 ? "" : d; if (w) w(st, d) },
    awake() { LmNative.awake(true); return {release: () => { LmNative.awake(false); return Promise.resolve() }} },
    look(o) { LmNative.dim(!!o.night); LmNative.look(light, css("--bg0") || "#0B0D11") },
    save(url) { LmNative.save(url.split(",")[1]) },
    saved(ok) { toast(T(ok ? "savedT" : "saveNo")) },
    back() {                                    // the back key: closes what is open; false: the app goes away
        if (Peek.close()) return true; if (glance) { closeGlance(); return true } if (More.close()) return true; if (sheetPart) { pick(null); return true }
        if (this.screen === "scan") { this.closeCam(); this.pcs.length ? this.list() : this.welcome(); return true } if (this.screen === "named" || this.screen === "failed") { this.pcs.length ? this.list() : this.welcome(); return true }
        if (this.screen === "intro" && this.step) { this.intro(this.step - 1); return true } if (this.screen === "list" && this.pc) { this.enter(this.pc); return true } if (!this.screen && now && tab !== "home") { go("home"); return true } return false
    },
}
