import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../yourpc/fmt.js" as F

// Hardware > PC cooling. The test first; under the "ready?" card, does this PC still cool as at first (components/CoolingNow.qml,
// 1.42.0), beside the saved tests. The cooling test (1.41.0; smart since 1.41.1, engine/coolingtest.py + coolingsmart.py): a full load on the
// processor, the graphics card or both that ends by itself when the temperature stands still (or runs until the
// person stops it), then two minutes of cooling down. 1.42.0: before a test there are two cards - the choices in their order
// (what, how long, a name) and beside them "ready?" with the start button, always in view. Is the PC ready for a fair test (mains power,
// power mode, busy programs, idle temperature). While it runs: the time left, the three phases, each loaded part
// live and a live chart (temperature / speed / power / fans) with its numbers above it and one sentence under it
// (engine/coolingview.py; every number stands in one place only). After it: a score against this PC's first test
// under the same conditions, why, what held it back, what to do, the last similar test. Saved tests carry tags
// and stand side by side; compare / select / delete are in their right-click menu (1.43.0). It stops at 95 °C (processor) / 90 °C (graphics card) or on any error. It only
// reads: no fan, clock or power setting is touched.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.cooling
    // The saved tests and the "ready?" check have a signal of their own (1.44.0): before, every reading - one a second, also while
    // nothing ran - built every saved test's row and the open result again, and a click in that moment was lost. What stays the
    // same is a text or a number here, not a list: a list from the engine counts as new each time.
    readonly property var saved: tools.coolingSaved
    readonly property string tagKey: (d.tags || []).join("\n")
    readonly property string markKey: (d.mark_names || []).join("\n")
    readonly property bool heavy: d.heavy !== false
    function listOf(key) { return key === "" ? [] : key.split("\n") }
    readonly property bool running: d.state === "running"
    // the test just ended: its result takes the page's place; Back (Main.qml: innerBack) returns to the start of a new test
    property bool showRes: false
    readonly property bool inner: showRes && !running && res !== null
    function innerBack() { showRes = false; seen = null; flick.contentY = openedAt; openedAt = 0 }
    onRunningChanged: { axis = axisTo; seen = null; openedAt = 0; showRes = !running && !!d.result; flick.contentY = 0; if (showRes) tools.coolingUnseen() }
    // a saved test, opened again from the list below (null: the test that just ended)
    property var seen: null
    property real openedAt: 0                    // where the list stood: Back returns there
    function openSaved(w) {
        if (running) return                      // the chart belongs to the running test
        var x = tools.coolingOpen(w)
        if (!x.result) return
        if (!inner) openedAt = flick.contentY
        seen = x; showRes = true; flick.contentY = 0
        if (chartKinds.indexOf(chartKind) < 0) chartKind = "temp"
    }
    readonly property var src: seen || d
    readonly property var res: src.result || null
    readonly property var lv: d.live || ({})
    property string kind: "cpu"                  // what to test: cpu / gpu / both
    // 1.41.1: a part that cannot be tested here (no temperature) is not left picked: the first that can is
    function fixKind() { if (!can(kind)) kind = can("cpu") ? "cpu" : can("gpu") ? "gpu" : kind }
    onDChanged: { fixKind(); if (seen) { var x = tools.coolingOpen(seen.result.when); if (x.result) seen = x; else innerBack() } }
    // a test that ended while another page was open: its result, or why it stopped, stands here once
    Component.onCompleted: { fixKind(); if (!running && d.result && tools.coolingUnseen()) showRes = true }
    property var picks: []                       // two to four saved tests of one kind to compare (their "when")
    property bool comparing: false               // "Compare" mode: pick them
    readonly property string pickKind: { var x = saved.filter(function (t) { return t.when === page.picks[0] })[0]; return x ? x.kind || "cpu" : "" }
    readonly property bool many: !!cmp.items     // three or four
    readonly property var lineColors: many ? [Tokens.sub, Tokens.cyan, Tokens.orange, Tokens.violet] : []
    function flipCompare(w) { picks = picks.indexOf(w) >= 0 ? picks.filter(function (x) { return x !== w }) : picks.length < 4 ? picks.concat([w]) : picks }
    // a text of the engine about three or four tests: {0} is the name of the first one...
    // (each name stands apart from the numbers beside it, or "TEST 2: 5" would read as one piece in Persian)
    function apart(name) { return Tr.rtl ? "\u200f\u2068" + name + "\u2069\u200f" : "\u2068" + name + "\u2069" }
    function named(p) {
        if (!p) return ""
        return (Tr.lang === "fa" ? p[1] : p[0]).split(/\{(\d)\}/).map(function (t, i) { return i % 2 ? page.apart(page.title((page.cmp.items || [])[t])) : Tr.line(t) }).join("")
    }
    property bool selecting: false               // "Select" mode: pick saved tests to delete (like Sessions)
    property var picked: ({})                    // "when" -> true
    readonly property string runKind: running ? (d.kind || "cpu") : (res ? (res.kind || "cpu") : kind)
    readonly property bool cpuOn: runKind !== "gpu"
    readonly property bool gpuOn: runKind !== "cpu"
    function can(k) { return k === "cpu" ? d.has_temp !== false : k === "gpu" ? d.has_gpu_temp !== false : (d.has_temp !== false && d.has_gpu_temp !== false) }
    function togglePick(w) { var o = Object.assign({}, picked); if (o[w]) delete o[w]; else o[w] = true; picked = o }
    function pickedList() { return Object.keys(picked).map(function (x) { return parseFloat(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    function endCompare() { comparing = false; picks = [] }
    property var menuOf: null                    // the saved test whose menu is open
    function rowMenu(x, it, mx, my) { if (selecting || comparing) return; menuOf = x; testMenu.openAt(it, mx, my) }
    function deg(v) { return F.known(v) ? Tr.line(Math.round(v) + " °C") : "—" }
    // how warm the tested parts were before it started
    function before(r) {
        var i = r.cond.idle || {}
        return r.kind === "both" ? !F.known(i.c) && !F.known(i.g) ? "—" : Tr.line("CPU " + deg(i.c) + " · GPU " + deg(i.g)) : deg(i[r.kind === "gpu" ? "g" : "c"])
    }
    function mhz(v) { return F.mhz(v) || "—" }
    function sgn(v, u) { return F.known(v) ? Tr.line((v > 0 ? "+" : "") + Math.round(v) + u) : "—" }
    function both(p) { return p ? (Tr.lang === "fa" ? Tr.line(p[1]) : p[0]) : "" }              // the engine's texts carry both languages
    function when(x) { return x ? Tr.date(x.when || 0, true, true) : "" }
    function title(x) { return x ? (x.name || when(x)) : "" }                                    // a test without a name is known by its date
    function mode(x) { return x && (x.plan || x.slider) ? Tr.t(x.plan || "") + (x.slider === "best" ? " · " + Tr.t("best performance") : x.slider === "saver" ? " · " + Tr.t("power saver") : "") : Tr.t("Unknown") }
    function fanText(f) { return !f || f.state === "unknown" ? Tr.t("Not reported") : f.state === "zero" ? Tr.t("Shows 0 rpm") : Tr.line(f.end + " rpm") }
    // fans that turned as fast before the test had no way up: said in words, not with a dash (1.44.0)
    function fansRow(f) { return f && F.known(f.secs) ? ["Fans reached full speed after", Tr.line(clock(f.secs))]
                               : f && f.state === "ok" && F.known(f.idle) && F.known(f.end) ? ["Fan speed", Tr.t("The same from the start")] : ["Fans reached full speed after", "—"] }
    function pct(x) { return x && F.known(x.pct) ? x.pct + "%" : "" }
    function cmpRow(label, k, u, better) { var a = cmp.a || {}, b = cmp.b || {}, f = function (v) { return F.known(v) ? Tr.line(Math.round(v) + u) : "" }
                                           return [label, f(a[k]), f(b[k]), F.known(a[k]) && F.known(b[k]) ? Math.round(b[k]) - Math.round(a[k]) : "", better, u, a[k]] }
    readonly property var pre: tools.coolingPre
    readonly property var idle: pre.idle || ({})
    // 1.41.1: the idle temperature is watched for 15 readings; when none comes the page says so instead of waiting for ever
    property int idleWait: 0
    // 1.47.0: the number stands there with the first reading; only the word on whether it is steady needs six of them (before, the row hid it for so long)
    readonly property bool idleSeen: kind === "both" ? F.known(idle.c) || F.known(idle.g) : F.known(kind === "gpu" ? idle.g : idle.c)
    readonly property bool idleOpen: !running && (idle.stable === undefined || idle.stable === null || !idleSeen)
    readonly property bool idleOut: idleOpen && !idleSeen && idleWait >= 45
    onIdleOpenChanged: idleWait = 0
    Timer { interval: 1000; repeat: true; running: page.visible && page.idleOpen && !page.idleOut; onTriggered: page.idleWait += 1 }
    // a difference the eye may trust: over 2 °C / 3 % (the rule of the Sessions comparison), else about the same
    function real(row) { var v = row[3], from = row[6] || 0; return row[5] === " °C" ? Math.abs(v) > 2 : row[5] === " MHz" ? from > 0 && Math.abs(v / from) >= 0.03 : Math.abs(v) >= 3 }
    property var tags: []                        // picked for the next test
    function flipTag(t) { var a = tags.slice(), i = a.indexOf(t); if (i < 0) a.push(t); else a.splice(i, 1); tags = a }
    function clock(s) { s = Math.max(0, Math.round(s))
                        if (s >= 3600) return Math.floor(s / 3600) + ":" + ("0" + Math.floor(s % 3600 / 60)).slice(-2) + ":" + ("0" + s % 60).slice(-2)
                        return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function heat(v) { return !F.known(v) ? Tokens.sub : v >= 90 ? Tokens.danger : v >= 80 ? Tokens.warn : v >= 65 ? Tokens.orange : Tokens.good }
    function scoreColor(s) { return !F.known(s) ? Tokens.dim : s >= 80 ? Tokens.good : s >= 60 ? Tokens.accent : s >= 40 ? Tokens.warn : Tokens.danger }
    // how a test stands to this PC's baseline: the words (CoolingSmart.standing) and one colour for each answer
    function vsText(rel, short) { return rel && rel.vs ? both(short ? rel.vs.short : rel.vs.text) : "—" }
    function vsColor(rel) { var t = rel && rel.vs ? rel.vs.tone : ""; return t === "good" ? Tokens.good : t === "warn" ? Tokens.warn : Tokens.sub }
    function kindName(k) { return k === "gpu" ? Tr.t("Graphics card") : k === "both" ? Tr.t("Processor + graphics card") : Tr.t("Processor") }
    // the readings drawn left to right as they come: the rest of the axis waits. Five minutes hold a usual test
    // with its rest; a longer one makes the axis grow with it, bit by bit (a minute at a time made the line jump back)
    readonly property real span: src.span || 0
    // Once the end is known (steady, cooling down) the axis ends there, like the ring: both are full at the same moment
    readonly property real axisTo: running && F.known(d.axis) ? Math.max(d.axis, span) : Math.max(300, span + 5)
    property real axis: 300
    onAxisToChanged: if (Motion.still || !running || !page.visible) axis = axisTo
    readonly property int secs: d.secs || 0
    readonly property bool endless: d.endless === true       // 1.41.1: no time limit - until the person stops it
    property bool pickEndless: false
    // the time as the chart and the ring draw it: one steady clock a little behind the readings, so there is always a
    // next point to draw towards (an animation restarted by every reading stopped and went)
    property real shown: 0
    property real ringV: 0
    readonly property real ringTo: F.known(d.left) ? Math.min(1, shown / Math.max(1, secs + d.left)) : 1
    function step(dt) {
        var gap = Math.max(0, span - 1.2) - shown
        shown = gap > 6 || gap < -2 ? shown + gap : Math.min(Math.max(span, shown), shown + dt * Math.max(0, Math.min(3, 1 + gap * 0.4)))
        ringV += (ringTo - ringV) * Math.min(1, dt * 5)
        if (axis !== axisTo) axis = Math.abs(axisTo - axis) < 0.5 ? axisTo : axis + (axisTo - axis) * Math.min(1, dt * 4)
    }
    // The line moves about 3 dots a second: 15 small steps draw it as evenly as 60 (1.44.0, before the window was drawn some 47
    // times a second for the whole test). Every frame only while the axis or the ring has a way to go (a phase begins).
    readonly property bool stepping: running && visible && !Motion.still
    readonly property bool hurry: Math.abs(axisTo - axis) > axis * 0.03 || Math.abs(ringTo - ringV) > 0.04
    FrameAnimation { running: page.stepping && page.hurry; onTriggered: page.step(Math.min(0.1, frameTime)) }
    Timer { property real last: 0
            interval: 66; repeat: true; running: page.stepping && !page.hurry
            onRunningChanged: last = 0
            onTriggered: { var t = Date.now(); page.step(last ? Math.min(0.2, (t - last) / 1000) : 0.066); last = t } }
    onSpanChanged: if (Motion.still) { shown = span; ringV = ringTo }
    // a finished chart ends at its last point: a saved line can stop a few seconds before the test did
    readonly property real chartEnd: running ? axis : (src.times || []).length ? src.times[src.times.length - 1] : span
    readonly property int phase: d.phase === "cool" ? 2 : d.phase === "steady" ? 1 : 0
    property string chartKind: "temp"            // the live chart: temp / clk / pow / fan
    readonly property var chartXs: { var all = chartEnd; return all > 0 ? (src.times || []).map(function (t) { return Math.min(1, t / all) }) : [] }
    // the charts there are readings for (a test saved before 1.42.0 kept only its temperature)
    readonly property var chartKinds: running || !seen ? ["temp", "clk", "pow", "fan"] : ["temp", "clk", "pow", "fan"].filter(function (k) {
        return k === "temp" || (k === "fan" ? seen.fans : k === "clk" ? (cpuOn ? seen.clk : seen.gclk) : (cpuOn ? seen.pow : seen.gpow)).length > 0 })
    // the phases a test really kept: without the steady moment only "under load" and "cooling down" are known
    readonly property bool phasesKnown: running || F.known(src.steady)
    // a fan for each part, told apart by its name (most laptops): two lines in the parts' colours; else only the fastest
    readonly property bool twoFans: [src.cfan, src.gfan].every(function (v) { return (v || []).some(function (x) { return F.known(x) }) })
    readonly property var chartSeries: {
        var k = chartKind, c = k === "clk" ? src.clk : k === "pow" ? src.pow : src.line, g = k === "clk" ? src.gclk : k === "pow" ? src.gpow : src.gline
        if (k === "fan") return twoFans ? [src.cfan, src.gfan] : [src.fans || []]
        return cpuOn && gpuOn ? [c || [], g || []] : cpuOn ? [c || []] : [g || []]
    }
    // everything that was read at one moment, for the pointer: the parts under load, the row of the open tab in bold. A row without any reading is left out
    readonly property var moment: {
        var parts = [], on = [], s = src, one = !(cpuOn && gpuOn)
        if (cpuOn) { parts.push([Tr.t("Processor"), Tokens.cpu]); on.push("c") }
        if (gpuOn) { parts.push([Tr.t("Graphics card"), Tokens.gpu]); on.push("g") }
        function row(k, label, unit, c, g, warn) { return {label: Tr.t(label), unit: unit, now: chartKind === k, warn: warn || 0, vals: on.map(function (p) { return (p === "c" ? c : g) || [] })} }
        var rows = [row("temp", "Temperature", " °C", s.line, s.gline, 90)]
        if (gpuOn) rows.push(row("", "Hotspot", " °C", [], s.hots))
        rows.push(row("clk", "Clock", " MHz", s.clk, s.gclk), row("pow", "Power", " W", s.pow, s.gpow))
        if (!twoFans) rows.push({label: Tr.t("Fastest fan"), unit: " rpm", now: chartKind === "fan", vals: [s.fans || []]})
        else if (one) rows.push({label: Tr.t("CPU fan"), unit: " rpm", now: chartKind === "fan", vals: [s.cfan]}, {label: Tr.t("GPU fan"), unit: " rpm", now: chartKind === "fan", vals: [s.gfan]})
        else rows.push(row("fan", "Fans", " rpm", s.cfan, s.gfan))
        if (!one && !twoFans) rows[rows.length - 1].vals.push(s.fans || [])
        return {parts: parts, rows: rows.filter(function (r) { return r.vals.some(function (v) { return v.some(function (x) { return F.known(x) }) }) })}
    }
    // the marks (1.44.0): by hand while it runs, or found by Lmonitor (engine/coolingmarks.py)
    readonly property var marks: running ? d.marks || [] : res ? res.marks || [] : []
    function markName(m) { return m.title ? both(m.title) : (d.mark_names || []).indexOf(m.own) >= 0 || markKnown.indexOf(m.own) >= 0 ? Tr.t(m.own) : m.own }
    // where the level line of mark i ends: at the next mark, or where the load ends (after that it cools down anyway)
    function markEnd(i) {
        var at = marks[i].at, to = running && phase !== 2 ? chartEnd : (src.load_secs || chartEnd)
        marks.forEach(function (m) { if (m.at > at && m.at < to) to = m.at })
        return Math.min(1, to / Math.max(1, chartEnd))
    }
    readonly property bool markable: !running && !!res && F.known(res.score) && (src.times || []).length > 1        // a saved test takes marks later too
    readonly property var markKnown: ["Cooling pad on", "Back of the laptop raised", "Side panel opened", "Fan mode changed", "Room made cooler"]
    // the phases as a band behind the chart
    readonly property var phaseBand: {
        var all = chartEnd, load = Math.min(src.load_secs || 0, chartEnd)
        if (all <= 0) return []
        var st = F.known(src.steady) ? Math.min(src.steady, load) : load
        var o = [[0, st / all, Tokens.orange, 0.7]]
        if (st < load) o.push([st / all, load / all, Tokens.accent, 0.8])
        if (span > load) o.push([load / all, Math.min(1, span / all), Tokens.good, 0.8])
        if (running) o[o.length - 1][1] = 1             // the chart uncovers it together with the line
        return o
    }
    readonly property var phaseNames: F.known(src.steady) || running ? ["Warming up", "Steady", "Cooling down"].filter(function (n, i) { return i !== 1 || (F.known(src.steady) && src.steady < (src.load_secs || 0)) }) : ["Working hard", "Cooling down"]
    readonly property var tab: (src.tabs || ({}))[chartKind] || null
    // the scale fits what was measured: round steps, no large empty part; the temperature always shows its 90° line
    readonly property var scale: {
        var a = [].concat.apply([], chartSeries).filter(function (v) { return F.known(v) }), i
        if (chartKind === "temp") {
            var low = a.length ? Math.min.apply(null, a) : 40, top = a.length && Math.max.apply(null, a) >= 98 ? 110 : 100, from = Math.max(0, Math.floor((Math.min(low, 70) - 3) / 10) * 10), tt = []
            for (i = Math.ceil(from / 20) * 20; i <= top; i += 20) tt.push(i)
            return {lo: from, hi: top, ticks: tt}
        }
        if (!a.length) return {lo: 0, hi: 1, ticks: [0]}
        var mn = Math.min.apply(null, a), mx = Math.max(1, Math.max.apply(null, a)), lo = mn > mx * 0.5 ? mn - Math.max(mx - mn, mx * 0.1) * 0.3 : 0, hi = mx + (mx - lo) * 0.06
        var raw = (hi - lo) / 5, p = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10)), st = p * [1, 2, 2.5, 5, 10].filter(function (x) { return x * p >= raw && (x !== 2.5 || p >= 10) })[0], ts = []
        lo = Math.floor(lo / st) * st; hi = Math.ceil(hi / st) * st
        for (i = 0; lo + i * st <= hi + st / 100; ++i) ts.push(lo + i * st)
        return {lo: lo, hi: hi, ticks: ts}
    }
    readonly property var cmp: picks.length > 1 ? tools.coolingCompare(picks) : ({})

    // a ring: the part of a circle that is done (time, a score)
    component Ring: Canvas {
        id: ring
        property real value: 0
        property color color: Tokens.accent
        property real thick: 10
        onValueChanged: requestPaint()
        onColorChanged: requestPaint()
        onPaint: {
            var c = getContext("2d"); c.reset()
            var r = Math.min(width, height) / 2 - thick / 2, cx = width / 2, cy = height / 2
            c.lineWidth = thick; c.lineCap = "round"
            c.strokeStyle = Tokens.well; c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.stroke()
            if (value > 0) { c.strokeStyle = color; c.beginPath(); c.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, value)); c.stroke() }
        }
    }
    // a number with its unit beside it, small and quiet; it reads left to right in Persian too
    component Num: Row {
        id: nu
        property var value: null
        property string unit: ""
        property real size: 17
        property color tone: Tokens.text
        spacing: 3; layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
        Text { id: nuV; text: F.known(nu.value) ? "\u2066" + Math.round(nu.value) + "\u2069" : "—"; color: F.known(nu.value) ? nu.tone : Tokens.dim
               font.family: nu.size > 30 ? Tokens.fontDisplay : Tokens.font; font.pixelSize: nu.size; font.weight: Font.Bold
               Behavior on color { ColorAnimation { duration: Motion.ms(400) } } }
        Text { visible: F.known(nu.value); y: nu.size > 30 ? 6 : nuV.baselineOffset - baselineOffset; text: nu.unit; color: Tokens.sub; font.family: Tokens.font; font.pointSize: nu.size > 30 ? 13.5 : 9.4 }
    }
    // one part, only what it does right now: the rest of its numbers stand above the chart
    component LivePart: Card {
        id: lp
        property string title: ""
        property string sub: ""
        property bool tested: true
        property var temp: null
        property var rows: []                    // [[label, value, unit], ...]
        property color tone: Tokens.accent
        height: 136
        Rectangle { x: 20; y: 18; width: 3; height: 34; radius: 1.5; color: lp.tone }
        Column { x: 33; y: 14; width: parent.width - 53 - chip.width; spacing: 0
            Text { text: lp.title; color: Tokens.text; font.family: Tokens.font; font.pointSize: 11.2; font.weight: Font.DemiBold }
            Text { width: parent.width; elide: Text.ElideRight; text: lp.sub; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 } }
        Rectangle {                              // hot / warm, or why it is here at all
            id: chip
            readonly property bool warm: lp.tested && F.known(lp.temp) && lp.temp >= 80
            visible: warm || !lp.tested
            anchors.right: parent.right; anchors.rightMargin: 20; y: 18; width: visible ? chipT.implicitWidth + 22 : 0; height: 26; radius: 13
            color: warm ? Tokens.tint(page.heat(lp.temp), 0.13) : Tokens.well
            Text { id: chipT; anchors.centerIn: parent; text: Tr.t(!lp.tested ? "Only to compare" : lp.temp >= 90 ? "Hot" : "Warm"); color: chip.warm ? (lp.temp >= 90 ? Tokens.danger : Tokens.warnText) : Tokens.sub
                   font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold } }
        Num { id: big; x: 20; y: 66; value: lp.temp; unit: "°C"; size: 46; tone: page.heat(lp.temp) }
        Row {
            id: small
            readonly property real from: 20 + Math.max(116, big.width + 22)
            x: from; y: 72; width: parent.width - from - 14
            Repeater { model: lp.rows.length
                Item { id: sm; readonly property var one: lp.rows[index] || ["", null, ""]
                    width: small.width / 3; height: 48
                    Rectangle { visible: index > 0; width: 1; height: parent.height - 4; y: 2; color: Tokens.line }
                    Column { x: index > 0 ? 14 : 0; width: parent.width - x; spacing: 1
                        Text { width: Math.min(implicitWidth, parent.width); elide: Text.ElideRight; text: Tr.t(sm.one[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4
                               InfoDot { visible: sm.one[0] === "Hotspot"; term: visible ? "hotspot" : ""; x: parent.width + 6; anchors.verticalCenter: parent.verticalCenter } }
                        Num { value: sm.one[1]; unit: sm.one[2] } } } }
        }
    }

    // the chart of the running or just finished test: its numbers above it, what they mean under it
    component TestChart: Column {
        id: tc
        spacing: 10
        readonly property bool two: page.chartSeries.length > 1
        Item { width: parent.width; height: 32
            Text { id: tcT; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("During the test"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 11.2; font.weight: Font.DemiBold }
            Row { visible: tc.two; x: tcT.width + 20; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                  Repeater { model: page.chartKind === "fan" ? [[Tokens.cpu, "CPU fan"], [Tokens.gpu, "GPU fan"]] : [[Tokens.cpu, "Processor"], [Tokens.gpu, "Graphics card"]]
                             Row { spacing: 6
                                   Rectangle { width: 10; height: 3; radius: 1.5; color: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                                   Text { text: Tr.t(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 } } } }
            InfoDot { term: ({clk: "mhz", pow: "w", fan: "rpm"})[page.chartKind] || ""; anchors.right: coolSeg.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter }
            Segmented { id: coolSeg; objectName: "coolChart"; anchors.right: parent.right; model: page.chartKinds.map(function (k) { return ({temp: "Temperature", clk: "Clock", pow: "Power", fan: "Fans"})[k] }); index: page.chartKinds.indexOf(page.chartKind)
                        onPicked: function (i) { page.chartKind = page.chartKinds[i] } }
        }
        Row {                                    // the numbers of this tab
            id: stats
            objectName: "coolStats"
            readonly property var list: page.tab ? page.tab.stats : []
            visible: list.length > 0; width: parent.width; height: visible ? 66 : 0
            Repeater { model: stats.list.length
                Item { id: it; readonly property var one: stats.list[index] || ({part: "", label: ""})
                    width: Math.min(190, stats.width / Math.max(1, stats.list.length)); height: 66
                    Rectangle { visible: index > 0; width: 1; height: 58; y: 4; color: Tokens.line }
                    Column { x: index > 0 ? 18 : 0; width: parent.width - x - 6; spacing: 1
                        Row { width: parent.width; spacing: 6
                              Rectangle { id: stDot; visible: it.one.part !== ""; width: visible ? 8 : 0; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: it.one.part === "gpu" ? Tokens.gpu : Tokens.cpu }
                              Text { width: Math.min(implicitWidth, parent.width - (stDot.visible ? 14 : 0)); elide: Text.ElideRight; text: Tr.t(it.one.label); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 } }
                        Num { value: it.one.v; unit: it.one.u }
                        Text { visible: !!it.one.sub; width: parent.width; elide: Text.ElideRight; text: it.one.sub ? page.both(it.one.sub) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 } } } }
        }
        PlainChart { objectName: "coolPlot"; z: 2; width: parent.width; height: 184; menus: page.running || page.markable; onAsked: function (f, m, mx, my) { markMenu.at(this, mx, my, f * page.chartEnd, m >= 0 ? page.marks[m] : null) }
                     moment: page.moment      // (z: what stands under the pointer may reach over the lines below)
                     markTints: page.chartKind === "temp" ? [Tokens.orange, Tokens.good] : []; tellFrom: page.chartKind === "temp" ? 2 : 0
                     marks: page.marks.map(function (m, i) { return {at: Math.min(1, m.at / Math.max(1, page.chartEnd)), to: page.markEnd(i), auto: m.auto, title: page.markName(m), text: page.both(m.text)} })
                     reveal: page.running ? Math.min(1, page.shown / page.axis) : 1; xs: page.chartXs; span: page.chartEnd
                     lo: page.scale.lo; hi: page.scale.hi; ticks: page.scale.ticks
                     level: page.chartKind === "temp" ? 90 : -1; levelColor: Tokens.danger; levelText: page.chartKind === "temp" ? Tr.line(Tr.t("90° hot")) : ""
                     warnFrom: page.chartKind === "temp" ? 90 : -1; warnText: Tr.t("Over the hot line")
                     unit: page.chartKind === "temp" ? " °C" : page.chartKind === "clk" ? " MHz" : page.chartKind === "pow" ? " W" : " rpm"
                     series: page.chartSeries; states: page.phaseBand; stateNames: page.phaseNames; fill: page.chartKind !== "fan" || !page.twoFans       // two fans turn nearly alike: a fill would tint the other line
                     names: page.chartKind !== "fan" ? (page.cpuOn && page.gpuOn ? [Tr.t("Processor"), Tr.t("Graphics card")] : [Tr.t(page.cpuOn ? "Processor" : "Graphics card")]) : page.twoFans ? [Tr.t("CPU fan"), Tr.t("GPU fan")] : [Tr.t("Fastest fan speed")]
                     colors: page.chartKind === "fan" ? (page.twoFans ? [Tokens.cpu, Tokens.gpu] : [Tokens.accent]) : page.cpuOn ? [Tokens.cpu, Tokens.gpu] : [Tokens.gpu] }
        Row { visible: !page.running; spacing: 14      // while it runs the three phases stand at the top
              Repeater { model: page.phasesKnown ? [[Tokens.orange, "Warming up"], [Tokens.accent, "Steady"], [Tokens.good, "Cooling down"]] : [[Tokens.orange, "Working hard"], [Tokens.good, "Cooling down"]]
                         Row { spacing: 6
                               Rectangle { width: 10; height: 10; radius: 3; color: modelData[0]; opacity: 0.8; anchors.verticalCenter: parent.verticalCenter }
                               Text { text: Tr.t(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 } } } }
        Column {                                 // the marks: when, what, and what it did
            objectName: "coolMarks"
            visible: page.marks.length > 0; width: parent.width; spacing: 6
            Repeater { model: page.marks.length
                Rectangle {
                    id: mr
                    readonly property var one: page.marks[index] || ({at: 0, own: "", text: null})
                    readonly property color tone: mr.one.tone === "good" ? Tokens.good : mr.one.tone === "warn" ? Tokens.warn : Tokens.sub
                    width: parent.width; height: Math.max(46, mrC.height + 14); radius: 10; color: mrMa.containsMouse ? Qt.tint(Tokens.well, Tokens.fg(0.05)) : Tokens.well
                    Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 26; height: 26; radius: 13; color: Tokens.tint(mr.one.auto ? Tokens.good : Tokens.accent, 0.18)
                                Icon { anchors.centerIn: parent; name: mr.one.auto ? "cool" : "star"; size: 14; color: mr.one.auto ? Tokens.good : Tokens.accent } }
                    Text { x: 50; anchors.verticalCenter: parent.verticalCenter; text: "\u2066" + page.clock(mr.one.at) + "\u2069"; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 }
                    Column { id: mrC; x: 100; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 14; spacing: 1
                        Text { width: parent.width; elide: Text.ElideRight; text: page.markName(mr.one); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold }
                        Text { width: parent.width; wrapMode: Text.WordWrap; text: page.both(mr.one.text); color: mr.one.tone === "good" ? Tokens.good : mr.one.tone === "warn" ? Tokens.warnText : Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2 } }
                    MouseArea { id: mrMa; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.RightButton; onClicked: function (m) { markMenu.at(mr, m.x, m.y, mr.one.at, mr.one) } }
                } }
        }
        Text {                                   // nobody finds a right click by himself
            objectName: "coolMarkHint"
            visible: page.running || page.markable; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2
            text: page.marks.length ? Tr.t(page.chartKind === "temp" ? "The two numbers at a mark: the temperature at that moment, then what it became. Orange means hotter, green means cooler." : "The two numbers at a mark: the value at that moment, then what it became.") + " " + Tr.t("Right-click a mark to name it or take it away.") : Tr.t( "Did you change something, like switching on a cooling pad? Right-click that moment on the chart. Then you see what it did.")
        }
        Rectangle {                              // what it means, in one sentence
            objectName: "coolInsight"
            readonly property string mood: page.tab ? page.tab.tone : "info"
            readonly property color tone: mood === "warn" ? Tokens.warn : mood === "ok" ? Tokens.good : Tokens.accent
            visible: !!page.tab; width: parent.width; height: visible ? Math.max(38, insT.implicitHeight + 18) : 0; radius: 10; color: mood === "warn" ? Tokens.tint(tone, 0.09) : Tokens.well
            Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; radius: 10; color: Tokens.tint(parent.tone, 0.2)
                        Icon { anchors.centerIn: parent; size: 12; stroke: 2.4; color: parent.parent.tone; name: parent.parent.mood === "warn" ? "bang" : parent.parent.mood === "ok" ? "check" : "info" } }
            Text { id: insT; x: 42; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54; wrapMode: Text.WordWrap; text: page.tab ? page.both(page.tab.text) : ""
                   color: parent.mood === "warn" ? Tokens.warnText : Tokens.text; font.family: Tokens.font; font.pointSize: 9.8 }
        }
    }
    // two saved tests over each other, everything at once: each chart says what it shows and of which part. The older test is
    // grey, the newer one has the part's colour (as in the table: quiet, then bold)
    property string cmpPart: "cpu"
    component CompareChart: Rectangle {
        id: cc
        readonly property var ch: page.cmp.chart || ({})
        readonly property var parts: ch.parts || []
        readonly property string part: parts.indexOf(page.cmpPart) >= 0 ? page.cmpPart : parts[0] || ""
        readonly property color tone: part === "gpu" ? Tokens.gpu : Tokens.cpu
        readonly property var charts: (ch.charts || []).filter(function (c) { return c.part === cc.part || c.part === "any" })
        readonly property var names: page.many ? page.cmp.items.map(function (x) { return page.title(x) }) : [page.title(page.cmp.a), page.title(page.cmp.b)]
        readonly property var tones: page.many ? page.lineColors : [Tokens.dim, tone]
        z: 1                                     // (what stands under the pointer may reach over the table)
        // both tests at one moment: every number they kept, whichever chart the pointer is on
        function momentOf(kind) {
            var cut = function (s) { return s.length > 18 ? s.slice(0, 17) + "…" : s }, find = function (k) { return cc.charts.filter(function (c) { return c.kind === k })[0] }, rows = []
            ;[["temp", "Temperature", " °C"], ["spot", "Hotspot", " °C"], ["clk", "Clock", " MHz"], ["pow", "Power", " W"], ["fan", "Fans", " rpm"]].forEach(function (r) {
                var l = r[0] === "spot" ? (cc.part === "gpu" ? cc.ch.spot || [] : []) : (find(r[0]) || {}).lines || []
                if (l.some(function (v) { return v.length > 0 })) rows.push({label: Tr.t(r[1]), unit: r[2], now: r[0] === kind, vals: l}) })
            return {parts: names.map(function (n, i) { return [page.many ? String(i + 1) : cut(n), cc.tones[i]] }), rows: rows}      // (four names do not fit: their numbers, as above the charts)
        }
        visible: charts.length > 0
        height: visible ? ccCol.height + 28 : 0; radius: 12; color: Tokens.well
        Column {
            id: ccCol; x: 16; y: 14; width: parent.width - 32; spacing: 14
            Segmented { objectName: "coolCmpPart"; visible: cc.parts.length > 1; model: cc.parts.map(function (p) { return p === "gpu" ? "Graphics card" : "Processor" }); index: cc.parts.indexOf(cc.part)
                        onPicked: function (i) { page.cmpPart = cc.parts[i] } }
            Flow { width: parent.width; spacing: 16
                Repeater { model: page.many ? cc.names.map(function (n, i) { return [cc.tones[i], ""] }) : [[Tokens.dim, "Older"], [cc.tone, "Newer"]]
                    Row { spacing: 6
                        Rectangle { width: 14; height: 4; radius: 2; color: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: page.many ? (index + 1) + " · " + page.apart(cc.names[index]) + (index === 0 ? "  (" + Tr.t("the oldest") + ")" : "") : Tr.line(Tr.t(modelData[1]) + ": " + cc.names[index]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 } } } }
            Text { objectName: "coolCmpEnds"; visible: !!cc.ch.ends; width: parent.width; wrapMode: Text.WordWrap; text: cc.ch.ends ? page.named(cc.ch.ends) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2 }
            Grid { id: ccGrid; objectName: "coolCmpCharts"; width: parent.width; columns: width >= 620 ? 2 : 1; columnSpacing: 22; rowSpacing: 18
                Repeater { model: cc.charts
                    Column {
                        id: one
                        readonly property string kind: modelData.kind
                        readonly property var info: ({temp: ["Processor temperature", "Graphics card temperature", "°"], clk: ["Processor clock", "Graphics card clock", " MHz"],
                                                      pow: ["Processor power use", "Graphics card power use", " W"], fan: ["CPU fan", "GPU fan", " rpm"]})[kind]
                        width: (ccGrid.width - ccGrid.columnSpacing * (ccGrid.columns - 1)) / ccGrid.columns; spacing: 8
                        z: cmpPlot.over ? 5 : 0
                        Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.part === "any" ? "Fastest fan speed" : one.info[modelData.part === "gpu" ? 1 : 0])
                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                        PlainChart { id: cmpPlot; objectName: "coolCmpChart"; z: 2; moment: cc.momentOf(one.kind); notes: page.many ? (modelData.notes || []).map(function (n) { return n ? page.named(n) : null }) : modelData.notes || []; width: parent.width; height: 132; fill: false; span: cc.ch.secs || 0
                                     lo: one.kind === "temp" ? 20 : 0; hi: one.kind === "temp" ? 100 : one.kind === "fan" ? page.d.fan_full || 0 : 0
                                     unit: one.info[2]; names: cc.names; series: modelData.lines; colors: cc.tones }
                        Text { visible: modelData.none >= 0; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8
                               text: !visible ? "" : page.many ? Tr.t("Not every test saved this.") : Tr.t(modelData.none === 0 ? "The older test did not save this." : "The newer test did not save this.") }
                        Item { objectName: "coolCmpWhy"; visible: !!modelData.why; width: parent.width; height: visible ? whyT.implicitHeight + 4 : 0      // what is different here, and why (engine CoolingWhy)
                               Icon { y: 3; name: "info"; size: 14; color: Tokens.accent }
                               Text { id: whyT; x: 22; width: parent.width - 22; wrapMode: Text.WordWrap; text: modelData.why ? page.both(modelData.why) : ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2 } }
                        Column { objectName: "coolCmpWhys"; visible: page.many && (modelData.whys || []).length > 0; width: parent.width; spacing: 6           // each one against the oldest
                                 Repeater { model: modelData.whys || []
                                     Item { width: one.width; height: wsT.implicitHeight + 2
                                            readonly property var who: modelData[0]          // the tests this sentence is about
                                            Row { id: wsD; x: 3; y: 6; spacing: 3; Repeater { model: who; Rectangle { width: 8; height: 8; radius: 4; color: cc.tones[modelData] || Tokens.sub } } }
                                            Text { id: wsT; x: wsD.width + 14; width: parent.width - x; wrapMode: Text.WordWrap
                                                   text: (who.length > 1 && who.length === cc.names.length - 1 ? "" : who.map(function (i) { return page.apart(cc.names[i]) }).join(Tr.rtl ? "، " : ", ") + ": ") + page.both(modelData[1]); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9 } } } }
                    } } }
        }
    }
    // three or four tests in one table: the numbers only, the best one of a row in green
    component ManyTable: Rectangle {
        id: mt
        readonly property var items: page.cmp.items || []
        readonly property bool held: items.some(function (x) { return x.held })
        readonly property var rows: [["Tags", items.map(function (x) { return (x.tags || []).map(function (t) { return Tr.t(t) }).join(" · ") }), "", 0],
                ["Power mode", items.map(function (x) { return x.cond ? page.mode(x.cond) : "" }), "", 0]]
            .concat([["Processor, last minute", "cpu_end", " °C", -1], ["Graphics card, last minute", "gpu_end", " °C", -1], ["Hotspot, highest", "spot_max", " °C", -1], ["Processor clock at the end", "clk_end", " MHz", held ? 0 : 1],
                     ["Graphics clock at the end", "gclk_end", " MHz", 1], ["Processor power use", "pow_avg", " W", held ? 1 : 0], ["Graphics card power use", "gpow_avg", " W", 0]]
                    .map(function (r) { return [r[0], items.map(function (x) { return F.known(x[r[1]]) ? Math.round(x[r[1]]) : "" }), r[2], r[3]] }))
            .concat([["Fans at the end", items.map(function (x) { return x.fan ? page.fanText(x.fan) : "" }), "", 0], ["Cooled after 2 minutes", items.map(function (x) { return page.pct(x.recovery) }), "", 0]])
            .filter(function (r) { return r[1].some(function (v) { return v !== "" }) })
        // the best number of a row, when it is really better than the worst one and the tests were alike
        function bestOf(r) {
            var v = r[1].filter(function (x) { return x !== "" })
            if (!r[3] || v.length < 2 || (page.cmp.warn || []).length) return null
            var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v)
            return (r[2] === " °C" ? hi - lo > 2 : hi >= lo * 1.03) ? (r[3] > 0 ? hi : lo) : null
        }
        height: mtCol.height + 20; radius: 12; color: Tokens.well
        Column { id: mtCol; x: 16; y: 10; width: parent.width - 32
            readonly property real first: width * 0.26
            readonly property real cell: (width - first) / Math.max(1, mt.items.length)
            Item { width: parent.width; height: 34
                Repeater { model: mt.items.length
                    Row { x: mtCol.first + index * mtCol.cell; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                          Rectangle { width: 8; height: 8; radius: 4; color: page.lineColors[index]; anchors.verticalCenter: parent.verticalCenter }
                          Text { width: Math.min(implicitWidth, mtCol.cell - 24); elide: Text.ElideRight; text: page.title(mt.items[index]); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold } } } }
            Repeater { model: mt.rows
                Item { id: mr_; width: mtCol.width; height: 32
                    readonly property var row: modelData
                    readonly property var bestV: mt.bestOf(modelData)
                    Rectangle { width: parent.width; height: 1; color: Tokens.line }
                    Text { width: mtCol.first - 8; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: Tr.t(mr_.row[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                    Repeater { model: mr_.row[1]
                        Text { x: mtCol.first + index * mtCol.cell; width: mtCol.cell - 10; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                               text: modelData === "" ? "—" : mr_.row[2] !== "" ? Tr.line(modelData + mr_.row[2]) : modelData
                               color: mr_.bestV !== null && modelData === mr_.bestV ? Tokens.good : Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold } } } }
        }
    }
    // tags to switch on and off
    component TagPicker: Flow {
        id: tp
        property var on: []
        signal flipped(string t)
        spacing: 6
        Repeater { model: page.listOf(page.tagKey)
            Rectangle { readonly property bool picked: tp.on.indexOf(modelData) >= 0
                width: tgT.implicitWidth + 22; height: 28; radius: 9; color: picked ? Tokens.accentA(0.16) : tgMa.containsMouse ? Qt.tint(Tokens.well, Tokens.fg(0.05)) : Tokens.well
                border.width: 1; border.color: picked ? Tokens.accent : Tokens.line
                Text { id: tgT; anchors.centerIn: parent; text: Tr.t(modelData); color: parent.picked ? Tokens.accent : Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                MouseArea { id: tgMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tp.flipped(modelData) } } }
    }

    component StepHead: Item {                   // "1  What should work hard?"
        id: sh
        property int n: 1
        property string text: ""
        property string side: ""
        width: parent ? parent.width : 400; height: 24
        Rectangle { width: 22; height: 22; radius: 11; color: Tokens.accentA(0.18); anchors.verticalCenter: parent.verticalCenter
                    Text { anchors.centerIn: parent; text: sh.n; color: Tokens.accent; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.Bold } }
        Text { id: shT; x: 32; anchors.verticalCenter: parent.verticalCenter; text: sh.text; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.DemiBold }
        Text { visible: sh.side !== ""; x: shT.x + shT.width + 10; width: parent.width - x; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: sh.side; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8 }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 18

            Column { visible: !page.running; width: parent.width; spacing: 6
              SectionTitle { visible: !page.inner; text: "Cooling test"; big: true }
              Text { x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6
                   text: Tr.t("Your PC works hard for a few minutes, and you see how well it stays cool. Do it before and after cleaning to see the difference.") }
              Text { objectName: "coolMeaning"; visible: !page.inner; x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6
                   text: Tr.t("It shows how well the heat gets out, not how powerful the part is.") }
            }

            Item {                                       // ---- before a test: the choices, and beside them "ready?" with the start button
                id: setup
                objectName: "coolSetup"
                Spot { name: "cooling" }
                visible: !page.running && !page.inner
                readonly property bool wide: width >= 860
                readonly property real rightW: wide ? Math.round(Math.max(330, Math.min(460, width * 0.38))) : width
                width: parent.width; height: !visible ? 0 : wide ? Math.max(choose.height, ready.height) : choose.height + 14 + ready.height
                Card {
                    id: choose
                    width: setup.wide ? setup.width - setup.rightW - 14 : setup.width; height: setup.wide ? Math.max(chCol.height + 40, ready.height) : chCol.height + 40
                    Column {
                        id: chCol
                        x: 20; y: 20; width: parent.width - 40; spacing: 12
                        StepHead { n: 1; text: Tr.t("What should work hard?") }
                        Row {
                            objectName: "coolKinds"
                            width: parent.width; spacing: 10
                            Repeater {
                                model: [{k: "cpu", icon: "chip", t: "CPU cooling", n: page.heavy ? "Heavy calculations on the whole processor" : "The whole processor is busy", c: Tokens.cpu},
                                        {k: "gpu", icon: "gpu", t: "GPU cooling", n: "Draws a moving picture as fast as it can", c: Tokens.gpu},
                                        {k: "both", icon: "flame", t: "Both", n: "The hardest one, like a heavy game", c: Tokens.orange}]
                                Rectangle {
                                    id: kt
                                    readonly property bool on: page.kind === modelData.k && ok
                                    readonly property bool ok: page.can(modelData.k)
                                    width: (parent.width - 20) / 3; height: width > 300 ? 108 : 132; radius: 14
                                    color: on ? Tokens.tint(modelData.c, 0.13) : kma.containsMouse && ok ? Qt.tint(Tokens.well, Tokens.fg(0.04)) : Tokens.well
                                    border.width: on ? 1.5 : 1; border.color: on ? modelData.c : Tokens.line
                                    Behavior on color { ColorAnimation { duration: Motion.ms(160) } }
                                    activeFocusOnTab: ok
                                    Accessible.role: Accessible.RadioButton; Accessible.checked: on; Accessible.name: Tr.t(modelData.t)
                                    Keys.onSpacePressed: page.kind = modelData.k
                                    Keys.onReturnPressed: page.kind = modelData.k
                                    FocusRing {}
                                    Rectangle { x: 14; y: 14; width: 36; height: 36; radius: 10; opacity: kt.ok ? 1 : 0.5; color: kt.on ? Tokens.tint(modelData.c, 0.24) : Tokens.cardHi
                                                Icon { anchors.centerIn: parent; name: modelData.icon; size: 19; color: kt.on ? modelData.c : Tokens.sub } }
                                    Rectangle { visible: kt.on; anchors.right: parent.right; anchors.rightMargin: 12; y: 14; width: 18; height: 18; radius: 9; color: modelData.c
                                                Icon { anchors.centerIn: parent; name: "check"; size: 11; stroke: 3; color: "white" } }
                                    Column { x: 14; y: 58; width: parent.width - 24; spacing: 2
                                        Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.t); color: kt.ok ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold }
                                        Text { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                               text: Tr.t(kt.ok ? modelData.n : modelData.k === "gpu" ? "Its temperature cannot be read" : "Needs the processor's temperature") } }
                                    MouseArea { id: kma; anchors.fill: parent; hoverEnabled: true; enabled: kt.ok; cursorShape: Qt.PointingHandCursor
                                                onClicked: page.kind = modelData.k }
                                }
                            }
                        }
                        Item {                               // why two of them cannot be picked, and the one click that changes it
                            objectName: "coolNeedsAdmin"
                            visible: !page.can("cpu"); width: parent.width; height: visible ? Math.max(admT.height, admB.height) : 0
                            Text { id: admT; width: parent.width - admB.width - 12; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; color: Tokens.warnText; font.family: Tokens.font; font.pointSize: 8.8
                                   text: Tr.t("The processor's temperature is needed: open Lmonitor as administrator") }
                            Pill { id: admB; visible: !backend.isAdmin; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; label: "Open again as administrator"; onClicked: backend.fixMissing("admin") }
                        }
                        Item { width: 1; height: 2 }
                        StepHead { n: 2; text: Tr.t("How long?") }
                        Column {
                            objectName: "coolLength"
                            width: parent.width; spacing: 6
                            Segmented { model: ["Ends by itself", "No time limit"]; index: page.pickEndless ? 1 : 0; onPicked: function (i) { page.pickEndless = i === 1 } }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                   text: page.pickEndless ? Tr.t("It runs until you stop it. After five minutes it also gives a result.") : Tr.t("Ends when the temperature stays the same for a minute: 2.5 to 10 minutes.") }
                        }
                        Item { width: 1; height: 2 }
                        StepHead { n: 3; text: Tr.t("Why this test?"); side: Tr.t("optional: helps you find it later") }
                        TagPicker { width: parent.width; on: page.tags; onFlipped: function (t) { page.flipTag(t) } }
                        Rectangle {
                            width: Math.min(340, parent.width); height: 36; radius: 10; color: Tokens.well; border.width: 1; border.color: nameIn.activeFocus ? Tokens.accent : Tokens.line
                            TextInput {
                                id: nameIn
                                objectName: "coolName"
                                x: 10; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 40; clip: true
                                font.family: Tokens.font; font.pixelSize: 14
                                transform: Scale { origin.x: nameIn.width / 2; xScale: Tr.rtl ? -1 : 1 }
                                horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                Text { visible: nameIn.text === "" && !nameIn.activeFocus; anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                       horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
                                       // 1.41.0 fix: no flip of its own - the field around it is already flipped back
                                       // (two flips drew the Persian hint mirrored)
                                       text: Tr.t("Name (optional)"); color: Tokens.dim; font: nameIn.font }
                            }
                        }
                    }
                }
                Card {                                   // ---- is the PC ready for a fair test? then start
                    id: ready
                    objectName: "coolPrecheck"
                    x: setup.wide ? choose.width + 14 : 0; y: setup.wide ? 0 : choose.height + 14
                    width: setup.rightW; height: rdCol.height + 40
                    Column {
                        id: rdCol
                        x: 20; y: 20; width: parent.width - 40; spacing: 14
                        Text { text: Tr.t("Ready for a fair test?"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.DemiBold }
                        Column {
                            width: parent.width
                            Repeater {
                                model: [
                                    {o: "coolBattery", icon: "power", t: "Power source", ok: page.pre.ac === null || page.pre.ac === undefined ? null : page.pre.ac === true,
                                     v: page.pre.ac === false ? Tr.t("On battery") : page.pre.ac === true ? Tr.t("Plugged in") : Tr.t("Unknown"),
                                     n: page.pre.ac === false ? Tr.t("The laptop is on its battery, so Windows makes it slower. Plug it in for a correct result.") : ""},
                                    {o: "coolMode", icon: "bolt", t: "Power mode", ok: page.pre.plan ? true : null, v: page.mode(page.pre), n: ""},
                                    {o: "coolApps", icon: "layers", t: "Other programs", ok: (page.pre.apps || []).length === 0,
                                     v: (page.pre.apps || []).length === 0 ? Tr.t("None busy") : Tr.line(page.pre.apps.slice(0, 2).map(function (a) { return a.name + " " + Math.round(a.cpu) + "%" }).join(" · ")),
                                     n: (page.pre.apps || []).length ? Tr.t("Close them. They warm the PC up too.") : ""},
                                    {o: "coolIdle", icon: "thermo", t: "Temperature now", ok: page.idleOpen ? null : page.idle.stable,
                                     v: page.idleOut ? Tr.t("Not readable") : !page.idleSeen ? Tr.t("Checking...")
                                        : (page.idleOpen && Tr.rtl ? "\u200f\u2066" : "") + (page.kind === "both" ? Tr.line(page.deg(page.idle.c) + " · " + page.deg(page.idle.g)) : page.deg(page.kind === "gpu" ? page.idle.g : page.idle.c))
                                          + (page.idleOpen ? (Tr.rtl ? "\u2069" : "") + " · " + Tr.t("Checking...") : ""),
                                     n: page.idleOut ? Tr.t("No number came. You can still start.") : page.idleOpen || page.idle.stable !== false ? "" : (page.idle.use || 0) >= 15 ? Tr.t("The PC is busy right now. Wait a moment.") : Tr.t("Still changing. Wait a minute or two."),
                                     bar: page.idleOpen && !page.idleOut}]
                                Item {
                                    id: pr
                                    objectName: modelData.o
                                    readonly property color tone: modelData.ok === true ? Tokens.good : modelData.ok === false ? Tokens.warn : Tokens.sub
                                    width: parent.width; height: 42 + (prN.visible ? prN.height + 6 : 0) + (modelData.bar ? 8 : 0)
                                    Rectangle { visible: index > 0; width: parent.width; height: 1; color: Tokens.line }
                                    Rectangle { y: 8; width: 26; height: 26; radius: 13; color: Tokens.tint(pr.tone, 0.15)
                                                Icon { anchors.centerIn: parent; size: 14; stroke: modelData.ok === true ? 2.6 : 1.6; name: modelData.ok === true ? "check" : modelData.ok === false ? "alert" : modelData.icon; color: pr.tone } }
                                    Text { id: prT; x: 38; y: 21 - height / 2; text: Tr.t(modelData.t); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                                    Text { anchors.right: parent.right; y: 21 - height / 2; width: Math.min(implicitWidth, parent.width - prT.x - prT.width - 12); elide: Text.ElideRight; text: modelData.v; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                                    Text { id: prN; visible: modelData.n !== ""; x: 38; y: 38; width: parent.width - 38; wrapMode: Text.WordWrap; text: modelData.n; color: modelData.ok === false ? Tokens.warnText : Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                    Rectangle { objectName: "coolIdleBar"; visible: modelData.bar === true; x: 38; y: 40; width: parent.width - 38; height: 4; radius: 2; color: Tokens.track
                                                Rectangle { height: 4; radius: 2; color: Tokens.accent; width: parent.width * Math.max(0.04, page.idle.done || 0) } }
                                }
                            }
                        }
                        Rectangle {                      // what will happen, right above the button that makes it happen
                            objectName: "coolWarning"
                            visible: page.can(page.kind)
                            width: parent.width; height: visible ? warnCol.height + 24 : 0; radius: 12; color: Tokens.tint(Tokens.orange, 0.10)
                            Column {
                                id: warnCol
                                x: 12; y: 12; width: parent.width - 24; spacing: 7
                                Repeater {
                                    model: [["fan", "The PC gets warm and the fans get loud. That is normal."], ["shield", "If it gets too hot, the test stops by itself. It changes no settings."]]
                                           .concat(page.kind === "cpu" ? [] : [["overlay", "A small window opens at the bottom of the screen."]])
                                    Item { width: warnCol.width; height: wT.height
                                           Icon { y: 1; name: modelData[0]; size: 15; color: Tokens.orange }
                                           Text { id: wT; x: 26; width: parent.width - 26; wrapMode: Text.WordWrap; text: Tr.t(modelData[1]); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8 } }
                                }
                            }
                        }
                        Pill { objectName: "coolStart"; visible: page.can(page.kind); width: parent.width; height: visible ? 44 : 0; radius: 12; primary: true; icon: "play"; label: Tr.t("Start the test")
                               onClicked: { tools.coolingStart(nameIn.text, page.kind, page.pickEndless, page.tags); page.tags = []; nameIn.text = ""; page.chartKind = "temp"; flick.contentY = 0 } }
                    }
                }
            }

            Card {                                       // ---- running: the time left, where the test stands, and the way out
                objectName: "coolRunning"
                visible: page.running
                width: parent.width; height: visible ? 154 : 0
                Item {                                   // the time left, in a ring
                    id: ringBox
                    x: 22; y: 18; width: 118; height: 118
                    Ring { anchors.fill: parent; thick: 9; color: [Tokens.orange, Tokens.accent, Tokens.good][page.phase]
                           value: Math.round(page.ringV * 2000) / 2000 }
                    Column { anchors.centerIn: parent; spacing: 0
                        Text { anchors.horizontalCenter: parent.horizontalCenter; text: page.clock(F.known(page.d.left) ? page.d.left : page.secs)
                               color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: F.known(page.d.left) || page.secs < 3600 ? 28 : 21; font.weight: Font.Bold }
                        Text { anchors.horizontalCenter: parent.horizontalCenter; text: Tr.t(!F.known(page.d.left) ? "so far" : page.d.left_most ? "left at most" : "left"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 } }
                }
                Item {
                    x: ringBox.x + ringBox.width + 26; y: 20; width: stopB.x - x - 26; height: 116
                    Text { id: hxT; text: Tr.t("The test is running"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 12.4; font.weight: Font.DemiBold }
                    Text { x: hxT.width + 12; anchors.baseline: hxT.baseline; width: parent.width - x; elide: Text.ElideRight; text: Tr.t(page.d.eased === true ? "The load is lowered to keep the processor near 90°. That is normal" : "Do nothing heavy on the PC until it ends"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6 }
                    Row {                                // the three phases; how long the first two take depends on the PC
                        objectName: "coolPhases"
                        y: 40; width: parent.width; spacing: 10
                        Repeater {
                            model: [["Warming up", "Until the temperature is steady"], ["Steady", "The result comes from here"], ["Cooling down", "Two minutes of rest"]]
                            Rectangle { id: st; width: (parent.width - 20) / 3; height: 74; radius: 12
                                readonly property bool now: index === page.phase
                                readonly property color tone: [Tokens.orange, Tokens.accent, Tokens.good][index]
                                readonly property real part: (page.d.steps || [])[index] || 0
                                color: now ? Tokens.tint(tone, 0.10) : Tokens.well; border.width: 1; border.color: now ? Tokens.tint(tone, 0.5) : "transparent"
                                Rectangle { x: 12; y: 15; width: 8; height: 8; radius: 4; color: index <= page.phase ? st.tone : Tokens.lineStrong }
                                Text { x: 28; y: 8; width: parent.width - 38; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: index <= page.phase ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pointSize: 10.1; font.weight: Font.DemiBold }
                                Text { x: 12; y: 31; width: parent.width - 22; elide: Text.ElideRight; text: Tr.t(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 }
                                Rectangle { x: 12; y: 60; width: parent.width - 24; height: 3; radius: 1.5; color: Tokens.track; opacity: 0.6 }
                                Rectangle { objectName: "coolStep"; x: 12; y: 60; width: (parent.width - 24) * st.part; height: 3; radius: 1.5; color: st.tone
                                            Behavior on width { enabled: page.running && page.visible; NumberAnimation { duration: Motion.ms(300) } } } }
                        }
                    }
                }
                Pill { id: stopB; objectName: "coolStop"; anchors.right: parent.right; anchors.rightMargin: 20; y: 18; height: 34; danger: true; icon: "stop"; label: Tr.t(page.phase === 2 ? "Skip the rest" : page.endless && page.secs >= 300 ? "Finish" : "Stop"); onClicked: tools.coolingStop() }
            }
            Row {                                        // ---- both parts, live; the one not under load is there to compare
                visible: page.running
                width: parent.width; spacing: 14
                LivePart { width: (parent.width - 14) / 2; tested: page.cpuOn; title: Tr.t("Processor"); sub: page.d.cpu_name || ""; tone: Tokens.cpu; temp: page.lv.c_temp
                           rows: [["Power", page.lv.c_pow, "W"], ["Clock", page.lv.c_clk, "MHz"], ["Load", page.lv.c_use, "%"]] }
                LivePart { width: (parent.width - 14) / 2; tested: page.gpuOn; title: Tr.t("Graphics card"); sub: page.d.gpu_name || ""; tone: Tokens.gpu; temp: page.lv.g_temp
                           rows: [["Hotspot", page.lv.g_spot, "°C"], ["Power", page.lv.g_pow, "W"], ["Load", page.lv.g_use, "%"]] }
            }
            Card {                                       // ---- the chart
                visible: page.running
                width: parent.width; height: visible ? runChart.height + 30 : 0
                Loader { id: runChart; active: page.running; x: 20; y: 14; width: parent.width - 40; sourceComponent: TestChart {} }      // (one chart at a time: a hidden one still followed every reading)
            }

            Card {                                       // ---- the result
                objectName: "coolResult"
                visible: page.inner
                width: parent.width; height: visible ? resCol.height + 40 : 0
                Column {
                    id: resCol
                    x: 22; y: 20; width: parent.width - 44; spacing: 14
                    Item {
                        width: parent.width; height: Math.max(rings.height, words.height)
                        readonly property var rel: page.res ? (page.res.rel || null) : null
                        id: top
                        Row {
                            id: rings
                            spacing: 18; anchors.verticalCenter: parent.verticalCenter
                            Repeater {                   // one score against this PC's first test; a ring for each part where there is none (no conditions saved)
                                model: !page.res || !F.known(page.res.score) ? [] : top.rel ? []
                                       : [[page.res.kind !== "gpu", page.res.kind === "gpu" || !F.known(page.res.score) ? null : (page.res.cpu_score !== undefined ? page.res.cpu_score : page.res.score), "Processor", 100],
                                          [page.res.kind === "gpu" || page.res.kind === "both", page.res.gpu_score, "Graphics card", 100]]
                                Column {
                                    visible: modelData[0]; spacing: 6
                                    Item { width: 112; height: 112; anchors.horizontalCenter: parent.horizontalCenter
                                        Ring { anchors.fill: parent; thick: 9; value: F.known(modelData[1]) ? modelData[1] / 100 : 0; color: page.scoreColor(modelData[1]) }
                                        Text { anchors.centerIn: parent; text: F.known(modelData[1]) ? modelData[1] : "—"; color: page.scoreColor(modelData[1])
                                               font.family: Tokens.fontDisplay; font.pixelSize: 34; font.weight: Font.Bold } }
                                    // (what the number stands for: alone under the ring, "Processor" read like a grade of the processor itself)
                                    Text { objectName: "coolScoreName"; anchors.horizontalCenter: parent.horizontalCenter; text: Tr.t("Cooling score"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: Tr.t(modelData[2]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                }
                            }
                        }
                        Column { id: words; x: rings.width > 0 ? rings.width + 20 : 0; anchors.verticalCenter: parent.verticalCenter; spacing: 5; width: parent.width - x - resActs.width - 16
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.src.title || ""); color: Tokens.text; font.family: Tokens.font; font.pointSize: 12; font.weight: Font.DemiBold }
                            Text { objectName: "coolStanding"; visible: !!top.rel; text: page.vsText(top.rel); color: page.vsColor(top.rel); font.family: Tokens.fontDisplay; font.pixelSize: 26; font.weight: Font.Bold }
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.src.text || ""); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                            Text { visible: !!top.rel && !!top.rel.changed; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                   text: Tr.t("So it is not compared with your other tests. The marks under the chart say what the change did.") }
                            Text { visible: !!top.rel && !top.rel.first && !top.rel.changed; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                   text: !top.rel || !top.rel.base_when ? "" : Tr.line(Tr.t("Compared with your first test in this mode") + " (" + Tr.date(top.rel.base_when, true, true) + "). " + Tr.t("A difference of up to 2 °C or 3% does not count.")) }
                            Text { width: parent.width; elide: Text.ElideRight; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8
                                   text: page.res ? Tr.line([page.title(page.res), page.kindName(page.res.kind || "cpu"), page.res.cond ? page.mode(page.res.cond) : "", page.clock(page.res.secs)].filter(function (x) { return x !== "" }).join("  ·  ")) : "" } }
                        Row { id: resActs; anchors.right: parent.right; spacing: 8
                            Pill { objectName: "coolAgain"; visible: page.inner; small: true; height: 32; icon: "refresh"; label: Tr.t("New test"); onClicked: page.innerBack() }
                            Pill { objectName: "coolShare"; visible: !!(page.res && F.known(page.res.score)); small: true; height: 32; primary: true; icon: "export"; label: Tr.t("Share")
                                   onClicked: page.Window.window.openCoolShare(page.res.when) } }
                    }
                    Flow {                               // why this score: each thing that counted, with its points
                        objectName: "coolWhy"
                        visible: !!(top.rel && top.rel.parts.length)
                        width: parent.width; spacing: 8
                        Repeater { model: top.rel ? top.rel.parts : []
                            Rectangle { readonly property color tone: modelData.points > 0 ? Tokens.good : modelData.points < 0 ? Tokens.warn : Tokens.sub
                                width: whyR.width + 24; height: 32; radius: 10; color: Tokens.well
                                Row { id: whyR; anchors.centerIn: parent; spacing: 8
                                    Icon { anchors.verticalCenter: parent.verticalCenter; size: 14; stroke: 2.4; color: parent.parent.tone; name: modelData.points > 0 ? "check" : modelData.points < 0 ? "bang" : "dots" }
                                    Text { text: page.both(modelData.text); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; anchors.verticalCenter: parent.verticalCenter } } } }
                    }
                    Rectangle {                          // against the last similar test (by itself)
                        objectName: "coolVsLast"
                        readonly property string k: page.src.against ? page.src.against.tone : ""
                        readonly property color tone: k === "warn" ? Tokens.warn : k === "good" ? Tokens.good : Tokens.sub
                        visible: !!page.src.against
                        width: parent.width; height: visible ? Math.max(48, vsT.implicitHeight + 26) : 0; radius: 12; color: Tokens.tint(tone, 0.10); border.width: 1; border.color: Tokens.tint(tone, 0.4)
                        Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; size: 17; color: parent.tone; name: parent.k === "warn" ? "alert" : "ok" }
                        Text { id: vsT; x: 42; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 56; wrapMode: Text.WordWrap; color: Tokens.text
                               text: page.src.against ? page.both(page.src.against.text) : ""; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                    }
                    Column {                             // heat or the power limit: when and how much; then what to do
                        objectName: "coolLimits"
                        visible: !!page.res && ((page.res.limit_texts || []).length + (page.res.tips || []).length) > 0
                        width: parent.width; spacing: 8
                        Repeater { model: !page.res ? [] : (page.res.limit_texts || []).map(function (t, i) { return [page.res.limits[i].cause === "heat" ? "flame" : "bolt", page.res.limits[i].cause === "heat" ? Tokens.danger : Tokens.warn, t] })
                                                                 .concat((page.res.tips || []).map(function (t) { return ["info", Tokens.accent, t] }))
                            Item { width: parent.width; height: Math.max(28, limT.implicitHeight + 8)
                                Rectangle { width: 28; height: 28; radius: 8; color: Tokens.tint(modelData[1], 0.15); Icon { anchors.centerIn: parent; name: modelData[0]; size: 15; color: modelData[1] } }
                                Text { id: limT; x: 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 40; wrapMode: Text.WordWrap; text: page.both(modelData[2]); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2 } } }
                    }
                    Grid {                               // the numbers of each part
                        id: numGrid
                        width: parent.width; columns: width >= 990 ? 6 : 3; columnSpacing: 18; rowSpacing: 12
                        Repeater {
                            // (what stands above the chart is not said again; an old test without a chart keeps all of it)
                            readonly property bool all: !page.tab
                            model: !page.res ? [] : [].concat(
                                all && page.res.kind !== "gpu" ? [["Processor, hottest", page.deg(page.res.cpu_max)], ["Last minute", page.deg(page.res.cpu_end)],
                                                           ["Clock at the start", page.mhz(page.res.clk_start)], ["Clock at the end", page.mhz(page.res.clk_end)],
                                                           ["Power", F.watts(page.res.pow_avg)], ["Highest power use", F.watts(page.res.pow_max)]] : [],
                                all && (page.res.kind === "gpu" || page.res.kind === "both") ? [["Graphics card, hottest", page.deg(page.res.gpu_max)], ["Last minute", page.deg(page.res.gpu_end)],
                                                           ["Clock at the start", page.mhz(page.res.gclk_start)], ["Clock at the end", page.mhz(page.res.gclk_end)],
                                                           ["Power", F.watts(page.res.gpow_avg)]] : [],
                                page.res.kind === "gpu" || page.res.kind === "both" ? [["Hotspot, highest", page.deg(page.res.spot_max)]] : [],
                                all && page.res.cond ? [["Fans at the end", page.fanText(page.res.fan)]] : [],
                                page.res.cond ? [page.fansRow(page.res.fan),
                                                 ["After 2 minutes of rest", page.res.recovery ? page.deg(page.res.recovery.to) : "—"],
                                                 ["Cooled down by", page.res.recovery && F.known(page.res.recovery.pct) ? page.res.recovery.pct + "%" : "—"]]
                                              .concat(all || page.res.kind === "both" ? [["Before the test", page.before(page.res)]] : []) : [])
                            Column { visible: modelData[1] !== "—" || F.known(page.res.score); width: (numGrid.width - 18 * (numGrid.columns - 1)) / numGrid.columns; spacing: 2
                                Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8 }
                                Text { width: Math.min(implicitWidth, parent.width); wrapMode: Text.WordWrap; text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold } }
                        }
                    }
                    Loader { active: page.inner && Math.max((page.src.line || []).length, (page.src.gline || []).length) > 1; visible: active; width: parent.width; z: 1; sourceComponent: TestChart {} }
                    Column { visible: !!(page.res && F.known(page.res.score) && page.res.cond); width: parent.width; spacing: 6
                        Text { text: Tr.t("Tags"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8 }
                        TagPicker { width: parent.width; on: page.res ? (page.res.tags || []) : []; onFlipped: function (t) { tools.coolingTag(page.res.when, t) } } }
                    Text { visible: !!(page.res && F.known(page.res.score)); width: parent.width; wrapMode: Text.WordWrap
                           color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8
                           text: page.res && page.res.rel ? Tr.t("The result comes from: the temperature in the last minute, how much of its clock it kept, the fans, and how fast it cooled down. A number this PC does not give is left out.")
                                 : Tr.t("The result comes from the temperature in the last minute and how much of its clock it lost. 100 means: the processor stayed under 70 °C (the graphics card under 75 °C) and kept its clock.") }
                }
            }

            Item {                                       // ---- under the choices: saved tests + the reminder; under "ready?": the games
                id: lower
                visible: !page.running                   // nothing of it can be used during a test
                readonly property bool side: setup.visible && setup.wide
                readonly property real leftW: side ? choose.width : width
                width: parent.width; height: Math.max(remind.y + remind.height, coolNow.visible ? coolNow.y + coolNow.height : 0)
            CoolingNow { id: coolNow; objectName: "coolNow"; visible: !page.inner
                         x: lower.side ? choose.width + 14 : 0; width: lower.side ? setup.rightW : lower.width
                         y: lower.side ? ready.height + 14 - setup.height - body.spacing : 0 }      // right under the card above it
            Card {                                       // ---- saved results, compare two
                id: savedCard
                visible: page.saved.length > 0
                y: !lower.side && coolNow.visible ? coolNow.height + body.spacing : 0
                width: lower.leftW; height: visible ? savedCol.height + 40 : 0
                Column {
                    id: savedCol
                    x: 22; y: 20; width: parent.width - 44; spacing: 10
                    Item { width: parent.width; height: 30
                           Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Saved tests"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold }
                           Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                               Pill { objectName: "coolEnd"; small: true; visible: page.comparing || page.selecting       // only the way out
                                      label: page.comparing ? Tr.t("Stop comparing") : Tr.t("Cancel")
                                      onClicked: page.comparing ? page.endCompare() : page.endSelect() } } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8
                           text: page.selecting ? Tr.t("Pick the tests to delete.") : page.comparing ? Tr.t(page.picks.length === 0 ? "Pick two to four tests of the same kind, for example before and after cleaning." : page.picks.length === 1 ? "Now pick one to three more tests of the same kind." : page.picks.length < 4 ? "You can add more tests, up to four." : "Four tests are the most. Click one again to take it out.") : page.inner ? Tr.t("Click the open test again to close it.") : Tr.t("Click a test to see its result. Right-click it to compare or delete it.") }
                    Repeater {
                        model: page.saved
                        Rectangle {
                            readonly property bool on: page.selecting ? !!page.picked[modelData.when] : page.comparing ? page.picks.indexOf(modelData.when) >= 0 : page.inner && !!page.res && page.res.when === modelData.when
                            readonly property bool pick: page.selecting || page.comparing
                            // like with like: once one is picked, only tests of its kind can join it, four at most
                            readonly property bool can: !page.comparing || on || (page.picks.length < 4 && (page.pickKind === "" || page.pickKind === (modelData.kind || "cpu")))
                            opacity: can ? 1 : 0.45
                            readonly property real dx: pick ? 30 : 0
                            activeFocusOnTab: true; Accessible.role: Accessible.Button; Accessible.name: page.title(modelData)
                            Keys.onSpacePressed: rowMa.use()
                            Keys.onReturnPressed: rowMa.use()
                            Keys.onMenuPressed: page.rowMenu(modelData, this, width / 2, height / 2)
                            FocusRing {}
                            width: savedCol.width; height: 54; radius: 10
                            color: on ? Tokens.accentA(0.12) : rowMa.containsMouse && can ? Qt.tint(Tokens.well, Tokens.fg(0.05)) : Tokens.well; border.width: on ? 1 : 0; border.color: Tokens.accent
                            Check { visible: parent.pick; x: 12; anchors.verticalCenter: parent.verticalCenter; checked: parent.on }
                            Rectangle { id: kindTag; x: 14 + parent.dx; anchors.verticalCenter: parent.verticalCenter; width: kindT.implicitWidth + 14; height: 20; radius: 6
                                        color: Tokens.tint(modelData.kind === "gpu" ? Tokens.gpu : modelData.kind === "both" ? Tokens.orange : Tokens.cpu, 0.16)
                                        Text { id: kindT; anchors.centerIn: parent; text: modelData.kind === "both" ? "CPU + GPU" : page.kindName(modelData.kind || "cpu"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold } }
                            Column { x: kindTag.x + kindTag.width + 12; anchors.verticalCenter: parent.verticalCenter; spacing: 2; width: parent.width - x - endT.width - 28
                                Text { width: parent.width; elide: Text.ElideRight; text: page.title(modelData); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8; visible: text !== ""
                                       text: Tr.line([modelData.name ? page.when(modelData) : "", modelData.cond ? page.mode(modelData.cond) : ""].concat((modelData.tags || []).map(function (t) { return Tr.t(t) })).filter(function (x) { return x !== "" }).join("  ·  ")) } }
                            Row { id: endT; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                                Text { readonly property bool hot: (modelData.reason || "").indexOf("_hot") > 0 && modelData.verdict !== "burst"
                                       text: modelData.verdict === "burst" ? Tr.t("No result") : hot ? Tr.t("Too hot") : page.vsText(modelData.rel, savedCard.width < 900); color: hot ? Tokens.danger : page.vsColor(modelData.rel); font.family: Tokens.font; font.pointSize: 9.2 }
                                Text { text: modelData.kind === "both" ? Tr.line("CPU " + page.deg(modelData.cpu_end) + " · GPU " + page.deg(modelData.gpu_end))
                                              : page.deg(modelData.kind === "gpu" ? modelData.gpu_end : modelData.cpu_end); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.Bold }
                                Icon { visible: !page.selecting && !page.comparing; name: "chev"; size: 14; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter
                                       rotation: page.inner && page.res && page.res.when === modelData.when ? 90 : 0 } }
                            MouseArea { id: rowMa; anchors.fill: parent; hoverEnabled: true; cursorShape: parent.can ? Qt.PointingHandCursor : Qt.ArrowCursor
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        onClicked: function (m) { if (m.button === Qt.RightButton) page.rowMenu(modelData, rowMa, m.x, m.y); else use() }
                                        function use() { var w = modelData.when
                                                     if (page.selecting) { page.togglePick(w); return }
                                                     if (!page.comparing) {      // the open one closes again
                                                         if (page.inner && page.res.when === w) page.innerBack(); else page.openSaved(w)
                                                         return }
                                                     if (parent.can) page.flipCompare(w) } }
                        }
                    }
                    Item {                               // delete what was picked
                        id: delBar
                        visible: page.selecting
                        width: parent.width; height: 30
                        readonly property int n: page.pickedList().length
                        Text { x: 4; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub; font.family: Tokens.font; visible: !delBtn.asking
                               font.pointSize: 8.8; text: Tr.line(delBar.n + Tr.t(delBar.n === 1 ? " test picked" : " tests picked")) }
                        ConfirmButton { id: delBtn; objectName: "coolDelete"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        danger: true; small: true; icon: "trash"; ready: delBar.n > 0; label: Tr.t("Delete")
                                        question: Tr.line(Tr.t("Delete ") + delBar.n + Tr.t(" test(s)?"))
                                        onConfirmed: { tools.coolingDeleteMany(page.pickedList()); page.endSelect() } }
                    }
                    Column {                             // two to four tests side by side, the oldest one first
                        id: cmpCol
                        objectName: "coolCompare"
                        visible: page.comparing && (page.many || (!!page.cmp.a && !!page.cmp.b))
                        width: parent.width; spacing: 10
                        Rectangle {                      // the answer first, in one sentence
                            objectName: "coolVerdict"
                            readonly property var v: page.cmp.verdict || null
                            readonly property color tone: !v ? Tokens.sub : v.tone === "good" ? Tokens.good : v.tone === "warn" ? Tokens.warn : Tokens.sub
                            visible: v !== null
                            width: parent.width; height: visible ? Math.max(48, verT.implicitHeight + 26) : 0; radius: 12; color: Tokens.tint(tone, 0.10); border.width: 1; border.color: Tokens.tint(tone, 0.4)
                            Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; size: 17; color: parent.tone; name: parent.v && parent.v.tone === "good" ? "ok" : parent.v && parent.v.tone === "warn" ? "alert" : "compare" }
                            Text { id: verT; x: 42; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 56; wrapMode: Text.WordWrap; color: Tokens.text
                                   text: parent.v ? page.named(parent.v.text) : ""; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                        }
                        Rectangle {                      // not like with like: said first
                            visible: (page.cmp.warn || []).length > 0
                            width: parent.width; height: visible ? wCol.height + 22 : 0; radius: 10; color: Tokens.tint(Tokens.warn, 0.12)
                            Icon { x: 12; y: 12; name: "alert"; size: 16; color: Tokens.warn }
                            Column { id: wCol; x: 38; y: 11; width: parent.width - 52; spacing: 3
                                Text { width: parent.width; wrapMode: Text.WordWrap; text: page.cmp.verdict ? Tr.t("What was different:") : Tr.t("These two cannot be compared fairly: the conditions were different."); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                Repeater { model: page.cmp.warn || []
                                    Text { width: wCol.width; wrapMode: Text.WordWrap; text: page.named(modelData); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 } } }
                        }
                        CompareChart { width: parent.width }
                        Loader { objectName: "coolMany"; active: page.many; visible: active; width: parent.width; sourceComponent: ManyTable { width: parent ? parent.width : 0 } }
                        Rectangle {
                            visible: !page.many
                            width: parent.width; height: cmpRows.height + 20; radius: 12; color: Tokens.well
                            Column {
                                id: cmpRows; x: 16; y: 10; width: parent.width - 32
                                readonly property var a: page.cmp.a || ({})
                                readonly property var b: page.cmp.b || ({})
                                Repeater {
                                    // [label, before, after, difference, +1: more is better / -1: less is better / 0: neither]
                                    model: !cmpCol.visible || page.many ? [] : [["", page.title(cmpRows.a), page.title(cmpRows.b), "", 0],
                                            ["Tags", (cmpRows.a.tags || []).map(function (t) { return Tr.t(t) }).join(" · "), (cmpRows.b.tags || []).map(function (t) { return Tr.t(t) }).join(" · "), "", 0],
                                            ["Power mode", cmpRows.a.cond ? page.mode(cmpRows.a.cond) : "", cmpRows.b.cond ? page.mode(cmpRows.b.cond) : "", "", 0],
                                            ["Against your first test", cmpRows.a.rel ? page.vsText(cmpRows.a.rel, true) : "", cmpRows.b.rel ? page.vsText(cmpRows.b.rel, true) : "", "", 0],
                                            page.cmpRow("Processor, last minute", "cpu_end", " °C", -1), page.cmpRow("Graphics card, last minute", "gpu_end", " °C", -1),
                                            page.cmpRow("Hotspot, highest", "spot_max", " °C", -1),
                                            page.cmpRow("Processor clock at the end", "clk_end", " MHz", cmpRows.a.held || cmpRows.b.held ? 0 : 1), page.cmpRow("Graphics clock at the end", "gclk_end", " MHz", 1),
                                            // (more power is only better where the test held the temperature: then it is what the cooling carries)
                                            page.cmpRow("Processor power use", "pow_avg", " W", cmpRows.a.held || cmpRows.b.held ? 1 : 0), page.cmpRow("Graphics card power use", "gpow_avg", " W", 0),
                                            ["Fans at the end", cmpRows.a.fan ? page.fanText(cmpRows.a.fan) : "", cmpRows.b.fan ? page.fanText(cmpRows.b.fan) : "", "", 0],
                                            ["Cooled after 2 minutes", page.pct(cmpRows.a.recovery), page.pct(cmpRows.b.recovery), "", 0]]
                                           .filter(function (x) { return x[1] !== "" || x[2] !== "" })
                                    Item { width: cmpRows.width; height: 32
                                        Rectangle { visible: index > 0; width: parent.width; height: 1; color: Tokens.line }
                                        Text { width: parent.width * 0.295; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                        Text { x: parent.width * 0.30; width: parent.width * 0.285; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: modelData[1] || "—"; color: index === 0 ? Tokens.text : Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 9.2; font.weight: index === 0 ? Font.DemiBold : Font.Normal }
                                        Text { x: parent.width * 0.59; width: parent.width * 0.285; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: modelData[2] || "—"; color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                        Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.Bold
                                               readonly property bool num: typeof modelData[3] === "number"
                                               text: num ? page.sgn(modelData[3], modelData[5]) : ""
                                               color: !num || modelData[4] === 0 || !page.real(modelData) || (page.cmp.warn || []).length ? Tokens.sub : modelData[3] * modelData[4] > 0 ? Tokens.good : Tokens.warn } }
                                }
                            }
                        }
                    }
                }
            }
            Card {                                       // ---- the reminder (off by default, only on this PC)
                id: remind
                y: savedCard.y + (savedCard.visible ? savedCard.height + body.spacing : 0)
                width: lower.leftW; height: 62
                Icon { x: 22; anchors.verticalCenter: parent.verticalCenter; name: "clock"; size: 18; color: Tokens.sub }
                Column { x: 54; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 130; spacing: 2
                    Text { width: parent.width; elide: Text.ElideRight; text: Tr.t("Remind me every 3 months"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                    Text { width: parent.width; elide: Text.ElideRight; text: Tr.t("A message next to the clock. Nothing is sent anywhere."); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.8 } }
                ToggleSwitch { objectName: "coolRemind"; anchors.right: parent.right; anchors.rightMargin: 22; anchors.verticalCenter: parent.verticalCenter
                               checked: page.d.remind === true; onToggled: function (v) { tools.coolingRemind(v) } }
            }
            }
        }
    }
    PopMenu {                                    // ---- what was changed at a mark; the mark itself is there already
        id: markMenu
        objectName: "markMenu"
        width: 272; area: page
        property real mark: -1
        property real test: 0                    // the saved test; 0 = the running or just finished one
        property string own: ""
        property bool isNew: true                // a new mark at this moment; else the one that was clicked
        function at(it, mx, my, secs, m) {
            var name = m ? m.own : ""
            isNew = !m; mark = m ? m.id : secs; own = name; test = page.running || !page.res ? 0 : page.res.when; markIn.text = name !== "" && page.markKnown.indexOf(name) < 0 ? name : ""
            owner = it; openAt(it, mx, my)
        }
        function give(n) { close(Motion.keys); if (isNew) tools.coolingMark(test, mark, n); else tools.coolingMarkName(test, mark, n) }
        Text { x: 10; width: parent.width - 20; height: 32; verticalAlignment: Text.AlignVCenter; text: Tr.line(Tr.t("What did you change?") + " (" + "\u2066" + page.clock(markMenu.mark) + "\u2069)"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
        Repeater { model: page.listOf(page.markKey)
                   PopRow { objectName: "markRow"; text: modelData; on: markMenu.own === modelData; onClicked: markMenu.give(modelData) } }
        Item { width: parent.width; height: 44
            Rectangle { x: 6; y: 4; width: parent.width - 12; height: 36; radius: 10; color: Tokens.well; border.width: 1; border.color: markIn.activeFocus ? Tokens.accent : Tokens.line
                TextInput { id: markIn; objectName: "markOwn"; x: 10; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 40; clip: true
                            activeFocusOnTab: true; font.family: Tokens.font; font.pixelSize: 14; transform: Scale { origin.x: markIn.width / 2; xScale: Tr.rtl ? -1 : 1 }
                            horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                            onAccepted: if (text.trim() !== "") markMenu.give(text)
                            Text { visible: markIn.text === ""; anchors.fill: parent; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
                                   text: Tr.t("Something else: write it, then Enter"); color: Tokens.dim; font: markIn.font } } } }
        PopRow { objectName: "markOnly"; visible: markMenu.isNew; height: visible ? 36 : 0; icon: "star"; text: "Only mark it"; onClicked: markMenu.give("") }
        PopRow { objectName: "markGone"; visible: !markMenu.isNew; height: visible ? 36 : 0; icon: "trash"; danger: true; text: "Remove this mark"; onClicked: { markMenu.close(Motion.keys); tools.coolingMarkRemove(markMenu.test, markMenu.mark) } }
    }
    PopMenu {                                    // ---- everything a saved test can do: the right mouse button on it, or the Menu key (as on Sessions)
        id: testMenu
        objectName: "testMenu"
        width: 236; area: page; owner: savedCard
        function pick(f) { close(Motion.keys); f() }
        PopRow { objectName: "coolCmpMode"; icon: "compare"; text: "Compare with other tests"; height: visible ? 36 : 0
                 visible: page.saved.filter(function (x) { return page.menuOf && (x.kind || "cpu") === (page.menuOf.kind || "cpu") }).length > 1       // (only with its own kind)
                 onClicked: testMenu.pick(function () { page.picks = [page.menuOf.when]; page.comparing = true }) }
        PopRow { objectName: "coolSelect"; icon: "ok"; text: "Select several tests"; visible: page.saved.length > 1; height: visible ? 36 : 0
                 onClicked: testMenu.pick(function () { page.picked = ({}); page.togglePick(page.menuOf.when); page.selecting = true }) }
        Item { visible: page.saved.length > 1; width: parent.width; height: visible ? 9 : 0; Rectangle { x: 8; y: 4; width: parent.width - 16; height: 1; color: Tokens.line } }
        PopRow { objectName: "coolDeleteOne"; icon: "trash"; danger: true; text: "Delete this test"; ask: "Delete it? Click again"
                 onClicked: testMenu.pick(function () { var w = page.menuOf.when; if (page.inner && page.res.when === w) page.innerBack(); tools.coolingDeleteMany([w]) }) }
    }
}
