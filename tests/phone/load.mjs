// One phone that asks: node load.mjs <data folder> <core name> <python> <poke.py> <seconds> [fast]   "fast": as many letters as it can, else one a second. Prints how many were answered.
import fs from "node:fs"
import path from "node:path"
import vm from "node:vm"
import {webcrypto} from "node:crypto"
import {execFileSync} from "node:child_process"
const [dir, core, py, poke, secs, fast] = process.argv.slice(2), here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, "$1"))
const box = {self: {crypto: webcrypto}, Uint8Array, Float64Array, Int32Array, Uint32Array, crypto: webcrypto}; vm.runInNewContext(fs.readFileSync(path.join(here, "../../native/core/phone/nacl.js"), "utf8"), box)
const nacl = box.self.nacl || box.nacl, file = n => path.join(dir, "Lmonitor", n), sleep = ms => new Promise(r => setTimeout(r, ms)), rnd = n => new Uint8Array(webcrypto.getRandomValues(new Uint8Array(n))), un = s => new Uint8Array(Buffer.from(s, "hex"))
const state = () => { try { return JSON.parse(fs.readFileSync(file("phone_state.json"), "utf8")) } catch { return {} } }, cat = (...a) => new Uint8Array(Buffer.concat(a.map(x => Buffer.from(x))))
const seal = (o, key) => { const n = rnd(24); return cat(n, nacl.secretbox(new Uint8Array(Buffer.from(">" + JSON.stringify(o))), n, key)) }
while (state().state !== "on") await sleep(50)
const s = rnd(32), base = `http://${state().ip}:${state().port}/api`; fs.writeFileSync(file("phone_ask.json"), JSON.stringify({pair: Buffer.from(s).toString("hex"), until: Date.now() / 1000 + 200})); execFileSync(py, [poke, "LmonitorPhone" + core]); while (!(state().until > 0)) await sleep(50)
const post = async (body, key) => { const r = await fetch(base, {method: "POST", body}), b = new Uint8Array(await r.arrayBuffer()), t = r.ok && nacl.secretbox.open(b.subarray(24), b.subarray(0, 24), key); return t ? JSON.parse(Buffer.from(t.subarray(1)).toString()) : null }
const me = await post(cat(Buffer.from("P"), seal({r: "1", name: "Load"}, s)), s), key = un(me.key), ask = o => post(cat(Buffer.from("D"), un(me.id), seal(o, key)), key), sid = (await ask({c: "hello", r: "1"})).s
let n = 0, ok = 0, seq = 0; for (const t = Date.now(); Date.now() - t < secs * 1000;) { const a = await ask({c: "now", s: sid, n: ++n, h: seq}); if (a && a.now) ++ok, seq = a.hn ?? seq; if (!fast) await sleep(1000) }
console.log(JSON.stringify({asked: n, ok}))
