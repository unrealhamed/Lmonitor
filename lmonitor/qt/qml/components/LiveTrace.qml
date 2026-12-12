import QtQuick
import Lmonitor

// A small live chart of one or two readings (the newest 30 s, read 4 times a second; see
// Backend.live_view). keys: "c_use", "g_use", "r_use", "c_temp", "g_temp", "net_down", "net_up".
LiveLine {
    id: sp
    property var keys: []
    property bool fit: false                 // the scale follows the readings shown (temperatures)
    property real floorTop: 0                // with more than this: the scale grows (network speeds)
    readonly property var d: Clock.live || ({})
    series: keys.map(function (k) { return sp.d[k] || [] })
    slots: d.points || 120; extra: d.extra || 0; slotMs: d.slot_ms || 250; endMs: d.end_ms || 0
    delayMs: (keys.indexOf("c_temp") >= 0 ? d.slow_ms : d.delay_ms) || 0
    readonly property var range: {
        if (!fit && floorTop <= 0) return [0, 100]
        var a = 1e12, b = -1e12
        series.forEach(function (s) { s.forEach(function (v) { if (v !== null && v !== undefined) { if (v < a) a = v; if (v > b) b = v } }) })
        if (floorTop > 0) return [0, Math.max(floorTop, b * 1.1)]
        return a > b ? [0, 100] : [a - Math.max(2, (b - a) * 0.25), b + Math.max(2, (b - a) * 0.25)]
    }
    lo: range[0]; hi: range[1]
    Behavior on lo { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
    Behavior on hi { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
}
