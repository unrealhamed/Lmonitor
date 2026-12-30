// A job of the PC that hangs (the map) and one that fails (the summary): what the phone hears. tests/test_phase130.py, class Stuck.
// Prints one line of JSON per check: {"name", "ok"}.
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

await until(() => state().state === "on" && state().port > 0, 8000); base = `http://${state().ip}:${state().port}`
const p = (await P(await code())).d; await hello(p); fs.writeFileSync(file("sessions.db"), "")
let a = await q(p, "map"); say("the map: wait", a.d && a.d.wait === true, a.d)
const t = Date.now(); for (; Date.now() - t < 25000 && a.d.wait; await sleep(500)) a = await q(p, "map")
say("a job that hangs is ended, and the phone is told", a.d.failed === true && Date.now() - t > 5000, a.d)
a = await q(p, "last"); const u = Date.now(); for (; Date.now() - u < 8000 && !a.d.failed; await sleep(300)) a = await q(p, "last")
say("the summary does not wait behind it, a job that fails is told, too", a.d.failed === true, a.d)
a = await q(p, "map"); say("not started again at once", a.d.failed === true && !a.d.wait, a.d)
