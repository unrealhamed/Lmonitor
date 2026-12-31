// "What uses the most" on the phone's map: off, on, next to a game with safe mode; the answers go to tests/test_phase137.py, which holds them against Windows' own numbers.
// node tops.mjs <data folder> <core name> <python> <poke.py> <pictures folder>
import fs from "node:fs"
import path from "node:path"
import {open, sleep, until} from "./web.mjs"
const [dir, core, py, poke, out] = process.argv.slice(2), say = (k, v) => console.log(JSON.stringify({[k]: v})); let web = null
try {
    web = await open(dir, core, py, poke); const {config, cdp, js, size, wrong, secret, base} = web, shot = async n => { const r = await cdp("Page.captureScreenshot", {format: "png"}); fs.mkdirSync(out, {recursive: true}); fs.writeFileSync(path.join(out, n + ".png"), Buffer.from(r.result.data, "base64")) }
    await size(390, 844); await cdp("Page.navigate", {url: base + "#p=" + secret}); await until(() => js(`!!(window.app && typeof now !== "undefined" && now && view && mapData)`).catch(() => false), 20000); await js(`go("map")`); await sleep(700)
    const there = () => until(() => js(`!!(Tops.a && !Tops.a.wait)`), 6000), text = () => js(`document.querySelector(".topbox").innerText`)
    await js(`pick("ram")`); await there(); say("off", {a: await js("Tops.a"), text: await text()}); await js(`P.map.scrollTop = 1e5`); await sleep(300); await shot("tops_off")
    say("off_at", Date.now() / 1000); await config({phone_apps: true}); await sleep(5500); await js("Tops.go()"); await until(() => js("!!(Tops.a && Tops.a.top)"), 8000); say("ram", await js("Tops.a.top")); await sleep(600); await js(`P.map.scrollTop = 1e5`); await sleep(300); await shot("tops_ram"); say("ram_text", await text())
    const y = () => js(`document.querySelector(".rail").getBoundingClientRect().top + P.map.scrollTop`), y0 = await y(); await js(`pick("cpu")`); await sleep(50); const y1 = await y(); await until(() => js("!!(Tops.a && Tops.a.top)"), 8000); say("cpu", await js("Tops.a.top")); say("still", [y1, await y()]); await js(`P.map.scrollTop = 1e5`); await shot("tops_cpu")
    await js(`pick("gpu")`); await until(() => js("!!(Tops.a && !Tops.a.wait)"), 8000); say("gpu", await js("Tops.a")); await js(`P.map.scrollTop = 1e5`); await sleep(500); await shot("tops_gpu"); await js(`[...document.querySelectorAll(".topbox .seg button")][1].click()`); await until(() => js("!!(Tops.a && Tops.key() === 'vram' && !Tops.a.wait)"), 8000); say("vram", await js("Tops.a")); await sleep(500); await shot("tops_vram")
    say("open", Date.now() / 1000); await sleep(9000); say("shut", Date.now() / 1000); await js(`pick(null)`); const n = await js(`Tops.run`); await sleep(8000); say("asks no more", await js(`Tops.run`) === n && !await js("Tops.part")); say("idle", Date.now() / 1000); await sleep(9000); say("end", Date.now() / 1000)
    await config({language: "fa"}); await until(() => js("fa"), 5000); await js(`pick("gpu")`); await until(() => js("!!(Tops.a && !Tops.a.wait)"), 8000); await js(`P.map.scrollTop = 1e5`); await sleep(500); await shot("tops_fa"); await js(`Tops.a = {hush: true}; Tops.fill(); clearTimeout(Tops.timer)`); await sleep(100); await shot("tops_hush"); await js(`pick(null)`); await sleep(9000); say("again", Date.now() / 1000); say("wrong", wrong)
} catch (e) { console.error(e) ; process.exitCode = 1 } finally { if (web) await web.close() }
