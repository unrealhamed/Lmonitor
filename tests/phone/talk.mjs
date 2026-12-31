// The talk between a phone and the core (native/core/phone.h), with the page's own crypto library. node talk.mjs <data folder> <core name>
// Prints one line of JSON per check: {"name", "ok"}. tests/test_phase130.py starts the core and reads them.
import fs from "node:fs"
import path from "node:path"
import vm from "node:vm"
import {webcrypto} from "node:crypto"
import {execFileSync} from "node:child_process"
const [dir, core, py, poke] = process.argv.slice(2), here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, "$1"))
const box = {self: {crypto: webcrypto}}; box.self.self = box.self; vm.runInNewContext(fs.readFileSync(path.join(here, "../../native/core/phone/nacl.js"), "utf8"), Object.assign(box, {Uint8Array, Float64Array, Int32Array, Uint32Array, crypto: webcrypto}))
const nacl = box.self.nacl || box.nacl, sleep = ms => new Promise(r => setTimeout(r, ms)), hex = b => Buffer.from(b).toString("hex"), un = s => new Uint8Array(Buffer.from(s, "hex")), rnd = n => new Uint8Array(webcrypto.getRandomValues(new Uint8Array(n)))
const say = (name, ok, more) => console.log(JSON.stringify({name, ok: !!ok, more: ok ? undefined : more}))
const file = n => path.join(dir, "Lmonitor", n), state = () => { try { return JSON.parse(fs.readFileSync(file("phone_state.json"), "utf8")) } catch { return {} } }
const until = async (f, ms = 4000) => { for (const t = Date.now(); Date.now() - t < ms; await sleep(40)) if (f()) return true; return false }
const event = w => execFileSync(py, [poke, "Lmonitor" + w + core])
const ask = d => { fs.writeFileSync(file("phone_ask.json"), JSON.stringify(d)); event("Phone") }
const config = d => { const f = file("settings.json"), s = JSON.parse(fs.readFileSync(f, "utf8")); fs.writeFileSync(f, JSON.stringify(Object.assign(s, d))); event("Changed") }
const cat = (...a) => new Uint8Array(Buffer.concat(a.map(x => Buffer.from(x)))), seal = (o, key, first = ">") => { const n = rnd(24); return cat(n, nacl.secretbox(new Uint8Array(Buffer.from(first + (typeof o === "string" ? o : JSON.stringify(o)))), n, key)) }
const open = (b, key) => { const t = nacl.secretbox.open(b.subarray(24), b.subarray(0, 24), key); return t && t[0] === 60 ? JSON.parse(Buffer.from(t.subarray(1)).toString()) : null }
let base = ""
const post = async (body, key) => { const r = await fetch(base + "/api", {method: "POST", body}), b = new Uint8Array(await r.arrayBuffer()); return r.ok ? {code: 200, d: open(b, key), raw: b} : {code: r.status, text: Buffer.from(b).toString()} }
const P = (secret, name = "Test phone") => post(cat(Buffer.from("P"), seal({r: "abc", name}, secret)), secret)
const D = (p, o) => post(cat(Buffer.from("D"), un(p.id), seal(o, un(p.key))), un(p.key))
const hello = async p => { p.s = (await D(p, {c: "hello", r: "x1"})).d.s; p.n = 0 }, q = (p, c, more) => D(p, {c, s: p.s, n: ++p.n, ...more})
const code = async (life = 300) => { const s = rnd(32); ask({pair: hex(s), until: Date.now() / 1000 + life}); await until(() => state().until > 0); return s }

say("off: no server, no state", state().state === undefined || state().state === "off", state())
config({phone_on: true}); say("on: it listens", await until(() => state().state === "on" && state().port > 0), state()); base = `http://${state().ip}:${state().port}`
const home = await fetch(base + "/"), page = await home.text()
say("the page comes, with its rules", home.status === 200 && page.includes("/app.js") && /default-src 'none'/.test(home.headers.get("content-security-policy")) && !/unsafe/.test(home.headers.get("content-security-policy")), home.status)
for (const f of ["/app.css", "/app.js", "/nacl.js", "/words.js", "/map.js", "/chart.js", "/icon.png"]) { const r = await fetch(base + f); say("file " + f, r.status === 200 && (await r.arrayBuffer()).byteLength > 200, r.status) }
say("no other file", (await fetch(base + "/../settings.json")).status === 404 && (await fetch(base + "/phones.json")).status === 404)
say("another name in the address is refused", await new Promise(r => import("node:http").then(h => h.get({host: state().ip, port: state().port, headers: {Host: "evil.example"}}, x => r(x.statusCode === 421)))))

say("no code on the screen: refused", (await P(rnd(32))).code === 403)
let s = await code(); say("a wrong secret: refused", (await P(rnd(32))).code === 403)
const bad = cat(Buffer.from("P"), seal({r: "abc", name: "x"}, s)); bad[40] ^= 1; say("a changed letter: refused", (await post(bad, s)).code === 403)
say("written by the PC, sent back: refused", (await post(cat(Buffer.from("P"), seal({r: "a"}, s, "<")), s)).code === 403)
let a = await P(s); const one = a.d; say("pairing works", a.code === 200 && one && one.r === "abc" && /^[0-9a-f]{16}$/.test(one.id) && /^[0-9a-f]{64}$/.test(one.key), a)
a = await P(s); say("the same code again: refused", a.code === 403 && a.text === "old", a)
s = await code(1); await sleep(1300); a = await P(s); say("an old code: refused", a.code === 403 && a.text === "old", a)
say("a file of the keys, no key in the state", fs.existsSync(file("phones.json")) && !fs.readFileSync(file("phone_state.json"), "utf8").includes(one.key))

await hello(one); a = await q(one, "now"); await sleep(1300); a = await q(one, "now"); const now = a.d && a.d.now
say("readings", now && now.cpu && now.gpu && now.ram.total > 1 && typeof now.fa === "boolean" && now.overlay.look, a.d); say("the number and the run come back", a.d.n === one.n && one.s.startsWith(a.d.s))
const same = cat(Buffer.from("D"), un(one.id), seal({c: "mark", s: one.s, n: ++one.n}, un(one.key))); await post(same, un(one.key)); a = await post(same, un(one.key)); say("the same message twice: not done again", a.d && a.d.again === true, a)
a = await D(one, {c: "now", s: "00".repeat(16), n: 999}); say("a run nobody opened: say hello first", a.d && a.d.again === true)
a = await D({id: one.id, key: hex(rnd(32))}, {c: "hello", r: "x"}); say("a wrong key: refused", a.code === 403); a = await D({id: "00".repeat(8), key: one.key}, {c: "hello", r: "x"}); say("an unknown phone: refused", a.code === 403)
for (let i = 0; i < 20 && !(a = (await q(one, "now")).d.now).rec; ++i) await sleep(500); say("a game is recorded (the test's own)", !!a.rec, a.rec); const marks = a.rec ? a.rec.marks.length : 0
await q(one, "mark"); await sleep(1500); a = (await q(one, "now")).d.now; say("lag: a mark on the session", a.rec && a.rec.marks.length === marks + 1 && a.rec.marks[marks].at >= 0, a.rec); for (let i = 0; i < 24 && a.rec.marks[marks].kind === "wait"; ++i) { await sleep(500); a = (await q(one, "now")).d.now } say("the cause of the mark, while the game runs", ["fps", "pause", "none", "blind"].includes(a.rec.marks[marks].kind), a.rec)
await q(one, "pause"); await sleep(1500); a = (await q(one, "now")).d.now; const t1 = a.rec && a.rec.secs; say("pause", a.rec && a.rec.paused, a.rec); await sleep(1200); a = (await q(one, "now")).d.now; say("nothing runs on while it is paused", a.rec && Math.abs(a.rec.secs - t1) < 0.2, a.rec)
await q(one, "resume"); await sleep(1500); a = (await q(one, "now")).d.now; say("go on", a.rec && !a.rec.paused, a.rec)
a = await q(one, "now", {h: 0}); let h1 = a.d; say("the last minutes come at once, a reading a second", h1.hist && h1.hist.length > 5 && h1.hn >= h1.hist.length && h1.hist.every((r, i) => r.length === 13 && (!i || (r[0] - h1.hist[i - 1][0] > 0.4 && r[0] - h1.hist[i - 1][0] < 2.6))), h1.hist)
await sleep(2300); a = await q(one, "now", {h: h1.hn}); say("then only what is new", a.d.hist && a.d.hist.length >= 1 && a.d.hist.length <= 4 && a.d.hist[0][0] > h1.hist.at(-1)[0], a.d.hist); a = await q(one, "now"); say("not asked: not sent", !a.d.hist)
a = await q(one, "look", {key: "card"}); let o = {}; for (let i = 0; i < 10 && o.look !== "card"; ++i) { await sleep(400); o = (await q(one, "now")).d.now.overlay } say("another look of the overlay", a.d.ok && o.look === "card", o)
for (const c of ["shutdown", "fan", "launch", "file", "../x"]) { a = await q(one, c); say("no such order: " + c, a.d && a.d.ok === false, a.d) }
config({phone_control: false}); await sleep(1200); a = await q(one, "mark"); say("view only: no mark", a.d && a.d.no === true, a.d); a = await q(one, "overlay", {on: true}); say("view only: no overlay", a.d && a.d.no === true, a.d); a = await q(one, "now"); say("view only: it may look", a.d && a.d.now && a.d.now.ctl === false)
config({phone_control: true})
const big = await fetch(base + "/api", {method: "POST", body: new Uint8Array(9000)}).then(r => r.status, () => 400); say("a letter that is too long: refused", big === 400, big)
s = await code(); const again = (await post(cat(Buffer.from("P"), seal({r: "abc", name: "Test phone", was: ["zz", "00".repeat(8), one.id]}, s)), s)).d; say("the same phone scans again: one entry, not two", again && again.id !== one.id && state().phones.length === 1 && (await q(one, "now")).code === 403, state().phones); Object.assign(one, again); await hello(one)
s = await code(); const two = (await P(s, "Second")).d; await hello(two); say("a second phone", (await q(two, "now")).d.now); ask({revoke: one.id}); await until(() => (state().phones || []).length === 1); a = await q(one, "now"); say("access taken away: refused", a.code === 403 && state().phones.length === 1, a); say("the other one stays", (await q(two, "now")).d.now)
fs.writeFileSync(file("phone_net.txt"), '{"net": "public"}'); event("Phone"); say("a public network: closed", await until(() => state().state === "public") && await fetch(base + "/").then(() => false, () => true), state())
fs.writeFileSync(file("phone_net.txt"), '{"net": "private"}'); event("Phone"); say("home again: open by itself, the phone still known", await until(() => state().state === "on") && !!(await (async () => { base = `http://${state().ip}:${state().port}`; await hello(two); return (await q(two, "now")).d.now })()), state())
fs.writeFileSync(path.join(dir, "two.json"), JSON.stringify(two))
config({phone_on: false}); say("switched off: closed", await until(() => state().state === "off") && await fetch(base + "/").then(() => false, () => true), state())
