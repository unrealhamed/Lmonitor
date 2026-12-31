import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "../components/scale.js" as Scale
import "fmt.js" as F

// Next to the picture on Home while nothing is opened (1.40.0): this computer, "Right now" (GPU
// and CPU tiles in the maker's own color, as on every page, with their last minute) and the system: the latest warning,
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
    readonly property var cool: Clock.dash && Clock.dash.cool_last ? Clock.dash.cool_last : null
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var fast: Clock.live.now || ({})      // the newest readings, 4 times a second
    function now(k, v) { return F.known(fast[k]) ? fast[k] : v }
    readonly property var cpu: lv.cpu || ({})
    readonly property var gpu: lv.gpu || ({})
    readonly property var net: lv.network || ({})
    readonly property var last: page && page.now ? page.now.last || null : null
    // the entrance after the launch intro: rows rise one after another (70 ms apart), numbers count up
    property real enterT: 99
    property real countK: 1
    function rowK(i) { var k = Math.max(0, Math.min(1, (enterT - 0.2 - i * 0.07) / 0.5)); return 1 - Math.pow(1 - k, 3) }
    function entrance() { enterAnim.restart(); countAnim.restart() }
    NumberAnimation { id: enterAnim; target: lp; property: "enterT"; from: 0; to: 1.4; duration: 1400 }
    NumberAnimation { id: countAnim; target: lp; property: "countK"; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic }

    // 1.41.1: in the unit that fits (B/s, KB/s, MB/s, or bits), the newest reading itself: "0.0 MB/s" stood still before
    function speed(k, v) { var x = now(k, v); return F.known(x) ? Scale.net(x, backend.settings.net_unit) : F.DASH }
    function dur(secs) { return secs > 0 ? Tr.t(F.duration(Math.max(60, Math.floor(secs / 60) * 60))).replace(/ /g, "\u00a0") : "" }      // whole minutes, as on Sessions; never "1" on one line and "hour" on the next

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
            if (!Motion.moving) { v = target; k = 1; return }
            from = v; k = 0
        }
        property Connections step: Connections {
            target: Motion
            enabled: gl.k < 1
            function onMovingChanged() { if (!Motion.moving) { gl.v = gl.target; gl.k = 1 } }      // stopped on its way: the true number
            function onStepped(dt) {
                gl.k = Math.min(1, gl.k + dt / 0.3)
                gl.v = gl.from + (gl.target - gl.from) * (1 - Math.pow(1 - gl.k, 3))
            }
        }
    }
    readonly property bool laptop: page ? page.laptop : false
    function deg(v) { return F.known(v) ? Math.round(v) + "\u00b0C" : F.DASH }
    function canOpen(p) { return !!page && page.sceneReady && page.partKnown(p) }        // no hand over a tile that opens nothing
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
        property bool about: false               // ... as Windows says it, not measured
        property var power: null
        property string key: ""                  // its line: a key of backend.live
        property bool can: false                 // its part is on the drawing: a click opens it
        signal clicked()
        Glide { id: gu; target: uc.use }
        height: 112; radius: 14; color: "transparent"
        Glass { anchors.fill: parent; radius: 14; fill: tma.containsMouse ? Qt.tint(Tokens.card, Tokens.tint(uc.tone, 0.09)) : Tokens.card }
        Text { x: 12; y: 14; text: uc.name; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.Bold }
        Text { anchors.right: parent.right; anchors.rightMargin: 12; y: 6
               text: uc.known ? Math.round(gu.v * lp.countK) + "%" : "\u2014"; color: Tokens.text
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
                    readonly property real at: Math.min(nums.width * [0, 0.28, 0.58][index], nums.width - implicitWidth)
                    readonly property string v: index === 0 ? lp.deg(uc.temp) : index === 1 ? (F.known(uc.power) ? Math.round(uc.power) + " W" : "") : F.mhz(uc.clock, uc.about)
                    text: v; x: Tr.rtl ? nums.width - at - width : at
                    color: index === 0 ? Tokens.ypTemp(uc.temp, uc.kind) : Tokens.text
                    font.family: Tokens.font; font.pointSize: uc.width < 150 ? 7.3 : 7.8; font.weight: Font.Bold; font.features: { "tnum": 1 }
                    WhyDot { x: parent.implicitWidth + 4; anchors.verticalCenter: parent.verticalCenter   // the numbers read left to right in both languages
                             kind: uc.kind; missing: index === 0 && !F.known(uc.temp) }   // 1.41.0: why the "--"
                }
            }
        }
        MouseArea { id: tma; anchors.fill: parent; enabled: uc.can; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: uc.clicked() }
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
        anchors.fill: parent; contentHeight: col.height; clip: true
        interactive: !lp.wide && contentHeight > height; boundsBehavior: Flickable.StopAtBounds
        Column {
        id: col
        width: parent.width; spacing: 12
        Column {
            width: parent.width; spacing: 8
            Item {                               // this computer
                width: parent.width; height: 48
                opacity: lp.rowK(0); transform: Rise { i: 0 }
                Rectangle { y: 2; width: 36; height: 36; radius: 10; color: Tokens.accentA(0.12)
                            Icon { anchors.centerIn: parent; name: lp.laptop ? "laptop" : "tower"; color: Tokens.accent } }
                Text { x: 46; y: 0; width: parent.width - 46; elide: Text.ElideRight; color: Tokens.text
                       text: { var y = lp.hw.system || ({}); return (y.family && y.family.length > 2 ? y.family : "") || y.model || y.family || Tr.t("Your PC") }   // some firmware names the family "X"
                       font.family: Tokens.font; font.pointSize: 10.5; font.weight: Font.Bold }
                Text { x: 46; y: 22; text: Tr.t("Click a part to see it closer"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 }
            }
            Item {
                width: parent.width; height: 16
                opacity: lp.rowK(1); transform: Rise { i: 1 }
                Text { x: 4; text: Tr.t("Right now"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold }
                Row { anchors.right: parent.right; anchors.rightMargin: 4; spacing: 6
                      Rectangle { width: 6; height: 6; radius: 3; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter
                                  opacity: Motion.reduced || Motion.resting ? 1 : 0.55 + 0.45 * Motion.wave(2) }
                      Text { text: Tr.t("live"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 } }
            }
            Row {
                width: parent.width; spacing: 8
                opacity: lp.rowK(1); transform: Rise { i: 1 }
                Tile { width: (parent.width - 8) / 2; name: "GPU"; tone: Tokens.gpu
                       model: F.shortGpu(lp.hw.gpu ? lp.hw.gpu.name : "")
                       use: F.known(lp.fast.g_use) ? lp.fast.g_use : lp.gpu.use || 0; known: F.known(lp.fast.g_use) || F.known(lp.gpu.use); key: "g_use"
                       temp: lp.now("g_temp", lp.gpu.temp); kind: "gpu"; clock: lp.now("g_clk", lp.gpu.clock); power: lp.now("g_pow", lp.gpu.power); can: lp.canOpen("gpu"); onClicked: lp.openPart("gpu") }
                Tile { width: (parent.width - 8) / 2; name: "CPU"; tone: Tokens.cpu
                       model: F.cpuModel(lp.hw.cpu)
                       use: F.known(lp.fast.c_use) ? lp.fast.c_use : lp.cpu.use || 0; known: F.known(lp.fast.c_use) || F.known(lp.cpu.use); key: "c_use"
                       temp: lp.now("c_temp", lp.cpu.temp); clock: lp.now("c_clk", lp.cpu.clock); about: lp.cpu.approx === true; power: lp.now("c_pow", lp.cpu.power); can: lp.canOpen("cpu"); onClicked: lp.openPart("cpu") }
            }
            Text { x: 4; text: Tr.t("System"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold
                   opacity: lp.rowK(3) }
            ListGroup {
                width: parent.width
                opacity: lp.rowK(4); transform: Rise { i: 4 }
                ListRow { icon: "bell"; title: "Recent alerts"; noteLines: 2
                          note: lp.alerts.length ? Tr.line(Tr.t(lp.alerts[0].title) + " · " + lp.alerts[0].when) : "No warnings so far"
                          clickable: true; onClicked: lp.Window.window.goTo("Hardware")
                          Tag { visible: lp.alertsOpen > 0; tone: Tokens.hot; text: Tr.line(lp.alertsOpen + Tr.t(" open")) } }
                ListRow {                        // 1.41.0: PC cooling (its page has the whole of it)
                    objectName: "homeCooling"
                    readonly property var c: Clock.dash && Clock.dash.cooling ? Clock.dash.cooling : null
                    readonly property var parts: c ? ["cpu", "gpu"].map(function (k) { return c[k] || ({}) })
                                                       .filter(function (x) { return x.status && x.status !== "none" }) : []
                    readonly property real worst: { var w = -99; for (var i = 0; i < parts.length; ++i) if (parts[i].diff !== undefined && parts[i].status !== "learning") w = Math.max(w, parts[i].diff); return w }
                    readonly property bool known: worst > -99
                    readonly property int days: { var d = 0; for (var i = 0; i < parts.length; ++i) d = Math.max(d, parts[i].days || 0); return d }
                    readonly property int matched: { var m = 0; for (var i = 0; i < parts.length; ++i) m = Math.max(m, parts[i].matched || 0); return m }
                    readonly property real clean: c && c.clean ? c.clean : 6
                    icon: "fan"; title: "PC cooling"; noteLines: 2; valueLow: true
                    note: !parts.length ? "Not enough games yet"
                          : !known ? (days < (c.need_days || 8) ? Tr.line(Tr.t("A good comparison needs about 8 days of games: ") + days + Tr.t(" days so far"))
                                                                : Tr.line(matched + Tr.t(" of 4 games so far")))
                          : "Against its first week"                       // the value says how (the page has the whole sentence)
                    value: !known ? "" : Math.abs(worst) < 3 ? Tr.t("As before") : (worst > 0 ? "+" : "−") + Math.abs(Math.round(worst)) + "°"
                    valueColor: !known ? Tokens.sub : worst >= clean ? Tokens.hot : worst >= 3 ? Tokens.orange : Tokens.good
                    valueStrong: known && worst >= 3
                    clickable: true; onClicked: lp.Window.window.goTo("Cooling test")
                }
                ListRow {                        // 1.41.1: the last cooling test: how it stands to the first one, and when
                    objectName: "homeCoolTest"
                    readonly property var vs: lp.cool ? lp.cool.vs || null : null
                    // short words only: the row is narrow
                    readonly property var words: vs ? vs.short : null
                    icon: "thermo"; title: "Last cooling test"; noteLines: 2; valueLow: true
                    note: lp.cool ? Tr.near(lp.cool.when) : "No saved test"
                    value: !lp.cool ? "" : !words ? F.DASH : Tr.lang === "fa" ? Tr.line(words[1]) : words[0]
                    valueColor: !vs ? Tokens.sub : vs.tone === "good" ? Tokens.good : vs.tone === "warn" ? Tokens.warn : Tokens.sub
                    clickable: true; onClicked: lp.Window.window.goTo("Cooling test")
                }
                ListRow { icon: "net"; title: "Network"; noteLines: 2
                          note: lp.net.adapter === "" ? Tr.t("Not connected") : Tr.line(F.join([lp.net.kind || lp.net.adapter || "", lp.net.today ? Tr.t(lp.net.today_part ? "today at least" : "today") + "\u00a0" + lp.net.today.replace(" ", "\u00a0") : ""]))
                          clickable: true; onClicked: lp.Window.window.goTo("Network usage")
                          Io { objectName: "homeNet"; a: lp.speed("net_down", lp.net.down); b: lp.speed("net_up", lp.net.up) } }
                ListRow {                        // 1.46.0: is a phone looking? One click to its page
                    id: phoneRow; objectName: "homePhone"
                    readonly property var st: backend.phone.home
                    icon: "phone"; title: "Phone"; noteLines: 2
                    note: !st.on ? "See your PC on your phone" : st.live > 1 ? Tr.line(st.live + Tr.t(" phones")) : st.live ? "\u2068" + st.name + "\u2069"
                          : !st.ok ? "Something is in the way" : st.seen ? Tr.t("Last seen:") + " " + Tr.t(st.seen) : "No phone yet"
                    value: Tr.t(!st.on ? "Off" : st.live ? "Connected" : "Not connected")
                    valueColor: st.live ? Tokens.goodText : st.on && !st.ok ? Tokens.warnText : Tokens.sub; valueStrong: !!st.live
                    clickable: true; onClicked: lp.Window.window.goTo("Phone")
                    Connections { target: backend; function onSettingsChanged() { backend.phone.lookHome() } }
                    Timer { interval: 2000; repeat: true; triggeredOnStart: true; running: lp.visible && Qt.application.state !== Qt.ApplicationHidden; onTriggered: backend.phone.lookHome() }
                }
                ListRow { visible: lp.last !== null; icon: "game"; title: "Last game session"; noteLines: 2
                          note: lp.last ? Tr.line(F.join([lp.last.game, Tr.near(lp.last.start), lp.dur(lp.last.duration)])) : ""
                          value: lp.last && F.known(lp.last.avg_fps) ? Math.round(lp.last.avg_fps) + " FPS" : F.DASH; valueColor: Tokens.accent; valueStrong: true
                          clickable: true; onClicked: lp.Window.window.goTo("Sessions") }
            }
            Item { width: 1; height: 6 }
        }
        }
    }
}
