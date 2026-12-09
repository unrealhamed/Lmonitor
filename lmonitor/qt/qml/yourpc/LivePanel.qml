import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "fmt.js" as F

// "Live usage" next to the picture (Home, nothing opened): CPU and GPU cards with a
// 10-segment load bar, RAM, video memory, network (the only chart: 60 s, download above the
// middle line, upload below), the system drive, and the last game session at the bottom.
// Real readings once a second from the existing sensor loop; numbers glide in 300 ms; "—" when
// a reading is missing.
Item {
    id: lp
    property var page
    property bool wide: false                   // under the picture (small window): two columns
    // what the rows need (never from height: the page sets height from this in a small window, and
    // while `wide` was still settling that made a binding loop)
    readonly property real contentHeight: wide ? Math.max(colA.height, colB.height) : colA.height + colB.height
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var cards: page ? page.cards || ({}) : ({})
    readonly property var cpu: lv.cpu || ({})
    readonly property var gpu: lv.gpu || ({})
    readonly property var net: lv.network || ({})
    readonly property var last: page && page.now ? page.now.last || null : null
    readonly property bool hasGpu: hw.gpu ? hw.gpu.discrete === true : false
    readonly property var sysDrive: {
        var d = (hw.drives || []).filter(function (x) { return x.letters && x.letters.indexOf("C:") >= 0 })
        return d.length ? d[0] : ((hw.drives || [])[0] || null)
    }
    readonly property var sysLive: sysDrive && lv.drives ? lv.drives[sysDrive.id] || ({}) : ({})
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
    readonly property color divider: Tokens.light ? "#E3E6EA" : "#1C222B"
    readonly property color segOff: Tokens.light ? "#E3E7EC" : "#1E242E"

    function mb(v) { return F.known(v) ? (v / 1048576).toFixed(1) + " MB/s" : F.DASH }
    function mbsDisk(v) { return F.known(v) ? v.toFixed(1) + " MB/s" : F.DASH }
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
        return Qt.formatDate(d, "d MMM")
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
    component Row2: Item {                       // a row: name + sub-line at the start, values at the end
        id: r2
        property string name: ""
        property string sub: ""
        default property alias extra: body.data
        width: parent ? parent.width : 0
        height: 84
        Rectangle { width: parent.width; height: 1; color: lp.divider }
        Column {
            id: nameCol; y: 14; spacing: 4
            Text { text: Tr.t(r2.name); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
            Text { text: r2.sub; visible: text !== ""; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 }
        }
        Item { id: body; y: 14; width: r2.width; height: r2.height - 14 }
    }
    component Bar: Rectangle {                   // a thin bar; fills from the start side (right in Persian)
        id: bar
        property real frac: 0
        property color fill: Tokens.accent
        height: 6; radius: 3; color: lp.segOff
        // glides on the page's 50 Hz clock: a width animation of its own ran on every small change
        // (RAM, disk: every second) and drew the window at the screen's full rate
        Glide { id: bg; target: Math.max(0, Math.min(1, bar.frac)) }
        Rectangle { height: parent.height; radius: 3; color: parent.fill; width: parent.width * bg.v }
    }
    component UseCard: Rectangle {               // design M: name + model, readings, big load, a plain line of the last minute
        id: uc
        property string name: ""
        property string model: ""
        property real use: 0
        property bool known: false
        property color tone: Tokens.accent
        property var temp: null
        property string kind: "cpu"              // which temperature limits color it
        property var hot: null                   // GPU hot spot (1.30.0)
        property var clock: null                 // MHz
        property var power: null
        property var hist: []
        Glide { id: gu; target: uc.use }
        height: 100; radius: 14; color: Tokens.card; border.width: 1; border.color: Tokens.line
        clip: true
        Text { x: 16; y: 13; width: uc.width - 140; elide: Text.ElideRight
               text: F.join([uc.name, uc.model]); color: Tokens.text
               font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.DemiBold }
        Row {                                     // temperature · clock · power (what is known)
            x: 16; y: 32; spacing: 10
            Text { visible: F.known(uc.temp); text: Math.round(uc.temp || 0) + "\u00b0C"; color: Tokens.ypTemp(uc.temp, uc.kind)
                   font.family: Tokens.font; font.pixelSize: 12 }
            Text { visible: F.known(uc.hot); text: Tr.line(Tr.t("hot spot") + " " + Math.round(uc.hot || 0) + "\u00b0C")
                   color: Tokens.ypTemp(uc.hot, "hot"); font.family: Tokens.font; font.pixelSize: 12 }
            Text { visible: F.known(uc.clock) && uc.clock > 0; text: ((uc.clock || 0) / 1000).toFixed(2) + " GHz"; color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 12 }
            Text { visible: F.known(uc.power); text: Math.round(uc.power || 0) + " W"; color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 12 }
        }
        Text { anchors.right: parent.right; anchors.rightMargin: 16; y: 6
               text: uc.known ? Math.round(gu.v * lp.countK) + "%" : "\u2014"; color: uc.tone
               font.family: Tokens.fontDisplay; font.pixelSize: 28; font.weight: Font.Bold }
        LiveSpark { x: 16; y: 54; width: uc.width - 32; height: 34
                    values: uc.hist; color: uc.tone; maxValue: 100; fillTop: 0; lineWidth: 1.8 }
    }

    // ---------------------------------------------------------------- column A
    Column {
        id: colA
        width: lp.wide ? (lp.width - 28) / 2 : lp.width
        spacing: 0
        Item {
            width: parent.width; height: 40
            opacity: lp.rowK(0); transform: Translate { y: 14 * (1 - lp.rowK(0)) }
            Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Live usage"); color: Tokens.text
                   font.family: Tokens.font; font.pixelSize: 16; font.weight: Font.Bold }
            Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                  Rectangle { width: 6; height: 6; radius: 3; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter
                              opacity: Motion.reduced ? 1 : 0.55 + 0.45 * Motion.wave(2) }
                  Text { text: Tr.t("live"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 } }
        }
        Item { width: 1; height: 4 }
        Column {
            width: parent.width; spacing: 8
            opacity: lp.rowK(1); transform: Translate { y: 14 * (1 - lp.rowK(1)) }
            UseCard { width: parent.width; name: "GPU"; tone: lp.gpuC
                      model: F.shortGpu(lp.hw.gpu ? lp.hw.gpu.name : "")
                      use: lp.gpu.use || 0; known: F.known(lp.gpu.use); hist: (lp.lv.hist || {}).guse || []
                      temp: lp.gpu.temp; kind: "gpu"; hot: lp.gpu.hot; clock: lp.gpu.clock; power: lp.gpu.power }
            UseCard { width: parent.width; name: "CPU"; tone: lp.cpuC
                      model: F.cpuModel(lp.hw.cpu)
                      use: lp.cpu.use || 0; known: F.known(lp.cpu.use); hist: (lp.lv.hist || {}).cuse || []
                      temp: lp.cpu.temp; clock: lp.cpu.clock; power: lp.cpu.power }
        }
        Item { width: 1; height: 6 }
        Row2 {                                   // RAM
            opacity: lp.rowK(2); transform: Translate { y: 14 * (1 - lp.rowK(2)) }
            id: ramRow
            readonly property var r: lp.lv.ram || null
            name: "RAM"
            Glide { id: gr; target: ramRow.r ? ramRow.r.used : 0 }
            Text { anchors.right: parent.right; text: ramRow.r ? (gr.v * lp.countK).toFixed(1) + " / " + Math.round(ramRow.r.total) + " GB" : F.DASH
                   color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
            Bar { y: 31; width: parent.width; fill: Tokens.accent; frac: ramRow.r ? ramRow.r.used / ramRow.r.total : 0 }
            Text { y: 44
                   text: ramRow.r ? Tr.line(Math.round(ramRow.r.used / ramRow.r.total * 100) + "% · " + (ramRow.r.total - ramRow.r.used).toFixed(1) + " GB " + Tr.t("free")) : ""
                   color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 }
            height: 76
        }
        Row2 {                                   // storage: the drives inside the PC, used / total
            opacity: lp.rowK(3); transform: Translate { y: 14 * (1 - lp.rowK(3)) }
            id: stRow
            readonly property var drives: (lp.hw.drives || []).filter(function (d) { return d.kind !== "usb" && d.size_gb })
            readonly property var sums: {
                var tot = 0, free = 0, known = 0
                for (var i = 0; i < drives.length; ++i) {
                    var dl = lp.lv.drives ? lp.lv.drives[drives[i].id] || ({}) : ({})
                    tot += drives[i].size_gb
                    if (F.known(dl.free_gb)) { free += dl.free_gb; known++ }
                }
                return {total: tot, free: free, ok: drives.length > 0 && known === drives.length}
            }
            readonly property real used: sums.ok ? sums.total - sums.free : 0
            visible: drives.length > 0
            name: "Storage"
            Glide { id: gs; target: stRow.used }
            Text { anchors.right: parent.right
                   text: stRow.sums.ok ? Math.round(gs.v * lp.countK) + " / " + Math.round(stRow.sums.total) + " GB" : F.DASH
                   color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
            Bar { y: 31; width: parent.width; fill: Tokens.ypRead; frac: stRow.sums.ok && stRow.sums.total ? stRow.used / stRow.sums.total : 0 }
            Text { y: 44; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12
                   text: Tr.line(F.join([stRow.drives.map(function (d) { return Tr.t(F.driveLabel(d.kind))
                                                                    + (d.letters && d.letters.length ? " " + d.letters.join(" ") : "") }).join(" + "),
                                         stRow.sums.ok && stRow.sums.total ? Math.round(stRow.used / stRow.sums.total * 100) + "%" : "",
                                         stRow.sums.ok ? Math.round(stRow.sums.free) + " GB " + Tr.t("free") : ""])) }
            height: 76
        }
        Row2 {                                   // the system drive: read and write, each with its own activity bar (1.27.0)
            opacity: lp.rowK(4); transform: Translate { y: 14 * (1 - lp.rowK(4)) }
            id: diskRow
            height: 96
            name: "Disk"
            Glide { id: gdr; target: lp.sysLive.read || 0 }
            Glide { id: gdw; target: lp.sysLive.write || 0 }
            // MB/s on a log scale: 1 MB/s already shows, about 2 GB/s fills the bar
            function frac(v) { return F.known(v) ? Math.min(1, Math.log(1 + Math.max(0, v)) / Math.log(2001)) : 0 }
            Text { anchors.right: parent.right; y: 2
                   text: lp.sysDrive ? Tr.t(F.driveLabel(lp.sysDrive.kind)) + " C:" : ""
                   color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 }
            Repeater {
                model: [{n: "Read", v: lp.sysLive.read, g: gdr, c: Tokens.ypIn}, {n: "Write", v: lp.sysLive.write, g: gdw, c: Tokens.ypOut}]
                Item {
                    y: 28 + index * 26; width: diskRow.width; height: 22
                    Text { text: Tr.t(modelData.n); color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12 }
                    Text { anchors.right: parent.right
                           text: (index === 0 ? "↓ " : "↑ ") + (F.known(modelData.v) ? lp.mbsDisk(modelData.g.v) : F.DASH)
                           color: modelData.c; font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.Bold }
                    Bar { y: 18; width: parent.width; height: 4; fill: modelData.c; frac: diskRow.frac(modelData.g.v) }
                }
            }
        }
    }

    // ---------------------------------------------------------------- column B (under A when narrow... beside it)
    Column {
        id: colB
        x: lp.wide ? colA.width + 28 : 0
        y: lp.wide ? 48 : colA.height
        width: colA.width
        Row2 {                                   // network + its 60 s chart
            opacity: lp.rowK(5); transform: Translate { y: 14 * (1 - lp.rowK(5)) }
            id: netRow
            name: "Network"
            // desktop (1.28.1): the hover box sits inside the panel and around the content, the row is
            // 10 px shorter so it fits smaller windows; the laptop keeps its 1.28.0 geometry
            readonly property bool desk: lp.page ? !lp.page.laptop : true
            sub: Tr.line(F.join([lp.net.kind || lp.net.adapter || "", F.known(lp.net.today) ? Tr.t("today") + " " + lp.size(lp.net.today) : ""]))
            Glide { id: gd; target: lp.net.down || 0 }
            Glide { id: gup; target: lp.net.up || 0 }
            Column {
                anchors.right: parent.right; spacing: 4
                Text { anchors.right: parent.right; text: "↓ " + (F.known(lp.net.down) ? lp.mb(gd.v) : F.DASH); color: Tokens.ypIn
                       font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.Bold }
                Text { anchors.right: parent.right; text: "↑ " + (F.known(lp.net.up) ? lp.mb(gup.v) : F.DASH); color: Tokens.ypOut
                       font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.Bold }
            }
            MirrorSpark {
                y: netRow.desk ? 46 : 50; width: parent.width; height: netRow.desk ? 34 : 38
                down: (lp.lv.hist || {}).down || []
                up: (lp.lv.hist || {}).up || []
                downColor: Tokens.ypIn; upColor: Tokens.ypOut
            }
            height: netRow.desk ? 118 : 128
            // the whole row opens the Network usage page: speeds, adapter, totals and history
            Rectangle { z: -1; x: netRow.desk ? -4 : -8; y: netRow.desk ? -8 : 1
                        width: parent.width + (netRow.desk ? 8 : 16); height: parent.height + (netRow.desk ? 4 : -2); radius: 10
                        color: netMouse.containsMouse ? Tokens.fg(0.05) : "transparent" }
            Text { anchors.right: parent.right; y: netRow.desk ? 80 : 92   // always there, so it reads as a link
                   text: Tr.t("Usage history and details") + (Tr.rtl ? "  ‹" : "  ›"); color: netMouse.containsMouse ? Tokens.accent : Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 11 }
            MouseArea { id: netMouse; z: 5; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: lp.Window.window.goTo("Network usage") }
        }
        Item { width: 1; height: lp.wide ? 12 : 0 }
        Item {                                   // narrow: the session card follows the rows
            visible: lp.wide; width: parent.width; height: visible ? lastCard.height : 0
        }
    }

    // ---------------------------------------------------------------- the last game session
    Rectangle {
        id: lastCard
        opacity: lp.rowK(6); transform: Translate { y: 14 * (1 - lp.rowK(6)) }
        // only when there is room under the rows (small windows: the rows come first)
        visible: lp.wide || colA.height + colB.height + 8 + height <= lp.height
        width: colA.width; height: 76; radius: 14
        x: lp.wide ? colB.x : 0
        y: lp.wide ? colB.y + colB.height - height : lp.height - height
        color: Tokens.card; border.width: 1; border.color: Tokens.line
        Text { x: 16; y: 12; text: Tr.t("Last game session"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11 }
        Text { visible: lp.last === null; x: 16; y: 36; text: Tr.t("No session recorded yet"); color: Tokens.sub
               font.family: Tokens.font; font.pixelSize: 13 }
        Item {
            visible: lp.last !== null
            anchors.fill: parent
            Text { x: 16; y: 30; width: parent.width - 140; elide: Text.ElideRight
                   text: lp.last ? lp.last.game : ""; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
            Text { x: 16; y: 52; width: parent.width - 32; elide: Text.ElideRight; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11
                   text: lp.last ? Tr.line(F.join([lp.when(lp.last.start), lp.dur(lp.last.duration),
                                                   F.known(lp.last.low1) ? "1% low " + Math.round(lp.last.low1) : ""])) : "" }
            Text { anchors.right: parent.right; anchors.rightMargin: 16; y: 16
                   text: lp.last && F.known(lp.last.avg_fps) ? Math.round(lp.last.avg_fps) + " FPS" : F.DASH; color: Tokens.accent
                   font.family: Tokens.fontDisplay; font.pixelSize: 24; font.weight: Font.Bold }
        }
    }
}
