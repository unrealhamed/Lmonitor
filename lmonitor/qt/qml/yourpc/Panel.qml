import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "fmt.js" as F

// The panel next to the picture (HANDOFF section 8): a headline, one line of context, up to
// six readings, one tip that comes from the readings (never a made-up one) and the last
// minutes of a temperature. `part` = "" for the whole PC, else the part that is open.
Item {
    id: pn
    property var page
    property string part: ""
    property string shown: ""               // what is on screen (changes after the fade-out)
    readonly property real colW: width
    readonly property real contentHeight: body.height
    readonly property var c: content(shown)
    function intro() { body.enterAll() }
    property real count: 1                  // the readings count up when the panel changes (0..1)
    SequentialAnimation { id: countUp
        ScriptAction { script: pn.count = Motion.reduced ? 1 : 0 }
        PauseAnimation { duration: 60 }
        NumberAnimation { target: pn; property: "count"; to: 1; duration: Motion.reduced ? 1 : 900 } }

    onPartChanged: { swapOut.restart() }
    SequentialAnimation {
        id: swapOut
        NumberAnimation { target: body; property: "opacity"; to: 0; duration: 180; easing.type: Easing.InQuad }
        ScriptAction { script: { pn.shown = pn.part; body.enterAll() } }
    }

    readonly property var hw: page ? page.hw : ({})
    readonly property var yp: page && page.yp ? page.yp : ({})
    readonly property bool laptop: page ? page.laptop : false

    function cpuTitle() { var c = hw.cpu || {}; return c.model ? (c.brand === "RYZEN" ? "Ryzen " : "Core ") + c.model : (c.name || Tr.t("Processor")) }
    function stat(label, value, color) { return {label: label, value: value, color: color || Tokens.ypText} }
    function maxT(a, b) { return F.known(a) && F.known(b) ? Math.max(a, b) : F.known(a) ? a : b }
    // the fan of one chip: its own name ("CPU" / "GPU", laptops), the graphics card's own reading, or the
    // motherboard's CPU fan channel; "—" when no fan says whose it is
    function chipFan(chip) {
        var i = (yp.fan_names || []).indexOf(chip), g = yp.gpu || {}
        if (i >= 0 && F.known((yp.fans || [])[i])) return F.rpm(yp.fans[i])
        if (chip === "GPU") return g.fans && g.fans.length ? F.rpm(g.fans[0]) : F.known(g.fan_pct) ? F.pct(g.fan_pct) : F.DASH
        var ch = (yp.fan_channels || []).filter(function (c) { return /cpu/i.test(c.name) && !/opt/i.test(c.name) && c.confirmed && !c.dup_of })
        return ch.length ? F.rpm(ch[0].rpm) : F.DASH
    }
    function channels(st) {
        var ch = {}
        st.forEach(function (s) { var c = /Controller\s*(\d)/i.exec(s.slot), m = /Channel\s*([A-Z])/i.exec(s.slot); if (c || m) ch[(c ? c[1] : "") + (m ? m[1] : "")] = 1 })
        return Object.keys(ch).length
    }

    function content(p) {
        var cpu = yp.cpu || {}, gpu = yp.gpu || {}, ram = yp.ram, bat = yp.battery, fans = page ? page.fanSpeeds : []
        var hist = yp.hist || {cpu: [], gpu: []}
        var G = hw.gpu || {}, C = hw.cpu || {}
        if (p === "pipes" && !laptop) {                     // a desktop's own cooler for the processor
            var chs = (yp.fan_channels || []).filter(function (c) { return c.confirmed && !c.dup_of && /pump|aio|liquid|water/i.test(c.name || "") })
            var hs = F.heatsink(cpu.temp, cpu.power, null, null)
            return {kicker: Tr.t("CPU cooler"), kc: Tokens.ypWarm, title: Tr.t(chs.length ? "Water cooler" : "Air cooler"),
                    context: Tr.t("A general shape: Windows does not say which model it is"),
                    stats: [stat(Tr.t("CPU fan"), chipFan("CPU"))].concat(chs.length && F.known(chs[0].rpm) ? [stat(Tr.t("Water pump"), F.rpm(chs[0].rpm))] : []).concat([
                            stat(Tr.t("CPU"), F.temp(cpu.temp), Tokens.ypTemp(cpu.temp)), stat(Tr.t("Load"), F.pct(cpu.use)), stat(Tr.t("Power"), F.watts(cpu.power)),
                            stat(Tr.t("Heatsink, a guess"), F.known(hs) ? "≈ " + hs + " °C" : F.DASH)]),
                    tip: Tr.t("Click the CPU to see it in layers."), spark: ["c_temp"], sc: Tokens.ypWarm, sl: Tr.t("CPU temperature")}
        }
        if (p === "pipes") {                                // the laptop's cooler (nothing measures it: worked out)
            var sink = F.heatsink(cpu.temp, cpu.power, G.discrete ? gpu.temp : null, G.discrete ? gpu.power : null)
            return {kicker: Tr.t("Heatsink"), kc: Tokens.ypWarm, title: Tr.t("Pipes that carry the heat"),
                    context: Tr.t(G.discrete ? "Shared by the CPU and the GPU" : "Cools the CPU"),
                    stats: [stat(Tr.t("Heatsink, a guess"), F.known(sink) ? "≈ " + sink + " °C" : F.DASH),
                            stat(Tr.t("Fans"), fans.length ? F.fans(fans) : F.DASH),
                            stat(Tr.t("CPU"), F.temp(cpu.temp), Tokens.ypTemp(cpu.temp)),
                            stat(Tr.t("GPU"), G.discrete ? F.temp(gpu.temp) : F.DASH, Tokens.ypTemp(gpu.temp, "gpu")),
                            stat(Tr.t("CPU + GPU power"), F.known(yp.power) ? "≈ " + F.watts(yp.power) : F.DASH)],
                    tip: Tr.t("Nothing measures this part. The number is a rough guess from the chips next to it."),
                    spark: [F.known(cpu.temp) ? "c_temp" : "g_temp"], sc: Tokens.ypWarm,
                    sl: F.known(cpu.temp) ? Tr.t("CPU temperature") : Tr.t("GPU temperature")}
        }
        if (p === "cpu") {
            var cores = C.p_cores ? Tr.line(C.cores + Tr.t(" cores") + " (" + C.p_cores + " P + " + C.e_cores + " E)")
                                  : (C.cores ? Tr.line(C.cores + Tr.t(" cores")) : "")
            var tip = !F.known(cpu.temp) ? Tr.t("The processor's temperature cannot be read right now.")
                    : cpu.temp >= 90 ? Tr.t("Very hot. Check that the fans turn and the air vents are not blocked.")
                    : laptop && G.discrete ? Tr.t("In most laptops the CPU and GPU share one cooler. When the GPU works hard in a game, the CPU gets warm too.")
                    : Tr.t("The temperature is normal.")
            return {kicker: Tr.t("Processor"), kc: Tokens.ypHeat, title: cpuTitle(),
                    context: F.join([cores, C.threads ? Tr.line(C.threads + Tr.t(" threads")) : ""]),
                    stats: [stat(Tr.t("Temperature"), F.temp(cpu.temp), Tokens.ypTemp(cpu.temp)), stat(Tr.t("Load"), F.pct(cpu.use)),
                            stat(Tr.t("Power"), F.watts(cpu.power)), stat(Tr.t("Clock"), F.mhz(cpu.clock) || F.DASH),
                            stat(Tr.t("CPU fan"), chipFan("CPU")),
                            stat(Tr.t("Heatsink, a guess"),
                                 F.known(F.heatsink(cpu.temp, cpu.power, laptop && G.discrete ? gpu.temp : null, laptop && G.discrete ? gpu.power : null))
                                 ? "≈ " + F.heatsink(cpu.temp, cpu.power, laptop && G.discrete ? gpu.temp : null, laptop && G.discrete ? gpu.power : null) + " °C" : F.DASH)],
                    tip: tip, spark: ["c_temp"], sc: Tokens.ypHeat, sl: Tr.t("CPU temperature")}
        }
        if (p === "gpu") {
            var vr = gpu.vram, look = G.look || {}        // 1.43.0: the maker of the card; the size of the chip maker's own card is not this card's
            var lim = gpu.limit === "power" ? Tr.t("It uses all the electricity it may use. That is normal in a heavy game.")
                    : gpu.limit === "thermal" ? Tr.t("Slower because of heat. Check the fans and the air vents.")
                    : F.known(gpu.use) && gpu.use < 30 && page.game ? Tr.t("The graphics card could do more. Something else holds the game back, often the CPU or an FPS lock.")
                    : gpu.limit === "none" ? Tr.t("Nothing holds it back right now.")
                    : Tr.t("This graphics card does not say what slows it down.")
            return {kicker: Tr.t(laptop ? "Graphics" : "Graphics card"), kc: laptop ? Tokens.ypWarm : Tokens.ypHot,
                    title: F.shortGpu(G.name) || Tr.t("Graphics"),
                    context: F.join([vr ? Math.round(vr[1]) + " GB" : "", look.sure && look.sure !== "general" ? (look.maker + " " + look.name).trim() : ""]),
                    stats: [stat(Tr.t("Temperature"), F.temp(gpu.temp), Tokens.ypTemp(gpu.temp, "gpu"))].concat(
                            F.known(gpu.hot) ? [stat(Tr.t("Hot spot"), F.temp(gpu.hot), Tokens.ypTemp(gpu.hot, "hot"))] : []).concat([
                            stat(Tr.t("Load"), F.pct(gpu.use)),
                            stat(Tr.t("Clock"), F.mhz(gpu.clock) || F.DASH), stat(Tr.t("Power"), F.watts(gpu.power)),
                            stat(Tr.t("VRAM"), vr ? vr[0].toFixed(1) + " / " + Math.round(vr[1]) + " GB" : F.DASH),
                            stat(Tr.t("GPU fan"), chipFan("GPU"))]),
                    tip: lim, spark: ["g_temp"], sc: laptop ? Tokens.ypWarm : Tokens.ypHot, sl: Tr.t("GPU temperature")}
        }
        if (p === "ram") {
            var stv = (hw.ram || {}).sticks || [], s0 = stv[0] || {}
            var total = stv.reduce(function (a, s) { return a + (s.gb || 0) }, 0) || (hw.ram || {}).total_gb
            var empty = Math.max(0, ((hw.ram || {}).slots || 0) - stv.length)
            var full = ram && ram.used / ram.total > 0.85
            return {kicker: Tr.t("Memory"), kc: Tokens.ypWrite,
                    title: F.join([total + " GB", s0.type && s0.speed ? s0.type + "-" + s0.speed : s0.type || ""]),
                    context: F.join([F.sticks(stv), Tr.t(s0.form || ""),
                                     stv.length > 1 && channels(stv) > 1 ? Tr.t("two sticks together (faster)") : ""]),
                    stats: [stat(Tr.t("In use"), ram ? F.gb(ram.used) : F.DASH), stat(Tr.t("Free"), ram ? F.gb(ram.total - ram.used) : F.DASH, Tokens.accent),
                            stat(Tr.t("Speed"), s0.speed ? s0.speed + " MT/s" : F.DASH)],
                    tip: full ? Tr.t("RAM is almost full. Close programs you do not use, so the game has more room.")
                         : empty > 0 ? Tr.line(empty + Tr.t(empty === 1 ? " slot is empty: you can add RAM later." : " slots are empty: you can add RAM later."))
                         : ram ? Tr.t("There is enough free RAM right now.") : "",
                    spark: null}
        }
        if (["nvme", "m2sata", "ssd", "hdd", "drive"].indexOf(p) >= 0) {
            var dv = F.driveList(hw), dd = F.driveOf(hw, p)
            var dl = yp.drives && dd.id !== undefined ? yp.drives[dd.id] || {} : {}
            var low = F.known(dl.free_gb) && dd.size_gb && dl.free_gb * 1.0737 / dd.size_gb < 0.1       // free: as Windows counts; size: as the maker does
            var kind = Tr.t(F.driveType(dd))
            return {disk: dd.id, others: dv.filter(function (x) { return x !== dd && x.id !== dd.id }),
                    kicker: Tr.line(Tr.t(dd.letters && dd.letters.indexOf("C:") >= 0 ? "Windows' drive" : "Drive") + (dd.letters && dd.letters.length ? " · " + dd.letters.join(" ") : "")),
                    kc: Tokens.ypRead, title: dd.model || kind,
                    context: F.join([kind, F.size(dd.size_gb)]),
                    stats: [stat(Tr.t("Temperature"), F.temp(dl.temp), Tokens.ypTemp(dl.temp, "drive")), stat(Tr.t("Free"), F.known(dl.free_gb) ? F.size(dl.free_gb) : F.DASH, low ? Tokens.ypRed : Tokens.accent),
                            stat(Tr.t("Health"), dl.health ? Tr.t(dl.health) : F.DASH, dl.health === "Healthy" ? Tokens.accent : Tokens.ypText),
                            stat(Tr.t("Read"), F.mbs(dl.read), Tokens.cyan), stat(Tr.t("Write"), F.mbs(dl.write), Tokens.orange)],
                    tip: low ? Tr.t("Less than a tenth is free. A full drive makes Windows and games slower. Storage shows what you can clean.")
                         : dd.kind === "hdd" ? Tr.t("This is an old type of drive (hard drive). Games open faster from an SSD.")
                         : F.known(dl.free_gb) ? Tr.t("There is enough free space.") : "",
                    spark: null}
        }
        if (p === "battery") {
            var B = hw.battery || {}, b = bat || {}, hb = F.batHealth(b, B)
            return {kicker: Tr.t("Battery"), kc: Tokens.accent,
                    title: b.plugged === undefined ? Tr.t("Reading your PC…") : b.plugged ? Tr.t(F.known(b.rate_w) && b.rate_w > 0 ? "Plugged in · charging" : "Plugged in") : Tr.t("On battery"),
                    context: !b.plugged && b.secs_left ? Tr.line(Tr.t(F.duration(b.secs_left)) + Tr.t(" left")) : "",
                    stats: [stat(Tr.t("Charge"), F.pct(b.pct), Tokens.accent),
                            stat(Tr.t(b.plugged === false ? "Power it gives" : "Charging speed"), F.rateW(b.rate_w)),
                            stat(Tr.t("Now"), F.wh(b.remaining_wh)),
                            stat(Tr.t("Health"), F.known(hb) ? hb + "%" : F.DASH, F.known(hb) && hb < 80 ? Tokens.ypWarm : Tokens.accent),
                            stat(Tr.t("Full charge now"), F.wh(F.known(b.full_wh) ? b.full_wh : B.full_wh)),
                            stat(Tr.t("When new"), F.wh(F.known(b.design_wh) ? b.design_wh : B.design_wh)),
                            stat(Tr.t("Times charged"), F.known(B.cycles) ? String(B.cycles) : Tr.t("Not reported"))],
                    tip: F.known(hb) ? (hb >= 80 ? Tr.t("The battery is healthy. It wears more slowly if you keep it between 20% and 80%.")
                                                 : Tr.line(Tr.t("The battery holds ") + hb + Tr.t("% of the charge it held when new.")))
                         : Tr.t("Administrator rights are needed to see this battery's health."),
                    spark: null}
        }
        if (p === "fans" && !laptop && yp.fan_channels) {
            // the desktop (1.28.1): every fan channel, what it reads, and how sure that a fan is on it
            var all = yp.fan_channels.filter(function (c) { return !c.dup_of })
            var conf = all.filter(function (c) { return c.confirmed }), dups = yp.fan_channels.length - all.length
            var cool = /cpu|pump|aio|opt|liquid|water/i
            var st2 = all.slice(0, 6).map(function (c) {
                return stat(c.name + (cool.test(c.name) ? Tr.t(" (cooler)") : ""),
                            c.state === "spinning" ? F.rpm(c.rpm) : c.state === "stopped" ? Tr.t("stopped")
                                  : c.state === "unreadable" ? Tr.t("unreadable") : Tr.t("has not turned yet"),
                            c.confirmed ? Tokens.ypText : Tokens.ypDim) })
            return {kicker: Tr.t("Cooling"), kc: Tokens.ypRead,
                    title: all.length ? Tr.line(conf.length + Tr.t(conf.length === 1 ? " working fan" : " working fans") + " · "
                                                + all.length + Tr.t(all.length === 1 ? " fan connection" : " fan connections"))
                                      : Tr.t("No fan connections found"),
                    context: Tr.t("Air comes in at the front and goes out at the back and top"),
                    stats: st2,
                    tip: !all.length ? Tr.t("The motherboard tells Windows nothing about fans, so none are drawn.")
                         : Tr.t("A fan is counted once it has turned. If it never has, nothing may be connected there.")
                           + (dups > 0 ? " " + Tr.t("A fan that shows up twice is counted once.") : ""),
                    spark: null}
        }
        if (p === "fans") {
            var fi = yp.fan_info || {}
            var sinkT = F.heatsink(cpu.temp, cpu.power, G.discrete ? gpu.temp : null, G.discrete ? gpu.power : null)
            var outs = F.fanExits((hw.chassis || {}).laptop, page.openFan)
            var n = fans.length || (F.known(fi.count) ? fi.count : 0)   // the count can be known without the speeds
            return {kicker: Tr.t("Cooling"), kc: Tokens.ypRead,
                    title: n ? Tr.line(n + Tr.t(n === 1 ? " fan" : " fans") + (fans.length ? " · " + F.fans(fans) : "")) : Tr.t("Fans"),
                    context: laptop ? Tr.t(outs.back && outs.side ? "Air comes in from below and goes out at the back and the side"
                                          : outs.side ? "Air comes in from below and goes out at the side" : "Air comes in from below and goes out at the back") : Tr.t("Air comes in at the front and goes out at the back and top"),
                    stats: fans.slice(0, 6).map(function (v, i) { return stat(page.fanName(i), F.rpm(v)) })
                           .concat(laptop && F.known(sinkT) ? [stat(Tr.t("Heatsink, a guess"), "≈ " + sinkT + " °C")] : []),
                    tip: laptop && (hw.chassis || {}).level === "estimate" && !fans.length
                         ? Tr.t("This laptop says nothing about its fans, and Lmonitor does not know this model. The fans in the drawing are a guess.")
                         : !fans.length ? Tr.t("This PC does not tell how fast its fans turn, so in the drawing they turn at one steady speed.")
                         : F.avg(fans) <= 0 ? Tr.t("The fans are off: the laptop is cool enough without them.")
                         : F.known(cpu.temp) && cpu.temp >= 85 ? Tr.t("It is hot and the fans work hard. Leave more room for air under the laptop.")
                         : Tr.t("The fans turn faster by themselves when it gets warm."),
                    spark: null}
        }
        if (p === "psu") {
            // the power supply as a part: what it reports about itself (a few models do, over USB),
            // else what the PC's firmware describes, else plainly that no program can tell. Never
            // the CPU + GPU power in its place (that is on the CPU and GPU panels).
            var PL = yp.psu || null, PS = hw.psu || null
            var pname = PL && PL.name ? PL.name : PS ? [PS.maker || "", PS.model || PS.name || ""].filter(function (x) { return x }).join(" ") : ""
            var pst = []
            if (PL) {
                pst = [stat(Tr.t("Gives now"), F.known(PL.out_w) ? PL.out_w + " W" : F.DASH, Tokens.accent),
                       stat(Tr.t("Takes now"), F.known(PL.in_w) ? PL.in_w + " W" : F.DASH),
                       stat(Tr.t("Temperature"), F.temp(PL.temp), Tokens.ypTemp(PL.temp, "board")),
                       stat(Tr.t("Fan"), F.known(PL.fan) ? F.rpm(PL.fan) : F.DASH),
                       stat(Tr.t("How little it wastes"), F.known(PL.eff) ? PL.eff + "%" : F.DASH)]
            }
            pst.push(stat(Tr.t("The most it can give"), PS && PS.watts ? PS.watts + " W" : Tr.t("Not reported")))
            return {kicker: Tr.t("Power supply"), kc: Tokens.accent,
                    title: pname || Tr.t("Model cannot be found out"),
                    context: PL ? Tr.t("The power supply reports this itself, over USB")
                           : PS ? Tr.t("From the PC's own information")
                           : Tr.t("Nothing in the PC describes this power supply"),
                    stats: pst,
                    tip: PL ? Tr.t("These are the power supply's own readings.")
                         : Tr.t("Most power supplies cannot talk to the PC, so no program can read their model. The label on the power supply shows it."),
                    spark: null}
        }
        if (p === "board") {
            var S = hw.system || {}, st0 = hw.ram ? hw.ram.sticks || [] : []
            var nv = (hw.drives || []).filter(function (d) { return F.isM2(d) }).length
            var size = ((hw.chassis || {}).key || "")
            return {kicker: Tr.t("Motherboard"), kc: Tokens.accent,
                    title: S.board || Tr.t("Model not known"),
                    context: F.join([S.maker || "", size === "itx" ? "Mini-ITX" : size === "matx" ? "Micro-ATX" : size === "atx" ? "ATX" : ""]),
                    stats: [stat(Tr.t("RAM slots"), hw.ram && hw.ram.slots ? Tr.line(st0.length + " / " + hw.ram.slots + Tr.t(" used")) : F.DASH),
                            stat(Tr.t("M.2 drives"), String(nv)),
                            stat(Tr.t("Graphics"), G.discrete ? F.shortGpu(G.name) : Tr.t("Built-in graphics")),
                            stat(Tr.t("Processor"), cpuTitle())],
                    tip: size ? Tr.t("The size of the board is read from its model name.") : "",
                    spark: null}
        }
        // ---- the whole PC
        var hot = maxT(cpu.temp, gpu.temp)
        var g = page ? page.game : null
        var title = !F.known(hot) ? Tr.t("Watching your PC") : hot >= 88 ? Tr.t("Very warm") : hot >= 75 ? Tr.t("Warm, but fine") : Tr.t("Cool and calm")
        var ctx = g ? F.join([g.name, g.fps + " FPS", page.now.recording ? Tr.t("saving this session") : ""])
                : laptop && bat ? Tr.t(bat.plugged ? "Resting · plugged in" : "Resting · on battery") : Tr.t("Idle")
        function gpuStat(on) {          // GPU temperature, with the hot spot when the card reports it
            if (on && F.known(gpu.hot) && F.known(gpu.temp))
                return stat(Tr.t("GPU / hot spot"), Math.round(gpu.temp) + " / " + Math.round(gpu.hot) + " °C",
                            Tokens.ypTemp(gpu.hot, "hot") === Tokens.ypText ? Tokens.ypTemp(gpu.temp, "gpu") : Tokens.ypTemp(gpu.hot, "hot"))
            return stat(Tr.t("GPU"), on ? F.temp(gpu.temp) : F.DASH, Tokens.ypTemp(gpu.temp, "gpu"))
        }
        var s = laptop
            ? [stat(Tr.t("CPU"), F.temp(cpu.temp), Tokens.ypTemp(cpu.temp)), gpuStat(G.discrete),
               stat(Tr.t("Battery"), bat ? F.pct(bat.pct) : F.DASH, Tokens.accent), stat(Tr.t("Fans"), fans.length ? F.fans(fans) : F.DASH),
               stat(Tr.t("RAM"), ram ? F.gb(ram.used) : F.DASH), stat(Tr.t("CPU + GPU power"), F.known(yp.power) ? "≈ " + F.watts(yp.power) : F.DASH)]
            : [stat("FPS", g ? String(g.fps) : F.DASH, Tokens.accent), stat(Tr.t("1% Low"), g && g.low ? String(g.low) : F.DASH),
               stat(Tr.t("CPU + GPU power"), F.known(yp.power) ? "≈ " + F.watts(yp.power) : F.DASH),
               stat(Tr.t("CPU"), F.temp(cpu.temp), Tokens.ypTemp(cpu.temp)), gpuStat(true),
               stat(Tr.t("RAM"), ram ? F.gb(ram.used) : F.DASH)]
        var tipT = gpu.limit === "thermal" ? Tr.t("The graphics card is slower right now because of heat.")
                 : F.known(hot) && hot >= 88 ? Tr.t("A part is hot. Open the hottest part to see why.")
                 : laptop && G.discrete ? Tr.t("The CPU and GPU share one cooler here. Click one to see how.")
                 : Tr.t("Click any part to see inside it.")
        return {kicker: Tr.t("Right now"), kc: Tokens.accent, title: title, context: ctx, stats: s, tip: tipT,
                spark: laptop ? ["c_temp"] : ["g_temp"], sc: laptop ? Tokens.ypHeat : Tokens.ypHot,
                sl: laptop ? Tr.t("CPU temperature") : Tr.t("GPU temperature")}
    }

    readonly property var icons: ({cpu: "chip", gpu: "gpu", ram: "ram", nvme: "disk", m2sata: "disk", drive: "disk", ssd: "disk", hdd: "hdd", battery: "battery",
                                   fans: "fan", pipes: "thermo", board: "board", psu: "psu"})
    readonly property var goal: ({cpu: ["Graphs", "Open graphs"], gpu: ["Graphs", "Open graphs"], ram: ["Graphs", "Open graphs"], fans: ["Graphs", "Open graphs"], pipes: ["Graphs", "Open graphs"],
                                  nvme: ["Storage", "Open Storage"], m2sata: ["Storage", "Open Storage"], drive: ["Storage", "Open Storage"], ssd: ["Storage", "Open Storage"], hdd: ["Storage", "Open Storage"]})[shown]
                                 || ["Hardware", "Hardware details"]
    Flickable {
        anchors.fill: parent; contentHeight: body.height + 8; clip: true
        interactive: contentHeight > height; boundsBehavior: Flickable.StopAtBounds
    Column {
        id: body
        width: parent.width; spacing: 16
        // each line rises into place one after the other when the panel changes
        function enterAll() {
            opacity = 1
            for (var i = 0; i < children.length; ++i) if (children[i].rise) children[i].rise(i * 60)
            countUp.restart()
        }

        component Rise: Item {
            id: ri
            property real k: 1
            opacity: k
            transform: Translate { y: 12 * (1 - ri.k) }
            function rise(delay) { k = 0; rp.duration = delay; ra.restart() }
            SequentialAnimation { id: ra
                PauseAnimation { id: rp; duration: 0 }
                NumberAnimation { target: ri; property: "k"; to: 1; duration: 450; easing.type: Easing.OutCubic } }
        }

        Rise {                                              // the part: its icon, name and one line
            width: pn.colW; height: Math.max(46, hcol.height)
            Rectangle { width: 46; height: 46; radius: 12; color: Tokens.accentA(0.12)
                        Icon { anchors.centerIn: parent; size: 23; name: pn.icons[pn.shown] || "info"; color: Tokens.accent } }
            Column {
                id: hcol; x: 60; width: parent.width - 60; spacing: 4
                Text { width: parent.width; text: pn.c.title; color: Tokens.text; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                       font.family: Tokens.fontDisplay; font.pixelSize: 21; font.weight: Font.DemiBold }
                Text { width: parent.width; text: pn.c.context || pn.c.kicker; color: Tokens.sub; visible: text !== ""; wrapMode: Text.WordWrap
                       font.family: Tokens.font; font.pixelSize: 15 }
            }
        }
        Rise {                                              // the readings, two a row
            width: pn.colW; height: grid.height
            Grid {
                id: grid; width: parent.width; columns: 2; rowSpacing: 10; columnSpacing: 10
                Repeater {
                    model: pn.c.stats.length              // (by number: a new reading changes the texts, the boxes stay)
                    Rectangle {
                        readonly property var st: pn.c.stats[index] || ({label: "", value: "", color: Tokens.text})
                        width: (grid.width - 10) / 2; height: 62; radius: 12; color: Tokens.well
                        Text { x: 13; y: 10; width: parent.width - 26; text: st.label; color: Tokens.sub; elide: Text.ElideRight
                               font.family: Tokens.font; font.pixelSize: 14 }
                        Text { x: 13; y: 31; width: parent.width - 26; text: F.counted(st.value, pn.count); color: st.color; elide: Text.ElideRight
                               font.family: Tokens.fontDisplay; font.pixelSize: 18; font.weight: Font.DemiBold
                               Behavior on color { ColorAnimation { duration: Motion.ms(400) } } }
                    }
                }
            }
        }
        Rise {                                              // a drive: its partitions (1.27.0)
            id: partsR
            // asked again with every reading (once a second): the free space stays current
            readonly property var parts: { var tick = pn.yp; return pn.c && pn.c.disk !== undefined ? backend.partitionsOf(pn.c.disk) : null }
            readonly property bool drive: pn.c !== null && pn.c.disk !== undefined
            function bsize(b) { return b === null || b === undefined ? F.DASH : b < 1073741824 ? Math.round(b / 1048576) + " MB" : F.size(Math.round(b / 1073741824)) }     // as Windows counts, like every other free space
            function pname(p) {
                if (p.letter) return p.letter + (p.label ? "  " + p.label : "")
                return Tr.t(p.kind === "efi" ? "Windows start files" : p.kind === "msr" ? "Kept for Windows" : p.kind === "recovery" ? "Recovery" : "Without a letter")
            }
            width: pn.colW; height: partsCol.height; visible: drive
            Column {
                id: partsCol; width: parent.width; spacing: 6
                Text { text: !partsR.parts ? Tr.t("Reading the drive...")
                             : Tr.line(Tr.t("Parts of the drive") + " · " + partsR.parts.length)
                       color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold }
                Repeater {
                    model: (partsR.parts || []).length
                    Item {
                        readonly property var pt: (partsR.parts || [])[index] || ({})
                        width: partsCol.width; height: 38
                        Text { y: 0; width: parent.width * 0.5; elide: Text.ElideRight; text: partsR.pname(pt)
                               color: pt.letter ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.DemiBold }
                        // used / total and the share used; a dash = Windows does not report it (not 0)
                        Text { anchors.right: parent.right; y: 0; LayoutMirroring.enabled: false
                               text: (F.known(pt.used) ? partsR.bsize(pt.used) + " / " : F.DASH + " / ") + partsR.bsize(pt.size)
                                     + (F.known(pt.pct) ? "  ·  " + pt.pct + "%" : "")
                               color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 12 }
                        Rectangle { y: 20; width: parent.width; height: 4; radius: 2; color: Tokens.ypPartHi
                                    Rectangle { height: 4; radius: 2; width: parent.width * (F.known(pt.pct) ? pt.pct / 100 : 0)
                                                color: pt.pct >= 90 ? Tokens.ypRed : Tokens.ypRead } }
                        Text { y: 26; text: F.known(pt.free) ? Tr.line(partsR.bsize(pt.free) + " " + Tr.t("free")) : (pt.fs ? "" : Tr.t("nothing readable here"))
                               color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 10 }
                    }
                }
            }
        }
        Rise {                                              // the PC's other drives, each with its own type
            id: othersR
            readonly property var list: pn.c && pn.c.others ? pn.c.others : []
            width: pn.colW; height: othersCol.height; visible: list.length > 0
            Column {
                id: othersCol; width: parent.width; spacing: 6
                Text { text: Tr.line(Tr.t("Other drives") + " · " + othersR.list.length); color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold }
                Repeater {
                    model: othersR.list
                    Item {
                        width: othersCol.width; height: 34
                        Text { width: parent.width * 0.68; elide: Text.ElideRight; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.DemiBold
                               text: Tr.line(F.join([Tr.t(F.driveType(modelData)), (modelData.letters || []).join(" ")])) }
                        Text { anchors.right: parent.right; text: F.size(modelData.size_gb) || F.DASH; color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 12 }
                        Text { y: 17; width: parent.width; elide: Text.ElideRight; text: modelData.model || ""; color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 11 }
                    }
                }
            }
        }
        Rise {                                              // a temperature over the last minute
            readonly property var vals: { var k = pn.c.spark; return k ? (Clock.live[k[0]] || []).filter(function (v) { return F.known(v) }) : [] }
            width: pn.colW; height: 124; visible: vals.length > 1
            Text { text: pn.c.sl || ""; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.DemiBold }
            Text { anchors.right: parent.right; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 13
                   text: parent.vals.length ? Math.round(Math.min.apply(null, parent.vals)) + " – " + Math.round(Math.max.apply(null, parent.vals)) + " °C" : "" }
            LiveTrace { y: 28; width: parent.width; height: 96; keys: pn.c.spark || []; colors: [pn.c.sc || Tokens.accent]; fit: true }
        }
        Rise {                                              // what it means (from the readings)
            width: pn.colW; height: tipText.implicitHeight; visible: pn.c.tip !== ""
            Text { id: tipText; width: parent.width; text: pn.c.tip; wrapMode: Text.WordWrap
                   color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; lineHeight: 1.35 }
        }
        Rise {
            width: pn.colW; height: 34
            Pill { height: 34; label: pn.goal[1]; onClicked: pn.Window.window.goTo(pn.goal[0]) }
        }
    }
    }
}
