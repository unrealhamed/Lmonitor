import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../components/scale.js" as Scale
import "../yourpc/fmt.js" as F

// Graphs (1.40.0): one chart for any mix of readings. Each kind of unit gets its own band with
// its own scale (temperature, usage, power, frame rate, fan speed), so different units
// are never drawn against one shared, misleading scale. Ready-made sets on the side; the chosen
// lines, hidden lines and the time range (real time or one minute) are remembered. Every value is a real reading
// (backend.graphs); a reading that is missing leaves a gap and says "No number yet".
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var ranges: [{s: 0, n: "Real time"}, {s: 60, n: "1 min"}]
    readonly property int secs: backend.settings.graph_secs === 60 ? 60 : 0
    readonly property int rangeIndex: secs === 60 ? 1 : 0
    readonly property real slotMs: d.slot_ms || 1000
    readonly property int points: d.points || 60
    property var d: backend.graphs(secs)
    function refresh() { d = backend.graphs(secs) }
    onSecsChanged: refresh()
    Connections { target: backend; function onLiveChanged() { page.refresh() } }      // 4 new readings a second
    // a reading of the sensor library comes once a second: the chart is then drawn a little later, so
    // every line's end is already there when it slides in
    readonly property bool slowLine: lines.some(function (k) { return k === "c_temp" || k === "c_pow" || k.indexOf("fan:") === 0 })

    // ---- every reading that can go on the chart; its unit decides its band
    readonly property var units: ({
        temp: {name: "Temperature", suffix: "°", unit: "°C", min: 20, step: 5, fit: true},
        pct: {name: "Usage", suffix: "%", unit: "%", min: 0, fixed: 100},
        w: {name: "Power", suffix: " W", unit: "W", min: 0, step: 10},
        fps: {name: "FPS", suffix: "", min: 0, step: 30},
        rpm: {name: "Fan speed", kind: "rpm", unit: "rpm", min: 0, step: 500}})
    readonly property var unitOrder: ["temp", "pct", "w", "fps", "rpm"]
    // every reading has a colour of its own (user, 1.43.0: with one colour for all lines of a part nobody could tell them apart); the
    // usage lines carry the makers' colours
    readonly property bool redCard: (Tokens.brands.gpu || [])[0] === "#ED1C24"       // AMD: its red is the usage line
    readonly property var base: [
        {key: "c_temp", title: "CPU temperature", unit: "temp", color: "#F28C38"},
        {key: "g_temp", title: "GPU temperature", unit: "temp", color: redCard ? "#22A06B" : "#E5484D"},
        {key: "g_hot", title: "GPU hot spot", unit: "temp", color: "#C453C4"},
        {key: "c_use", title: "CPU usage", unit: "pct", color: String(Tokens.cpu)},
        {key: "g_use", title: "GPU usage", unit: "pct", color: String(Tokens.gpu)},
        {key: "r_use", title: "RAM usage", unit: "pct", color: "#8E6CEF"},
        {key: "c_pow", title: "CPU power", unit: "w", color: "#D9A514"},
        {key: "g_pow", title: "GPU power", unit: "w", color: "#14A3A0"},
        {key: "fps", title: "FPS", unit: "fps", color: "#4F86F7"}]          // 1.42.0: the network has a page of its own
    // the names change only when a fan appears / disappears: a text key keeps the lists from
    // being rebuilt on every new reading
    readonly property string fanKey: Object.keys(d.fans || {}).join("\u0001")
    readonly property var fanNames: fanKey === "" ? [] : fanKey.split("\u0001")
    readonly property var fanColors: ["#2FA8D8", "#E08A3C", "#9B7BEA", "#5FAE5A"]
    readonly property var all: base.concat(fanNames.map(function (n, i) {
        return {key: "fan:" + n, title: n, unit: "rpm", color: fanColors[i % fanColors.length]} }))
    function metric(key) {
        for (var i = 0; i < all.length; ++i) if (all[i].key === key) return all[i]
        if (key.indexOf("fan:") === 0) return {key: key, title: key.substring(4), unit: "rpm", color: fanColors[0]}
        return null
    }
    function values(key) { return (key.indexOf("fan:") === 0 ? (d.fans || {})[key.substring(4)] : d[key]) || [] }
    // the numbers next to the lines change once a second (the lines follow every reading): 4 and more
    // times a second they could not be read
    property var shownD: d
    Timer { interval: 1000; repeat: true; running: page.visible; onTriggered: page.shownD = page.d }
    function nowOf(key) { return last((key.indexOf("fan:") === 0 ? (shownD.fans || {})[key.substring(4)] : shownD[key]) || []) }
    function last(vals) {
        for (var i = vals.length - 1; i >= 0; --i) if (vals[i] !== null && vals[i] !== undefined) return vals[i]
        return null
    }
    // the readings inside the chart's frame: the oldest slots wait outside it (the chart is drawn a little late)
    function inView(vals) { var x = d.extra || 0; return x > 0 && vals.length > points ? vals.slice(Math.max(0, vals.length - points - Math.ceil(((slowLine ? d.slow_ms : d.delay_ms) || 0) / slotMs) - 1)) : vals }
    function fmt(m, v) {
        if (v === null || v === undefined) return "—"
        var u = units[m.unit]
        if (u.kind === "rpm") return Math.round(v) + " rpm"
        return Math.round(v) + u.suffix
    }

    // ---- the chosen lines (remembered); at most 8
    readonly property var lines: (backend.settings.graph_lines || ["c_temp", "g_temp"]).filter(function (k) { return page.metric(k) !== null })
    readonly property var off: backend.settings.graph_off || []
    function setLines(l) { backend.setSetting("graph_lines", l.slice(0, 8)) }
    function setOff(l) { backend.setSetting("graph_off", l) }
    function add(key) { if (lines.indexOf(key) < 0 && lines.length < 8) setLines(lines.concat([key])) }
    function remove(key) {
        if (lines.length <= 1) return                     // one line always stays
        setLines(lines.filter(function (k) { return k !== key })); setOff(off.filter(function (k) { return k !== key }))
    }
    function toggleOff(key) { setOff(off.indexOf(key) >= 0 ? off.filter(function (k) { return k !== key }) : off.concat([key])) }
    // one band per unit, in a fixed order
    readonly property var lanes: {
        var out = []
        for (var u = 0; u < unitOrder.length; ++u) {
            var ms = lines.map(page.metric).filter(function (m) { return m && m.unit === page.unitOrder[u] && page.off.indexOf(m.key) < 0 })
            if (ms.length) out.push({unit: unitOrder[u], items: ms})
        }
        return out
    }
    // the scale of a band: round numbers, each once, in the unit that fits (scale.js). Temperatures: around the
    // readings; loads: 0-100; the rest from 0
    function laneScale(l, tall) {
        var u = units[l.unit], lo = 1e15, hi = -1e15, parts = tall ? 5 : 3
        l.items.forEach(function (it) { page.inView(page.values(it.key)).forEach(function (v) {
            if (v !== null && v !== undefined) { if (v < lo) lo = v; if (v > hi) hi = v } }) })
        var none = lo > hi
        if (u.fixed) return Scale.nice(0, u.fixed, {parts: tall ? 4 : 2, suffix: u.suffix, fixed: true})
        if (u.fit) return Scale.nice(none ? 20 : Math.max(0, lo - 2), none ? 100 : Math.max(hi + 2, lo + 8), {parts: parts, least: 5, suffix: u.suffix})
        return Scale.nice(0, Math.max(u.kind === "rpm" ? shownD.fan_full || 3000 : u.step || 10, none ? 0 : u.kind === "rpm" ? hi : hi * 1.06), {parts: parts, least: 1, suffix: u.kind === "rpm" ? "" : u.suffix})
    }
    // lowest / average / highest of what the chart shows
    function stats(key) {
        var lo = 1e15, hi = -1e15, sum = 0, n = 0
        var a = (key.indexOf("fan:") === 0 ? (shownD.fans || {})[key.substring(4)] : shownD[key]) || []
        a = inView(a)
        for (var i = 0; i < a.length; ++i) { var v = a[i]; if (v === null || v === undefined) continue
                                             if (v < lo) lo = v; if (v > hi) hi = v; sum += v; ++n }
        return n ? [nowOf(key), lo, sum / n, hi] : [null, null, null, null]
    }

    // ---- ready-made sets, grouped by the question they answer (1.42.0): the game first (what most people open this for), then one
    // part at a time, then the same reading of every part beside each other
    readonly property var presetGroups: [
        {title: "While you play", sets: [{name: "Gaming", icon: "game", note: "FPS, and how busy and hot the GPU is", keys: ["fps", "g_use", "g_temp"]}]},
        {title: "One part", sets: [{name: "Processor", icon: "chip", note: "CPU: heat, usage, power", keys: ["c_temp", "c_use", "c_pow"]},
                                   {name: "Graphics card", icon: "gpu", note: "GPU: heat, usage, power", keys: ["g_temp", "g_use", "g_pow"]}]},
        {title: "Compare the parts", sets: [{name: "Temperatures", icon: "thermo", note: "CPU, GPU and hot spot", keys: ["c_temp", "g_temp", "g_hot"]},
                                            {name: "Usage", icon: "dash", note: "CPU, GPU and RAM", keys: ["c_use", "g_use", "r_use"]},
                                            {name: "Power", icon: "bolt", note: "CPU and GPU", keys: ["c_pow", "g_pow"]},
                                            {name: "Fan speed", icon: "fan", note: "Every fan", keys: []}]}]
    readonly property var presets: presetGroups.reduce(function (a, gr) { return a.concat(gr.sets) }, [])
    function presetKeys(p) { return p.name === "Fan speed" ? fanNames.map(function (n) { return "fan:" + n }) : p.keys }
    function presetOn(p) { var k = presetKeys(p); return k.length > 0 && k.length === lines.length && k.every(function (x) { return page.lines.indexOf(x) >= 0 }) }

    // ================================================================= layout
    readonly property real sideW: 272
    readonly property string presetName: { var p = presets.filter(presetOn)[0]; return p ? p.name : "" }
    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: Math.max(side.height, chartCard.height + 14 + netCard.height) + 32
        boundsBehavior: Flickable.StopAtBounds
    Column {                                   // the ready-made sets
        id: side
        width: page.sideW; spacing: 12
        Repeater {
            model: page.presetGroups
            Column {
                id: pg
                width: side.width; spacing: 6
                SectionTitle { text: modelData.title }
                Card {
                    width: parent.width; height: presetCol.height + 8
                    Column {
                        id: presetCol; y: 4; width: parent.width
                        Repeater {
                            model: modelData.sets
                            Item {
                                id: ps
                                objectName: "preset_" + modelData.name
                                readonly property var keys: page.presetKeys(modelData)
                                readonly property bool can: keys.length > 0
                                readonly property bool on: page.presetOn(modelData)
                                function pick() { if (can) { page.setOff([]); page.setLines(keys) } }
                                width: presetCol.width; height: 54
                                activeFocusOnTab: can
                                Accessible.role: Accessible.RadioButton; Accessible.checked: on; Accessible.name: Tr.t(modelData.name)
                                Keys.onSpacePressed: pick()
                                Keys.onReturnPressed: pick()
                                Rectangle { anchors.fill: parent; anchors.leftMargin: 4; anchors.rightMargin: 4; anchors.topMargin: 1; anchors.bottomMargin: 1; radius: 12
                                            color: ps.on ? Tokens.accentA(0.15) : pMa.containsMouse ? Tokens.well : "transparent"
                                            border.width: ps.on ? 1 : 0; border.color: Tokens.accentA(0.5) }
                                FocusRing { gap: -3; radius: 12 }
                                Rectangle { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; radius: 8; color: ps.on ? Tokens.accentA(0.2) : Tokens.well; opacity: ps.can ? 1 : 0.5
                                            Icon { anchors.centerIn: parent; name: modelData.icon; size: 16; color: ps.on ? Tokens.accent : Tokens.sub } }
                                Column { x: 54; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 14; spacing: 1
                                    Item { width: parent.width; height: psT.height
                                        Text { id: psT; text: Tr.t(modelData.name); color: ps.on ? Tokens.accent : ps.can ? Tokens.text : Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                        Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold
                                               text: { var k = ps.keys      // the first of its lines that has a reading; the fans: all of them, as on every page
                                                       if (modelData.name === "Fan speed") return ps.can ? F.fans(k.map(page.nowOf)) : ""
                                                       if (modelData.name === "Gaming" && page.nowOf("fps") === null) return Tr.t("No game")
                                                       for (var i = 0; i < k.length; ++i) { var m = page.metric(k[i]), v = m ? page.nowOf(k[i]) : null
                                                                                            if (v !== null && v !== undefined) return page.fmt(m, v) + (k[i] === "fps" ? " FPS" : "") }
                                                       return "—" } } }
                                    Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(ps.can ? modelData.note : "This PC does not tell it"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } }
                                MouseArea { id: pMa; anchors.fill: parent; hoverEnabled: true; enabled: ps.can; cursorShape: Qt.PointingHandCursor; onClicked: ps.pick() }
                            }
                        }
                    }
                }
            }
        }
    }

    Card {                                     // the network has no line on the chart: its two numbers stand at the bottom of the page
        id: netCard
        objectName: "graphNet"
        x: chartCard.x; y: chartCard.height + 14; width: chartCard.width; height: 50
        function open() { page.Window.window.goTo("Network usage") }
        readonly property var net: Clock.live.now || ({})
        function speed(k) { var v = net[k]; return v === null || v === undefined ? "—" : Scale.net(v, backend.settings.net_unit) }
        activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.name: Tr.t("Network usage")
        Keys.onSpacePressed: open()
        Keys.onReturnPressed: open()
        FocusRing {}
        Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 12; color: netMa.containsMouse ? Tokens.well : "transparent" }
        Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "net"; color: Tokens.sub }
        Row { x: 46; anchors.verticalCenter: parent.verticalCenter; spacing: 22
              Repeater { model: [["Download", "net_down", Tokens.cyan], ["Upload", "net_up", Tokens.orange]]
                         Row { spacing: 7
                               Text { text: Tr.t(modelData[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                               Text { text: "\u2066" + netCard.speed(modelData[1]) + "\u2069"; color: modelData[2]; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.Bold } } } }
        Text { anchors.right: netCh.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Network usage"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
        Icon { id: netCh; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; name: "chev"; size: 14; color: Tokens.dim }
        MouseArea { id: netMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: netCard.open() }
    }
    Card {                                     // the chart
        id: chartCard
        Spot { name: "graph" }
        x: page.sideW + 14; width: flick.width - x
        height: foot.y + foot.height + 18
        Text { id: cardTitle; x: 18; y: 21; text: Tr.t(page.presetName || "Your chart"); color: Tokens.text
               font.family: Tokens.fontDisplay; font.pixelSize: 15; font.weight: Font.DemiBold }
        Segmented { anchors.right: parent.right; anchors.rightMargin: 18; y: 16
                    model: page.ranges.map(function (r) { return r.n }); index: page.rangeIndex
                    onPicked: function (i) { backend.setSetting("graph_secs", page.ranges[i].s) } }
        Flow {                                 // the lines on it: show / hide, remove, add
            id: pills
            x: 18; y: 58; width: parent.width - 36; spacing: 6
            Repeater {
                model: page.lines
                Rectangle {
                    id: pl
                    readonly property var m: page.metric(modelData)
                    readonly property bool hidden: page.off.indexOf(modelData) >= 0
                    width: pillRow.width + (page.lines.length > 1 ? 40 : 22); height: 30; radius: 15
                    color: Tokens.well; border.width: 1; border.color: Tokens.line
                    opacity: hidden ? 0.55 : 1
                    Row {
                        id: pillRow; x: 11; anchors.verticalCenter: parent.verticalCenter; spacing: 7
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 5
                                    color: pl.hidden ? "transparent" : pl.m ? pl.m.color : Tokens.dim
                                    border.width: pl.hidden ? 1.5 : 0; border.color: Tokens.dim }
                        Text { anchors.verticalCenter: parent.verticalCenter; color: Tokens.text; font.strikeout: pl.hidden
                               text: pl.m ? (pl.m.raw ? pl.m.title : Tr.t(pl.m.title)) : ""
                               font.family: Tokens.font; font.pointSize: 8.9 }
                        Text { anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub
                               text: pl.m ? page.fmt(pl.m, page.nowOf(modelData)) : ""
                               font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                    }
                    // a click hides the line for now, or shows it again
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: page.toggleOff(modelData) }
                    Icon { visible: page.lines.length > 1; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                           name: "x"; size: 12; color: xMa.containsMouse ? Tokens.text : Tokens.dim
                           MouseArea { id: xMa; anchors.fill: parent; anchors.margins: -8; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                       onClicked: page.remove(modelData) } }
                }
            }
            Rectangle {
                id: addBtn
                visible: page.lines.length < 8
                width: addRow.width + 24; height: 30; radius: 15
                color: addMa.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi; border.width: 1; border.color: Tokens.line
                Row { id: addRow; anchors.centerIn: parent; spacing: 6
                      Icon { anchors.verticalCenter: parent.verticalCenter; name: "plus"; size: 14; color: Tokens.text }
                      Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Add"); color: Tokens.text
                             font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } }
                activeFocusOnTab: true
                Accessible.role: Accessible.Button; Accessible.name: Tr.t("Add")
                Keys.onSpacePressed: addMenu.show()
                Keys.onReturnPressed: addMenu.show()
                FocusRing {}
                MouseArea { id: addMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: addMenu.show() }
            }
        }
        Item {                                 // the bands: taller with more kinds of units
            id: bands
            x: 18; y: pills.y + pills.height + 16; width: parent.width - 36
            // 1.41.1: as tall as reads well - one band more, several bands less each - and the numbers of each
            // line under it (it filled the whole page before: a flat line in a huge empty frame)
            readonly property int count: Math.max(1, page.lanes.length)
            readonly property bool many: page.lanes.length > 1
            readonly property real headH: many ? 24 : 0                 // several bands: each one's name above it, never on its line
            readonly property real gapH: many ? 18 : 0
            readonly property real laneH: count === 1 ? Math.max(240, Math.min(400, page.height * 0.42))
                                                      : Math.max(120, Math.min(210, page.height * 0.52 / count))
            height: count * (laneH + headH) + (count - 1) * gapH
            Repeater {
                model: page.lanes
                Item {
                    readonly property var u: page.units[modelData.unit]
                    readonly property var sc: page.laneScale(modelData, bands.laneH > 180)
                    readonly property var series: modelData.items.map(function (m) { return page.values(m.key) })
                    readonly property bool empty: series.every(function (s) { return page.last(s) === null })
                    y: index * (bands.laneH + bands.headH + bands.gapH) + bands.headH; width: bands.width; height: bands.laneH
                    GraphChart {
                        width: parent.width; height: parent.height
                        axisEnd: !Tr.rtl; ticks: parent.sc.ticks
                        series: parent.series
                        colors: modelData.items.map(function (m) { return m.color })
                        fill: true
                        // a new scale glides in instead of jumping
                        minValue: parent.sc.lo; maxValue: parent.sc.hi
                        Behavior on minValue { NumberAnimation { duration: Motion.ms(350); easing.type: Easing.OutCubic } }
                        Behavior on maxValue { NumberAnimation { duration: Motion.ms(350); easing.type: Easing.OutCubic } }
                        slotMs: page.slotMs; slots: page.points; scrollEnd: page.d.end_ms || 0; extra: page.d.extra || 0
                        delayMs: (page.slowLine ? page.d.slow_ms : page.d.delay_ms) || 0
                    }
                    Text { visible: bands.many; x: Tr.rtl ? parent.width - width : 0; y: -21; text: Tr.line(Tr.t(parent.u.name) + (parent.u.unit ? " · " + parent.u.unit : "")); color: Tokens.sub
                           font.family: Tokens.font; font.pointSize: 8; font.weight: Font.DemiBold }
                    Text { visible: parent.empty; anchors.centerIn: parent; color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 9
                           text: modelData.unit === "fps" ? Tr.t("No game is open") : Tr.t("No number yet") }
                }
            }
            Text { visible: page.lanes.length === 0; anchors.centerIn: parent; color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 9; text: Tr.t("Every line is hidden. Click a name to show it.") }
        }
        Item {                                 // the time axis; time runs left to right in both languages
            id: times
            x: 18; y: bands.y + bands.height + 8; width: parent.width - 36; height: 14
            readonly property real gap: 48
            readonly property string ago: page.secs === 0 ? Tr.t("10 s ago") : Tr.t(page.ranges[page.rangeIndex].n + " ago")
            Text { x: Tr.rtl ? parent.width - width : 0; text: times.ago; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
            Text { x: Tr.rtl ? times.gap : parent.width - times.gap - width; text: Tr.t("now"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
        }
        Column {                               // each line in numbers: now, lowest, average, highest of what is shown
            id: nums
            objectName: "graphNumbers"
            x: 18; y: times.y + 30; width: parent.width - 36
            readonly property var cols: ["Now", "Lowest", "Average", "Highest"]
            readonly property real cw: Math.min(130, width * 0.16)
            Item { width: parent.width; height: 26
                Repeater { model: nums.cols
                    Text { x: nums.width - (4 - index) * nums.cw; width: nums.cw; text: Tr.t(modelData); color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold } } }
            Repeater {
                model: page.lines.filter(function (k) { return page.off.indexOf(k) < 0 })
                Item {
                    id: nr
                    readonly property var m: page.metric(modelData)
                    readonly property var st: page.stats(modelData)
                    width: nums.width; height: 38
                    Rectangle { width: parent.width; height: 1; color: Tokens.line }
                    Rectangle { x: 2; anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 5; color: nr.m ? nr.m.color : Tokens.dim }
                    Text { x: 22; anchors.verticalCenter: parent.verticalCenter; width: nums.width - 4 * nums.cw - 30; elide: Text.ElideRight
                           text: nr.m ? (nr.m.raw ? nr.m.title : Tr.t(nr.m.title)) : ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                    Repeater { model: 4
                        Text { x: nums.width - (4 - index) * nums.cw; width: nums.cw; anchors.verticalCenter: parent.verticalCenter
                               text: nr.m ? page.fmt(nr.m, nr.st[index]) : "—"; color: index === 0 ? Tokens.text : Tokens.sub
                               font.family: Tokens.font; font.pointSize: 9.4; font.weight: index === 0 ? Font.Bold : Font.Normal } }
                }
            }
        }
        Text { id: foot; x: 18; y: nums.y + nums.height + 12; width: parent.width - 36; wrapMode: Text.WordWrap; color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 8.4
               text: (page.lines.indexOf("fps") >= 0 ? Tr.t("FPS shows when a game is open.") + " " : "")
                     + Tr.t("Click a name to hide its line.") }

        PopMenu {                              // + Add: every reading, with a tick for the ones on the chart
            id: addMenu; objectName: "addMenu"
            owner: addBtn; width: 260
            x: Math.min(parent.width - width - 12, pills.x + addBtn.x); y: pills.y + addBtn.y + addBtn.height + 6
            // never below the page's end: a smaller window gets a shorter list that scrolls
            room: open || built ? Math.max(120, Math.min(420, page.height - addMenu.parent.mapToItem(page, 0, y).y - 12)) : 420
            Repeater {
                model: addMenu.built ? page.all : []
                Column {
                    id: mi
                    width: parent ? parent.width : 240
                    readonly property bool head: index === 0 || page.all[index - 1].unit !== modelData.unit
                    readonly property bool on: page.lines.indexOf(modelData.key) >= 0
                    Text { visible: mi.head; x: 12; topPadding: 8; bottomPadding: 3; text: Tr.t(page.units[modelData.unit].name); color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 7.9; font.weight: Font.DemiBold }
                    PopRow { raw: true; text: modelData.raw ? modelData.title : Tr.t(modelData.title); on: mi.on
                             opacity: !mi.on && page.lines.length >= 8 ? 0.4 : 1
                             onClicked: mi.on ? page.remove(modelData.key) : page.add(modelData.key)
                             Row { spacing: 8
                                   Icon { visible: mi.on; name: "ok"; size: 15; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                                   Rectangle { width: 9; height: 9; radius: 4.5; color: modelData.color; anchors.verticalCenter: parent.verticalCenter } } }
                }
            }
        }
    }
    }
}
