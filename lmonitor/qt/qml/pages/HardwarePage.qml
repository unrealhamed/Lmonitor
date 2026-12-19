import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../yourpc/fmt.js" as F

// Hardware (1.40.0): one line per part Windows reports (backend.hardwareLayout) with its live
// readings (the same real readings as Your PC: backend.dashboard.yp - opened while this page is on
// screen); a click opens its facts and a button that shows it on the drawing. Next to it: this PC,
// the warnings (each with its switch) and the latest ones. Every other detail, by tab (the 1.x
// rows), is one click away at the end. A value that is not reported is left out or shows "—".
Item {
    id: page
    property int tab: 0
    readonly property int g: Tokens.gap
    readonly property var lay: backend.hardwareLayout || {}
    readonly property var yp: backend.dashboard && backend.dashboard.yp ? backend.dashboard.yp : ({})
    Component.onCompleted: backend.setYourPcOpen(true)
    Component.onDestruction: { backend.openHardware(0, false); backend.setYourPcOpen(false) }
    function n0(v, u) { return v === null || v === undefined || isNaN(v) ? "—" : Math.round(v) + (u || "") }
    function ghz(mhz) { return mhz === null || mhz === undefined ? "—" : (mhz >= 1000 ? (mhz / 1000).toFixed(2) + " GHz" : Math.round(mhz) + " MHz") }
    function join(a) { return Tr.line(a.filter(function (x) { return x && x !== "—" }).join("  ·  ") || "—") }
    function mhz(v) { return v === null || v === undefined || isNaN(v) ? "" : Math.round(v).toString().replace(/\B(?=(\d{3})+$)/g, ",") + " MHz" }
    function gb(v) { return v === null || v === undefined ? "" : Math.round(v) + " GB" }
    readonly property var pc: backend.dashboard && backend.dashboard.pc_info ? backend.dashboard.pc_info : ({})
    readonly property real sinkT: { var dg = laptop && gpu.discrete === true
                                    var v = F.heatsink(yc.temp, yc.power, dg ? yg.temp : null, dg ? yg.power : null); return F.known(v) ? v : NaN }

    readonly property var cpu: lay.cpu || {}
    readonly property var gpu: lay.gpu || {}
    readonly property var ram: lay.ram || {}
    readonly property var sys: lay.system || {}
    readonly property var drives: lay.drives || []
    readonly property bool laptop: lay.kind === "laptop"
    // the numbers: the newest readings, 4 times a second (Backend.live_view), over the once-a-second ones
    readonly property var fast: Clock.live.now || ({})
    function over(base, map) { var o = Object.assign({}, base || {}); for (var k in map) if (F.known(fast[map[k]])) o[k] = fast[map[k]]; return o }
    readonly property var yc: over(yp.cpu, {use: "c_use", temp: "c_temp", power: "c_pow", clock: "c_clk"})
    readonly property var yg: { var o = over(yp.gpu, {use: "g_use", temp: "g_temp", power: "g_pow", clock: "g_clk", hot: "g_hot"}); if (fast.g_mem) o.vram = fast.g_mem; return o }
    readonly property var fans: fast.fans && fast.fans.length && (yp.fans || []).length === fast.fans.length ? fast.fans.concat(yg.fans || []) : (yp.fans || []).concat(yg.fans || [])
    readonly property var ramNow: yp.ram ? ({used: F.known(fast.ram_gb) ? fast.ram_gb : yp.ram.used, total: yp.ram.total}) : null
    function net(k, v) { return F.known(fast[k]) ? Tokens.fmtNet(fast[k], backend.settings.net_unit) : v || "" }

    Flickable {
        anchors.fill: parent
        contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 14
            Text { x: 4; text: Tr.t("Click a part for its details."); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 10 }
            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Card {                                          // ---- the parts
                    width: parent.w; height: parts.height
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
                                 facts: [["Video memory", page.gpu.vram_mb ? Math.round(page.gpu.vram_mb / 1024) + " GB" : ""], ["Driver", page.pc.driver || ""],
                                         ["In use", page.n0(page.yg.use, "%")], ["Temperature", page.n0(page.yg.temp, "°")], ["Hot spot", page.n0(page.yg.hot, "°")],
                                         ["Video memory in use", page.yg.vram ? page.yg.vram[0].toFixed(1) + " / " + Math.round(page.yg.vram[1]) + " GB" : ""],
                                         ["Clock", page.mhz(page.yg.clock)], ["Power", page.n0(page.yg.power, " W")]] }
                        Repeater {
                            model: page.gpu.integrated || []
                            HwItem { icon: "gpu"; title: modelData; facts: [["Type", Tr.t("Integrated graphics")], ["Inside", page.cpu.name || ""]] }
                        }
                        HwItem { visible: !!page.sys.board; icon: "board"; title: page.sys.board || ""; part: page.laptop ? "" : "board"
                                 facts: [["Type", page.laptop ? Tr.t("Mainboard") : Tr.t("Motherboard")], ["Maker", page.sys.maker || ""],
                                         ["Memory slots", page.ram.slots ? Tr.line((page.ram.sticks || []).length + " / " + page.ram.slots + Tr.t(" used")) : ""],
                                         ["M.2 drives", String(page.drives.filter(function (d) { return d.kind === "nvme" }).length)]] }
                        HwItem { icon: "ram"; part: "ram"
                                 readonly property var st: (page.ram.sticks || []).filter(function (x) { return x.gb })
                                 readonly property var s0: st[0] || ({})
                                 title: Tr.line((page.ram.total_gb || "—") + " GB" + (s0.type ? " " + s0.type + (s0.speed ? "-" + s0.speed : "") : ""))
                                 metrics: [page.ramNow ? page.ramNow.used.toFixed(1) + " GB" : "", page.ramNow ? Math.round(page.ramNow.used / page.ramNow.total * 100) + "%" : ""]
                                 facts: [["Slots", page.ram.slots ? Tr.line(st.length + " / " + page.ram.slots + Tr.t(" used")) : ""],
                                         ["Modules", F.join([F.sticks(st), Tr.t(s0.form || "")])],
                                         ["In use", page.ramNow ? page.ramNow.used.toFixed(1) + " / " + Math.round(page.ramNow.total) + " GB" : ""]] }
                        Repeater {
                            model: page.drives
                            HwItem {
                                readonly property var live: { var l = (page.yp.drives || {})[modelData.id] || {}, f = (page.fast.drives || {})[modelData.id]
                                              return f ? Object.assign({}, l, {read: f[0], write: f[1]}) : l }
                                icon: modelData.kind === "hdd" ? "hdd" : "disk"
                                part: modelData.kind === "nvme" ? "nvme" : modelData.kind === "hdd" ? "hdd" : modelData.kind === "sata_ssd" ? "ssd" : ""
                                title: (modelData.letters.length ? modelData.letters.join(" ") + " · " : "") + modelData.model
                                metrics: [live.free_gb !== null && live.free_gb !== undefined ? Tr.line(page.gb(live.free_gb) + Tr.t(" free")) : ""]
                                facts: [["Type", Tr.t(({nvme: "NVMe SSD", sata_ssd: "SATA SSD", hdd: "Hard drive", usb: "USB drive"})[modelData.kind] || "Drive")],
                                        ["Size", page.gb(modelData.size_gb)], ["Free", page.gb(live.free_gb)], ["Health", live.health ? Tr.t(live.health) : ""],
                                        ["Temperature", page.n0(live.temp, "°")], ["Read", F.mbs(live.read)], ["Write", F.mbs(live.write)]]
                            }
                        }
                        HwItem { icon: "fan"; title: Tr.t("Fans"); part: "fans"
                                 whyKind: "fan"; whyMissing: !page.fans.length
                                 metrics: [page.fans.length ? F.rpm(Math.max.apply(null, page.fans)) : ""]
                                 facts: [["Reported", page.fans.length ? Tr.line(page.fans.length + Tr.t(" fans report their speed")) : Tr.t("No fan reports its speed to Windows here")],
                                         ["Each fan", page.fans.map(function (v) { return Math.round(v) }).join(" / ") + (page.fans.length ? " rpm" : "")]] }
                        HwItem { icon: "thermo"; title: Tr.t("Heatsink"); part: page.laptop ? "pipes" : "cpu"
                                 small: isNaN(page.sinkT) ? "" : Tr.t("est."); metrics: [isNaN(page.sinkT) ? "" : "≈ " + Math.round(page.sinkT) + "°"]
                                 facts: [["Heatsink, est.", isNaN(page.sinkT) ? "—" : "≈ " + Math.round(page.sinkT) + "°"],
                                         ["How it is worked out", Tr.t("No sensor reads the heatsink. It is estimated from the temperature and the power of the chips on it: a rough guide only.")]] }
                        HwItem { visible: !!page.yp.battery; icon: "battery"; title: Tr.t("Battery"); part: page.laptop ? "battery" : ""
                                 readonly property var b: page.yp.battery || ({})
                                 readonly property var hb: page.lay.battery || ({})
                                 readonly property var full: b.full_wh || hb.full_wh
                                 readonly property var design: b.design_wh || hb.design_wh
                                 metrics: [page.n0(b.pct, "%")]
                                 facts: [["State", page.yp.battery ? Tr.t(b.plugged ? "Plugged in" : "On battery") : ""],
                                         ["Capacity", full && design ? Tr.line(design + Tr.t(" Wh when new") + " · " + full + Tr.t(" Wh now")) : ""],
                                         ["Health", full && design ? Math.round(full / design * 100) + "%" : ""],
                                         ["Cycles", hb.cycles ? String(hb.cycles) : ""]] }
                    }
                }
                Column {
                    width: parent.w; spacing: 22
                    Column {                                    // ---- this PC
                        width: parent.width; spacing: 10
                        SectionTitle { text: "This computer"; big: true }
                        Card {
                            width: parent.width; height: thisPc.height
                            Column {
                                id: thisPc; width: parent.width
                                HwItem { first: true; icon: page.laptop ? "laptop" : "tower"; title: page.sys.family || page.sys.model || Tr.t(page.laptop ? "Laptop" : "Desktop PC")
                                         facts: [["Maker", page.sys.maker || ""], ["Model", page.sys.model !== page.sys.family ? page.sys.model || "" : ""],
                                                 ["System", page.pc.windows || ""], ["Running for", page.pc.uptime ? Tr.t(page.pc.uptime) : ""], ["Power plan", page.pc.plan ? Tr.t(page.pc.plan) : ""],
                                                 ["Layout of the drawing", (!page.laptop ? Tr.t("Desktop: a typical tower with the detected parts; places not measured")
                                                     : (page.lay.chassis || {}).level === "family" ? Tr.line(Tr.t("From this family's teardowns: ") + page.lay.chassis.family)
                                                     : (page.lay.chassis || {}).level === "reported" ? Tr.t("Fan count reported by this laptop; positions typical")
                                                     : Tr.t("Estimated: this model is not in Lmonitor's list yet"))]] }
                                HwItem { icon: "monitor"; title: Tr.t("Display")
                                         facts: [["Size", Math.round(Screen.width * Screen.devicePixelRatio) + " × " + Math.round(Screen.height * Screen.devicePixelRatio)],
                                                 ["Refresh rate", Screen.refreshRate ? Math.round(Screen.refreshRate) + " Hz" : ""], ["Scale", Math.round(Screen.devicePixelRatio * 100) + "%"], ["Name", Screen.name]] }
                                HwItem { icon: "wifi"
                                         readonly property var n: backend.dashboard && backend.dashboard.network ? backend.dashboard.network : ({})
                                         title: n.kind || n.adapter || Tr.t("Network"); metrics: ["↓ " + (page.net("net_down", n.down) || "—"), "↑ " + (page.net("net_up", n.up) || "—")]
                                         facts: [["State", n.connected === false ? Tr.t("Not connected") : Tr.line(Tr.t("Connected") + (n.ipv4 ? " · " + n.ipv4 : ""))], ["Link speed", n.link ? n.link + " Mbit/s" : ""],
                                                 ["Download now", page.net("net_down", n.down)], ["Upload now", page.net("net_up", n.up)]] }
                            }
                        }
                    }
                    ListGroup {                                 // ---- 1.40.4: the cooling, compared with its first month
                        id: coolG
                        width: parent.width; big: true; title: "Cooling over time"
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
                                   : !coolG.known ? "Still learning your cooling"
                                   : coolG.worst >= (coolG.c.clean || 6) ? "Runs hotter than in its first month"
                                   : coolG.worst >= 3 ? "A little warmer than in its first month" : "Cooling as good as in its first month"
                            note: !coolG.known ? (coolG.coolParts.length ? Tr.line(Tr.t("A fair comparison needs about 6 weeks of games: ") + coolG.days + Tr.t(" days so far"))
                                                                    : "Every game of 10 minutes or longer is compared with your PC's first month at the same power and load.")
                                  : coolG.worst >= (coolG.c.clean || 6) ? "Cleaning the fans and new thermal paste usually bring it back."
                                  : coolG.worst >= 3 ? "Worth watching. Keep the air vents free." : "Same power and load, then and now, across all your games."
                        }
                        Repeater {
                            model: coolG.coolParts
                            ListRow {
                                readonly property var p: coolG.st(modelData.k)
                                big: true; icon: modelData.icon; title: modelData.t
                                note: p.status === "learning" ? Tr.line(p.matched + Tr.t(" of 4 recent sessions compared so far"))
                                      : Tr.line(p.matched + Tr.t(" sessions of ") + p.games + Tr.t(" game(s) in the last month, at the same power and load"))
                                value: p.status === "learning" ? Tr.t("Learning") : p.status === "same" ? Tr.t("As before")
                                       : (p.diff > 0 ? "+" : "−") + Math.abs(Math.round(p.diff)) + "°"
                                valueColor: p.status === "warmer" ? (p.diff >= (coolG.c.clean || 6) ? Tokens.hot : Tokens.orange) : p.status === "learning" ? Tokens.sub : Tokens.good
                                valueStrong: p.status === "warmer"
                            }
                        }
                        ListRow {                               // 1.41.0: measure it now (Tools > Cooling test)
                            objectName: "coolTestLink"
                            icon: "thermo"; title: "5-minute cooling test"; chevron: true; clickable: true
                            note: "Measure your cooling now - before and after cleaning, for example."
                            onClicked: page.Window.window.goTo("Cooling test")
                        }
                    }
                    ListGroup {                                 // ---- the warnings, each with its switch
                        width: parent.width; big: true; title: "Warn me about problems"
                        Repeater {
                            model: [{g: "cpu", icon: "thermo", t: "Processor too hot", k: "alert_cpu", lo: 80, hi: 100},
                                    {g: "gpu", icon: "gpu", t: "Graphics card too hot", k: "alert_gpu", lo: 75, hi: 95},
                                    {g: "ram", icon: "ram", t: "Memory almost full", n: "Over 92% for half a minute"},
                                    {g: "disk", icon: "disk", t: "Drive almost full", n: "Less than 10% free"},
                                    {g: "batt", icon: "battery", t: "Battery wear", n: "When its health drops below 70%", hide: !page.laptop},
                                    {g: "fps", icon: "game", t: "Frame rate drops", n: "Under half of the usual for a few seconds, in a game"}].filter(function (x) { return !x.hide })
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
                               text: Tr.t("Warnings appear as a Windows notification. Lmonitor never changes anything by itself.") }
                    }
                }
            }
            Disclose { id: more; text: "All details"; onOpenChanged: backend.openHardware(page.tab, open) }
            Column {                            // every detail (the readings of each tab)
                visible: more.open
                width: parent.width; spacing: 12
                Segmented { model: backend.hardwareTabs; index: page.tab
                            onPicked: function (i) { page.tab = i; backend.openHardware(i, true) } }
                Row {
                    width: parent.width; spacing: page.g
                    Repeater {
                        model: 2
                        Column {
                            width: (parent.width - page.g) / 2; spacing: page.g
                            Repeater {
                                model: more.open && backend.hardware.length > index ? backend.hardware[index] : []
                                RowsCard { width: parent.width; fs: 14.5; title: modelData.title; rows: modelData.rows }
                            }
                        }
                    }
                }
            }
        }
    }
}
