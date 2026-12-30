// A phone whose app is closed: it asks once and the core answers when something happened; the app's own file and its sum. node watch.mjs <data folder> <core name> ...
// tests/test_phase133.py starts the core and reads the lines {"name", "ok"}.
import http from "node:http"
import {createHash} from "node:crypto"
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
// (node's own fetch sometimes never sends the next letter on a connection that was held for seconds: a plain request, like the app's)
const wire = new http.Agent({keepAlive: true}), post = (body, key) => new Promise((ok, no) => { const u = new URL(base + "/api"), r = http.request({host: u.hostname, port: u.port, path: u.pathname, method: "POST", agent: wire, headers: {"Content-Length": body.length}}, x => { const got = []; x.on("data", d => got.push(d)); x.on("end", () => { const b = new Uint8Array(Buffer.concat(got)); ok(x.statusCode === 200 ? {code: 200, d: open(b, key), raw: b} : {code: x.statusCode, text: Buffer.from(b).toString()}) }) }); r.on("error", no); r.end(Buffer.from(body)) })
const P = (secret, name = "Test phone") => post(cat(Buffer.from("P"), seal({r: "abc", name}, secret)), secret)
const D = (p, o) => post(cat(Buffer.from("D"), un(p.id), seal(o, un(p.key))), un(p.key))
const hello = async p => { p.s = (await D(p, {c: "hello", r: "x1"})).d.s; p.n = 0 }, q = (p, c, more) => D(p, {c, s: p.s, n: ++p.n, ...more})
const code = async (life = 300) => { const s = rnd(32); ask({pair: hex(s), until: Date.now() / 1000 + life}); await until(() => state().until > 0); return s }

const tryIt = d => fs.writeFileSync(file("phone_try.txt"), JSON.stringify(d)), ALL = 255
config({phone_on: true}); say("on", await until(() => state().state === "on" && state().port > 0)); base = `http://${state().ip}:${state().port}`
const none = await fetch(base + "/app"); say("the page behind the small code", none.status === 200 && (await none.text()).includes("/more.js"))
const apk = fs.readFileSync(file("Lmonitor.apk")), size = (await (await fetch(base + "/app.json")).json()).size, got = Buffer.from(await (await fetch(base + "/lmonitor.apk")).arrayBuffer()); say("the app's file comes whole", size === apk.length && got.equals(apk), [size, got.length])
const s = await code(), one = (await P(s)).d; await hello(one); let a; for (let i = 0; i < 9 && !(a = (await q(one, "now")).d.now); ++i) await sleep(300); say("version, what goes on and the count of events", /^\d+\.\d+\.\d+$/.test(a.ver) && typeof a.live === "number" && typeof a.es === "number", a)
a = (await q(one, "app")).d; say("the sum of the app under seal", a.app && a.app.size === apk.length && a.app.sha === createHash("sha256").update(apk).digest("hex") && a.app.ver === (await q(one, "now")).d.now.ver, a)
for (let i = 0; i < 20 && !((await q(one, "now")).d.now.live & 1); ++i) await sleep(400)
a = (await q(one, "watch", {m: ALL, e: -1})).d; say("asked for the count: answered at once, a game is on", a.on === true && (a.live & 1) && a.ev.length === 0, a); let e = a.e
let t = Date.now(); a = (await q(one, "watch", {m: ALL, e})).d; let took = Date.now() - t; say("nothing happens: the question lies there", took > 4500 && took < 8500 && a.on && a.ev.length === 0, [took, a]); e = a.e
t = Date.now(); setTimeout(() => tryIt({cpu: 97}), 300); let heat = null; for (let i = 0; i < 5 && !heat; ++i) { a = (await q(one, "watch", {m: ALL, e})).d; e = a.e; heat = a.ev.find(v => v.k === "heat") } took = Date.now() - t; say("very hot for ten seconds: told at once", heat && heat.b === 97 && took > 9000 && took < 15000, [took, a])
tryIt({cpu: 60}); a = (await q(one, "watch", {m: 64, e: 0, q: 1})).d; say("the open page asks what was new: only what it wants, no waiting", a.ev.length === 0, a); a = (await q(one, "watch", {m: ALL, e: 0, q: 1})).d; say("... and what it wants comes", a.ev.some(v => v.k === "heat"), a)
t = Date.now(); a = (await q(one, "watch", {m: 8, e})).d; say("nothing on that this phone wants: go to sleep", a.on === false && Date.now() - t < 4500, [Date.now() - t, a])
tryIt({pct: 79, plugged: true}); await sleep(2500); t = Date.now(); setTimeout(() => tryIt({pct: 80, plugged: true}), 1500); a = {ev: []}; for (let i = 0; i < 3 && !a.ev.length; ++i) { a = (await q(one, "watch", {m: 32, e})).d; e = a.e } say("the battery reaches 80 % on the charger", a.ev[0] && a.ev[0].k === "batt" && a.ev[0].a === 80, a)
say("then nothing is armed for it", (await q(one, "watch", {m: 32, e})).d.on === false)
const live = q(one, "watch", {m: ALL, e}); await sleep(600); ask({revoke: one.id}); const cut = await Promise.race([live.then(() => "answer", () => "cut"), sleep(3000).then(() => "open")]); say("access taken away: the waiting question is cut", cut === "cut", cut); say("... and refused after that", (await q(one, "watch", {m: ALL, e})).code === 403)
wire.destroy()
