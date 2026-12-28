.pragma library
// Number texts of the Your PC page. Unknown (null) always shows "—" (never a guess).
var DASH = "—"
function known(v) { return v !== null && v !== undefined && !isNaN(v) }
function temp(v) { return known(v) ? Math.round(v) + " °C" : DASH }
function deg(v) { return known(v) ? Math.round(v) + "°" : DASH }        // on the drawing: short
function pct(v) { return known(v) ? Math.round(v) + "%" : DASH }
function watts(v) { return known(v) ? Math.round(v) + " W" : DASH }
function mhz(v, about) { return known(v) && v > 0 ? (about ? "~" : "") + Math.round(v) + " MHz" : "" }     // one form of a clock on every page; about: Windows' own value, not the sensor's
function gb(v, d) { return known(v) ? v.toFixed(d === undefined ? 1 : d) + " GB" : DASH }
function size(gbv) { return !known(gbv) ? "" : gbv >= 1000 ? (gbv / 1000).toFixed(gbv >= 10000 ? 0 : 1).replace(/\.0$/, "") + " TB" : Math.round(gbv) + " GB" }
function rpm(v) { return known(v) ? Math.round(v) + " rpm" : DASH }
// every fan of the PC in one text, the same on every page (1.41.1): "2500 / 2800 rpm"; more than three: "800 - 1400 rpm"
function fans(a) {
    a = (a || []).filter(known).map(Math.round)
    if (!a.length) return DASH
    return (a.length > 3 ? Math.min.apply(null, a) + " - " + Math.max.apply(null, a) : a.join(" / ")) + " rpm"
}
// the small capitals of a label; a name with its own capitals keeps them ("NVMe", "eMMC", 1.41.1)
function caps(s) { return String(s).split(" ").map(function (w) { return /[A-Z].*[A-Z]/.test(w) ? w : w.toUpperCase() }).join(" ") }
function mbs(v) { return known(v) ? (v >= 100 ? Math.round(v) : v.toFixed(1)) + " MB/s" : DASH }
// a drive's type as Windows reports it (hw_ident.drive_kind); an unknown one is just "Drive" - never a guess.
// One rule for the drawing, its panel, the detail pictures and Hardware.
function driveLabel(k) { return k === "nvme" ? "NVMe" : k === "hdd" ? "HDD" : k === "sata_ssd" ? "SATA SSD" : k === "sata_m2" ? "SATA M.2" : k === "emmc" ? "eMMC" : "Drive" }
function driveType(d) { var k = d ? d.kind : ""                            // in full, for a line of text
                        return k === "nvme" ? "NVMe SSD" : k === "sata_m2" ? (d.form === "mSATA" ? "mSATA SSD" : "M.2 SATA SSD") : k === "sata_ssd" ? "SATA SSD"
                             : k === "hdd" ? "Hard drive" : k === "emmc" ? "eMMC" : k === "usb" ? "USB drive" : d && d.media === "SSD" ? "SSD" : "Drive" }
function isM2(d) { return d.kind === "nvme" || d.kind === "sata_m2" }
// which part of the drawing a drive is (and which detail picture opens)
function drivePart(d) { return ({nvme: "nvme", sata_m2: "m2sata", sata_ssd: "ssd", hdd: "hdd"})[d.kind] || "drive" }
function isSystem(d) { return (d.letters || []).indexOf("C:") >= 0 }
function driveList(hw) {                 // the drives inside the PC, the system drive first
    var l = ((hw || {}).drives || []).filter(function (d) { return d.kind !== "usb" })
    return l.filter(isSystem).concat(l.filter(function (d) { return !isSystem(d) }))
}
function driveOf(hw, part) { return driveList(hw).filter(function (d) { return drivePart(d) === part })[0] || {} }
// the battery: rate with its sign (+ charging, - discharging, 0 = nothing flows), Wh, health
function rateW(v) { return known(v) ? (v > 0.05 ? "+" : v < -0.05 ? "−" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 && v !== 0 ? 1 : 0) + " W" : DASH }
function wh(v) { return known(v) ? v.toFixed(v < 100 ? 1 : 0) + " Wh" : DASH }
function batHealth(live, hw) {              // one health for every page: what it holds now against new, never over 100
    var l = live || {}, h = hw || {}, f = l.full_wh || h.full_wh, d = l.design_wh || h.design_wh
    var v = f && d ? f / d * 100 : known(l.health) ? l.health : known(h.health) ? h.health : null
    return v === null ? null : Math.min(100, Math.round(v))
}
// the newest reading over the once-a-second one; map: {use: "g_use", ...}
function over(base, fast, map) { var o = Object.assign({}, base || {}); for (var k in map) if (fast && known(fast[map[k]])) o[k] = fast[map[k]]; return o }
function join(a) { return a.filter(function (x) { return x !== "" && x !== null && x !== undefined }).join(" · ") }
function avg(a) { if (!a || !a.length) return null; var s = 0; for (var i = 0; i < a.length; ++i) s += a[i]; return s / a.length }
function duration(secs) { if (!known(secs)) return ""
                          var all = Math.round(secs / 60), h = Math.floor(all / 60), m = all % 60
                          return !h ? m + " min" : m ? h + " h " + m + " min" : h + " h" }
function shortGpu(n) { return (n || "").replace(/^(NVIDIA|AMD|Intel\(R\)|Intel)\s+/i, "").replace(/^GeForce\s+/i, "").replace(/\s+GPU$/i, "") }
// the power supply: as it names itself over USB, else as the PC's firmware describes it
function psuName(live, hw) { return live && live.name ? live.name : hw ? [hw.maker, hw.model || hw.name].filter(Boolean).join(" ") : "" }
// as written on the card itself: "RX 580"
function cardName(n) { return shortGpu(n).replace(/^Radeon\s+(\(TM\)\s+)?/i, "").replace(/\s+Series$/i, "") }
function cpuModel(c) { return c && c.model ? (c.brand === "RYZEN" ? "Ryzen " : "Core ") + c.model : (c ? c.name : "") }

// "1 640 rpm" at c = 0.5 -> "820 rpm": the first number of a text counts up (0..1)
function counted(v, c) {
    v = String(v)
    if (c >= 1) return v
    var m = /^([^0-9]*)([0-9](?:[0-9.,]| (?=[0-9]))*)(.*)$/.exec(v)
    if (!m) return v
    var raw = m[2].replace(/[ ,]/g, ""), target = parseFloat(raw)
    if (!isFinite(target)) return v
    var dec = (raw.split(".")[1] || "").length
    var e = 1 - Math.pow(1 - c, 3)
    var n = (target * e).toFixed(dec)
    if (m[2].indexOf(" ") >= 0 && target >= 1000) { var s = String(Math.round(target * e)); n = s.length > 3 ? s.slice(0, -3) + " " + s.slice(-3) : s }
    return m[1] + n + m[3]
}

// The heatsink has no sensor: estimated from each chip's temperature minus the drop across the
// chip -> heatsink contact (power x a typical thermal resistance: CPU ~0.32, GPU ~0.14 deg C per
// watt). The warmer of the two is the heatsink's (they share it on laptops). null when unknown.
function heatsink(cpuT, cpuW, gpuT, gpuW) {
    var a = known(cpuT) ? cpuT - (known(cpuW) ? cpuW * 0.32 : 0) : null
    var b = known(gpuT) ? gpuT - (known(gpuW) ? gpuW * 0.14 : 0) : null
    var v = a === null ? b : b === null ? a : Math.max(a, b)
    return v === null ? null : Math.round(v)
}
// fan speed -> turns a second on the drawing: 0.5 .. 2; not reported: a slow even turn; 0 = the fan really stands still
// How fast a drawn fan turns, in turns a second (full: the speed of a fast fan of its kind). Never more than 0.8: with 48 pictures a second a
// blade then moves less than a quarter of the way to the next one. Faster, the eye loses the blade and sees jumps (2 turns: even backwards).
function fanRps(rpm, full) { return !known(rpm) ? 0.4 : rpm <= 0 ? 0 : Math.min(0.8, 0.25 + 0.55 * rpm / (full || 6000)) }
// where the air of the i-th fan leaves, from the laptop's map (chassis.json: fins = at the back, side_fins = at a side);
// right: the drawing is the mirror image (its closed side is on the left)
function fanExits(lay, i) {
    var l = lay || {}, fan = (l.fans || [])[i], fins = l.fins || [], sides = l.side_fins || []
    if (!fan) return {back: true, side: false, right: i > 0}
    var mid = l["case"] ? l["case"][0] + l["case"][2] / 2 : 300, x = fan[0]
    var back = fins.some(function (r) { return x > r[0] - 20 && x < r[0] + r[2] + 20 })
    var own = sides.filter(function (r) { return (r[0] + r[2] / 2 > mid) === (x > mid) })[0] || (back ? null : sides[0])
    return {back: back || !own, side: !!own, right: own ? own[0] + own[2] / 2 > mid : x > mid}
}
// ASUS TUF of the 507 generation (FX507 / FA507): its bottom and its fan are drawn as they are
function tuf507(hw) {
    var s = (hw || {}).system || {}
    return ((hw || {}).chassis || {}).key === "asus-tuf-f15" && /F[AX]507/i.test([s.model, s.label, s.board, s.version, s.sku].join(" "))
}
// the memory modules as they are: "2 × 8 GB", or "8 + 16 GB" when they differ; "" when a size is not reported
function sticks(list) {
    var g = (list || []).map(function (s) { return s.gb })
    if (!g.length || g.some(function (v) { return !known(v) })) return g.length ? g.length + " ×" : ""
    return g.every(function (v) { return v === g[0] }) ? g.length + " × " + g[0] + " GB" : g.join(" + ") + " GB"
}
