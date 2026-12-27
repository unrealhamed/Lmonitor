import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../components/scale.js" as Scale
import "../yourpc/fmt.js" as F

// Classic Home (1.40.0): one line saying how the PC is right now, three live tiles (CPU, GPU, RAM -
// each with its last minute), then at a glance (latest warning, network, battery, the last game)
// next to the drives and the suggestions. Every number is a real reading; a missing one shows "—"
// and the sentence says less.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: backend.dashboard
    readonly property bool ready: d && d.ready === true
    readonly property var cards: ready && d.cards ? d.cards : ({})
    // the newest readings over the once-a-second ones, as on Your PC
    readonly property var cpuC: F.over(cards.cpu, fast, {use: "c_use", temp: "c_temp", clock_mhz: "c_clk", power_w: "c_pow"})
    readonly property var gpuC: F.over(cards.gpu, fast, {use: "g_use", temp: "g_temp", clock_mhz: "g_clk", power_w: "g_pow"})
    readonly property var ramC: cards.ram || ({})
    readonly property var net: ready && d.network ? d.network : ({})
    readonly property var pc: ready && d.pc_info ? d.pc_info : ({})
    readonly property var now: ready && d.now ? d.now : ({})
    readonly property var drives: ready && d.drives ? d.drives : []
    readonly property var ins: ready && d.insights ? d.insights : ({items: []})
    readonly property var hwb: (backend.hardwareLayout || ({})).battery || ({})
    readonly property var alerts: backend.alerts.recent || []
    readonly property var fast: Clock.live.now || ({})        // the newest readings, 4 times a second
    readonly property string subtitle: {                      // (asked again with every reading: the app stays open for days)
        var tick = page.d, h = new Date().getHours(), y = (backend.hardwareLayout || ({})).system || ({})
        var n = y.family || y.model || (ready && d.pc ? d.pc : "")
        return Tr.line(Tr.t(h < 5 ? "Good evening" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening") + (n ? " · " + n : ""))
    }

    function speed(k, v) { var x = F.known(fast[k]) ? fast[k] : v; return F.known(x) ? Scale.net(x, backend.settings.net_unit) : "—" }       // the newest, in the unit that fits
    function num(v, digits) { return F.known(v) ? (digits ? v.toFixed(digits) : String(Math.round(v))) : "—" }
    function go(name) { Window.window.goTo(name) }

    // ---- the one-line state: a game in front, very hot, or fine (only from real readings)
    readonly property var mood: {
        var gm = page.now.game
        if (gm) return {tone: Tokens.good, icon: "game", title: Tr.line(Tr.t("Playing ") + gm.name),
                        sub: Tr.line(F.join([gm.fps + " FPS", "CPU " + F.deg(page.cpuC.temp), "GPU " + F.deg(page.gpuC.temp)]))}
        if ((F.known(page.cpuC.temp) && Math.round(page.cpuC.temp) >= Tokens.tempLimits.cpu[0]) || (F.known(page.gpuC.temp) && Math.round(page.gpuC.temp) >= Tokens.tempLimits.gpu[0]))
            return {tone: Tokens.danger, icon: "flame", title: Tr.t("Your PC is running very hot"),
                    sub: Tr.t("Check that the fans turn and the air vents are not blocked.")}
        var parts = []
        if (F.known(page.cpuC.temp)) parts.push("CPU " + F.deg(page.cpuC.temp))
        if (F.known(page.gpuC.temp)) parts.push("GPU " + F.deg(page.gpuC.temp))
        if (F.known(page.ramC.use)) parts.push("RAM " + Math.round(page.ramC.use) + "%")
        if (!parts.length) return {tone: Tokens.sub, icon: "clock", title: Tr.t("Reading your PC…"), sub: ""}
        if (backend.alerts.open) return {tone: Tokens.hot, icon: "alert", title: Tr.t(page.alerts.length ? page.alerts[0].title : "Recent alerts"), sub: Tr.line(F.join(parts))}
        return {tone: Tokens.good, icon: "ok", title: Tr.t("Everything looks fine"), sub: Tr.line(F.join(parts))}
    }

    // ---- a wide live chart: its lines with their newest values, as tall as the page leaves room for (1.41.1)
    component Wide: Card {
        id: wd
        property string title: ""
        property var keys: []
        property var names: []
        property var vals: []
        property var colors: []
        property bool fit: false
        property real floorTop: 0
        signal clicked()
        Text { x: 20; y: 16; text: Tr.t(wd.title); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
        Row { anchors.right: parent.right; anchors.rightMargin: 20; y: 15; spacing: 18
              Repeater { model: wd.keys.length
                         Row { spacing: 7
                               Rectangle { width: 10; height: 3; radius: 1.5; color: wd.colors[index]; anchors.verticalCenter: parent.verticalCenter }
                               Text { text: Tr.t(wd.names[index]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; anchors.verticalCenter: parent.verticalCenter }
                               Text { text: wd.vals[index] || "—"; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter } } } }
        Repeater {                              // the scale of the temperatures: lowest, middle, highest
            model: wd.fit ? 3 : 0
            Item { x: 20; y: Math.round(48 + (wd.height - 66) * index / 2); width: wd.width - 40
                   Rectangle { x: 34; width: parent.width - 34; height: 1; color: Tokens.line }
                   Text { y: index === 0 ? -2 : index === 1 ? -7 : -12; text: Math.round(wtr.range[1] - (wtr.range[1] - wtr.range[0]) * index / 2) + "°"; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 } }
        }
        LiveTrace { id: wtr; x: wd.fit ? 54 : 20; y: 48; width: parent.width - x - 20; height: parent.height - 66; keys: wd.keys; colors: wd.colors; fit: wd.fit; minSpan: wd.fit ? 20 : 0; floorTop: wd.floorTop }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: wd.clicked() }
    }

    // ---- a live tile: name, temperature, the big number, power and clock, its last minute
    component Tile: Card {
        id: tl
        property string name: ""
        property color tone: Tokens.accent
        property string rtext: ""
        property color rightColor: Tokens.sub
        property bool strong: true
        property string big: "—"
        property string unit: ""
        property var sides: []
        property string key: ""                 // its line: a key of backend.live
        property string part: ""
        height: 172
        Row { x: 20; y: 19; spacing: 8
              Rectangle { width: 8; height: 8; radius: 4; color: tl.tone; anchors.verticalCenter: parent.verticalCenter }
              Text { text: tl.name; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold } }
        Text { anchors.right: parent.right; anchors.rightMargin: 20; y: 18; text: tl.rtext; color: tl.rightColor
               font.family: Tokens.font; font.pointSize: tl.strong ? 10.3 : 8.5; font.weight: tl.strong ? Font.Bold : Font.Normal }
        // the number and its unit read left to right in both languages
        Row { x: 20; y: 40; spacing: 3; layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
              Text { id: bigT; text: tl.big; color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 34; font.weight: Font.DemiBold }
              Text { text: tl.unit; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 13; anchors.baseline: bigT.baseline } }
        Column { anchors.right: parent.right; anchors.rightMargin: 20; y: 52; spacing: 3
                 Repeater { model: tl.sides.length
                            Text { anchors.right: parent.right; text: tl.sides[index] || ""; visible: text !== ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.Bold } } }
        LiveTrace { x: 20; y: 100; width: parent.width - 40; height: 54; keys: [tl.key]; colors: [tl.tone] }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: Window.window.openPart(tl.part) }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 14

            Card {                                  // ---- how the PC is right now
                width: parent.width; height: 96
                Rectangle { x: 24; anchors.verticalCenter: parent.verticalCenter; width: 52; height: 52; radius: 16
                            color: Tokens.tint(page.mood.tone, 0.15)
                            Icon { anchors.centerIn: parent; name: page.mood.icon; color: page.mood.tone; size: 21 } }
                Column { x: 94; anchors.verticalCenter: parent.verticalCenter; spacing: 2; width: parent.width - 94 - lookBtn.width - 42
                         Text { width: parent.width; elide: Text.ElideRight; text: page.mood.title; color: Tokens.text
                                font.family: Tokens.fontDisplay; font.pixelSize: 18; font.weight: Font.DemiBold }
                         Text { width: parent.width; elide: Text.ElideRight; text: page.mood.sub; color: Tokens.sub
                                font.family: Tokens.font; font.pointSize: 9 } }
                Pill { id: lookBtn; anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter
                       small: true; icon: page.now.game ? "overlay" : "laptop"
                       label: page.now.game ? Tr.t("Overlay") : Tr.t("Look inside")
                       onClicked: page.go(page.now.game ? "Overlay" : "Your PC") }
            }

            Row {                                   // ---- processor, graphics, memory
                width: parent.width; spacing: 14
                readonly property real w: (width - 28) / 3
                Tile { width: parent.w; name: "CPU"; tone: Tokens.cpu; part: "cpu"
                       rtext: F.deg(page.cpuC.temp); rightColor: F.known(page.cpuC.temp) && Math.round(page.cpuC.temp) < Tokens.tempLimits.cpu[2] ? Tokens.good : Tokens.ypTemp(page.cpuC.temp, "cpu")
                       big: page.num(page.cpuC.use); unit: "%"; key: "c_use"
                       sides: [F.known(page.cpuC.power_w) ? Math.round(page.cpuC.power_w) + " W" : "", F.mhz(page.cpuC.clock_mhz, page.cpuC.approx)] }
                Tile { width: parent.w; name: "GPU"; tone: Tokens.gpu; part: "gpu"
                       rtext: F.deg(page.gpuC.temp); rightColor: F.known(page.gpuC.temp) && Math.round(page.gpuC.temp) < Tokens.tempLimits.gpu[2] ? Tokens.good : Tokens.ypTemp(page.gpuC.temp, "gpu")
                       big: page.num(page.gpuC.use); unit: "%"; key: "g_use"
                       sides: [F.known(page.gpuC.power_w) ? Math.round(page.gpuC.power_w) + " W" : "", F.mhz(page.gpuC.clock_mhz)] }
                Tile { width: parent.w; name: "RAM"; tone: Tokens.ram; part: "ram"; strong: false
                       rtext: F.known(page.ramC.total_gb) ? Tr.line(Tr.t("of ") + Math.round(page.ramC.total_gb) + " GB") : ""
                       big: page.num(page.ramC.used_gb, 1); unit: "GB"; key: "r_use" }
            }

            Row {
                id: lists
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                ListGroup {                         // ---- at a glance
                    width: parent.w; title: "At a glance"
                    ListRow { icon: "bell"; title: "Recent alerts"
                              note: page.alerts.length ? Tr.line(Tr.t(page.alerts[0].title) + " · " + page.alerts[0].when) : "No warnings so far"
                              clickable: true; onClicked: page.go("Hardware")
                              Tag { tone: backend.alerts.open ? Tokens.hot : Tokens.good
                                    text: backend.alerts.open ? Tr.line(backend.alerts.open + Tr.t(" open")) : Tr.t("All clear") } }
                    ListRow { icon: "net"; title: "Network"; clickable: true; onClicked: page.go("Network usage")
                              note: page.net.adapter ? Tr.line([page.net.kind || page.net.adapter, page.net.today ? Tr.t(page.net.today_part ? "today at least" : "today") + "\u00a0" + page.net.today.replace(" ", "\u00a0") : ""].filter(function (x) { return x }).join(" · ")) : page.ready ? Tr.t("Not connected") : ""
                              value: "↓ " + page.speed("net_down", page.net.down_bps) }
                    ListRow { visible: !!page.pc.battery; icon: "battery"; title: "Battery"
                              note: Tr.line((F.known(F.batHealth(null, page.hwb)) ? Tr.t("Health") + " " + F.batHealth(null, page.hwb) + "% · " : "")
                                            + (page.pc.battery ? Tr.t(page.pc.battery.plugged ? "Plugged in" : "On battery") : ""))
                              value: page.pc.battery ? (page.pc.battery.pct === null || page.pc.battery.pct === undefined ? "—" : page.pc.battery.pct + "%") : ""
                              clickable: true; onClicked: Window.window.openPart("battery") }
                    ListRow { visible: !!page.now.last; icon: "game"; title: "Last game session"
                              note: page.now.last ? Tr.line(page.now.last.game + " · " + (page.now.last.start ? Tr.near(page.now.last.start) : Tr.t(page.now.last.when || ""))) : ""
                              value: page.now.last && F.known(page.now.last.avg_fps) ? Math.round(page.now.last.avg_fps) + " FPS" : "—"
                              clickable: true; onClicked: page.go("Sessions") }
                }
                Column {
                    width: parent.w; spacing: 22
                    ListGroup {                     // ---- the drives
                        width: parent.width; title: "Storage"
                        Repeater {
                            model: page.drives.length
                            ListRow {
                                readonly property var dv: page.drives[index] || ({})
                                first: index === 0
                                icon: "disk"; title: Tr.line(Tr.t("Drive ") + (dv.mount || ""))
                                note: F.known(dv.free_gb) ? Tr.line(Math.round(dv.free_gb) + Tr.t(" GB free of ") + Math.round(dv.total_gb) + " GB") : ""
                                clickable: true; onClicked: page.go("Storage")
                                Rectangle { width: Math.max(120, Math.min(300, lists.w * 0.42)); height: 8; radius: 4; color: Tokens.track
                                            Rectangle { height: parent.height; radius: 4; width: parent.width * Math.min(1, (dv.use || 0) / 100)
                                                        color: (dv.use || 0) > 90 ? Tokens.danger : (dv.use || 0) > 80 ? Tokens.warn : Tokens.accent } }      // as on Storage
                            }
                        }
                    }
                    ListGroup {                     // ---- suggestions (what Lmonitor measured, with the reason)
                        width: parent.width; title: "Suggestions"
                        Repeater {
                            model: Math.min(3, (page.ins.items || []).length)
                            ListRow {
                                readonly property var it: (page.ins.items || [])[index] || ({})
                                first: index === 0
                                icon: it.icon || (it.sev === "warn" ? "flame" : "info")
                                iconTint: it.sev === "warn" ? Tokens.hot : it.sev === "notice" ? Tokens.warn : it.sev === "ok" ? Tokens.good : Tokens.accent
                                title: it.text || ""; note: it.why || ""
                                clickable: !!it.go; onClicked: page.go(it.go)
                            }
                        }
                        ListRow { visible: (page.ins.items || []).length === 0; first: true; icon: "ok"; iconTint: Tokens.good; title: "Nothing to suggest right now" }
                    }
                }
            }

            Row {                                   // ---- 1.41.1: the lower half: the last 30 seconds of heat and network
                objectName: "classicCharts"
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                readonly property real h: Math.max(190, Math.min(420, page.height - lists.y - lists.height - 14 - 12))
                Wide { width: parent.w; height: parent.h; title: "Temperatures"; fit: true
                       keys: ["c_temp", "g_temp"]; names: ["Processor", "Graphics card"]; colors: [Tokens.cpu, Tokens.gpu]
                       vals: [F.known(page.cpuC.temp) ? Math.round(page.cpuC.temp) + "°C" : "", F.known(page.gpuC.temp) ? Math.round(page.gpuC.temp) + "°C" : ""]
                       onClicked: page.go("Graphs") }
                Wide { width: parent.w; height: parent.h; title: "Network"; floorTop: 131072
                       keys: ["net_down", "net_up"]; names: ["Download", "Upload"]; colors: [Tokens.cyan, Tokens.orange]
                       vals: [page.speed("net_down", page.net.down_bps), page.speed("net_up", page.net.up_bps)]
                       onClicked: page.go("Network usage") }
            }
        }
    }
}
