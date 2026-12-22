import QtQuick
import Lmonitor
import "../components"
import "parts"
import "draw.js" as D
import "fmt.js" as F

// The desktop PC, side panel off (1.28.0 redesign). Built around the motherboard: it sits in the
// middle of the case and carries the processor, the memory slots, the M.2 drives and the graphics
// card in its PCIe slot; the front (left) takes air in, the back (right) has the I/O and lets it
// out; the bottom chamber holds the power supply and the drive cage. Each part shows its own one
// or two live values right on it (no label column, no long leader lines); a click opens it with
// all its details in the side panel. Only detected parts are drawn: case fans as many as the
// motherboard reports (their places are the usual ones, and the drawing says so), otherwise empty
// fan mounts marked "not reported"; the power supply shows what the PC can tell about it, or that
// it cannot. Scene: 820 x 640.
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
    readonly property var caseR: [40, 18, 640, 604]
    readonly property var bounds: [34, 12, 652, 616]
    readonly property var boundsTight: bounds
    // the launch intro lands its case exactly on this one (YourPcPage.schematicRect)
    readonly property var caseRect: caseR
    readonly property var boxes: ({cpu: [cpuB[0] - 20, cpuB[1] - 20, cpuB[2] + 40, cpuB[3] + 40],
                                   ram: [ramX - 14, 84, ramW + 28, 210],
                                   gpu: [gpuX0 - 10, 288, gpuW + 20, 104],
                                   nvme: [m2B[0] - 16, m2B[1] - 30, m2B[2] + 32, 74], m2sata: [m2B[0] - 16, m2B[1] - 30, m2B[2] + 32, 74], drive: [60, 470, 230, 60],
                                   psu: [372, 466, 286, 138], ssd: [60, 470, 230, 60], hdd: [60, 530, 230, 70],
                                   fans: [44, 60, 120, 400], board: [boardB[0] - 6, boardB[1] - 6, boardB[2] + 12, boardB[3] + 12]})

    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property var sys: hw.system || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var spec: gpuD.spec || ({length: 300, slots: 2, fans: 2})
    // the motherboard and what sits on it (scene coordinates)
    readonly property var boardB: [176, 54, 380, 392]
    readonly property var cpuB: [292, 116, 104, 104]
    readonly property real ramX: 420
    readonly property real ramW: 4 * 12 + 3 * 7
    readonly property var m2B: [252, 248, 136, 18]
    // the graphics card hangs from its slot; longer cards reach further toward the front
    readonly property real gpuW: Math.max(250, Math.min(404, (spec.length || 300) / 300 * 360))
    readonly property real gpuX0: 532 - gpuW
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
    readonly property var mounts: [[102, 150], [102, 268], [102, 386], [600, 150]]
    // what each mount shows: a confirmed fan, then a channel without a speed (dashed), else nothing
    readonly property var mountCh: caseConf.concat(caseOpen).slice(0, mounts.length)
    readonly property int extraFans: Math.max(0, caseConf.length + caseOpen.length - mounts.length)
    function fanRps(v) { return v === undefined || v === null ? 0.55 : v <= 0 ? 0 : Math.max(0.5, Math.min(2, v / 1200)) }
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

    function introAll() {
        var k = [caseP, board, frontFans, cpuP, ramP, nvmeP, gpuP, psuP, ssdP, hddP]
        for (var i = 0; i < k.length; ++i) k[i].intro(0)
    }
    property real labelReveal: 1
    property real focusK: openPart !== "" ? 1 : 0
    Behavior on focusK { NumberAnimation { duration: 450; easing.type: Easing.InOutQuad } }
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
    readonly property real tagK: labelReveal * (1 - 0.85 * focusK)
    // 0..1: the parts moved apart (only the launch intro sets it: its exploded view)
    property real apart: 0

    // ---- text size (1.28.2): the whole drawing is scaled to fit the stage, so a fixed size here
    // was ~7 px on screen in a small window and ~22 px in a big one. The labels are sized against
    // the overview scale (the Loader's fit, not the zoom of an open part), so they stay about the
    // same size on screen at any window size; every part uses the same three sizes.
    readonly property real fit: parent && parent.fit ? parent.fit : 1
    readonly property real ts: Math.max(0.8, Math.min(1.3, 1 / fit))
    readonly property real fsCaps: 9.5 * ts
    readonly property real fsValue: 15 * ts
    readonly property real fsSub: 9.5 * ts
    // letter spacing pulls Persian letters apart: Latin capitals only
    readonly property real capsSpacing: Tr.lang === "fa" ? 0 : 0.8

    // a part's name (small capitals) and its value, written on the part itself
    component Tag: Column {
        property string name: ""
        property string value: ""
        property string sub: ""
        property color valueColor: Tokens.ypText
        property int align: Text.AlignLeft
        spacing: 1
        opacity: sc.tagK
        Text { width: parent.width; horizontalAlignment: parent.align; text: Tr.t(parent.name); color: Tokens.ypCaps; elide: Text.ElideRight
               font.family: Tokens.font; font.pixelSize: sc.fsCaps; font.weight: Font.Bold; font.letterSpacing: sc.capsSpacing }
        Text { width: parent.width; horizontalAlignment: parent.align; visible: text !== ""; text: parent.value; color: parent.valueColor
               font.family: Tokens.font; font.pixelSize: sc.fsValue; font.weight: Font.Bold; elide: Text.ElideRight
               font.features: { "tnum": 1 } }                  // digits of one width: values do not jump as they change
        Text { width: parent.width; horizontalAlignment: parent.align; visible: text !== ""; text: parent.sub; color: Tokens.ypDim
               font.family: Tokens.font; font.pixelSize: sc.fsSub; elide: Text.ElideRight }
    }

    // ---------------------------------------------------------------- the case
    Part {
        id: caseP; order: 0; box: [sc.caseR[0] - 2, sc.caseR[1] - 2, sc.caseR[2] + 4, sc.caseR[3] + 4]
        Rectangle { x: sc.caseR[0]; y: sc.caseR[1]; width: sc.caseR[2]; height: sc.caseR[3]; radius: 22
                    color: Tokens.ypCase; border.width: 1.6; border.color: Tokens.ypLine }
        // the top vent and the back's I/O cut-out with its expansion-slot covers
        Sketch { d: { var s = ""; for (var i = 0; i < 22; ++i) s += D.rect(220 + i * 18, sc.caseR[1] + 4, 10, 4); return s } fill: Tokens.ypHole }
        Rectangle { x: 648; y: 70; width: 16; height: 120; radius: 3; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: { var s = ""; for (var i = 0; i < 6; ++i) s += D.rect(651, 78 + i * 18, 10, 10); return s } fill: Tokens.ypHole }
        Sketch { d: { var s = ""; for (var i = 0; i < 6; ++i) s += D.rect(646, 290 + i * 16, 20, 6); return s } fill: Tokens.ypInner }
        // the front: where the intake fans sit
        Rectangle { x: 56; y: 64; width: 92; height: 386; radius: 12; color: "transparent"; border.width: 1; border.color: Tokens.ypInner }
        Text { x: 56; y: 70; width: 92; horizontalAlignment: Text.AlignHCenter; text: Tr.t("FRONT"); opacity: sc.tagK
               color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsCaps * 0.9; font.weight: Font.Bold; font.letterSpacing: sc.capsSpacing * 1.6 }
        Text { x: 628; y: 196; width: 56; horizontalAlignment: Text.AlignHCenter; text: Tr.t("BACK"); opacity: sc.tagK
               color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsCaps * 0.9; font.weight: Font.Bold; font.letterSpacing: sc.capsSpacing * 1.6 }
        // the bottom chamber (power supply + drives) under its cover
        Rectangle { x: 46; y: 462; width: 628; height: 154; radius: 14; color: Tokens.light ? "#E9EDF2" : "#0D1015"
                    border.width: 1; border.color: Tokens.ypInner }
    }

    // how sure this drawing is (never shown as a measurement), in the free strip under the board
    Text {
        x: 150; y: 448; width: 500; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; opacity: sc.tagK
        text: Tr.t("Typical tower: only detected parts are shown, their places are not measured")
        color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsSub * 0.92
    }

    // ---------------------------------------------------------------- the motherboard (the reference)
    Part {
        id: board; order: 1; part: "board"; box: [sc.boardB[0] - 2, sc.boardB[1] - 2, sc.boardB[2] + 4, sc.boardB[3] + 4]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: sc.boardB[0]; y: sc.boardB[1]; width: sc.boardB[2]; height: sc.boardB[3]; radius: 10
                    color: Tokens.ypBoard; border.width: 1.2; border.color: Tokens.ypLineHi }
        Sketch { d: D.traces(sc.boardB[0] + 4, sc.boardB[1] + 40, sc.boardB[2] - 8, sc.boardB[3] - 44, 30); stroke: Tokens.ypTrace }
        // power-delivery heatsinks around the socket, the chipset, the 24-pin
        Rectangle { x: 270; y: 86; width: 150; height: 18; radius: 4; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.fins(273, 89, 144, 12, 4, 1.3, true); fill: Tokens.ypChip }
        Rectangle { x: 262; y: 112; width: 18; height: 110; radius: 4; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.fins(265, 115, 12, 104, 4, 1.3, false); fill: Tokens.ypChip }
        Rectangle { x: 500; y: 92; width: 22; height: 70; radius: 3; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Rectangle { x: 470; y: 392; width: 46; height: 40; radius: 6; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.fins(473, 396, 40, 32, 4, 1.3, true); fill: Tokens.ypChip }
        // the expansion slot the graphics card sits in (empty: dashed)
        Rectangle { x: 210; y: 296; width: 300; height: 7; radius: 2; color: sc.hasGpu ? Tokens.ypChip : "transparent"
                    border.width: 1; border.color: Tokens.ypLine }
        Rectangle { x: 210; y: 376; width: 240; height: 6; radius: 2; color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
        // its name, top-left
        Column {
            x: sc.boardB[0] + 12; y: sc.boardB[1] + 8; spacing: 1; opacity: sc.tagK
            Text { text: Tr.t("MOTHERBOARD"); color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: sc.fsCaps; font.weight: Font.Bold; font.letterSpacing: sc.capsSpacing }
            Text { width: 230; elide: Text.ElideRight; text: sc.sys.board || Tr.t("Model not reported"); color: Tokens.ypSub
                   font.family: Tokens.font; font.pixelSize: sc.fsSub * 1.15; font.weight: Font.DemiBold }
        }
    }

    // heat over the processor and the graphics card (strength from their temperatures)
    Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); x: sc.cpuB[0] + 52 - radius; y: sc.cpuB[1] + 52 - radius; radius: 100; color: Tokens.ypHeat; period: 3000
           strength: F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3 }
    Glow { reveal: gpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu; x: sc.gpuX0 + sc.gpuW / 2 - radius; y: 340 - radius; radius: 140; color: Tokens.ypHot; period: 4200
           strength: F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25 }

    // ---------------------------------------------------------------- processor (+ its cooler's fan when reported)
    Part {
        id: cpuP; order: 3; part: "cpu"; ox: 40 * sc.apart; oy: -46 * sc.apart; box: [sc.cpuB[0] - 2, sc.cpuB[1] - 2, sc.cpuB[2] + 4, sc.cpuB[3] + 4]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: sc.cpuB[0]; y: sc.cpuB[1]; width: sc.cpuB[2]; height: sc.cpuB[3]; radius: 12
                    color: Tokens.ypPart; border.width: 1.4; border.color: Tokens.ypLineHi }
        Rectangle { x: sc.cpuB[0] + 18; y: sc.cpuB[1] + 10; width: 68; height: 34; radius: 6; border.width: 1       // the heat spreader (room for the values under it)
                    border.color: Tokens.light ? "#9CA6B3" : "#4A5260"
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.light ? "#D6DCE3" : "#353C47" }
                                         GradientStop { position: 1; color: Tokens.light ? "#C2CAD4" : "#262B33" } } }
        Text { x: sc.cpuB[0] + 18; y: sc.cpuB[1] + 14; width: 68; horizontalAlignment: Text.AlignHCenter; text: sc.cpuD.brand || "CPU"
               color: Tokens.light ? "#3A4350" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 8; font.weight: Font.ExtraBold; font.letterSpacing: 1 }
        Text { x: sc.cpuB[0] + 18; y: sc.cpuB[1] + 27; width: 68; horizontalAlignment: Text.AlignHCenter; text: (sc.cpuD.model || "").toUpperCase(); elide: Text.ElideRight
               color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 7; font.letterSpacing: 0.6 }
        Tag { x: sc.cpuB[0] + 6; y: sc.cpuB[1] + sc.cpuB[3] - height - 4; width: sc.cpuB[2] - 12; align: Text.AlignHCenter
              name: "CPU"; value: F.temp(sc.cpuL.temp); valueColor: Tokens.ypTemp(sc.cpuL.temp)
              sub: F.join([F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : "", sc.cpuCh && sc.cpuCh.confirmed ? F.rpm(sc.cpuCh.rpm) : ""]) }
    }

    // ---------------------------------------------------------------- memory slots (filled = a detected stick)
    Part {
        id: ramP; order: 4; part: "ram"; ox: 70 * sc.apart; oy: -20 * sc.apart; box: [sc.ramX - 4, 88, sc.ramW + 8, 200]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Repeater {
            model: sc.slots
            Item {
                readonly property bool on: sc.filled.indexOf(index) >= 0
                readonly property real xx: sc.ramX + (sc.slots === 2 ? [19, 38][index] : index * 19)
                Rectangle { x: parent.xx; y: 92; width: 12; height: 160; radius: 2
                            color: parent.on ? Tokens.ypPartHi : Tokens.ypSlot; border.width: 1
                            border.color: parent.on ? Tokens.ypLineHi : (Tokens.light ? "#D2D8E0" : "#20262F") }
                Rectangle { visible: parent.on; x: parent.xx + 2; y: 96; width: 8; height: 16; radius: 2; color: Tokens.accentA(0.85) }
                Sketch { visible: parent.on; fill: Tokens.light ? "#C7CED8" : "#1A1F28"
                         d: { var s = ""; for (var k = 0; k < 5; ++k) s += D.rect(parent.xx + 3, 120 + k * 25, 6, 16); return s } }
            }
        }
        Tag { x: sc.ramX - 30; y: 283 - height; width: sc.ramW + 60; align: Text.AlignHCenter
              name: "RAM"; value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
              sub: F.sticks(sc.sticks) }
    }

    // ---------------------------------------------------------------- M.2 drives on the board
    Part {
        id: nvmeP; order: 5; part: sc.m2Parts[0] || "nvme"; ox: -30 * sc.apart; oy: -10 * sc.apart; box: [sc.m2B[0] - 4, sc.m2B[1] - 24, sc.m2B[2] + 8, 50]; visible: sc.nvmes.length > 0
        hovered: sc.m2Parts.indexOf(sc.hoverPart) >= 0; dimmed: sc.openPart !== ""; selected: sc.m2Parts.indexOf(sc.openPart) >= 0
        Repeater {
            model: Math.min(2, sc.nvmes.length)
            Item {
                readonly property real yy: index === 0 ? sc.m2B[1] : 406
                readonly property real xx: index === 0 ? sc.m2B[0] : 214
                Rectangle { x: parent.xx; y: parent.yy; width: sc.m2B[2]; height: sc.m2B[3]; radius: 3; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypLineHi }
                Sketch { d: D.fins(parent.xx + 4, parent.yy + 3, sc.m2B[2] - 20, 12, 4, 1.3, true); fill: Tokens.ypChip }
                Rectangle { id: led; x: parent.xx + sc.m2B[2] - 10; y: parent.yy + 7; width: 4; height: 4; radius: 2; color: Tokens.ypIn
                            readonly property var dl: sc.driveLive(sc.nvmes[index])
                            readonly property bool busy: (dl.read || 0) + (dl.write || 0) > 0.5
                            opacity: led.busy && Motion.wave(0.5) < 0 ? 0.15 : 1 }
            }
        }
        Tag {
            readonly property var dd: sc.nvmes.length ? sc.nvmes[0] : ({})
            readonly property var dl: sc.driveLive(dd)
            x: sc.m2B[0]; y: sc.m2B[1] - height - 3; width: sc.m2B[2]
            name: F.driveLabel(dd.kind) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
            value: F.known(dl.temp) ? F.temp(dl.temp) : F.DASH
            sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)
        }
        Text {                         // 1.29.0: the second M.2 drive (below the graphics card) says which it is
            visible: sc.nvmes.length > 1; opacity: sc.tagK
            x: 214 + sc.m2B[2] + 8; y: 406 + sc.m2B[3] / 2 - height / 2
            readonly property var dd: sc.nvmes.length > 1 ? sc.nvmes[1] : ({})
            readonly property var dl: sc.driveLive(dd)
            text: F.driveLabel(dd.kind) + (dd.letters && dd.letters.length ? " " + dd.letters[0] : "")
                  + (F.known(dl.temp) ? "  " + F.temp(dl.temp) : "") + (sc.nvmes.length > 2 ? "  (+" + (sc.nvmes.length - 2) + ")" : "")
            color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: sc.fsSub; font.weight: Font.Bold
        }
    }

    // ---------------------------------------------------------------- the graphics card in its slot
    Sketch { visible: sc.hasGpu; d: "M" + (sc.gpuX0 + sc.gpuW * 0.62 + 12) + ",300 C" + (sc.gpuX0 + sc.gpuW * 0.62 + 12) + ",270 600,280 610,320 L612,470"
             stroke: Tokens.light ? "#CBD1D9" : "#1D232B"; sw: 6; opacity: 0.9 }
    Part {
        id: gpuP; order: 6; part: "gpu"; ox: -60 * sc.apart; oy: 34 * sc.apart; box: [sc.gpuX0 - 2, 290, sc.gpuW + 22, 92]; visible: sc.hasGpu
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: sc.gpuX0; y: 304; width: sc.gpuW; height: 74; radius: 10; border.width: 1.3; border.color: Tokens.ypLineHi
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.ypShroudTop }
                                         GradientStop { position: 0.5; color: Tokens.light ? "#DCE1E7" : "#1D222A" }
                                         GradientStop { position: 1; color: Tokens.ypShroudBot } } }
        Rectangle { x: sc.gpuX0 + 8; y: 310; width: sc.gpuW - 16; height: 1; color: Tokens.ypLineHi }
        Repeater {
            model: sc.gpuFans
            Fan { readonly property real span: (sc.gpuW - 120) / sc.gpuFans
                  x: sc.gpuX0 + 14 + span * (index + 0.5) - fr; y: 342 - fr
                  r: Math.min(28, span * 0.42); blades: 11; bladeColor: Tokens.light ? "#AEB7C3" : "#3E4756"
                  rps: sc.gpuFanRps * (1 + index * 0.06); hover: gpuP.lift }
        }
        Rectangle { x: sc.gpuX0 + sc.gpuW; y: 296; width: 12; height: 88; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }  // bracket at the back
        Tag { x: sc.gpuX0 + sc.gpuW - 104; y: 316; width: 96; align: Text.AlignRight
              name: "GPU"; value: F.temp(sc.gpuL.temp); valueColor: Tokens.ypTemp(sc.gpuL.temp, "gpu")
              sub: F.join([F.known(sc.gpuL.hot) ? Tr.t("hot spot") + " " + F.temp(sc.gpuL.hot) : "",
                           F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : ""]) }
    }

    // ---------------------------------------------------------------- fans: the front intakes and the back exhaust
    Part {
        id: frontFans; order: 2; part: "fans"; ox: -26 * sc.apart; box: [60, 110, 580, 310]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Repeater {
            model: sc.mountCh.length
            Item {
                readonly property var ch: sc.mountCh[index]
                readonly property var m: sc.mounts[index]
                // a channel that never showed a speed: a dashed mount with a question mark (not a fan)
                Rectangle { visible: !parent.ch.confirmed; x: parent.m[0] - 32; y: parent.m[1] - 32; width: 64; height: 64; radius: 32
                            color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
                Text { visible: !parent.ch.confirmed; x: parent.m[0] - 32; y: parent.m[1] - 9; width: 64; horizontalAlignment: Text.AlignHCenter
                       text: "?"; color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsValue; font.weight: Font.Bold }
                Fan { visible: parent.ch.confirmed; x: parent.m[0] - fr; y: parent.m[1] - fr; r: 32; blades: 9; frame: true
                      bladeColor: Tokens.light ? "#B0B9C4" : "#323A46"; rps: sc.fanRps(parent.ch.rpm); hover: frontFans.lift }
            }
        }
        Tag { id: caseTag; x: 54; y: 456 - height; width: 96; align: Text.AlignHCenter
              name: "Case fans"
              value: sc.caseFans.length ? F.rpm(F.avg(sc.caseFans)) : ""
              sub: sc.caseConf.length ? Tr.line(sc.caseConf.length + Tr.t(sc.caseConf.length === 1 ? " fan" : " fans")
                                                + (sc.extraFans ? " (+" + sc.extraFans + ")" : ""))
                   : sc.caseOpen.length ? Tr.t("no speed yet") : Tr.t("not reported") }
    }

    // ---------------------------------------------------------------- the power supply (a physical part)
    Part {
        id: psuP; order: 7; part: "psu"; ox: 34 * sc.apart; oy: 22 * sc.apart; box: [374, 474, 282, 132]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 376; y: 476; width: 278; height: 128; radius: 10; color: Tokens.light ? "#E1E6EC" : "#151A21"; border.width: 1.3; border.color: Tokens.ypLineHi }
        Rectangle { x: 388; y: 488; width: 104; height: 104; radius: 52; color: Tokens.ypHole; border.width: 1; border.color: Tokens.ypLine }
        Fan { x: 440 - fr; y: 540 - fr; r: 46; blades: 9; bladeColor: Tokens.light ? "#B4BCC7" : "#2A313C"
              rps: sc.psuL && F.known(sc.psuL.fan) ? sc.fanRps(sc.psuL.fan) : 0 }       // its fan turns only when the PSU reports it
        Rectangle { x: 640; y: 500; width: 8; height: 80; radius: 2; color: Tokens.ypChip }   // the power socket at the back
        Tag { x: 506; y: 494; width: 130
              name: "Power supply"
              value: sc.psuL && F.known(sc.psuL.out_w) ? sc.psuL.out_w + " W" : sc.psuS && sc.psuS.watts ? sc.psuS.watts + " W" : F.DASH
              valueColor: Tokens.ypText
              sub: sc.psuName !== "" ? sc.psuName : Tr.t("Model not detectable") }
    }

    // ---------------------------------------------------------------- the drive cage: 2.5" SSD, 3.5" hard drive
    Part {
        id: ssdP; order: 8; part: sc.flatPart; ox: -30 * sc.apart; oy: 18 * sc.apart; box: [62, 476, 226, 50]; visible: sc.ssds.length > 0
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 64; y: 478; width: 222; height: 44; radius: 6; border.width: 1; border.color: Tokens.ypLineHi
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Tokens.light ? "#D9DEE5" : "#2E343E" }
                        GradientStop { position: 1; color: Tokens.light ? "#CBD1D9" : "#22272F" } } }
        Tag {
            readonly property var dd: sc.ssds.length ? sc.ssds[0] : ({})
            readonly property var dl: sc.driveLive(dd)
            x: 76; y: 482; width: 200
            name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
            value: F.known(dl.temp) ? F.temp(dl.temp) : F.DASH
            sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free") + " · " + F.size(dd.size_gb)) : F.size(dd.size_gb)
        }
    }
    Part {
        id: hddP; order: 9; part: "hdd"; ox: -30 * sc.apart; oy: 30 * sc.apart; box: [62, 534, 226, 66]; visible: sc.hdds.length > 0
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 64; y: 536; width: 222; height: 62; radius: 6; color: Tokens.light ? "#D3D9E0" : "#262C35"; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: 230; y: 545; width: 44; height: 44; radius: 22; color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
        Rectangle { x: 248; y: 563; width: 8; height: 8; radius: 4; color: Tokens.ypChip }
        Tag {
            readonly property var dd: sc.hdds.length ? sc.hdds[0] : ({})
            readonly property var dl: sc.driveLive(dd)
            x: 76; y: 544; width: 150
            name: Tr.t("Hard drive") + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
            value: F.known(dl.temp) ? F.temp(dl.temp) : F.DASH
            sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free") + " · " + F.size(dd.size_gb)) : F.size(dd.size_gb)
        }
    }
    Text { visible: sc.ssds.length + sc.hdds.length === 0; x: 64; y: 530; width: 222; horizontalAlignment: Text.AlignHCenter
           text: Tr.t("No SATA drives"); color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsSub; opacity: sc.tagK }

    // ---- air: in at the front, out at the back and the top (only with confirmed case fans)
    Repeater {
        model: [{d: "M110,150 C250,150 420,160 600,150", c: 0}, {d: "M110,268 C230,262 360,230 452,30", c: 0},
                {d: "M110,386 C250,380 300,340 360,30", c: 1}]
        Airflow { d: modelData.d; count: 4; duration: 3.6 + index * 0.3; speed: 1
                  visible: sc.caseFans.length > 0 && !Motion.reduced && (modelData.c === 0 || sc.hasGpu)
                  reveal: sc.flowReveal * (1 - 0.9 * sc.focusK)
                  cool: Tokens.ypIn; warm: Tokens.ypHot }
    }
    // the case fans are drawn where case fans usually sit: said once, under the case
    Text {
        x: sc.caseR[0]; y: sc.caseR[1] + sc.caseR[3] + 6; width: sc.caseR[2]; opacity: sc.tagK
        horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: sc.fsSub
        text: sc.caseConf.length ? Tr.t("Case fans: the ones the motherboard reports turning, in their usual places")
              : sc.caseOpen.length ? Tr.t("Case fans: fan channels found, but none has shown a speed yet")
              : Tr.t("Case fans: the motherboard reports no fan channels")
    }

    // ---------------------------------------------------------------- where the pointer opens a part
    // (small parts on top of big ones: listed last)
    Repeater {
        model: [["board", sc.boardB[0], sc.boardB[1], sc.boardB[2], sc.boardB[3], true],
                // each fan / mount: exactly its visible size (a framed fan is 72 x 72, a dashed mount 64 x 64)
                ["fans", 102 - 36, 150 - 36, 72, 72, sc.mountCh.length > 0], ["fans", 102 - 36, 268 - 36, 72, 72, sc.mountCh.length > 1],
                ["fans", 102 - 36, 386 - 36, 72, 72, sc.mountCh.length > 2], ["fans", 600 - 36, 150 - 36, 72, 72, sc.mountCh.length > 3],
                ["fans", caseTag.x, caseTag.y, caseTag.width, caseTag.height, true],   // the "Case fans" tag (also when none is reported)
                [sc.m2Parts[1] || "nvme", 214 - 4, 400, sc.m2B[2] + 8 + 90, 30, sc.nvmes.length > 1],     // the second M.2 drive
                ["psu", 376, 476, 278, 128, true],
                [sc.flatPart, 64, 478, 222, 44, sc.ssds.length > 0], ["hdd", 64, 536, 222, 62, sc.hdds.length > 0],
                ["gpu", sc.gpuX0, 300, sc.gpuW + 12, 82, sc.hasGpu],
                ["cpu", sc.cpuB[0], sc.cpuB[1], sc.cpuB[2], sc.cpuB[3], true],
                ["ram", sc.ramX - 6, 88, sc.ramW + 12, 190, sc.slots > 0],
                [sc.m2Parts[0] || "nvme", sc.m2B[0] - 4, sc.m2B[1] - 26, sc.m2B[2] + 8, 48, sc.nvmes.length > 0]]
        MouseArea {
            visible: modelData[5]
            x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]
            hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onContainsMouseChanged: sc.point(modelData[0], containsMouse)
            onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked(modelData[0], q.x, q.y) }
        }
    }
}
