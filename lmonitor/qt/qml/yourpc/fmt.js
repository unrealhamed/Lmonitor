.pragma library
// Number texts of the Your PC page. Unknown (null) always shows "—" (never a guess).
var DASH = "—"
function known(v) { return v !== null && v !== undefined && !isNaN(v) }
function temp(v) { return known(v) ? Math.round(v) + " °C" : DASH }
function deg(v) { return known(v) ? Math.round(v) + "°" : DASH }        // on the drawing: short
function pct(v) { return known(v) ? Math.round(v) + "%" : DASH }
function watts(v) { return known(v) ? Math.round(v) + " W" : DASH }
function ghz(mhz) { return known(mhz) && mhz > 0 ? (mhz / 1000).toFixed(2) + " GHz" : "" }
function gb(v, d) { return known(v) ? v.toFixed(d === undefined ? 1 : d) + " GB" : DASH }
function size(gbv) { return !known(gbv) ? "" : gbv >= 1000 ? (gbv / 1000).toFixed(gbv >= 10000 ? 0 : 1).replace(/\.0$/, "") + " TB" : Math.round(gbv) + " GB" }
function rpm(v) { if (!known(v)) return DASH
                  var s = String(Math.round(v)); return (s.length > 3 ? s.slice(0, -3) + " " + s.slice(-3) : s) + " rpm" }
function mbs(v) { return known(v) ? (v >= 100 ? Math.round(v) : v.toFixed(1)) + " MB/s" : DASH }
// a drive's type as Windows reports it (hw_ident.drive_kind); an unknown one is just "Drive" - never a guessed "SSD"
function driveLabel(k) { return k === "nvme" ? "NVMe" : k === "hdd" ? "HDD" : k === "sata_ssd" ? "SSD" : k === "emmc" ? "eMMC" : "Drive" }
// the battery: rate with its sign (+ charging, - discharging, 0 = nothing flows), Wh, health
function rateW(v) { return known(v) ? (v > 0.05 ? "+" : v < -0.05 ? "−" : "") + Math.abs(v).toFixed(Math.abs(v) < 10 && v !== 0 ? 1 : 0) + " W" : DASH }
function wh(v) { return known(v) ? v.toFixed(v < 100 ? 1 : 0) + " Wh" : DASH }
function batHealth(live, hw) { return live && known(live.health) ? live.health : hw && known(hw.health) ? hw.health : null }
function join(a) { return a.filter(function (x) { return x !== "" && x !== null && x !== undefined }).join(" · ") }
function avg(a) { if (!a || !a.length) return null; var s = 0; for (var i = 0; i < a.length; ++i) s += a[i]; return s / a.length }
function duration(secs) { if (!known(secs)) return ""
                          var h = Math.floor(secs / 3600), m = Math.round(secs % 3600 / 60)
                          return h ? h + " h " + m + " min" : m + " min" }
function shortGpu(n) { return (n || "").replace(/^(NVIDIA|AMD|Intel\(R\)|Intel)\s+/i, "").replace(/^GeForce\s+/i, "").replace(/\s+GPU$/i, "") }
function cpuModel(c) { return c && c.model ? (c.brand === "RYZEN" ? "Ryzen " : /^ultra/i.test(c.model) ? "Core " : "Core ") + c.model : (c ? c.name : "") }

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
// the memory modules as they are: "2 × 8 GB", or "8 + 16 GB" when they differ; "" when a size is not reported
function sticks(list) {
    var g = (list || []).map(function (s) { return s.gb })
    if (!g.length || g.some(function (v) { return !known(v) })) return g.length ? g.length + " ×" : ""
    return g.every(function (v) { return v === g[0] }) ? g.length + " × " + g[0] + " GB" : g.join(" + ") + " GB"
}
