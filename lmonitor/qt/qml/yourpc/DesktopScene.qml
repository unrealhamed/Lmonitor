import QtQuick
import Lmonitor
import "../components"
import "parts"
import "draw.js" as D
import "fmt.js" as F
import "lift.js" as L

// The desktop PC, side panel off (1.43.0, approved picture docs/design/desktop-lift.html), drawn like the laptop's map: the parts
// close enough to know them, every reading in the column beside it. The motherboard carries the processor under its cooler, the
// memory slots, the M.2 drives and the graphics card in its slot; the front (left) has the fans, the back (right) the
// connectors; the chamber below holds the power supply and the drives. Only detected parts are drawn; case fans as many as the
// motherboard reports (their places are the usual ones, and the drawing says so). A click on the cooler, the processor or the
// graphics card lifts it off (parts/Lift.qml, details/DesktopLift.qml). Scene: 820 x 640.
Item {
    id: sc
    width: 820; height: 640
    property var hw: ({})
    property var live: null
    property var cards: ({})
    property string hoverPart: ""
    // Areas lie over each other (a chip on the cooler): the new one may say "entered" before the old one
    // says "left", so leaving only clears the light when it is still that part's own.
    function point(part, on) { if (on) hovered(part); else if (hoverPart === part) hovered("") }
    property string openPart: ""
    signal picked(string part, real x, real y)
    signal hovered(string part)

    // ---- where things are
    readonly property var caseR: [20, 14, 540, 580]
    readonly property var boardB: [132, 52, 318, 344]
    readonly property var cpuR: [196, 116, 60, 60]
    readonly property var coolR: [170, 90, 112, 112]
    readonly property var bolts: [[176, 96], [276, 96], [176, 196], [276, 196]]
    readonly property var m2A: [158, 222, 112, 16]
    readonly property var m2B: [158, 358, 112, 16]
    readonly property var psuR: [300, 452, 236, 122]
    readonly property var ssdR: [36, 430, 196, 54]
    readonly property var hddR: [36, 496, 196, 78]
    readonly property var mounts: [[74, 104], [74, 200], [74, 296], [500, 122]]        // three at the front, one at the back
    readonly property real ramX: 304
    // the card hangs from its slot at the back; a longer one reaches further to the front
    readonly property real cardW: Math.max(210, Math.min(304, (spec.length || 300) * 0.95))
    readonly property var cardR: [440 - cardW, 254, cardW, 76]
    readonly property var bounds: [14, 8, 750, 630]
    readonly property real tagRoom: 142                       // how wide the words beside the layers may be, also in a small window
    readonly property var boundsTight: [14, 8, 724, 630]
    // the launch intro lands its case exactly on this one (YourPcPage.schematicRect)
    readonly property var caseRect: caseR
    readonly property var boxes: ({cpu: coolR, gpu: cardR, pipes: coolR, board: boardB, psu: psuR,
                                   ram: [ramX - 14, 66, 100, 158],
                                   nvme: m2Box("nvme"), m2sata: m2Box("m2sata"), ssd: ssdR, drive: ssdR, hdd: hddR,
                                   fans: [30, 50, 520, 302]})
    function m2Box(p) { var r = m2Parts.length > 1 && m2Parts[0] !== p && m2Parts[1] === p ? m2B : m2A; return [r[0] - 10, r[1] - 16, r[2] + 20, r[3] + 32] }

    // these are not zoomed: they are lifted out of the drawing
    function lifts(part) { return part === "pipes" || part === "cpu" || part === "gpu" }
    readonly property bool lifted: lifts(openPart)
    readonly property bool aside: openPart !== "" && !lifted        // another part is open: the rest steps back
    readonly property bool onCard: rig.part === "gpu"
    property alias rig: rig
    Lift { id: rig; view: function (t) { return sc.onCard ? L.card(t, sc.cardR) : L.processor(t, sc.cpuR) } }
    property bool whole: false                                       // the page shows the drawing as it is, not zoomed
    readonly property bool still: whole && rig.t === rig.goal
    readonly property real restK: 1 - L.io((rig.c.b - 0.05) / 0.45)   // what is not the lifted part goes, close up
    readonly property real loose: onCard ? 0 : 9 * L.out((rig.t - 0.18) / 0.26) * rig.c.k * (1 - 0.35 * rig.c.z)
    function hit(x, y) { return inside.item ? inside.item.hit(x, y) : ({}) }

    readonly property var lv: live || ({})
    // the same numbers as the tiles beside the drawing (the newest readings)
    readonly property var cpuL: F.over(lv.cpu, Clock.live.now, {use: "c_use", temp: "c_temp", power: "c_pow"})
    readonly property var gpuL: F.over(lv.gpu, Clock.live.now, {use: "g_use", temp: "g_temp", hot: "g_hot", power: "g_pow"})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property var sys: hw.system || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var spec: gpuD.spec || ({length: 300, slots: 2, fans: 2})
    readonly property int gpuFans: Math.max(1, Math.min(3, spec.fans || 2))
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property int slots: hw.ram ? (Math.max(hw.ram.slots, sticks.length) >= 3 ? 4 : 2) : 4
    // which slots hold a stick (the board manual's order: A2 + B2 first)
    readonly property var filled: {
        var n = sticks.length
        if (slots === 2) return n >= 2 ? [0, 1] : n === 1 ? [0] : []
        return n >= 4 ? [0, 1, 2, 3] : n === 3 ? [0, 1, 3] : n === 2 ? [1, 3] : n === 1 ? [1] : []
    }
    readonly property var drives: F.driveList(hw)
    readonly property var nvmes: drives.filter(F.isM2)                              // NVMe and SATA sticks
    readonly property var ssds: drives.filter(function (d) { return !F.isM2(d) && d.kind !== "hdd" })   // SATA SSDs, eMMC and drives of unknown type
    readonly property var hdds: drives.filter(function (d) { return d.kind === "hdd" })
    readonly property var m2Parts: nvmes.slice(0, 2).map(F.drivePart)
    readonly property string flatPart: ssds.length ? F.drivePart(ssds[0]) : "ssd"       // a drive of unknown type stays "drive"
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }

    // ---- fans (1.28.1): from the fan channels the sensor library reads (backend "fan_channels",
    // hw_ident.fan_channels). A channel is a confirmed fan once it has turned; one that never showed
    // a speed may be an empty header, so it is drawn as a dashed mount, not as a fan. The same fan
    // read through two chips is drawn once. A channel named CPU / pump / AIO is the cooler's fan; the
    // others are case fans, placed where case fans usually sit (front, then back) - the drawing says so.
    readonly property var chs: (lv.fan_channels || []).filter(function (c) { return !c.dup_of })
    // 1.29.0: EVERY cooler channel (CPU fan, CPU_OPT, pump, W_PUMP+, AIO) belongs to the cooler. Before, only
    // the first one did: a pump counted as a case fan and its 2700 rpm went into the case fans' average.
    readonly property var coolerChs: chs.filter(function (c) { return sc.isCooler(c.name) })
    function isCooler(n) { return /cpu|pump|aio|opt|liquid|water/i.test(n || "") }
    readonly property var cpuCh: { for (var i = 0; i < coolerChs.length; ++i) if (/cpu/i.test(coolerChs[i].name) && !/opt/i.test(coolerChs[i].name)) return coolerChs[i]
                                   return coolerChs.length ? coolerChs[0] : null }
    readonly property var caseChs: chs.filter(function (c) { return !sc.isCooler(c.name) })
    readonly property var caseConf: caseChs.filter(function (c) { return c.confirmed })
    readonly property var caseOpen: caseChs.filter(function (c) { return !c.confirmed })
    readonly property var caseFans: caseConf.map(function (c) { return c.rpm || 0 })      // speeds of the confirmed case fans
    // what each mount shows: a confirmed fan, then a channel without a speed (dashed), else nothing
    readonly property var mountCh: caseConf.concat(caseOpen).slice(0, mounts.length)
    readonly property int mountN: mountCh.length        // (a number of its own: the click areas are not made anew with every reading)
    readonly property int extraFans: Math.max(0, caseConf.length + caseOpen.length - mounts.length)
    function fanRps(v) { return v === undefined || v === null ? 0.55 : v <= 0 ? 0 : Math.min(2, 0.5 + v / 3000 * 1.5) }
    readonly property real gpuFanRps: {
        var r = gpuL.fans && gpuL.fans.length ? gpuL.fans[0] : 0
        if (r) return Math.max(0.3, Math.min(2, r / 1500))
        if (F.known(gpuL.fan_pct)) return gpuL.fan_pct < 1 ? 0 : Math.max(0.3, gpuL.fan_pct / 50)   // 0% = fans stopped (quiet mode)
        return 0.55
    }
    // the power supply: one that reports itself (live, over USB) or the firmware's description
    readonly property var psuL: lv.psu || null
    readonly property var psuS: hw.psu || null
    readonly property string psuName: psuL && psuL.name ? psuL.name
                                    : psuS ? F.join([psuS.maker || "", psuS.model || psuS.name || ""]).replace(" · ", " ") : ""

    readonly property var sinkT: F.heatsink(cpuL.temp, cpuL.power, null, null)
    // a pump that turns (or a sensor of the liquid): the processor is cooled with water. Otherwise a general air cooler
    readonly property bool water: coolerChs.some(function (c) { return c.confirmed && /pump|aio|liquid|water/i.test(c.name || "") })
    readonly property string coolerRpm: cpuCh && cpuCh.confirmed ? F.rpm(cpuCh.rpm) : F.DASH
    readonly property var gpuFanR: { var s = (cardW - 20) / gpuFans, r = Math.min(33, s * 0.45), a = []
                                     for (var i = 0; i < gpuFans; ++i) a.push([cardR[0] + 10 + s * (i + 0.5), cardR[1] + cardR[3] / 2, r]); return a }
    readonly property real psuRps: psuL && F.known(psuL.fan) ? fanRps(psuL.fan) : 0
    readonly property bool airOut: caseFans.length > 0 && F.avg(caseFans) > 0

    // the same strong colours as on the laptop's map
    readonly property color outline: Tokens.light ? "#7C899C" : Tokens.ypLine
    readonly property color thin: Tokens.light ? "#C3CBD6" : Tokens.ypInner
    readonly property color face: Tokens.light ? Tokens.ypBody : Tokens.ypPart
    readonly property color inner: Tokens.light ? Tokens.ypDie : Tokens.ypChip
    readonly property color boardC: Tokens.light ? "#DCE2EA" : Tokens.ypBoard
    readonly property color traceC: Tokens.light ? "#BAC4D1" : Tokens.ypTrace
    readonly property color hole: Tokens.light ? Tokens.ypEdge : Tokens.ypHole
    readonly property color finC: Tokens.light ? Tokens.ypEdge : Tokens.ypLineHi
    readonly property color ink: Tokens.light ? Tokens.ypDie : Tokens.ypCaps
    readonly property color discC: Tokens.light ? Tokens.ypPartHi : Tokens.ypHole
    readonly property color rimC: Tokens.light ? Tokens.ypEdge : Tokens.ypLine

    function introAll() {
        var k = [caseP, board, fansP, coolP, ramP, nvmeP, gpuP, psuP, ssdP, hddP]
        for (var i = 0; i < k.length; ++i) k[i].intro(0)
    }
    property real labelReveal: 1
    property real focusK: openPart !== "" ? 1 : 0
    readonly property real homeK: (1 - focusK) * (1 - L.cl(sc.rig.t * 4))      // the names come back once the parts lie in their places again
    Behavior on focusK { NumberAnimation { duration: Motion.ms(450); easing.type: Easing.InOutQuad } }
    property real flowReveal: 1
    function delayedLabels() {
        if (Motion.reduced) { labelReveal = 1; flowReveal = 1; return }
        introTail.restart()
    }
    SequentialAnimation {
        id: introTail
        ScriptAction { script: { sc.labelReveal = 0; sc.flowReveal = 0 } }
        PauseAnimation { duration: 1000 }
        NumberAnimation { target: sc; property: "labelReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
        NumberAnimation { target: sc; property: "flowReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
    }
    readonly property real tagK: labelReveal * sc.homeK
    // 0..1: the parts moved apart (only the launch intro sets it: its exploded view)
    property real apart: 0

    component Flat: Item { property real z0: 0; y: -z0 * rig.rise }        // drawn at this height
    component Piece: Part { hovered: part !== "" && sc.hoverPart === part; dimmed: sc.aside; selected: sc.openPart === part && !sc.lifted }
    component Print: Text { color: sc.ink; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold }
    component Sink: Slab { property bool across: false; rig: sc.rig; z0: 2.4; high: 7; r: 4; fill: sc.face; line: Tokens.ypEdge
                           Sketch { fill: sc.finC; d: across ? D.fins(box[0] + 3, box[1] + 4, box[2] - 6, box[3] - 7, 4, 1.3, false) : D.fins(box[0] + 4, box[1] + 3, box[2] - 7, box[3] - 6, 4, 1.3, true) } }
    // the fans of a part, beside it: it lights up as one picture, and a fan turning inside that picture made the window draw everything twice
    component Beside: Item { property var of; opacity: of.opacity; transform: Translate { x: of.ox; y: 14 * (1 - of.enter) - 4 * of.lift + of.oy } }
    component Turning: Fan { close: true; blades: r >= 34 ? 13 : 9; disc: sc.discC; edge: sc.rimC; hub: Tokens.ypShroudTop }

    // ================================================================ what stays in the case
    Level {
        rig: sc.rig; n: 4; show: sc.restK
        Still {
            box: [sc.caseR[0] - 4, sc.caseR[1] - 4, sc.caseR[2] + 8, sc.caseR[3] + 22]; still: sc.still
            Part {
                id: caseP; order: 0; box: [sc.caseR[0] - 2, sc.caseR[1] - 2, sc.caseR[2] + 4, sc.caseR[3] + 4]
                Slab { rig: sc.rig; box: sc.caseR; z0: -12; high: 12; r: 22; fill: Tokens.ypCase; line: sc.outline; lw: 1.6 }
                Rectangle { x: 29; y: 23; width: 522; height: 562; radius: 15; color: "transparent"; border.width: 1; border.color: sc.thin }
                Sketch { fill: sc.hole; d: { var s = ""; for (var x = 170; x < 430; x += 14) s += D.rect(x, 18, 8, 4); return s } }
                // the front with its fans; at the back the connectors, the slot covers and a grille
                Rectangle { x: 30; y: 50; width: 88; height: 302; radius: 12; color: "transparent"; border.width: 1; border.color: sc.thin }
                Sketch { fill: sc.finC; d: { var s = ""; for (var y = 60; y < 342; y += 6) s += D.rect(24.5, y, 3, 3); return s } }
                Rectangle { x: 545; y: 176; width: 11; height: 92; radius: 3; color: Tokens.ypDuctIn; border.width: 0.8; border.color: Tokens.ypEdge }
                Sketch { fill: Tokens.ypLouver; d: { var s = ""; for (var i = 0; i < 6; ++i) s += D.rect(547.5, 181 + i * 14.4, 6, 8); return s } }
                Sketch { fill: sc.finC; d: { var s = ""; for (var i = 0; i < 5; ++i) s += D.rect(547, 284 + i * 13, 8, 6); return s } }
                Sketch { stroke: Tokens.ypEdge; sw: 1.6; d: { var s = ""; for (var y = 82; y < 164; y += 6) s += "M548," + y + " L554," + (y + 3) + " "; return s } }
                Rectangle { x: 29; y: 416; width: 522; height: 169; radius: 13; color: Tokens.light ? "#E9EDF2" : "#0D1015"; border.width: 1; border.color: sc.thin }
            }
            // ---- the motherboard: heatsinks, the socket, the long slot
            Piece {
                id: board; order: 1; part: "board"; box: [sc.boardB[0] - 2, sc.boardB[1] - 2, sc.boardB[2] + 4, sc.boardB[3] + 4]
                Slab { rig: sc.rig; box: sc.boardB; high: 2.4; r: 9; fill: sc.boardC; line: sc.outline; lw: 1.1 }
                Flat {
                    z0: 2.4
                    Sketch { d: D.traces(136, 92, 312, 300, 24); stroke: sc.traceC }
                    Text { opacity: 1 - rig.c.k; x: 144; y: 56; width: 200; elide: Text.ElideRight; text: sc.sys.board || Tr.t("Model not known"); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold }
                    Text { opacity: 1 - rig.c.k; x: 344; y: 56; width: 96; horizontalAlignment: Text.AlignRight; text: Tr.t("Motherboard"); color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.Bold }
                }
                Sink { box: [172, 72, 108, 14] }
                Sink { box: [148, 94, 16, 100]; across: true }
                Sink { box: [376, 346, 48, 38] }
                Slab { rig: sc.rig; box: [418, 78, 18, 62]; z0: 2.4; high: 4; r: 3; fill: sc.face; line: Tokens.ypEdge
                       Sketch { fill: sc.inner; d: { var s = ""; for (var i = 0; i < 8; ++i) s += D.rect(422, 82 + i * 7, 4, 4.4) + D.rect(428.5, 82 + i * 7, 4, 4.4); return s } } }
                Flat {
                    z0: 2.4
                    Rectangle { x: 158; y: 246; width: 264; height: 7; radius: 2; color: sc.hasGpu ? Tokens.ypSlot : Tokens.ypHole; border.width: 0.9; border.color: Tokens.ypEdge }
                    Rectangle { x: 156; y: 244; width: 268; height: 11; radius: 3; color: "transparent"; border.width: 1.4; border.color: Tokens.accent       // here the card goes back in
                                visible: opacity > 0; opacity: sc.onCard ? L.cl((rig.t - 0.3) * 4) : 0 }
                    Sketch { visible: !sc.hasGpu; d: D.rect(150, 262, 280, 64); stroke: Tokens.ypLineHi; dash: [5, 4] }
                    Text { visible: !sc.hasGpu; x: 150; y: 285; width: 280; horizontalAlignment: Text.AlignHCenter; text: Tr.t("No separate graphics card"); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 11 }
                }
            }
            // ---- memory: a detected module, or its empty slot
            Piece {
                id: ramP; order: 4; part: "ram"; ox: 70 * sc.apart; oy: -20 * sc.apart; box: [sc.ramX - 4, 70, 84, 150]
                Repeater {
                    model: sc.slots
                    Item {
                        id: slot
                        readonly property bool on: sc.filled.indexOf(index) >= 0
                        readonly property real xx: sc.ramX + 20 * (sc.slots === 2 ? index + 1 : index)
                        Slab { rig: sc.rig; z0: 2.4; box: [slot.xx, 74, 12, 142]; high: slot.on ? 9 : 0; r: 2; fill: slot.on ? (Tokens.light ? Tokens.ypBody : Tokens.ypPartHi) : Tokens.ypSlot
                               line: slot.on ? Tokens.ypEdge : sc.finC; lw: slot.on ? 1 : 0.8
                               Rectangle { visible: slot.on; x: slot.xx + 2; y: 78; width: 8; height: 14; radius: 2; color: Tokens.accent }
                               Sketch { visible: slot.on; fill: Tokens.ypDie; d: { var s = ""; for (var k = 0; k < 5; ++k) s += D.rect(slot.xx + 3, 98 + k * 23, 6, 16); return s } } }
                    }
                }
            }
            // ---- M.2 drives on the board: above and below the graphics card
            Part {
                id: nvmeP; order: 5; part: sc.m2Parts[0] || "nvme"; ox: -30 * sc.apart; oy: -10 * sc.apart; box: [154, 218, 120, 160]; visible: sc.nvmes.length > 0
                hovered: sc.m2Parts.indexOf(sc.hoverPart) >= 0; dimmed: sc.aside; selected: sc.m2Parts.indexOf(sc.openPart) >= 0
                Repeater {
                    model: Math.min(2, sc.nvmes.length)
                    Slab { id: stick; rig: sc.rig; box: index ? sc.m2B : sc.m2A; z0: 2.4; high: 2.4; r: 3; fill: Tokens.ypBody; line: Tokens.ypEdge
                           Rectangle { x: stick.box[0] + 5; y: stick.box[1] + 4; width: 40; height: 8; radius: 1; color: Tokens.ypDie }
                           Rectangle { x: stick.box[0] + 50; y: stick.box[1] + 4; width: 24; height: 8; radius: 1; color: Tokens.ypDie }
                           DriveLed { x: stick.box[0] + stick.box[2] - 10; y: stick.box[1] + 6; dl: sc.driveLive(sc.nvmes[index]) } }
                }
            }
            // ---- the power supply; its fan is drawn turning only when it reports it
            Piece {
                id: psuP; order: 7; part: "psu"; ox: 34 * sc.apart; oy: 22 * sc.apart; box: [sc.psuR[0] - 2, sc.psuR[1] - 2, sc.psuR[2] + 4, sc.psuR[3] + 4]
                Slab { rig: sc.rig; box: sc.psuR; high: 14; r: 10; fill: Tokens.light ? Tokens.ypBody : "#161B22"; line: Tokens.ypEdge; lw: 1.2
                       Print { x: 440; y: 471; width: 78; horizontalAlignment: Text.AlignRight; text: Tr.t("Power supply"); fontSizeMode: Text.HorizontalFit; minimumPixelSize: 7 }
                       Rectangle { x: 522; y: 496; width: 8; height: 56; radius: 2; color: sc.inner }
                       Sketch { fill: sc.finC; d: D.fins(430, 504, 82, 44, 6, 1.3, true) }
                       Turning { visible: sc.psuRps <= 0; x: 364 - fr; y: 513 - fr; r: 50; rps: 0 }
                       Sketch { d: D.circle(364, 513, 20) + D.circle(364, 513, 34) + D.circle(364, 513, 48); stroke: Tokens.tint(Tokens.ypEdge, 0.55) } }
            }
            // ---- the drives in their cage; an empty place is dashed
            Sketch { visible: !sc.ssds.length; d: D.rect(sc.ssdR[0], sc.ssdR[1], sc.ssdR[2], sc.ssdR[3]); stroke: sc.thin; dash: [5, 4] }
            Sketch { visible: !sc.hdds.length; d: D.rect(sc.hddR[0], sc.hddR[1], sc.hddR[2], sc.hddR[3]); stroke: sc.thin; dash: [5, 4] }
            Piece {
                id: ssdP; order: 8; part: sc.flatPart; ox: -30 * sc.apart; oy: 18 * sc.apart; box: [sc.ssdR[0] - 2, sc.ssdR[1] - 2, sc.ssdR[2] + 4, sc.ssdR[3] + 4]; visible: sc.ssds.length > 0
                Slab { rig: sc.rig; box: sc.ssdR; high: 5; r: 7; fill: sc.face; line: Tokens.ypEdge; lw: 1.1
                       Sketch { visible: sc.flatPart === "ssd"; fill: Tokens.ypDie; d: { var s = ""; for (var i = 0; i < 4; ++i) s += D.rect(156 + i * 17, 446, 12, 22); return s } }
                       DriveLed { x: 48; y: 470; dl: sc.driveLive(sc.ssds[0]) }
                       Print { x: 48; y: 437; text: sc.ssds.length ? Tr.t(F.driveLabel(sc.ssds[0].kind)) : "" } }
            }
            Piece {
                id: hddP; order: 9; part: "hdd"; ox: -30 * sc.apart; oy: 30 * sc.apart; box: [sc.hddR[0] - 2, sc.hddR[1] - 2, sc.hddR[2] + 4, sc.hddR[3] + 4]; visible: sc.hdds.length > 0
                Slab { rig: sc.rig; box: sc.hddR; high: 12; r: 7; fill: sc.face; line: Tokens.ypEdge; lw: 1.1
                       Sketch { d: D.circle(190, 535, 29) + D.circle(190, 535, 21); stroke: Tokens.ypEdge; sw: 1.1 }
                       Rectangle { x: 183; y: 528; width: 14; height: 14; radius: 7; color: sc.inner }
                       Sketch { d: "M222,562 L198,541"; stroke: Tokens.ypCaps; sw: 2.4 }
                       DriveLed { x: 48; y: 558; dl: sc.driveLive(sc.hdds[0]) }
                       Print { x: 48; y: 503; text: "HDD" } }
            }
            // a mount the motherboard knows, but nothing has turned there yet
            Repeater {
                model: sc.mountCh.length
                Item {
                    visible: !sc.mountCh[index].confirmed; opacity: fansP.opacity
                    Sketch { d: D.circle(sc.mounts[index][0], sc.mounts[index][1], 33); stroke: Tokens.ypLineHi; sw: 1.1; dash: [5, 4] }
                    Text { x: sc.mounts[index][0] - 20; y: sc.mounts[index][1] - 12; width: 40; horizontalAlignment: Text.AlignHCenter; text: "?"; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 17; font.weight: Font.Bold }
                }
            }
        }
        // heat over the processor and the graphics card (strength from their temperatures)
        Glow { reveal: coolP.enter * (1 - 0.88 * sc.focusK); x: 226 - radius; y: 146 - radius; radius: 110; color: Tokens.ypHeat; period: 3000
               strength: F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3 }
        Glow { reveal: gpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu; x: sc.cardR[0] + sc.cardW / 2 - radius; y: 292 - radius; radius: 140; color: Tokens.ypHot; period: 4200
               strength: F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25 }
        Turning { visible: sc.psuRps > 0; opacity: psuP.opacity; x: 364 - fr; y: 513 - fr - 14 * sc.rig.rise; r: 50; rps: sc.psuRps }
        Piece {
            id: fansP; order: 2; part: "fans"; ox: -26 * sc.apart; box: [30, 60, 512, 280]
            Repeater {
                model: sc.mountN
                Turning { visible: !!sc.mountCh[index] && sc.mountCh[index].confirmed; r: 34; frame: true; high: 10; rise: sc.rig.rise
                          x: sc.mounts[index][0] - fr; y: sc.mounts[index][1] - fr - 10 * sc.rig.rise; rps: sc.fanRps((sc.mountCh[index] || {}).rpm); hover: fansP.lift }
            }
        }
    }

    // ---- the warm air on its way out at the back (only with confirmed case fans that turn); it lies on the case and leans back with it
    Level {
        rig: sc.rig; n: 4; show: sc.restK
        Repeater {
            model: sc.airOut ? ["M500,106 L580,102", "M500,136 L580,140"] : []
            Airflow { d: modelData; reach: 46; count: 2; duration: 1.5; reveal: sc.flowReveal * sc.homeK }
        }
    }

    Item { id: underC }                                     // what the cooler leaves behind: paste, chip, socket

    // ================================================================ the processor's cooler: a general shape, Windows does not say which one it is
    Level {
        rig: sc.rig; n: sc.onCard ? 4 : 0; show: sc.onCard ? sc.restK : 1
        Item {                                              // the hoses of a water cooler; where its radiator hangs is not known
            visible: sc.water && opacity > 0; opacity: (sc.onCard ? 1 : 1 - L.cl(sc.rig.c.lift * 6)) * coolP.opacity
            Sketch { d: "M218,118 C214,70 240,60 250,42 M234,118 C232,80 262,66 276,42"; stroke: Tokens.ypUnder; sw: 10 }
            Sketch { d: "M218,118 C214,70 240,60 250,42 M234,118 C232,80 262,66 276,42"; stroke: sc.inner; sw: 8 }
            Rectangle { x: 168; y: 26; width: 240; height: 17; radius: 4; color: Tokens.tint(Tokens.ypCase, 0.9) }
            Sketch { d: D.rect(168, 26, 240, 17); stroke: Tokens.ypLineHi; sw: 1.2; dash: [6, 4] }
            Text { x: 168; y: 26; width: 240; height: 17; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: Tr.t("Radiator; its place is not known"); color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold }
        }
        Piece {
            id: coolP; order: 3; part: "pipes"; ox: 40 * sc.apart; oy: -46 * sc.apart; box: [sc.coolR[0] - 4, sc.coolR[1] - 4, sc.coolR[2] + 8, sc.coolR[3] + 8]
            hovered: sc.hoverPart === "pipes" || sc.hoverPart === "cpu"
            Still {
                box: [sc.coolR[0] - 6, sc.coolR[1] - 26, sc.coolR[2] + 12, sc.coolR[3] + 40]; still: sc.still
                Flat { z0: 1; visible: sc.rig.t > 0 || sc.water
                       Sketch { d: "M176,96 L276,196 M276,96 L176,196"; stroke: Tokens.ypCuEdge; sw: 8 }
                       Sketch { d: "M176,96 L276,196 M276,96 L176,196"; stroke: Tokens.ypPlateL; sw: 5.6 } }
                Slab { visible: sc.rig.t > 0; rig: sc.rig; box: [191, 111, 70, 70]; z0: 1; high: 4; r: 5; fill: Tokens.ypCopperB; line: Tokens.ypCuEdge }
                Item {                                      // air: fins on copper pipes
                    visible: !sc.water
                    Slab { rig: sc.rig; box: sc.coolR; z0: 8; high: 22; r: 6; side: Tokens.light ? Tokens.ypDie : Tokens.ypAluB; line: Tokens.ypEdge
                           shade: Gradient { GradientStop { position: 0; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } }
                           Sketch { fill: Tokens.tint(Tokens.ypFinL, 0.8); d: D.fins(173, 92, 106, 108, 3, 1.3, true) }
                           Sketch { fill: Tokens.ypCopperB; stroke: Tokens.ypCuEdge; d: { var s = ""; [-44, -15, 15, 44].forEach(function (o) { s += D.circle(226 + o, 96, 4) + D.circle(226 + o, 196, 4) }); return s } }
                           Sketch { fill: Tokens.ypCopperA; d: { var s = ""; [-44, -15, 15, 44].forEach(function (o) { s += D.circle(225.4 + o, 95.2, 2.1) + D.circle(225.4 + o, 195.2, 2.1) }); return s } } }
                    Repeater { model: sc.rig.rise > 0.02 ? 4 : 0        // the fins seen from the front, on the edge
                               Rectangle { x: 176; width: 100; height: 0.8; y: 202 - (8 + 22 * (index + 1) / 5) * sc.rig.rise; color: Tokens.tint(Tokens.ypFinL, 0.55) } }
                }
                Slab { visible: sc.water; rig: sc.rig; box: [185, 105, 82, 82]; z0: 5; high: 16; r: 41; fill: sc.face; line: Tokens.ypEdge; lw: 1.2
                       Rectangle { x: 189.6; y: 109.6; width: 72.8; height: 72.8; radius: 36.4; color: "transparent"; border.width: 2.4; border.color: Tokens.accentA(0.85) }
                       Rectangle { x: 196; y: 116; width: 60; height: 60; radius: 30; color: sc.discC } }
                Repeater {                                  // its four screws come out first
                    model: sc.rig.t > 0 || sc.water ? sc.bolts : []
                    Item {
                        Rectangle { x: modelData[0] - 1.4; y: modelData[1] - (3 + sc.loose) * sc.rig.rise; width: 2.8; height: (3 + sc.loose) * sc.rig.rise; color: Tokens.ypEdge }
                        Slab { rig: sc.rig; box: [modelData[0] - 4, modelData[1] - 4, 8, 8]; z0: 1 + sc.loose; r: 4; fill: sc.face; line: Tokens.ypEdge
                               Rectangle { x: modelData[0] - 1.5; y: modelData[1] - 1.5; width: 3; height: 3; radius: 1.5; color: Tokens.ypEdge } }
                    }
                }
            }
        }
        Beside {
            of: coolP
            Turning { visible: !sc.water; r: 47; x: 226 - fr; y: 146 - fr - 30 * sc.rig.rise; hover: coolP.lift
                      rps: !sc.cpuCh || !sc.cpuCh.confirmed ? 0.55 : sc.fanRps(sc.cpuCh.rpm) }
            Turning { visible: sc.water; r: 26; x: 226 - fr; y: 146 - fr - 21 * sc.rig.rise; rps: 0.8 }
        }
    }

    Item { id: underG }                                     // the layers of the graphics card

    // ================================================================ the graphics card in its slot: its cover with the fans
    Level {
        id: cardL
        readonly property real whole: sc.onCard && inside.item ? 15 : 0          // lifted, its other layers are drawn on their own
        rig: sc.rig; n: sc.onCard ? 0 : 4; show: sc.onCard ? 1 : sc.restK; visible: sc.hasGpu && opacity > 0.004
        Piece {
            id: gpuP; order: 6; part: "gpu"; ox: -60 * sc.apart; oy: 34 * sc.apart; box: [sc.cardR[0] - 2, 246, sc.cardW + 13, 92]
            Still {
                box: [sc.cardR[0] - 4, 238, sc.cardW + 18, 104]; still: sc.still
                Slab { rig: sc.rig; opacity: sc.onCard ? 1 - L.cl(sc.rig.c.z * 6) : 1; visible: opacity > 0; box: [440, 248, 9, 88]; high: 18; r: 2; fill: Tokens.ypPartHi; line: Tokens.ypEdge }      // the bracket at the back
                Slab { rig: sc.rig; box: sc.cardR; z0: cardL.whole; high: 23 - cardL.whole; r: 10; line: Tokens.ypLineHi; lw: 1.3
                       shade: Gradient { GradientStop { position: 0; color: Tokens.ypShroudTop } GradientStop { position: 0.5; color: Tokens.light ? Tokens.ypBody : "#1D222A" } GradientStop { position: 1; color: Tokens.light ? Tokens.ypPartHi : Tokens.ypShroudBot } }
                       Rectangle { x: sc.cardR[0] + 12; y: 258.2; width: sc.cardW - 24; height: 1.6; radius: 0.8; color: Tokens.tint(Tokens.gpu, 0.9) }
                       Sketch { stroke: Tokens.ypEdge; sw: 1.4; d: { var s = "", f = sc.gpuFanR; for (var i = 0; i < f.length - 1; ++i) { var x = (f[i][0] + f[i + 1][0]) / 2
                                    s += "M" + (x - 5) + ",322 L" + (x + 5) + ",310 M" + (x - 5) + ",274 L" + (x + 5) + ",264 " } return s } } }
            }
        }
        Beside {
            of: gpuP
            Repeater { model: sc.gpuFanR
                       Turning { r: modelData[2]; x: modelData[0] - fr; y: modelData[1] - fr - 23 * sc.rig.rise; rps: sc.gpuFanRps * (1 + index * 0.05); hover: gpuP.lift } }
        }
    }
    Level {                                                 // its power cable
        rig: sc.rig; n: 4; show: sc.restK * (sc.onCard ? 1 - L.cl(sc.rig.c.lift * 5) : 1) * gpuP.opacity; visible: sc.hasGpu && opacity > 0.004
        Flat { z0: 16
            readonly property string d: { var x = sc.cardR[0] + sc.cardW * 0.78 + 16; return "M" + x + ",326 C" + x + ",370 486,352 486,410 L486,456" }
            Sketch { d: parent.d; stroke: Tokens.light ? "#8E9BAD" : "#05070A"; sw: 7 }
            Sketch { d: parent.d; stroke: Tokens.light ? "#B7C1CE" : "#1D232B"; sw: 4.6 } }
    }

    Item { id: over }
    Loader {
        id: inside
        asynchronous: true
        readonly property bool wanted: sc.lifted || !sc.rig.resting
        onWantedChanged: if (wanted) setSource("details/DesktopLift.qml", {scene: sc, underC: underC, underG: underG, over: over}); else source = ""
    }

    // ---- how sure this drawing is (never shown as a measurement)
    Text {
        objectName: "layoutNote"
        horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
        x: sc.caseR[0]; y: sc.caseR[1] + sc.caseR[3] + 6; width: sc.caseR[2]; opacity: sc.tagK
        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 12
        text: Tr.t("A usual desktop case with only your own parts. Their exact places are not known") + ". "
              + (sc.caseConf.length ? Tr.t("Case fans: the ones that turn, in their usual places")
                 : sc.caseOpen.length ? Tr.t("Case fans: found, but none has turned yet")
                 : Tr.t("Case fans: the motherboard says nothing about them"))
    }

    // ---------------------------------------------------------------- the readings beside it, in the order of their parts (no line crosses another)
    readonly property bool tight: !!parent && !!parent.b && parent.b[2] === boundsTight[2]
    readonly property var there: [true, true, slots > 0 || !!lv.ram, nvmes.length > 0, hasGpu, nvmes.length > 1, ssds.length > 0, hdds.length > 0, true]
    readonly property var ys: { var n = there.filter(Boolean).length, h = Math.min(74, 520 / Math.max(1, n - 1)), i = 0; return there.map(function (on) { return 44 + h * (on ? i++ : i) }) }
    function pick(l) { sc.picked(l.key, l.px, l.py) }
    component Reading: LeaderLabel {
        lx: 606; ex: 588; reveal: sc.tagK; can: key !== ""; onActivated: sc.pick(this); onPointed: function (on) { sc.point(key, on) }
        hover: key !== "" && sc.hoverPart === key ? 1 : 0
        Behavior on hover { NumberAnimation { duration: Motion.ms(300); easing.type: Easing.OutCubic } }
    }
    component DriveReading: Reading {
        property var dd: ({})
        readonly property var dl: sc.driveLive(dd)
        tone: Tokens.ypWarm; key: dd.kind ? F.drivePart(dd) : ""
        name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
        value: F.deg(dl.temp); valueColor: Tokens.ypTemp(dl.temp, "drive")
        sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)
    }
    Reading { id: caseTag; key: "fans"; tone: Tokens.ypIn; px: 532; py: 96; ly: sc.ys[0]; name: "Case fans"
              value: sc.caseFans.length ? F.rpm(F.avg(sc.caseFans)) : F.DASH
              sub: sc.caseConf.length ? Tr.line(sc.caseConf.length + Tr.t(sc.caseConf.length === 1 ? " fan" : " fans") + (sc.extraFans ? " (+" + sc.extraFans + ")" : ""))
                   : sc.caseOpen.length ? Tr.t("has not turned yet") : Tr.t("not reported") }
    Reading { key: "cpu"; tone: Tokens.cpu; px: sc.water ? 262 : 278; py: 126; ly: sc.ys[1]; name: "CPU"; valueColor: Tokens.ypTemp(sc.cpuL.temp)
              value: F.deg(sc.cpuL.temp); sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""]) }
    Reading { key: "ram"; visible: sc.there[2]; tone: Tokens.ram; px: sc.ramX + 20 * (sc.slots === 2 ? 2 : 3) + 9; py: 186; ly: sc.ys[2]; name: "Memory"; can: sc.slots > 0
              value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
              sub: sc.sticks.length ? F.sticks(sc.sticks) : Tr.t("RAM slots not known") }
    DriveReading { visible: sc.nvmes.length > 0; dd: sc.nvmes[0] || ({}); px: 266; py: 226; ly: sc.ys[3] }
    Reading { key: "gpu"; visible: sc.hasGpu; tone: Tokens.gpu; px: 435; py: 321; ly: sc.ys[4]; name: "GPU"; valueColor: Tokens.ypTemp(sc.gpuL.temp, "gpu")
              readonly property bool hotToo: !Tr.rtl && F.known(sc.gpuL.hot)
              value: F.deg(sc.gpuL.temp); sub: F.join([hotToo ? "" : F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : "", hotToo ? Tr.t("hot spot") + " " + Math.round(sc.gpuL.hot) + "°" : ""]) }
    DriveReading {                                          // the second M.2 drive, below the graphics card
        visible: sc.nvmes.length > 1; dd: sc.nvmes[1] || ({}); px: 266; py: 366; ly: sc.ys[5]
        sub: (F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)) + (sc.nvmes.length > 2 ? "  (+" + (sc.nvmes.length - 2) + ")" : "") }
    DriveReading { visible: sc.ssds.length > 0; dd: sc.ssds[0] || ({}); px: 228; py: 438; ly: sc.ys[6] }
    DriveReading { visible: sc.hdds.length > 0; dd: sc.hdds[0] || ({}); px: 228; py: 502; ly: sc.ys[7] }
    Reading { key: "psu"; tone: Tokens.ypWarm; px: 532; py: 556; ly: sc.ys[8]; name: "Power supply"
              value: sc.psuL && F.known(sc.psuL.out_w) ? sc.psuL.out_w + " W" : sc.psuS && sc.psuS.watts ? sc.psuS.watts + " W" : F.DASH
              sub: sc.psuName !== "" ? sc.psuName : Tr.t("Model cannot be found out") }

    // ---------------------------------------------------------------- where the pointer opens a part
    // (small parts on top of big ones: listed last)
    Repeater {
        model: [["board", sc.boardB[0], sc.boardB[1], sc.boardB[2], sc.boardB[3], true],
                // each fan / mount: exactly its visible size
                ["fans", 74 - 38, 104 - 38, 76, 76, sc.mountN > 0], ["fans", 74 - 38, 200 - 38, 76, 76, sc.mountN > 1],
                ["fans", 74 - 38, 296 - 38, 76, 76, sc.mountN > 2], ["fans", 500 - 38, 122 - 38, 76, 76, sc.mountN > 3],
                [sc.m2Parts[1] || "nvme", sc.m2B[0] - 4, sc.m2B[1] - 6, sc.m2B[2] + 8, sc.m2B[3] + 12, sc.nvmes.length > 1],     // the second M.2 drive
                ["psu", sc.psuR[0], sc.psuR[1], sc.psuR[2], sc.psuR[3], true],
                [sc.flatPart, sc.ssdR[0], sc.ssdR[1], sc.ssdR[2], sc.ssdR[3], sc.ssds.length > 0], ["hdd", sc.hddR[0], sc.hddR[1], sc.hddR[2], sc.hddR[3], sc.hdds.length > 0],
                ["gpu", sc.cardR[0], 252, sc.cardW + 9, 82, sc.hasGpu],
                ["pipes", sc.coolR[0], sc.coolR[1], sc.coolR[2], sc.coolR[3], true],
                ["ram", sc.ramX - 6, 70, 84, 150, sc.slots > 0],
                [sc.m2Parts[0] || "nvme", sc.m2A[0] - 4, sc.m2A[1] - 8, sc.m2A[2] + 8, sc.m2A[3] + 14, sc.nvmes.length > 0]]
        MouseArea {
            visible: modelData[5]
            x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]
            hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onContainsMouseChanged: sc.point(modelData[0], containsMouse)
            onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked(modelData[0], q.x, q.y) }
        }
    }
}
