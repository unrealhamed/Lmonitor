// A browser without a window (Chrome or Edge) as a phone, for pages.mjs and the films of tools/review: open(folder of the core, its name, python, poke.py) -> what a script needs.
import fs from "node:fs"
import path from "node:path"
import os from "node:os"
import {spawn, execFileSync} from "node:child_process"
import {randomBytes} from "node:crypto"
export const sleep = ms => new Promise(r => setTimeout(r, ms)), until = async (f, ms = 6000) => { for (const t = Date.now(); Date.now() - t < ms; await sleep(60)) if (await f()) return true; return false }
export async function open(dir, core, py, poke) {
    const file = n => path.join(dir, "Lmonitor", n), read = n => { try { return JSON.parse(fs.readFileSync(file(n), "utf8")) } catch { return {} } }, event = w => execFileSync(py, [poke, "Lmonitor" + w + core])
    const config = async d => { fs.writeFileSync(file("settings.json"), JSON.stringify(Object.assign(read("settings.json"), d))); event("Changed"); await sleep(1300) }
    const exe = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].find(f => fs.existsSync(f))
    const prof = fs.mkdtempSync(path.join(os.tmpdir(), "lm_page_")), web = spawn(exe, ["--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + prof, "--no-first-run", "--disable-extensions", "--disable-background-networking", ...(process.env.LM_GL ? ["--use-angle=d3d11", "--ignore-gpu-blocklist"] : ["--disable-gpu"]),      // LM_GL: glass as a phone's graphics chip draws it, on the graphics card (never with the processor: that once took most of it beside a game)
         "--hide-scrollbars", "about:blank"], {stdio: "ignore"})
    const close = async () => { try { execFileSync("taskkill", ["/PID", String(web.pid), "/T", "/F"], {stdio: "ignore", windowsHide: true}) } catch {} await sleep(600); try { fs.rmSync(prof, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}) } catch {} }
    try {
        await until(() => fs.existsSync(path.join(prof, "DevToolsActivePort")), 15000); const port = fs.readFileSync(path.join(prof, "DevToolsActivePort"), "utf8").split("\n")[0], tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"), ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r)
        let id = 0; const wait = new Map(), wrong = [], asked = new Set(), hear = {}; ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { wait.get(d.id)(d); wait.delete(d.id) } if (hear[d.method]) hear[d.method](d.params); if (d.method === "Runtime.exceptionThrown") wrong.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); if (d.method === "Log.entryAdded" && d.params.entry.level === "error") wrong.push(d.params.entry.text + " " + (d.params.entry.url || "")); if (d.method === "Network.requestWillBeSent") asked.add(d.params.request.url) }
        const cdp = (method, params = {}) => new Promise(r => { wait.set(++id, r); ws.send(JSON.stringify({id, method, params})) }), js = async t => { const r = await cdp("Runtime.evaluate", {expression: t, awaitPromise: true, returnByValue: true, userGesture: true}); if (r.result.exceptionDetails) throw new Error(t.slice(0, 80) + ": " + JSON.stringify(r.result.exceptionDetails.exception?.description)); return r.result.result.value }
        for (const d of ["Page", "Runtime", "Log", "Network"]) await cdp(d + ".enable"); await cdp("Emulation.setTouchEmulationEnabled", {enabled: true})
        const size = async (w, h) => { await cdp("Emulation.setDeviceMetricsOverride", {width: w, height: h, deviceScaleFactor: 2, mobile: true, screenOrientation: {type: w > h ? "landscapePrimary" : "portraitPrimary", angle: w > h ? 90 : 0}}); await sleep(250) }
        const touch = (type, ...p) => cdp("Input.dispatchTouchEvent", {type, touchPoints: p.map(([x, y], id) => ({x, y, id}))}), tap = async (x, y, ms = 500) => { await touch("touchStart", [x, y]); await sleep(40); await touch("touchEnd"); await sleep(ms) }
        const mid = q => js(`(() => { const b = (${q}).getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2] })()`)
        const secret = randomBytes(32).toString("hex"); await until(() => read("phone_state.json").state === "on"); fs.writeFileSync(file("phone_ask.json"), JSON.stringify({pair: secret, until: Date.now() / 1000 + 300})); event("Phone"); await until(() => read("phone_state.json").until > 0)
        const base = `http://${read("phone_state.json").ip}:${read("phone_state.json").port}/`
        return {file, read, event, config, cdp, js, size, touch, tap, mid, wrong, asked, hear, secret, base, close: async () => { ws.close(); await close() }}
    } catch (e) { await close(); throw e }
}
