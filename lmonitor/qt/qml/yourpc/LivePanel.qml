import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "../components/scale.js" as Scale
import "fmt.js" as F

// Next to the picture on Home while nothing is opened (1.40.0): this computer, "Live usage" (GPU
// and CPU tiles in the maker's own color with their last minute) and the system: the latest warning,
// cooling over time, the last cooling test, network, the last game. 1.41.1: the parts (RAM, SSD, fans, heatsink, battery) are
// only on the drawing next to it - they were here a second time - so all of it fits at 1280 x 800. Real readings once a second from the existing sensor loop; numbers glide in 300 ms; "—"
// when a reading is missing. It scrolls when the window is small.
Item {
    id: lp
    property var page
    property bool wide: false                   // under the picture (small window): two columns
    // what the rows need (never from height: the page sets height from this in a small window, and
    // while `wide` was still settling that made a binding loop)
    readonly property real contentHeight: col.height
    readonly property var cool: backend.dashboard && backend.dashboard.cool_last ? backend.dashboard.cool_last : null
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var cards: page ? page.cards || ({}) : ({})
    readonly property var fast: Clock.live.now || ({})      // the newest readings, 4 times a second
    function now(k, v) { return F.known(fast[k]) ? fast[k] : v }
    readonly property var cpu: lv.cpu || ({})
    readonly property var gpu: lv.gpu || ({})
    readonly property var net: lv.network || ({})
    readonly property var last: page && page.now ? page.now.last || null : null
    readonly property bool hasGpu: hw.gpu ? hw.gpu.discrete === true : false
    // the maker's own color, only in this panel: NVIDIA green, AMD Radeon red, Intel blue,
    // Ryzen orange (unknown maker: the page's heat / violet colors)
    function brand(kind) {
        var L = Tokens.light
        return kind === "nvidia" ? (L ? "#5E9400" : "#76B900") : kind === "radeon" ? (L ? "#C8102E" : "#ED1C24")
             : kind === "intel" ? (L ? "#0068B5" : "#3D9BE9") : kind === "ryzen" ? (L ? "#D9541A" : "#F7731F") : ""
    }
    readonly property string cpuMaker: { var c = hw.cpu || {}, n = (c.name || "").toLowerCase()
        return c.brand === "RYZEN" || n.indexOf("amd") >= 0 ? "ryzen" : n.indexOf("intel") >= 0 || c.brand === "CORE" ? "intel" : "" }
    readonly property string gpuMaker: { var n = (hw.gpu ? hw.gpu.name || "" : "").toLowerCase()
        return /nvidia|geforce|rtx|gtx|quadro/.test(n) ? "nvidia" : /radeon|amd/.test(n) ? "radeon" : /intel|arc/.test(n) ? "intel" : "" }
    // the entrance after the launch intro: rows rise one after another (70 ms apart), numbers count up
    property real enterT: 99
    property real countK: 1
    function rowK(i) { var k = Math.max(0, Math.min(1, (enterT - 0.2 - i * 0.07) / 0.5)); return 1 - Math.pow(1 - k, 3) }
    function entrance() { enterAnim.restart(); countAnim.restart() }
    NumberAnimation { id: enterAnim; target: lp; property: "enterT"; from: 0; to: 1.4; duration: 1400 }
    NumberAnimation { id: countAnim; target: lp; property: "countK"; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic }
    readonly property color cpuC: brand(cpuMaker) !== "" ? brand(cpuMaker) : Tokens.ypHeat
    readonly property color gpuC: brand(gpuMaker) !== "" ? brand(gpuMaker) : Tokens.ypWrite
    readonly property string cpuMakerName: ({intel: "Intel", ryzen: "AMD Ryzen"})[cpuMaker] || ""
    readonly property string gpuMakerName: ({nvidia: "NVIDIA", radeon: "AMD Radeon", intel: "Intel"})[gpuMaker] || ""

    // 1.41.1: in the unit that fits (B/s, KB/s, MB/s, or bits), the newest reading itself: "0.0 MB/s" stood still before
    function speed(k, v) { var x = now(k, v); return F.known(x) ? Scale.net(x, backend.settings.net_unit) : F.DASH }
    function size(bytes) { return !F.known(bytes) ? F.DASH : bytes >= 1e9 ? (bytes / 1073741824).toFixed(1) + " GB" : Math.round(bytes / 1048576) + " MB" }
    function dur(secs) {
        if (!F.known(secs) || secs <= 0) return ""
        var h = Math.floor(secs / 3600), m = Math.round(secs % 3600 / 60)
        if (Tr.rtl) return h ? h + " ساعت و " + m + " دقیقه" : m + " دقیقه"
        return h ? h + " h " + m + " min" : m + " min"
    }
    function when(t) {
        if (!t) return ""
        var d = new Date(t * 1000), now = new Date()
        var day0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
        var hm = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2)
        if (d.getTime() >= day0) return Tr.line(Tr.t("today") + " " + hm)
        if (d.getTime() >= day0 - 86400000) return d.getHours() >= 18 ? Tr.t("last night") : Tr.line(Tr.t("yesterday") + " " + hm)
        return Tr.date(t, false)
    }

    // a number that glides to its new value (300 ms), stepped by the page's one 50 Hz clock
    // (Motion): an animation of its own would draw the whole window at the screen's full rate
    // (measured: ~100 frames a second on a 144 Hz laptop, 44 % of a core for a still Home page)
    component Glide: QtObject {
        id: gl
        property real target: 0
        property bool known: false
        property real v: 0
        property real from: 0
        property real k: 1
        onTargetChanged: {
            if (!Motion.active || Motion.reduced) { v = target; k = 1; return }
            from = v; k = 0
        }
        property Connections step: Connections {
            target: Motion
            enabled: gl.k < 1
            function onStepped(dt) {
                gl.k = Math.min(1, gl.k + dt / 0.3)
                gl.v = gl.from + (gl.target - gl.from) * (1 - Math.pow(1 - gl.k, 3))
            }
        }
    }
    readonly property bool laptop: page ? page.laptop : false
    function deg(v) { return F.known(v) ? Math.round(v) + "\u00b0C" : F.DASH }
    function mhz(v) { return F.known(v) && v > 0 ? Math.round(v) + " MHz" : "" }
    function openPart(p) { if (page) page.open(p, -1, -1) }
    readonly property var alerts: backend.alerts.recent || []
    readonly property int alertsOpen: backend.alerts.open || 0

    component Tile: Rectangle {                  // GPU / CPU: load, model, the last minute, readings
        id: uc
        property string name: ""
        property string model: ""
        property real use: 0
        property bool known: false
        property color tone: Tokens.accent
        property var temp: null
        property string kind: "cpu"              // which temperature limits color it
        property var clock: null                 // MHz
        property var power: null
        property string key: ""                  // its line: a key of backend.live
        signal clicked()
        Glide { id: gu; target: uc.use }
        height: 112; radius: 14; color: tma.containsMouse ? Qt.tint(Tokens.well, Tokens.tint(uc.tone, 0.09)) : Tokens.well
        Text { x: 12; y: 14; text: uc.name; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.Bold }
        Text { anchors.right: parent.right; anchors.rightMargin: 12; y: 6
               text: uc.known ? Math.round(gu.v * lp.countK) + "%" : "\u2014"; color: uc.tone
               font.family: Tokens.fontDisplay; font.pixelSize: 20; font.weight: Font.Bold }
        Text { x: 12; y: 34; width: uc.width - 24; elide: Text.ElideRight; text: uc.model; color: Tokens.dim
               font.family: Tokens.font; font.pointSize: 7.6 }
        LiveTrace { x: 12; y: 54; width: uc.width - 24; height: 26; keys: [uc.key]; colors: [uc.tone]; fillTop: 0 }
        Item {                                   // temperature, power, clock: one line, each at its own place
            id: nums                             // (a longer number never moves the others); from the left in Persian too
            z: 1                                 // above the tile's click area: the "i" of a missing reading takes its own click
            x: 12; y: 86; width: uc.width - 22; height: 14
            Repeater {
                model: 3
                Text {
                    readonly property real at: nums.width * [0, 0.28, 0.58][index]
                    readonly property string v: index === 0 ? lp.deg(uc.temp) : index === 1 ? (F.known(uc.power) ? Math.round(uc.power) + " W" : "") : lp.mhz(uc.clock)
                    text: v; x: Tr.rtl ? nums.width - at - width : at
                    color: index === 0 ? Tokens.ypTemp(uc.temp, uc.kind) : Tokens.text
                    font.family: Tokens.font; font.pointSize: uc.width < 150 ? 7.3 : 7.8; font.weight: Font.Bold; font.features: { "tnum": 1 }
                    WhyDot { x: parent.implicitWidth + 4; anchors.verticalCenter: parent.verticalCenter   // the numbers read left to right in both languages
                             kind: uc.kind; missing: index === 0 && !F.known(uc.temp) }   // 1.41.0: why the "--"
                }
            }
        }
        MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: uc.clicked() }
    }
    component Rise: Translate { property int i: 0; y: 14 * (1 - lp.rowK(i)) }
    component Io: Column {                       // two speeds under each other
        property string a: ""
        property string b: ""
        spacing: 1
        Text { anchors.right: parent.right; text: "\u2193 " + parent.a; color: Tokens.cyan; font.family: Tokens.font; font.pointSize: 8.1; font.weight: Font.Bold }
        Text { anchors.right: parent.right; text: "\u2191 " + parent.b; color: Tokens.orange; font.family: Tokens.font; font.pointSize: 8.1; font.weight: Font.Bold }
    }
    Flickable {
        id: flick
        anchors.fill: parent; contentHeight: col.height; clip: true
        interactive: !lp.wide && contentHeight > height; boundsBehavior: Flickable.StopAtBounds
        Column {
        id: col
        width: parent.width; spacing: 12
        Column {
            id: rows
            width: parent.width; spacing: 8
            Item {                               // this computer
                width: parent.width; height: 48
                opacity: lp.rowK(0); transform: Rise { i: 0 }
                Rectangle { y: 2; width: 36; height: 36; radius: 10; color: Tokens.accentA(0.12)
                            Icon { anchors.centerIn: parent; name: lp.laptop ? "laptop" : "tower"; color: Tokens.accent } }
                Text { x: 46; y: 0; width: parent.width - 46; elide: Text.ElideRight; color: Tokens.text
                       text: { var y = lp.hw.system || ({}); return (y.family && y.family.length > 2 ? y.family : "") || y.model || y.family || Tr.t("Your PC") }   // some firmware names the family "X"
                       font.family: Tokens.font; font.pointSize: 10.5; font.weight: Font.Bold }
                Text { x: 46; y: 22; text: Tr.t("Click a part to look closer"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 }
            }
            Item {
                width: parent.width; height: 16
                opacity: lp.rowK(1); transform: Rise { i: 1 }
                Text { x: 4; text: Tr.t("Live usage"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold }
                Row { anchors.right: parent.right; anchors.rightMargin: 4; spacing: 6
                      Rectangle { width: 6; height: 6; radius: 3; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter
                                  opacity: Motion.reduced ? 1 : 0.55 + 0.45 * Motion.wave(2) }
                      Text { text: Tr.t("live"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 } }
            }
            Row {
                width: parent.width; spacing: 8
                opacity: lp.rowK(1); transform: Rise { i: 1 }
                Tile { width: (parent.width - 8) / 2; name: "GPU"; tone: lp.gpuC
                       model: F.shortGpu(lp.hw.gpu ? lp.hw.gpu.name : "")
                       use: F.known(lp.fast.g_use) ? lp.fast.g_use : lp.gpu.use || 0; known: F.known(lp.fast.g_use) || F.known(lp.gpu.use); key: "g_use"
                       temp: lp.now("g_temp", lp.gpu.temp); kind: "gpu"; clock: lp.now("g_clk", lp.gpu.clock); power: lp.now("g_pow", lp.gpu.power); onClicked: if (lp.hasGpu) lp.openPart("gpu") }
                Tile { width: (parent.width - 8) / 2; name: "CPU"; tone: lp.cpuC
                       model: F.cpuModel(lp.hw.cpu)
                       use: F.known(lp.fast.c_use) ? lp.fast.c_use : lp.cpu.use || 0; known: F.known(lp.fast.c_use) || F.known(lp.cpu.use); key: "c_use"
                       temp: lp.now("c_temp", lp.cpu.temp); clock: lp.now("c_clk", lp.cpu.clock); power: lp.now("c_pow", lp.cpu.power); onClicked: lp.openPart("cpu") }
            }
            Text { x: 4; text: Tr.t("System"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold
                   opacity: lp.rowK(3) }
            ListGroup {
                width: parent.width; inset: true
                opacity: lp.rowK(4); transform: Rise { i: 4 }
                ListRow { icon: "bell"; title: "Recent alerts"; noteLines: 2
                          note: lp.alerts.length ? Tr.line(Tr.t(lp.alerts[0].title) + " · " + lp.alerts[0].when) : "No warnings so far"
                          clickable: true; onClicked: lp.Window.window.goTo("Hardware")
                          Tag { visible: lp.alertsOpen > 0; tone: Tokens.hot; text: Tr.line(lp.alertsOpen + Tr.t(" open")) } }
                ListRow {                        // 1.41.0: cooling over time (Hardware has the whole of it)
                    id: coolRow
                    objectName: "homeCooling"
                    readonly property var c: backend.dashboard && backend.dashboard.cooling ? backend.dashboard.cooling : null
                    readonly property var parts: c ? ["cpu", "gpu"].map(function (k) { return c[k] || ({}) })
                                                       .filter(function (x) { return x.status && x.status !== "none" }) : []
                    readonly property real worst: { var w = -99; for (var i = 0; i < parts.length; ++i) if (parts[i].diff !== undefined && parts[i].status !== "learning") w = Math.max(w, parts[i].diff); return w }
                    readonly property bool known: worst > -99
                    readonly property int days: { var d = 0; for (var i = 0; i < parts.length; ++i) d = Math.max(d, parts[i].days || 0); return d }
                    readonly property int matched: { var m = 0; for (var i = 0; i < parts.length; ++i) m = Math.max(m, parts[i].matched || 0); return m }
                    readonly property real clean: c && c.clean ? c.clean : 6
                    icon: "fan"; title: "Cooling over time"; noteLines: 2; valueLow: true
                    note: !parts.length ? "Not enough games yet"
                          : !known ? (days < (c.need_days || 8) ? Tr.line(Tr.t("A fair comparison needs about 8 days of games: ") + days + Tr.t(" days so far"))
                                                                : Tr.line(matched + Tr.t(" of 4 recent sessions compared so far")))
                          : "Against its first week"                       // the value says how (Hardware has the whole sentence)
                    value: !known ? "" : Math.abs(worst) < 3 ? Tr.t("As before") : (worst > 0 ? "+" : "−") + Math.abs(Math.round(worst)) + "°"
                    valueColor: !known ? Tokens.sub : worst >= clean ? Tokens.hot : worst >= 3 ? Tokens.orange : Tokens.good
                    valueStrong: known && worst >= 3
                    clickable: true; onClicked: lp.Window.window.goTo("Hardware")
                }
                ListRow {                        // 1.41.1: the last cooling test: how it stands to the first one, and when
                    id: coolTestRow
                    objectName: "homeCoolTest"
                    readonly property var vs: lp.cool ? lp.cool.vs || null : null
                    // "3% better" is short enough for the row; "the same" says to what
                    readonly property var words: !vs ? null : vs.tone === "good" || vs.tone === "warn" ? vs.short : vs.text
                    icon: "thermo"; title: "Last cooling test"; noteLines: 2; valueLow: true
                    note: lp.cool ? lp.when(lp.cool.when) : "Not tested yet"
                    value: !lp.cool ? "" : !words ? F.DASH : Tr.lang === "fa" ? Tr.line(words[1]) : words[0]
                    valueColor: !vs ? Tokens.sub : vs.tone === "good" ? Tokens.good : vs.tone === "warn" ? Tokens.warn : Tokens.sub
                    clickable: true; onClicked: lp.Window.window.goTo("Cooling test")
                }
                ListRow { icon: "net"; title: "Network"; noteLines: 2
                          note: Tr.line(F.join([lp.net.kind || lp.net.adapter || "", lp.net.today ? Tr.t("today") + "\u00a0" + lp.net.today.replace(" ", "\u00a0") : ""]))
                          clickable: true; onClicked: lp.Window.window.goTo("Network usage")
                          Io { objectName: "homeNet"; a: lp.speed("net_down", lp.net.down); b: lp.speed("net_up", lp.net.up) } }
                ListRow { visible: lp.last !== null; icon: "game"; title: "Last game session"; noteLines: 2
                          note: lp.last ? Tr.line(F.join([lp.last.game, lp.when(lp.last.start), lp.dur(lp.last.duration)])) : ""
                          value: lp.last && F.known(lp.last.avg_fps) ? Math.round(lp.last.avg_fps) + " FPS" : F.DASH; valueColor: Tokens.accent; valueStrong: true
                          clickable: true; onClicked: lp.Window.window.goTo("Sessions") }
            }
            Item { width: 1; height: 6 }
        }
        }
    }
}
