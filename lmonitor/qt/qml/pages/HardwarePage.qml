import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../components/scale.js" as Scale
import "../yourpc/fmt.js" as F

// Hardware (1.40.0): one line per part Windows reports (backend.hardwareLayout) with its live
// readings (the same real readings as Your PC: backend.dashboard.yp - opened while this page is on
// screen); a click opens its facts and a button that shows it on the drawing. Next to it: this PC,
// the warnings (each with its switch) and the latest ones. Every other detail, by tab (the 1.x
// rows), is one click away at the end. A value that is not reported is left out or shows "—".
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    property int tab: 0
    function keep() { return {tab: tab, open: more.open} }
    function restore(k) { tab = k.tab; more.open = k.open }
    readonly property int g: Tokens.gap
    readonly property var lay: backend.hardwareLayout || {}
    readonly property var yp: backend.dashboard && backend.dashboard.yp ? backend.dashboard.yp : ({})
    Component.onCompleted: backend.setYourPcOpen(true)
    Component.onDestruction: { backend.openHardware(0, false); backend.setYourPcOpen(false) }
    function n0(v, u) { return v === null || v === undefined || isNaN(v) ? "—" : Math.round(v) + (u || "") }
    function ghz(mhz) { return mhz === null || mhz === undefined ? "—" : (mhz >= 1000 ? (mhz / 1000).toFixed(2) + " GHz" : Math.round(mhz) + " MHz") }
    function join(a) { return Tr.line(a.filter(function (x) { return x && x !== "—" }).join("  ·  ") || "—") }
    function mhz(v) { return v === null || v === undefined || isNaN(v) ? "" : Math.round(v) + " MHz" }
    // "WD PC SN560 SDDPNQE-1T00-1002" -> "WD SN560" (the rest is a part number); 1024 GB -> "1 TB"
    function driveName(m) {
        var w = String(m || "").replace(/^Western Digital/i, "WD").split(/\s+/)
        var out = w.filter(function (x, i) { return !/^(NVMe|PC|SSD|M\.2)$/i.test(x) && !(i > 0 && /^[A-Z0-9]{5,}-[A-Z0-9-]+$/i.test(x)) })
        return out.join(" ") || m || ""
    }
    function driveSize(g) { return !g ? "" : g >= 950 ? String(Math.round(g / 1000 * 10) / 10) + " TB" : Math.round(g) + " GB" }
    // every part between LRI and PDI, so it stays whole and the line runs in the window's own direction:
    // Persian "درایو C و D · 1 TB · WD SN560" (from the right), English "C and D · 1 TB · WD SN560"
    function iso(t) { return "\u2066" + t + "\u2069" }
    function driveLetters(l) {
        var a = (l || []).map(function (x) { return page.iso(x.replace(":", "")) })
        var t = a.length < 2 ? a.join("") : a.slice(0, -1).join(Tr.rtl ? "\u060C " : ", ") + (Tr.rtl ? " و " : " and ") + a[a.length - 1]
        return t !== "" && Tr.rtl ? "درایو\u00a0" + t : t        // the space stays (a line may not break there)
    }
    function driveTitle(d) {
        var size = page.driveSize(d.size_gb), name = page.driveName(d.model)
        return (Tr.rtl ? "\u200F" : "\u200E") + [page.driveLetters(d.letters), size ? page.iso(size) : "", name ? page.iso(name) : ""].filter(function (x) { return x !== "" }).join(" · ")
    }
    function gb(v) { return v === null || v === undefined ? "" : Math.round(v) + " GB" }
    readonly property var pc: backend.dashboard && backend.dashboard.pc_info ? backend.dashboard.pc_info : ({})
    readonly property real sinkT: { var dg = laptop && gpu.discrete === true
                                    var v = F.heatsink(yc.temp, yc.power, dg ? yg.temp : null, dg ? yg.power : null); return F.known(v) ? v : NaN }

    readonly property var cpu: lay.cpu || {}
    readonly property var gpu: lay.gpu || {}
    readonly property string integrated: (gpu.integrated || []).join(" · ")
    readonly property var ram: lay.ram || {}
    readonly property var sys: lay.system || {}
    readonly property var drives: lay.drives || []
    readonly property bool laptop: lay.kind === "laptop"
    // the numbers: the newest readings, 4 times a second (Backend.live_view), over the once-a-second ones
    readonly property var fast: Clock.live.now || ({})
    function over(base, map) { var o = Object.assign({}, base || {}); for (var k in map) if (F.known(fast[map[k]])) o[k] = fast[map[k]]; return o }
    readonly property var yc: over(yp.cpu, {use: "c_use", temp: "c_temp", power: "c_pow", clock: "c_clk"})
    readonly property var yg: { var o = over(yp.gpu, {use: "g_use", temp: "g_temp", power: "g_pow", clock: "g_clk", hot: "g_hot"}); if (fast.g_mem) o.vram = fast.g_mem; return o }
    readonly property var fans: backend.dashboard.fans || []        // every fan, the graphics card's too (Backend.fan_list)
    readonly property var ramNow: yp.ram ? ({used: F.known(fast.ram_gb) ? fast.ram_gb : yp.ram.used, total: yp.ram.total}) : null
    function net(k, v) { return F.known(fast[k]) ? Scale.net(fast[k], backend.settings.net_unit) : v || "" }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 14
            Text { x: 4; text: Tr.t("Click a part for its details."); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 10 }
            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Column {                    // 1.41.1: the parts, then this computer under them (the column ended half way down)
                    width: parent.w; spacing: 22
                    Card {                                          // ---- the parts
                        Spot { name: "parts" }
                        width: parent.width; height: parts.height
                        Column {
                            id: parts; width: parent.width
                            HwItem { first: true; icon: "chip"; title: page.cpu.name || Tr.t("Processor"); part: "cpu"
                                     whyKind: "cpu"; whyMissing: !F.known(page.yc.temp)
                                     metrics: [page.n0(page.yc.use, "%"), page.n0(page.yc.temp, "°"), page.n0(page.yc.power, " W")]
                                     metricColors: [Tokens.text, Tokens.ypTemp(page.yc.temp, "cpu")]
                                     facts: [["Cores", page.cpu.cores ? Tr.line(page.cpu.cores + Tr.t(" cores") + (page.cpu.p_cores ? " (" + page.cpu.p_cores + " P + " + page.cpu.e_cores + " E)" : "") + " · " + page.cpu.threads + Tr.t(" threads")) : ""],
                                             ["In use", page.n0(page.yc.use, "%")], ["Temperature", page.n0(page.yc.temp, "°")],
                                             ["Power", page.n0(page.yc.power, " W")], ["Clock", page.mhz(page.yc.clock)]] }
                            HwItem { visible: page.gpu.discrete === true; icon: "gpu"; title: page.gpu.name || ""; part: "gpu"
                                     whyKind: "gpu"; whyMissing: !F.known(page.yg.temp)
                                     metrics: [page.n0(page.yg.use, "%"), page.n0(page.yg.temp, "°"), page.n0(page.yg.power, " W")]
                                     metricColors: [Tokens.text, Tokens.ypTemp(page.yg.temp, "gpu")]
                                     facts: [["VRAM", page.gpu.vram_mb ? Math.round(page.gpu.vram_mb / 1024) + " GB" : ""], ["Driver", page.pc.driver || ""],
                                             ["In use", page.n0(page.yg.use, "%")], ["Temperature", page.n0(page.yg.temp, "°")], ["Hot spot", page.n0(page.yg.hot, "°")],
                                             ["VRAM in use", page.yg.vram ? page.yg.vram[0].toFixed(1) + " / " + Math.round(page.yg.vram[1]) + " GB" : ""],
                                             ["Clock", page.mhz(page.yg.clock)], ["Power", page.n0(page.yg.power, " W")],
                                             ["Built-in graphics", page.integrated]] }
                            // 1.41.1: a row of its own only when it is the PC's only graphics (then with its readings);
                            // next to a graphics card it had nothing to show: it is a line in that card's facts
                            HwItem { visible: page.gpu.discrete !== true && page.integrated !== ""; icon: "gpu"; title: page.integrated
                                     metrics: [page.n0(page.yg.use, "%"), page.n0(page.yg.temp, "°"), page.n0(page.yg.power, " W")]
                                     facts: [["Type", Tr.t("Built-in graphics")], ["Inside", page.cpu.name || ""], ["Clock", page.mhz(page.yg.clock)]] }
                            HwItem { visible: !!page.sys.board; icon: "board"; title: Tr.t("Motherboard"); metrics: [page.sys.board || ""]; part: page.laptop ? "" : "board"
                                     facts: [["Model", page.sys.board || ""], ["Maker", page.sys.maker || ""],
                                             ["RAM slots", page.ram.slots ? Tr.line((page.ram.sticks || []).length + " / " + page.ram.slots + Tr.t(" used")) : ""],
                                             ["M.2 drives", String(page.drives.filter(function (d) { return F.isM2(d) }).length)]] }
                            HwItem { icon: "ram"; part: "ram"
                                     readonly property var st: (page.ram.sticks || []).filter(function (x) { return x.gb })
                                     readonly property var s0: st[0] || ({})
                                     title: Tr.line((page.ram.total_gb || "—") + " GB" + (s0.type ? " " + s0.type + (s0.speed ? "-" + s0.speed : "") : ""))
                                     metrics: [page.ramNow ? page.ramNow.used.toFixed(1) + " GB" : "", page.ramNow ? Math.round(page.ramNow.used / page.ramNow.total * 100) + "%" : ""]
                                     facts: [["Slots", page.ram.slots ? Tr.line(st.length + " / " + page.ram.slots + Tr.t(" used")) : ""],
                                             ["Sticks", F.join([F.sticks(st), Tr.t(s0.form || "")])],
                                             ["In use", page.ramNow ? page.ramNow.used.toFixed(1) + " / " + Math.round(page.ramNow.total) + " GB" : ""]] }
                            Repeater {
                                model: page.drives
                                HwItem {
                                    readonly property var live: { var l = (page.yp.drives || {})[modelData.id] || {}, f = (page.fast.drives || {})[modelData.id]
                                                  return f ? Object.assign({}, l, {read: f[0], write: f[1]}) : l }
                                    icon: modelData.kind === "hdd" ? "hdd" : "disk"
                                    part: F.drivePart(modelData)
                                    title: page.driveTitle(modelData)
                                    metrics: [live.free_gb !== null && live.free_gb !== undefined ? Tr.line(page.gb(live.free_gb) + Tr.t(" free")) : ""]
                                    facts: [["Model", modelData.model], ["Type", Tr.t(F.driveType(modelData))],
                                            ["Size", page.gb(modelData.size_gb)], ["Free", page.gb(live.free_gb)], ["Health", live.health ? Tr.t(live.health) : ""],
                                            ["Temperature", page.n0(live.temp, "°")], ["Read", F.mbs(live.read)], ["Write", F.mbs(live.write)]]
                                }
                            }
                            HwItem { icon: "fan"; title: Tr.t("Fans"); part: "fans"
                                     whyKind: "fan"; whyMissing: !page.fans.length
                                     metrics: [page.fans.length ? F.fans(page.fans) : ""]
                                     facts: [["From the PC itself", page.fans.length ? Tr.line(page.fans.length + Tr.t(" fans tell their speed")) : Tr.t("No fan tells Windows its speed here")]] }
                            HwItem { icon: "thermo"; title: Tr.t("Heatsink"); part: page.laptop ? "pipes" : "cpu"
                                     small: isNaN(page.sinkT) ? "" : Tr.t("est."); metrics: [isNaN(page.sinkT) ? "" : "≈ " + Math.round(page.sinkT) + "°"]
                                     facts: [["Heatsink, a guess", isNaN(page.sinkT) ? "—" : "≈ " + Math.round(page.sinkT) + "°"],
                                             ["How it is worked out", Tr.t("Nothing measures this part. The number is a rough guess from the chips next to it.")]] }
                            HwItem { visible: !!page.yp.battery; icon: "battery"; title: Tr.t("Battery"); part: page.laptop ? "battery" : ""
                                     readonly property var b: page.yp.battery || ({})
                                     readonly property var hb: page.lay.battery || ({})
                                     readonly property var full: b.full_wh || hb.full_wh
                                     readonly property var design: b.design_wh || hb.design_wh
                                     metrics: [page.n0(b.pct, "%")]
                                     facts: [["State", page.yp.battery ? Tr.t(b.plugged ? "Plugged in" : "On battery") : ""],
                                             ["Capacity", full && design ? Tr.line(design + Tr.t(" Wh when new") + " · " + full + Tr.t(" Wh now")) : ""],
                                             ["Health", F.known(F.batHealth(b, hb)) ? F.batHealth(b, hb) + "%" : ""],
                                             ["Times charged", hb.cycles ? String(hb.cycles) : ""]] }
                            Item {                  // 1.41.1: every other reading, in the same card (it was a small link at the page's end)
                                id: more
                                objectName: "allDetails"
                                property bool open: false
                                onOpenChanged: backend.openHardware(page.tab, open)
                                width: parent.width; height: 52
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button; Accessible.name: Tr.t("All details")
                                Keys.onSpacePressed: more.open = !more.open
                                Keys.onReturnPressed: more.open = !more.open
                                FocusRing { gap: -3; radius: 14 }
                                Rectangle { x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 14; color: moreMa.containsMouse ? Tokens.well : "transparent" }
                                Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 34; height: 34; radius: 9; color: Tokens.accentA(0.12)
                                            Icon { anchors.centerIn: parent; name: "layers"; size: 18; color: Tokens.accent } }
                                Text { x: 62; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("All details"); color: Tokens.accent
                                       font.family: Tokens.font; font.pointSize: 11; font.weight: Font.DemiBold }
                                Icon { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; name: "chev"; color: Tokens.accent
                                       rotation: more.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } }
                                MouseArea { id: moreMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: more.open = !more.open }
                            }
                            Fold {                  // its readings, by tab
                              id: moreFold; open: more.open
                              Column {
                                x: 16; width: parent.width - 32; topPadding: 4; bottomPadding: 16; spacing: 10
                                Flow { width: parent.width
                                       Segmented { model: backend.hardwareTabs; index: page.tab; onPicked: function (i) { page.tab = i; backend.openHardware(i, true) } } }
                                Repeater {
                                    model: moreFold.built ? [].concat(backend.hardware[0] || [], backend.hardware[1] || []) : []
                                    RowsCard { width: parent.width; fs: 13.5; flat: true; title: modelData.title; rows: modelData.rows }
                                }
                              }
                            }
                        }
                    }
                    Column {                                    // ---- this PC
                        width: parent.width; spacing: 10
                        SectionTitle { text: "This computer"; big: true }
                        Card {
                            width: parent.width; height: thisPc.height
                            Column {
                                id: thisPc; width: parent.width
                                HwItem { first: true; icon: page.laptop ? "laptop" : "tower"; title: page.sys.family || page.sys.model || Tr.t(page.laptop ? "Laptop" : "Desktop PC")
                                         facts: [["Maker", page.sys.maker || ""], ["Model", page.sys.model !== page.sys.family ? page.sys.model || "" : ""],
                                                 ["System", page.pc.windows || ""], ["Switched on for", page.pc.uptime ? Tr.t(page.pc.uptime) : ""], ["Power mode", page.pc.plan ? Tr.t(page.pc.plan) : ""],
                                                 ["How the drawing was made", (!page.laptop ? Tr.t("A usual desktop case with your parts. Their exact places are not known.")
                                                     : (page.lay.chassis || {}).level === "family" ? Tr.line(Tr.t("From opened laptops of this family: ") + page.lay.chassis.family)
                                                     : (page.lay.chassis || {}).level === "reported" ? Tr.t("The laptop says how many fans it has. Their places are a guess.")
                                                     : Tr.t("A guess: Lmonitor does not know this model yet"))]] }
                                HwItem { icon: "monitor"; title: Tr.t("Display"); objectName: "displayRow"
                                         readonly property int hz: backend.screenHz[backend.screens.indexOf(Screen.name)] || 0
                                         readonly property string label: { var i = backend.screens.indexOf(Screen.name); return i >= 0 ? backend.screenLabels[i] : Screen.name }
                                         metrics: [Math.round(Screen.width * Screen.devicePixelRatio) + " × " + Math.round(Screen.height * Screen.devicePixelRatio), hz ? hz + " Hz" : ""]
                                         facts: [["Size", Math.round(Screen.width * Screen.devicePixelRatio) + " × " + Math.round(Screen.height * Screen.devicePixelRatio)],
                                                 ["Pictures a second (Hz)", hz ? hz + " Hz" : ""], ["Size of texts", Math.round(Screen.devicePixelRatio * 100) + "%"], ["Name", Tr.t(label)], ["Model", label !== Screen.name ? Screen.name : ""]] }
                                HwItem { icon: "wifi"
                                         readonly property var n: backend.dashboard && backend.dashboard.network ? backend.dashboard.network : ({})
                                         title: n.kind || n.adapter || Tr.t("Network"); metrics: ["↓ " + (page.net("net_down", n.down) || "—"), "↑ " + (page.net("net_up", n.up) || "—")]
                                         facts: [["State", n.connected === false ? Tr.t("Not connected") : Tr.line(Tr.t("Connected") + (n.ipv4 ? " · " + n.ipv4 : ""))], ["Connection speed", n.link ? n.link + " Mbit/s" : ""],
                                                 ["Download now", page.net("net_down", n.down)], ["Upload now", page.net("net_up", n.up)]] }
                            }
                        }
                    }
                }
                Column {
                    width: parent.w; spacing: 22
                    ListGroup {                                 // ---- 1.40.4: the cooling, compared with its first week
                        id: coolG
                        width: parent.width; big: true; title: "PC cooling"
                        readonly property var c: backend.dashboard && backend.dashboard.cooling ? backend.dashboard.cooling : null
                        readonly property var coolParts: c ? [{k: "cpu", icon: "chip", t: "Processor"}, {k: "gpu", icon: "gpu", t: "Graphics card"}]
                                                        .filter(function (x) { return c[x.k] && c[x.k].status && c[x.k].status !== "none" }) : []
                        function st(k) { return c && c[k] ? c[k] : ({}) }
                        // the warmest part decides the first line
                        readonly property real worst: { var w = -99; for (var i = 0; i < coolParts.length; ++i) { var p = st(coolParts[i].k); if (p.diff !== undefined && p.status !== "learning") w = Math.max(w, p.diff) } return w }
                        readonly property bool known: worst > -99
                        readonly property int days: { var d = 0; for (var i = 0; i < coolParts.length; ++i) d = Math.max(d, st(coolParts[i].k).days || 0); return d }
                        ListRow {
                            first: true; big: true; icon: "fan"
                            iconTint: !coolG.known ? "transparent" : coolG.worst >= (coolG.c.clean || 6) ? Tokens.hot : coolG.worst >= 3 ? Tokens.orange : Tokens.good
                            title: !coolG.coolParts.length ? "Not enough games yet"
                                   : !coolG.known ? "Still learning how your PC cools"
                                   : coolG.worst >= (coolG.c.clean || 6) ? "Hotter than in its first week"
                                   : coolG.worst >= 3 ? "A little warmer than in its first week" : "Cools as well as in its first week"
                            note: !coolG.known ? (coolG.coolParts.length ? Tr.line(Tr.t("A good comparison needs about 8 days of games: ") + coolG.days + Tr.t(" days so far"))
                                                                    : "Every game of 10 minutes or more is compared with your PC's first week, at the same amount of work.")
                                  : coolG.worst >= (coolG.c.clean || 6) ? "Cleaning the fans and new thermal paste usually fix it."
                                  : coolG.worst >= 3 ? "Keep an eye on it, and keep the air vents free." : "The same amount of work, then and now, in all your games."
                        }
                        Repeater {
                            model: coolG.coolParts
                            ListRow {
                                readonly property var p: coolG.st(modelData.k)
                                big: true; icon: modelData.icon; title: modelData.t
                                note: p.status === "learning" ? Tr.line(p.matched + Tr.t(" of 4 games so far"))
                                      : Tr.line(p.matched + Tr.t(" sessions of ") + p.games + (p.games === 1 ? Tr.t(" game in the last week, with the same amount of work") : Tr.t(" games in the last week, with the same amount of work")))
                                value: p.status === "learning" ? Tr.t("Learning") : p.status === "same" ? Tr.t("As before")
                                       : (p.diff > 0 ? "+" : "−") + Math.abs(Math.round(p.diff)) + "°"
                                valueColor: p.status === "warmer" ? (p.diff >= (coolG.c.clean || 6) ? Tokens.hot : Tokens.orange) : p.status === "learning" ? Tokens.sub : Tokens.good
                                valueStrong: p.status === "warmer"
                            }
                        }
                        ListRow {                               // 1.41.0: measure it now (Tools > Cooling test)
                            objectName: "coolTestLink"
                            big: true; icon: "thermo"; title: "Cooling test"; chevron: true; clickable: true
                            note: "See how well your PC cools, for example before and after cleaning."
                            onClicked: page.Window.window.goTo("Cooling test")
                        }
                    }
                    ListGroup {                                 // ---- the warnings, each with its switch
                        width: parent.width; big: true; title: "Warn me about problems"
                        Repeater {
                            model: [{g: "cpu", icon: "thermo", t: "Processor too hot", k: "alert_cpu", lo: 80, hi: 100},
                                    {g: "gpu", icon: "gpu", t: "Graphics card too hot", k: "alert_gpu", lo: 75, hi: 95},
                                    {g: "ram", icon: "ram", t: "RAM almost full", n: "Over 92% for half a minute"},
                                    {g: "disk", icon: "disk", t: "Drive almost full", n: "Less than 10% free"},
                                    {g: "batt", icon: "battery", t: "Battery worn out", n: "When its health drops below 70%", hide: !page.laptop},
                                    {g: "fps", icon: "game", t: "FPS falls", n: "Under half of the usual FPS for a few seconds"}].filter(function (x) { return !x.hide })
                            Column {
                                id: wr
                                width: parent.width
                                readonly property bool on: backend.alerts.on === true && (backend.settings.alerts_off || []).indexOf(modelData.g) < 0
                                ListRow {
                                    first: index === 0; big: true
                                    icon: modelData.icon; title: modelData.t
                                    note: modelData.k ? Tr.line(Tr.t("When it stays above ") + (backend.settings[modelData.k] || 0) + "°" + Tr.t(" for half a minute")) : modelData.n
                                    ToggleSwitch { checked: wr.on
                                                   onToggled: function (v) {
                                                       var off = (backend.settings.alerts_off || []).filter(function (x) { return x !== modelData.g })
                                                       if (!v) off.push(modelData.g)
                                                       if (v && backend.alerts.on !== true) {      // the first one switched on again: only that one
                                                           off = ["cpu", "gpu", "ram", "disk", "batt", "fps"].filter(function (x) { return x !== modelData.g })
                                                           backend.setAlertsOn(true)
                                                       }
                                                       backend.setSetting("alerts_off", off) } }
                                }
                                SliderItem {
                                    visible: !!modelData.k && wr.on; indent: 56
                                    from: modelData.lo || 0; to: modelData.hi || 100; step: 1; unit: "°"
                                    value: backend.settings[modelData.k] || 0
                                    onMoved: function (v) { backend.setSetting(modelData.k, Math.round(v)) }
                                }
                            }
                        }
                    }
                    Column {
                        width: parent.width; spacing: 8
                        ListGroup {
                            width: parent.width; big: true; title: "Recent alerts"
                            Repeater {
                                model: (backend.alerts.recent || []).slice(0, 4)
                                ListRow { first: index === 0; big: true; icon: /hot|throttle|jump/.test(modelData.key) ? "flame" : modelData.key === "disk_full" ? "disk" : modelData.key === "fps_drop" ? "game" : modelData.key === "batt_worn" ? "battery" : "ram"
                                          title: modelData.title; note: Tr.line(modelData.when + " · " + Tr.t(modelData.tip))
                                          Tag { tone: modelData.open ? Tokens.hot : Tokens.good; text: Tr.t(modelData.open ? "Now" : "Over") } }
                            }
                            ListRow { visible: (backend.alerts.recent || []).length === 0; first: true; big: true
                                      icon: "ok"; iconTint: Tokens.good; title: "No warnings so far" }
                        }
                        Text { x: 4; width: parent.width - 8; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 9.6
                               text: Tr.t("Warnings show as a Windows message. Lmonitor never changes anything by itself.") }
                    }
                }
            }
        }
    }
}
