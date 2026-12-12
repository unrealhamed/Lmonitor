import QtQuick
import Lmonitor
import "../components"

// Graphs (1.40.0): one chart for any mix of readings. Each kind of unit gets its own band with
// its own scale (temperature, usage, power, frame rate, network, fan speed), so different units
// are never drawn against one shared, misleading scale. Ready-made sets on the side; the chosen
// lines, hidden lines and the time range (real time or one minute) are remembered. Every value is a real reading
// (backend.graphs); a reading that is missing leaves a gap and says "No sensor data".
Item {
    id: page
    readonly property var ranges: [{s: 0, n: "Real time"}, {s: 60, n: "1 min"}]
    readonly property int secs: backend.settings.graph_secs === 60 ? 60 : 0
    readonly property int rangeIndex: secs === 60 ? 1 : 0
    readonly property real slotMs: d.slot_ms || 1000
    readonly property int points: d.points || 60
    property var d: backend.graphs(secs)
    function refresh() { d = backend.graphs(secs) }
    onSecsChanged: refresh()
    Connections { target: backend; function onLiveChanged() { page.refresh() } }      // 4 new readings a second
    Component.onCompleted: backend.setGraphsOpen(true)
    Component.onDestruction: backend.setGraphsOpen(false)
    // a reading of the sensor library comes once a second: the chart is then drawn a little later, so
    // every line's end is already there when it slides in
    readonly property bool slowLine: lines.some(function (k) { return k === "c_temp" || k === "c_pow" || k.indexOf("fan:") === 0 })

    // ---- every reading that can go on the chart; its unit decides its band
    readonly property var units: ({
        temp: {name: "Temperature", suffix: "°", unit: "°C", min: 20, step: 5, fit: true},
        pct: {name: "Usage", suffix: "%", unit: "%", min: 0, fixed: 100},
        w: {name: "Power", suffix: " W", unit: "W", min: 0, step: 10},
        fps: {name: "FPS", suffix: "", min: 0, step: 30},
        net: {name: "Network", kind: "net", min: 0, step: 0},
        rpm: {name: "Fan speed", kind: "rpm", unit: "rpm", min: 0, step: 500}})
    readonly property var unitOrder: ["temp", "pct", "w", "fps", "net", "rpm"]
    readonly property var base: [
        {key: "c_temp", title: "CPU temperature", unit: "temp", color: "#F28C38"},
        {key: "g_temp", title: "GPU temperature", unit: "temp", color: "#E5484D"},
        {key: "g_hot", title: "GPU hot spot", unit: "temp", color: "#C2417A"},
        {key: "c_use", title: "CPU usage", unit: "pct", color: "#3B82F6"},
        {key: "g_use", title: "GPU usage", unit: "pct", color: "#22A06B"},
        {key: "r_use", title: "RAM usage", unit: "pct", color: "#8E6CEF"},
        {key: "c_pow", title: "CPU power", unit: "w", color: "#D9A514"},
        {key: "g_pow", title: "GPU power", unit: "w", color: "#14A3A0"},
        {key: "fps", title: "FPS", unit: "fps", color: "#4F86F7", rt: true},
        {key: "net_down", title: "Download", unit: "net", color: "#2AA7C4"},
        {key: "net_up", title: "Upload", unit: "net", color: "#E39A35"}]
    // the names change only when a fan appears / disappears: a text key keeps the lists from
    // being rebuilt on every new reading
    readonly property string fanKey: Object.keys(d.fans || {}).join("\u0001")
    readonly property var fanNames: fanKey === "" ? [] : fanKey.split("\u0001")
    readonly property var fanColors: ["#8E8E93", "#5E9EA0", "#B08D57", "#7C83B0"]
    readonly property var all: base.concat(fanNames.map(function (n, i) {
        return {key: "fan:" + n, title: n, unit: "rpm", color: fanColors[i % fanColors.length], raw: true} }))
    function metric(key) {
        for (var i = 0; i < all.length; ++i) if (all[i].key === key) return all[i]
        if (key.indexOf("fan:") === 0) return {key: key, title: key.substring(4), unit: "rpm", color: fanColors[0], raw: true}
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
    function fmt(m, v) {
        if (v === null || v === undefined) return "—"
        var u = units[m.unit]
        if (u.kind === "net") return Tokens.fmtNet(v, backend.settings.net_unit)
        if (u.kind === "rpm") return Math.round(v) + Tr.t(" RPM")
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
    // temperatures: the scale fits the readings (5° steps, labelled), like the approved design
    function laneSpan(l) {
        var lo = 1e9, hi = -1e9
        l.items.forEach(function (it) { page.values(it.key).forEach(function (v) {
            if (v !== null && v !== undefined) { if (v < lo) lo = v; if (v > hi) hi = v } }) })
        return lo > hi ? null : [lo, hi]
    }
    function laneMin(l) {
        var u = units[l.unit]
        if (!u.fit) return u.min || 0
        var sp = laneSpan(l)
        return sp ? Math.max(0, Math.floor((sp[0] - 3) / 5) * 5) : (u.min || 0)
    }
    function laneMax(l) {
        var u = units[l.unit]
        if (u.fixed) return u.fixed
        if (u.fit) { var sp = laneSpan(l); return sp ? Math.max(laneMin(l) + 10, Math.ceil((sp[1] + 3) / 5) * 5) : 100 }
        var m = 0
        l.items.forEach(function (it) { page.values(it.key).forEach(function (v) { if (v !== null && v !== undefined && v > m) m = v }) })
        if (u.kind === "net") return Math.max(1024, m * 1.15)
        var st = u.step || 10
        return Math.max(st, Math.ceil(m * 1.12 / st) * st)
    }

    // parts of the scale: whole numbers on its lines
    function laneDivs(l, tall) {
        var u = units[l.unit]
        if (!u.fit) return tall ? 4 : 2
        var n = Math.round((laneMax(l) - laneMin(l)) / 5), most = tall ? 5 : 3
        for (var k = 1; k <= n; ++k) if (n % k === 0 && n / k <= most) return n / k
        return 2
    }

    // ---- ready-made sets
    readonly property var presets: [
        {name: "Temperatures", keys: ["c_temp", "g_temp", "g_hot"]},
        {name: "Usage", keys: ["c_use", "g_use", "r_use"]},
        {name: "Gaming", keys: ["fps", "g_use", "g_temp"]},
        {name: "Network", keys: ["net_down", "net_up"]},
        {name: "Fan speed", keys: []},
        {name: "Power", keys: ["c_pow", "g_pow"]}]
    function presetKeys(p) { return p.name === "Fan speed" ? fanNames.map(function (n) { return "fan:" + n }) : p.keys }
    function presetOn(p) { var k = presetKeys(p); return k.length > 0 && k.length === lines.length && k.every(function (x) { return page.lines.indexOf(x) >= 0 }) }

    // ================================================================= layout
    readonly property real sideW: 250
    readonly property string presetName: { var p = presets.filter(presetOn)[0]; return p ? p.name : "" }
    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: Math.max(side.height, chartCard.height) + 32
        boundsBehavior: Flickable.StopAtBounds
        MouseArea { width: flick.width; height: flick.contentHeight; enabled: addMenu.open; onClicked: addMenu.open = false }
    Column {                                   // the ready-made sets
        id: side
        width: page.sideW; spacing: 10
        SectionTitle { text: "Presets" }
        Card {
            width: parent.width; height: presetCol.height
            Column {
                id: presetCol; width: parent.width
                Repeater {
                    model: page.presets
                    Item {
                        readonly property var keys: page.presetKeys(modelData)
                        readonly property bool on: page.presetOn(modelData)
                        width: presetCol.width; height: 52
                        opacity: keys.length ? 1 : 0.5
                        Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 14
                                    color: parent.on ? Tokens.accentA(0.13) : pMa.containsMouse ? Tokens.well : "transparent" }
                        Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                        Text { x: 16; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(modelData.name); color: parent.on ? Tokens.accent : Tokens.text
                               font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                        Text { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold
                               text: { var k = parent.keys      // the first of its lines that has a reading
                                       for (var i = 0; i < k.length; ++i) { var m = page.metric(k[i]), v = m ? page.nowOf(k[i]) : null
                                                                            if (v !== null && v !== undefined) return page.fmt(m, v) }
                                       return "—" } }
                        MouseArea { id: pMa; anchors.fill: parent; hoverEnabled: true; enabled: parent.keys.length > 0
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: { page.setOff([]); page.setLines(parent.keys) } }
                    }
                }
            }
        }
        Text { x: 4; width: parent.width - 8; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4; lineHeight: 1.15
               text: Tr.t("A preset fills the chart. Add or remove single lines on the chart itself.") }
    }

    Card {                                     // the chart
        id: chartCard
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
                MouseArea { id: addMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: addMenu.open = !addMenu.open }
            }
        }
        Item {                                 // the bands: taller with more kinds of units
            id: bands
            x: 18; y: pills.y + pills.height + 16; width: parent.width - 36
            height: Math.max(300, Math.min(540, 120 + page.lanes.length * 120))
            readonly property real gapH: 18
            readonly property real laneH: page.lanes.length ? (height - gapH * (page.lanes.length - 1)) / page.lanes.length : height
            Repeater {
                model: page.lanes
                Item {
                    readonly property var u: page.units[modelData.unit]
                    readonly property var series: modelData.items.map(function (m) { return page.values(m.key) })
                    readonly property bool empty: series.every(function (s) { return page.last(s) === null })
                    y: index * (bands.laneH + bands.gapH); width: bands.width; height: bands.laneH
                    GraphChart {
                        width: parent.width; height: parent.height
                        axisEnd: !Tr.rtl; divs: page.laneDivs(modelData, bands.laneH > 180)
                        series: parent.series
                        colors: modelData.items.map(function (m) { return m.color })
                        fill: true
                        // a new scale glides in instead of jumping
                        minValue: page.laneMin(modelData); maxValue: page.laneMax(modelData)
                        Behavior on minValue { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
                        Behavior on maxValue { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
                        fmtKind: parent.u.kind || ""
                        unit: parent.u.kind ? "" : parent.u.suffix
                        slotMs: page.slotMs; slots: page.points; scrollEnd: page.d.end_ms || 0; extra: page.d.extra || 0
                        delayMs: (page.slowLine ? page.d.slow_ms : page.d.delay_ms) || 0
                    }
                    // the band's name, over the old end of the line (time runs left to right)
                    Text { x: Tr.rtl ? parent.width - width - 6 : 6; y: 4; text: Tr.t(parent.u.name) + (parent.u.unit ? " · " + parent.u.unit : ""); color: Tokens.sub
                           font.family: Tokens.font; font.pointSize: 8; font.weight: Font.DemiBold }
                    Text { visible: parent.empty; anchors.centerIn: parent; color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 9
                           text: modelData.unit === "fps" ? Tr.t("No game in front") : Tr.t("No sensor data") }
                }
            }
            Text { visible: page.lanes.length === 0; anchors.centerIn: parent; color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 9; text: Tr.t("Every line is hidden. Click a name to show it.") }
        }
        Item {                                 // the time axis; time runs left to right in both languages
            id: times
            x: 18; y: bands.y + bands.height + 8; width: parent.width - 36; height: 14
            readonly property string ago: page.secs === 0 ? Tr.t("10 s ago") : Tr.t(page.ranges[page.rangeIndex].n + " ago")
            Text { x: Tr.rtl ? parent.width - width : 0; text: times.ago; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
            Text { x: Tr.rtl ? 44 : parent.width - 44 - width; text: Tr.t("now"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
        }
        Text { id: foot; x: 18; y: times.y + 26; width: parent.width - 36; wrapMode: Text.WordWrap; color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 8.4
               text: (page.lines.indexOf("fps") >= 0 ? Tr.t("FPS needs a game in front.") + " " : "")
                     + Tr.t("Lines with different units get their own band and scale. Click a name to hide its line.") }

        Rectangle {                            // + Add: every reading, with a tick for the ones on the chart
            id: addMenu
            property bool open: false
            visible: open
            z: 5
            x: Math.min(parent.width - width - 12, pills.x + addBtn.x); y: pills.y + addBtn.y + addBtn.height + 6
            width: 260; height: Math.min(380, menuCol.height + 12); radius: 12
            color: Tokens.menu; border.width: 1; border.color: Tokens.lineStrong
            MouseArea { anchors.fill: parent }
            Flickable {
                anchors.fill: parent; anchors.margins: 6; contentHeight: menuCol.height; clip: true
                Column {
                    id: menuCol; width: parent.width
                    Repeater {
                        model: page.all
                        Column {
                            id: mi
                            width: menuCol.width
                            readonly property bool head: index === 0 || page.all[index - 1].unit !== modelData.unit
                            readonly property bool on: page.lines.indexOf(modelData.key) >= 0
                            Text { visible: mi.head; x: 10; topPadding: 6; bottomPadding: 2; text: Tr.t(page.units[modelData.unit].name); color: Tokens.dim
                                   font.family: Tokens.font; font.pointSize: 7.7; font.weight: Font.DemiBold }
                            Rectangle {
                                width: parent.width; height: 32; radius: 7
                                color: mMa.containsMouse ? Tokens.accent : "transparent"
                                opacity: !mi.on && page.lines.length >= 8 ? 0.4 : 1
                                Rectangle { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; radius: 4.5; color: modelData.color }
                                Text { x: 28; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 60; elide: Text.ElideRight
                                       text: modelData.raw ? modelData.title : Tr.t(modelData.title); color: mMa.containsMouse ? Tokens.accentText : Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9 }
                                Icon { visible: mi.on; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                       name: "ok"; size: 15; color: mMa.containsMouse ? Tokens.accentText : Tokens.accent }
                                MouseArea { id: mMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                            onClicked: mi.on ? page.remove(modelData.key) : page.add(modelData.key) }
                            }
                        }
                    }
                }
            }
        }
    }
    }
}
