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
// motherboard reports (their places are the usual ones, and the drawing says so). The graphics card looks like the real one as far
// as its id tells (hardware_layout.gpu_look). A click on a part lifts it out (parts/Lift.qml, details/*Lift.qml); only the board
// and the case fans are just zoomed. Scene: 820 x 640.
Item {
    id: sc
    width: 820; height: 640
    property var hw: ({})
    property var live: null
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
    readonly property var m2A: [164, 222, 100, 16]
    readonly property var m2B: [164, 358, 100, 16]
    readonly property var psuR: [300, 452, 236, 122]
    readonly property var ssdR: [38, 466, 96, 67]            // a 2.5" and a 3.5" drive in their real sizes to each other
    readonly property var hddR: [146, 449, 142, 101]
    readonly property var mounts: [[74, 104], [74, 200], [74, 296], [500, 122]]        // three at the front, one at the back
    readonly property real ramX: 304
    // the card hangs from its slot at the back; a longer one reaches further to the front
    readonly property real cardW: Math.max(160, Math.min(304, (look.length || spec.length || 300) * 0.95))
    readonly property var cardR: [440 - cardW, 247, cardW, 94]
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

    // the parts that can be opened: only what is really in this PC
    function canOpen(part) {
        return part === "gpu" ? hasGpu : part === "ram" ? slots > 0 : ["cpu", "pipes", "board", "psu", "fans"].indexOf(part) >= 0
             || drives.some(function (d) { return F.drivePart(d) === part })
    }
    // these are not zoomed: they are lifted out of the drawing
    readonly property var liftFile: ({pipes: "DesktopLift", cpu: "DesktopLift", gpu: "DesktopLift", ram: "RamLift", nvme: "DriveLift", m2sata: "DriveLift", ssd: "DriveLift", hdd: "DriveLift", drive: "DriveLift", psu: "PsuLift"})
    function lifts(part) { return liftFile[part] !== undefined }
    // where a part lies that comes out in one movement, the drive that is meant, and whether its small drawing has made room for it
    function partR(p) { return p === "ram" ? [300, 72, 84, 146] : p === "psu" ? psuR : p === "hdd" ? hddR : p === "ssd" || p === "drive" ? ssdR : m2Parts[0] !== p && m2Parts[1] === p ? m2B : m2A }
    function liftDrive(p) { return p === "hdd" ? hdds[0] : p === "ssd" || p === "drive" ? ssds[0] : m2Parts[0] !== p && m2Parts[1] === p ? nvmes[1] : nvmes[0] }
    readonly property string gone: inside.item && !rig.resting && rig.c.z > 0.42 ? rig.part : ""
    readonly property var traceO: [136, 92]
    function slotX(i) { return ramX + 20 * (slots === 2 ? i + 1 : i) }
    readonly property bool lifted: lifts(openPart)
    readonly property bool aside: openPart !== "" && !lifted        // another part is open: the rest steps back
    readonly property bool onCard: rig.part === "gpu"
    readonly property bool onCool: rig.part === "pipes" || rig.part === "cpu"
    property alias rig: rig
    Lift { id: rig; brisk: !sc.onCard && !sc.onCool && part !== ""
           view: function (t) { return sc.onCard ? L.card(t, sc.cardR) : brisk ? L.part(t, "desktop", part, sc.partR(part)) : L.processor(t, sc.cpuR) } }
    property bool whole: false                                       // the page shows the drawing as it is, not zoomed
    readonly property bool still: whole && rig.t === rig.goal
    readonly property real restK: rig.brisk ? (rig.c.far === undefined ? 1 : rig.c.far) : 1 - L.io((rig.c.b - 0.05) / 0.45)   // what is not the lifted part goes, close up
    readonly property real loose: !onCool ? 0 : 9 * L.out((rig.t - 0.18) / 0.26) * rig.c.k * (1 - 0.35 * rig.c.z)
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
    readonly property var look: gpuD.look || ({style: "gaming", sure: "general", fans: spec.fans || 2, length: spec.length || 300})
    readonly property int gpuFans: Math.max(1, Math.min(3, look.fans || 2))
    readonly property color cardC: look.accent || Tokens.gpu        // its maker's colour; its numbers keep the chip's
    readonly property bool cabled: hasGpu && spec.connector !== "none"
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
    readonly property string psuName: F.psuName(psuL, psuS)

    readonly property var sinkT: F.heatsink(cpuL.temp, cpuL.power, null, null)
    // a pump that turns (or a sensor of the liquid): the processor is cooled with water. Otherwise a general air cooler
    readonly property bool water: coolerChs.some(function (c) { return c.confirmed && /pump|aio|liquid|water/i.test(c.name || "") })
    readonly property string coolerRpm: cpuCh && cpuCh.confirmed ? F.rpm(cpuCh.rpm) : F.DASH
    readonly property var gpuFanR: { var n = gpuFans, r = Math.min(42, (cardW - 16) / n * 0.475), y = cardR[1] + 47, a = []
                                     if (look.style === "blower") return [[cardR[0] + 47, y, 36]]
                                     if (n === 1) return [[cardR[0] + cardW / 2, y, 42]]
                                     for (var i = 0; i < n; ++i) a.push([cardR[0] + 8 + r + i * (cardW - 16 - 2 * r) / (n - 1), y, r]); return a }
    readonly property real psuRps: psuL && F.known(psuL.fan) ? fanRps(psuL.fan) : 0
    readonly property bool airOut: caseFans.length > 0 && F.avg(caseFans) > 0
    // the opening behind the back fan (1.44.0): that fan's speed, or all case fans together when none is known to sit there
    readonly property var wind: { var b = mountCh[3], rpm = b && b.confirmed ? b.rpm : F.avg(caseFans)
                                  return caseFans.length ? [{x: 562, y: 92, len: 60, dx: 1, dy: 0, reach: 25, k: Math.max(0, Math.min(1, (rpm || 0) / (lv.fan_full || 3000)))}] : [] }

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
    readonly property color wireC: Tokens.light ? "#8E9BAD" : "#05070A"
    readonly property color wireHi: Tokens.light ? "#C3CCD8" : "#2A313B"
    readonly property real ramPart: lv.ram && lv.ram.total ? lv.ram.used / lv.ram.total : 0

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

    Item { id: below }                                      // the piece of the case under an opened part

    // the warm air comes out from under the case, so it lies over no part and no name. It leans back with the case
    Level {
        rig: sc.rig; n: 4; show: sc.restK
        Wind { vents: sc.wind; color: heat([[sc.cpuL.temp, "cpu"], [sc.hasGpu ? sc.gpuL.temp : null, "gpu"]]); reveal: sc.flowReveal * sc.homeK }
    }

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
                id: ramP; order: 4; part: "ram"; ox: 70 * sc.apart; oy: -20 * sc.apart; box: [sc.ramX - 4, 68, 84, 154]
                Repeater {
                    model: sc.slots
                    Item {
                        id: slot
                        readonly property real xx: sc.slotX(index)
                        readonly property bool on: sc.filled.indexOf(index) >= 0
                        Flat {
                            z0: 2.4
                            Rectangle { x: slot.xx; y: 74; width: 12; height: 142; radius: 2; color: Tokens.ypSlot; border.width: 0.9; border.color: Tokens.light ? Tokens.ypEdge : Tokens.ypLineHi }
                            Sketch { visible: !slot.on; fill: Tokens.ypCopperB; d: D.row(slot.xx + 4.6, 80, 2.8, 2.2, 33, 4, true, 17) }
                            Sketch { fill: Tokens.light ? Tokens.ypPartHi : Tokens.ypLineHi; d: D.rect(slot.xx + 1.5, 70, 9, 6) + D.rect(slot.xx + 1.5, 214, 9, 6) }
                        }
                        RamEdge { rig: sc.rig; visible: slot.on && !(sc.rig.part === "ram" && !sc.rig.resting && inside.item); xx: slot.xx; part: sc.ramPart
                                  tone: sc.ramPart >= 0.93 ? Tokens.ypRed : sc.ramPart >= 0.85 ? Tokens.ypWarm : Tokens.ram }
                    }
                }
            }
            // ---- M.2 drives on the board: above and below the graphics card
            Part {
                id: nvmeP; order: 5; part: sc.m2Parts[0] || "nvme"; ox: -30 * sc.apart; oy: -10 * sc.apart; box: [156, 218, 114, 160]; visible: sc.nvmes.length > 0
                hovered: sc.m2Parts.indexOf(sc.hoverPart) >= 0; dimmed: sc.aside
                Repeater {
                    model: Math.min(2, sc.nvmes.length)
                    M2Stick { rig: sc.rig; box: index ? sc.m2B : sc.m2A; dl: sc.driveLive(sc.nvmes[index]); visible: !(sc.gone === sc.m2Parts[index] && (index === 0 || sc.m2Parts[0] !== sc.gone)) }
                }
            }
            // ---- the power supply; its fan is drawn turning only when it reports it
            Piece {
                id: psuP; order: 7; part: "psu"; ox: 34 * sc.apart; oy: 22 * sc.apart; box: [sc.psuR[0] - 2, sc.psuR[1] - 2, sc.psuR[2] + 4, sc.psuR[3] + 4]
                visible: !(sc.rig.part === "psu" && !sc.rig.resting && inside.item)
                PsuBox { rig: sc.rig; box: sc.psuR }
                PsuBox.Front { visible: sc.psuRps <= 0; box: sc.psuR; transform: Translate { y: -14 * sc.rig.rise } }
            }
            // ---- the drives in their cage; an empty place is dashed
            Sketch { visible: !sc.ssds.length; d: D.rect(sc.ssdR[0], sc.ssdR[1], sc.ssdR[2], sc.ssdR[3]); stroke: sc.thin; dash: [5, 4] }
            Sketch { visible: !sc.hdds.length; d: D.rect(sc.hddR[0], sc.hddR[1], sc.hddR[2], sc.hddR[3]); stroke: sc.thin; dash: [5, 4] }
            Piece {
                id: ssdP; order: 8; part: sc.flatPart; ox: -30 * sc.apart; oy: 18 * sc.apart; box: [sc.ssdR[0] - 2, sc.ssdR[1] - 2, sc.ssdR[2] + 6, sc.ssdR[3] + 4]; visible: sc.ssds.length > 0 && sc.gone !== part
                DriveBox { id: ssdB; rig: sc.rig; at: sc.ssdR; kind: sc.flatPart; label: sc.flatPart === "ssd" ? "SSD" : sc.ssds.length ? Tr.t(F.driveLabel(sc.ssds[0].kind)) : ""; sub: sc.flatPart === "ssd" ? "SATA" : "" }
                DriveLed { x: sc.ssdR[0] + 82; y: sc.ssdR[1] + 7 - 6 * ssdB.scale * sc.rig.rise; dl: sc.driveLive(sc.ssds[0]) }
            }
            Piece {
                id: hddP; order: 9; part: "hdd"; ox: -30 * sc.apart; oy: 30 * sc.apart; box: [sc.hddR[0] - 2, sc.hddR[1] - 2, sc.hddR[2] + 6, sc.hddR[3] + 4]; visible: sc.hdds.length > 0 && sc.gone !== part
                DriveBox { rig: sc.rig; at: sc.hddR; kind: "hdd" }
                DriveLed { x: sc.hddR[0] + 112; y: sc.hddR[1] + 68 - 14 * sc.rig.rise; dl: sc.driveLive(sc.hdds[0]) }
            }
            Flat {                                          // their thin cables go up behind the board
                z0: 3; opacity: Math.min(ssdP.enter, hddP.enter) * (sc.aside ? 0.12 : 1)
                readonly property string d: (sc.ssds.length ? "M135,496 C149,496 145,456 158,424 L158,398 " : "") + (sc.hdds.length ? "M289,489 C303,489 299,449 282,424 L282,398" : "")
                Sketch { d: parent.d; stroke: sc.wireC; sw: 4.6 }
                Sketch { d: parent.d; stroke: sc.wireHi; sw: 2.8 }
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
               strength: 0.6 * (F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3) }
        Glow { reveal: gpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu; x: sc.cardR[0] + sc.cardW / 2 - radius; y: 292 - radius; radius: 140; color: Tokens.ypHot; period: 4200
               strength: 0.5 * (F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25) }
        PsuBox.Front { visible: sc.psuRps > 0 && psuP.visible; opacity: psuP.opacity; box: sc.psuR; rps: sc.psuRps; transform: Translate { y: -14 * sc.rig.rise } }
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
            model: sc.airOut && !sc.wind.length ? ["M500,106 L580,102", "M500,136 L580,140"] : []
            Airflow { d: modelData; reach: 46; count: 2; duration: 1.5; reveal: sc.flowReveal * sc.homeK }
        }
    }

    Item { id: underC }                                     // what the cooler leaves behind: paste, chip, socket

    // ================================================================ the processor's cooler: a general shape, Windows does not say which one it is
    Level {
        rig: sc.rig; n: sc.onCool ? 0 : 4; show: sc.onCool ? 1 : sc.restK
        Item {                                              // the hoses of a water cooler; where its radiator hangs is not known
            visible: sc.water && opacity > 0; opacity: (sc.onCool ? 1 - L.cl(sc.rig.c.lift * 6) : 1) * coolP.opacity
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
                box: [sc.coolR[0] - 6, sc.coolR[1] - 32, sc.coolR[2] + 12, sc.coolR[3] + 46]; still: sc.still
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
        readonly property bool open: sc.onCard && !sc.rig.resting && !!inside.item          // lifted, its other layers are drawn on their own
        readonly property real z0: open ? 18 : 10
        rig: sc.rig; n: sc.onCard ? 0 : 4; show: sc.onCard ? 1 : sc.restK; visible: sc.hasGpu && opacity > 0.004
        Piece {
            id: gpuP; order: 6; part: "gpu"; ox: -60 * sc.apart; oy: 34 * sc.apart; box: [sc.cardR[0] - 2, 238, sc.cardW + 18, 112]
            Still {
                box: [sc.cardR[0] - 4, 216, sc.cardW + 22, 138]; still: sc.still
                Item {
                    visible: !cardL.open
                    CardCover.Ports { rig: sc.rig; card: sc.cardR }
                    Slab { rig: sc.rig; box: sc.cardR; high: 18; r: 8; fill: Tokens.ypUnder; side: Tokens.light ? Tokens.ypDie : Tokens.ypUnder }
                    CardCover.Edge { rig: sc.rig; card: sc.cardR; z0: 2.4 }
                }
                CardCover { rig: sc.rig; box: sc.cardR; fans: sc.gpuFanR; look: sc.look; accent: sc.cardC; name: F.cardName(sc.gpuD.name); z0: cardL.z0 }
                CardCover.Plug { visible: !cardL.open && sc.cabled; rig: sc.rig; card: sc.cardR; z0: 14 }
            }
        }
        Beside {
            of: gpuP
            Repeater { model: sc.gpuFanR
                       Turning { r: modelData[2]; x: modelData[0] - fr; y: modelData[1] - fr - (cardL.z0 + 9) * sc.rig.rise; rps: sc.gpuFanRps * (1 + index * 0.05); hover: gpuP.lift
                                 ring: sc.cardC; blades: sc.look.style === "gaming" ? 11 : sc.look.style === "blower" ? 17 : 9 } }
        }
    }
    Level {                                                 // the cables of the power supply: to the board, and to the card when it needs one
        rig: sc.rig; n: 4; show: sc.restK * (sc.onCard || sc.rig.part === "psu" ? 1 - L.cl(sc.rig.t * 2) : 1) * psuP.enter * (sc.aside ? 0.12 : 1); visible: opacity > 0.004
        Flat { id: wires; z0: 15
            readonly property string d: { var s = "", i, x = sc.cardR[0] + sc.cardW * 0.78 + 16
                for (i = 0; i < 5; ++i) s += "M" + (458 + i * 3.6) + ",455 C" + (458 + i * 3.6) + ",410 " + (462 + i * 3.6) + ",200 " + (458 + i * 2.5) + ",150 Q" + (456 + i * 2.5) + "," + (112 + i * 4) + " 433," + (106 + i * 5) + " "
                if (sc.cabled) for (i = -1; i < 2; ++i) s += "M" + (x + i * 4) + ",344 C" + (x + i * 4) + ",383 " + (446 + i * 4) + ",372 " + (446 + i * 4) + ",414 L" + (446 + i * 4) + ",455 "
                return s }
            Still {
                box: [Math.min(sc.cardR[0] + sc.cardW * 0.78, 420), 96, 480 - Math.min(sc.cardR[0] + sc.cardW * 0.78, 420), 364]; still: sc.still
                Sketch { d: wires.d; stroke: sc.wireC; sw: 3.8 }
                Sketch { d: wires.d; stroke: sc.wireHi; sw: 1.9 }
            } }
    }

    Item { id: front }                                      // an opened part
    Item { id: over }
    Loader {
        id: inside
        asynchronous: true
        readonly property bool wanted: sc.lifted || !sc.rig.resting
        onWantedChanged: { if (!wanted) { source = ""; return }
                           var f = sc.liftFile[sc.openPart]
                           setSource("details/" + f + ".qml", f === "DesktopLift" ? {scene: sc, underC: underC, underG: underG, over: over} : {scene: sc, under: below, front: front, over: over}) }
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
    Reading { key: "fans"; tone: Tokens.ypIn; px: 532; py: 96; ly: sc.ys[0]; name: "Case fans"
              value: sc.caseFans.length ? F.rpm(F.avg(sc.caseFans)) : F.DASH
              sub: sc.caseConf.length ? Tr.line(sc.caseConf.length + Tr.t(sc.caseConf.length === 1 ? " fan" : " fans") + (sc.extraFans ? " (+" + sc.extraFans + ")" : ""))
                   : sc.caseOpen.length ? Tr.t("has not turned yet") : Tr.t("not reported") }
    Reading { key: "cpu"; tone: Tokens.cpu; px: sc.water ? 262 : 278; py: 126; ly: sc.ys[1]; name: "CPU"; valueColor: Tokens.ypTemp(sc.cpuL.temp)
              value: F.deg(sc.cpuL.temp); sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""]) }
    Reading { key: "ram"; visible: sc.there[2]; tone: Tokens.ram; px: sc.ramX + 20 * (sc.slots === 2 ? 2 : 3) + 9; py: 186; ly: sc.ys[2]; name: "Memory"; can: sc.slots > 0
              value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
              sub: sc.sticks.length ? F.sticks(sc.sticks) : Tr.t("RAM slots not known") }
    DriveReading { visible: sc.nvmes.length > 0; dd: sc.nvmes[0] || ({}); px: 260; py: 230; ly: sc.ys[3] }
    Reading { key: "gpu"; visible: sc.hasGpu; tone: Tokens.gpu; px: 434; py: 331; ly: sc.ys[4]; name: "GPU"; valueColor: Tokens.ypTemp(sc.gpuL.temp, "gpu")
              readonly property bool hotToo: !Tr.rtl && F.known(sc.gpuL.hot)
              value: F.deg(sc.gpuL.temp); sub: F.join([hotToo ? "" : F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : "", hotToo ? Tr.t("hot spot") + " " + Math.round(sc.gpuL.hot) + "°" : ""]) }
    DriveReading {                                          // the second M.2 drive, below the graphics card
        visible: sc.nvmes.length > 1; dd: sc.nvmes[1] || ({}); px: 260; py: 366; ly: sc.ys[5]
        sub: (F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)) + (sc.nvmes.length > 2 ? "  (+" + (sc.nvmes.length - 2) + ")" : "") }
    DriveReading { visible: sc.ssds.length > 0; dd: sc.ssds[0] || ({}); px: 128; py: 470; ly: sc.ys[6] }
    DriveReading { visible: sc.hdds.length > 0; dd: sc.hdds[0] || ({}); px: 283; py: 546; ly: sc.ys[7] }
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
                ["gpu", sc.cardR[0], 243, sc.cardW + 14, 100, sc.hasGpu],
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
