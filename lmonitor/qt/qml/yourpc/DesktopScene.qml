import QtQuick
import Lmonitor
import "../components"
import "parts"
import "draw.js" as D
import "fmt.js" as F

// The tower with its side panel off (HANDOFF section 4): front fans, the board with the CPU
// socket and the memory slots, the M.2 drive, the graphics card (its length, slots and fan
// count from lmonitor/data/gpu_specs.json), the power supply and the 2.5" / 3.5" drives.
// Only detected parts are drawn; every label is a live reading. Scene: 820 x 640.
Item {
    id: sc
    width: 820; height: 640
    property var hw: ({})
    property var live: null
    property var cards: ({})
    property string hoverPart: ""
    property string openPart: ""
    signal picked(string part, real x, real y)
    signal hovered(string part)
    readonly property var bounds: [34, 14, 712, 572]
    readonly property var boundsTight: [34, 14, 692, 572]      // a smaller window: the labels' real width (no spare)
    readonly property var boxes: ({gpu: [gpuX0 - 8, 262, gpuW + 36, 124], cpu: [214, 108, 122, 114], ram: [326, 72, 84, 196],
                                   nvme: [170, 214, 152, 52], psu: [290, 420, 214, 150], ssd: [60, 430, 150, 52], hdd: [60, 474, 150, 56]})

    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var spec: gpuD.spec || ({length: 300, slots: 2, fans: 2})
    readonly property real gpuW: Math.max(230, Math.min(350, (spec.length || 300) / 300 * 336))
    readonly property real gpuX0: 440 - gpuW
    readonly property int gpuFans: Math.max(1, Math.min(3, spec.fans || 2))
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property int slots: hw.ram ? (Math.max(hw.ram.slots, sticks.length) >= 3 ? 4 : 2) : 4
    // which slots hold a stick (the board manual's order: A2 + B2 first)
    readonly property var filled: {
        var n = sticks.length
        if (slots === 2) return n >= 2 ? [0, 1] : n === 1 ? [0] : []
        return n >= 4 ? [0, 1, 2, 3] : n === 3 ? [0, 1, 3] : n === 2 ? [1, 3] : n === 1 ? [1] : []
    }
    readonly property var drives: (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    readonly property var nvmes: drives.filter(function (d) { return d.kind === "nvme" })
    readonly property var ssds: drives.filter(function (d) { return d.kind !== "nvme" && d.kind !== "hdd" })   // SATA SSDs, eMMC and drives of unknown type (labelled "Drive")
    readonly property var hdds: drives.filter(function (d) { return d.kind === "hdd" })
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }
    readonly property var fansL: lv.fans || []
    function fanRps(i, base) { var v = fansL.length ? fansL[i % fansL.length] : 0
                               return v ? Math.max(0.5, Math.min(2, v / 1200)) : base }
    readonly property real gpuFanRps: {
        var r = gpuL.fans && gpuL.fans.length ? gpuL.fans[0] : 0
        if (r) return Math.max(0.3, Math.min(2, r / 1500))
        if (F.known(gpuL.fan_pct)) return gpuL.fan_pct < 1 ? 0 : Math.max(0.3, gpuL.fan_pct / 50)   // 0% = fans stopped (quiet mode)
        return 0.55
    }

    function introAll() {
        var k = [caseP, board, frontFans, cpuP, ramP, nvmeP, gpuP, psuP, ssdP, hddP, rearFan]
        for (var i = 0; i < k.length; ++i) k[i].intro(0)
    }
    // after the parts (1.1 s) the labels come in, then the air starts to move (1.3 s)
    property real labelReveal: 1
    // 1 while a part is open: the rest (labels, air, glow) steps back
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
        PauseAnimation { duration: 1100 }
        NumberAnimation { target: sc; property: "labelReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
    }
    SequentialAnimation {
        running: introTail.running
        PauseAnimation { duration: 1300 }
        NumberAnimation { target: sc; property: "flowReveal"; to: 1; duration: 600; easing.type: Easing.OutCubic }
    }
    // air moves faster when the fans turn faster (not reported: an even pace)
    readonly property real airSpeed: fansL.length ? Math.max(0.6, Math.min(1.8, F.avg(fansL) / 1200)) : 1

    // ---- the case
    Part {
        id: caseP; order: 0; box: [38, 18, 474, 564]
        Rectangle { x: 40; y: 20; width: 470; height: 560; radius: 22; color: Tokens.ypCase; border.width: 1.6; border.color: Tokens.ypLine }
        Rectangle { x: 50; y: 30; width: 450; height: 540; radius: 16; color: "transparent"; border.width: 1; border.color: Tokens.ypInner }
        Sketch { d: { var s = ""; for (var i = 0; i < 16; ++i) s += D.rect(170 + i * 18, 23, 10, 4); return s } fill: Tokens.ypHole }
        Rectangle { x: 52; y: 34; width: 72; height: 378; radius: 10; color: "transparent"; border.width: 1; border.color: Tokens.ypInner }
        Sketch { d: D.dots(54, 36, 68, 374, 7, 1.5); fill: Tokens.ypInner }
    }

    // ---- motherboard: traces, I/O, power heatsinks, chipset
    Part {
        id: board; order: 1; box: [148, 60, 296, 340]
        Rectangle { x: 150; y: 62; width: 292; height: 336; radius: 8; color: Tokens.ypBoard; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.traces(150, 62, 288, 336, 24); stroke: Tokens.ypTrace }
        Rectangle { x: 418; y: 70; width: 22; height: 96; radius: 4; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: { var s = ""; for (var i = 0; i < 6; ++i) s += D.rect(422, 78 + i * 14, 14, 8); return s } fill: Tokens.ypHole }
        Rectangle { x: 200; y: 74; width: 132; height: 20; radius: 4; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.fins(203, 77, 126, 14, 4, 1.3, true); fill: Tokens.ypChip }
        Rectangle { x: 158; y: 74; width: 20; height: 140; radius: 4; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.fins(161, 78, 14, 132, 4, 1.3, false); fill: Tokens.ypChip }
        Rectangle { x: 344; y: 384; width: 60; height: 8; radius: 2; color: Tokens.ypPart }
        Sketch { visible: !sc.hasGpu; d: D.rect(160, 302, 270, 7); stroke: Tokens.ypLine; dash: [3, 3] }    // empty graphics slot
    }

    Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); x: 275 - radius; y: 165 - radius; radius: 105; color: Tokens.ypHeat; period: 3000
           strength: F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3 }
    Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu; x: 270 - radius; y: 330 - radius; radius: 150; color: Tokens.ypHot; period: 4200
           strength: F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25 }

    // ---- front intake fans
    Part {
        id: frontFans; order: 2; part: "fans"; box: [56, 70, 64, 300]
        Repeater { model: [105, 220, 335]
                   Fan { x: 88 - fr; y: modelData - fr; r: 28; blades: 9; frame: true; bladeColor: Tokens.light ? "#B0B9C4" : "#323A46"
                         rps: sc.fanRps(index, 1.1 + index * 0.05) } }
    }

    // ---- the processor in its socket (the name is printed as plain text, no logo)
    Part {
        id: cpuP; order: 3; part: "cpu"; box: [232, 122, 86, 86]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 234; y: 124; width: 82; height: 82; radius: 8; color: Tokens.ypPart; border.width: 1.4; border.color: Tokens.ypLineHi }
        Sketch { d: D.rect(240, 130, 70, 70); stroke: Tokens.ypChip; dash: [1, 1.5] }
        Rectangle { x: 250; y: 140; width: 50; height: 50; radius: 6; border.width: 1; border.color: Tokens.light ? "#9CA6B3" : "#4A5260"
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.light ? "#D6DCE3" : "#353C47" }
                                         GradientStop { position: 1; color: Tokens.light ? "#C2CAD4" : "#262B33" } } }
        Text { x: 250; y: 154; width: 50; horizontalAlignment: Text.AlignHCenter; text: sc.cpuD.brand || "CPU"
               color: Tokens.light ? "#3A4350" : "#C7CDD8"; font.family: Tokens.font; font.pointSize: 5.625; font.weight: Font.ExtraBold; font.letterSpacing: 1.2 }
        Text { x: 246; y: 166; width: 58; horizontalAlignment: Text.AlignHCenter; text: (sc.cpuD.model || "").toUpperCase(); elide: Text.ElideRight
               color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 6; font.letterSpacing: 0.8 }
        Rectangle { x: 240; y: 196; width: 4; height: 4; radius: 2; color: Tokens.ypWarm }
    }

    // ---- memory slots (filled = a detected stick)
    Part {
        id: ramP; order: 4; part: "ram"; box: [342, 82, 52, 176]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Repeater {
            model: sc.slots
            Item {
                readonly property bool on: sc.filled.indexOf(index) >= 0
                readonly property real xx: sc.slots === 2 ? [357, 383][index] : [344, 357, 370, 383][index]
                Rectangle { x: parent.xx; y: 84; width: 9; height: 172; radius: 2
                            color: parent.on ? Tokens.ypPartHi : Tokens.ypSlot; border.width: 1
                            border.color: parent.on ? Tokens.ypLineHi : (Tokens.light ? "#D2D8E0" : "#20262F") }
                Rectangle { visible: parent.on; x: parent.xx + 1.5; y: 88; width: 6; height: 14; radius: 1.5
                            gradient: Gradient { GradientStop { position: 0; color: Tokens.accentA(0.85) }
                                                 GradientStop { position: 1; color: Tokens.tint(Tokens.ypRead, 0.85) } } }
                Sketch { visible: parent.on; fill: Tokens.light ? "#C7CED8" : "#1A1F28"
                       d: { var s = ""; for (var k = 0; k < 6; ++k) s += D.rect(parent.xx + 2, 112 + k * 22, 5, 14); return s } }
            }
        }
    }

    // ---- M.2 drives on the board
    Part {
        id: nvmeP; order: 5; part: "nvme"; box: [180, 230, 132, 158]; visible: sc.nvmes.length > 0
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Repeater {
            model: Math.min(2, sc.nvmes.length)
            Item {
                readonly property real yy: index === 0 ? 232 : 372
                Rectangle { x: 182; y: parent.yy; width: 128; height: 16; radius: 3; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypLineHi }
                Sketch { d: D.fins(186, parent.yy + 3, 120, 10, 4, 1.3, true); fill: Tokens.ypChip }
                Rectangle { x: 304; y: parent.yy + 6; width: 4; height: 4; radius: 2; color: Tokens.ypLineHi }
                Rectangle { id: led; x: 188; y: parent.yy + 6; width: 3.6; height: 3.6; radius: 1.8; color: Tokens.ypRead
                            readonly property var dl: sc.driveLive(sc.nvmes[index])
                            readonly property bool busy: (dl.read || 0) + (dl.write || 0) > 0.5
                            opacity: led.busy && Motion.wave(0.5) < 0 ? 0.15 : 1 }
            }
        }
    }

    // ---- the graphics card: power cable, shroud, fans, bracket
    Sketch { visible: sc.hasGpu; d: "M314,282 C314,250 462,252 466,300 L466,436"; stroke: Tokens.light ? "#CBD1D9" : "#1D232B"; sw: 7 }
    Part {
        id: gpuP; order: 6; part: "gpu"; box: [sc.gpuX0 - 2, 276, sc.gpuW + 16, 104]; visible: sc.hasGpu
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: sc.gpuX0; y: 288; width: sc.gpuW; height: 80; radius: 10; border.width: 1.3; border.color: Tokens.ypLineHi
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.ypShroudTop }
                                         GradientStop { position: 0.5; color: Tokens.light ? "#DCE1E7" : "#1D222A" }
                                         GradientStop { position: 1; color: Tokens.ypShroudBot } } }
        Rectangle { x: sc.gpuX0 + 8; y: 294; width: sc.gpuW - 16; height: 1; color: Tokens.ypLineHi }
        Rectangle { x: sc.gpuX0; y: 359; width: sc.gpuW; height: 3; color: Tokens.light ? "#C9D0D9" : "#14181E" }
        Repeater {
            model: sc.gpuFans
            Fan { readonly property real span: (sc.gpuW - 40) / sc.gpuFans
                  x: sc.gpuX0 + 20 + span * (index + 0.5) - fr; y: 328 - fr
                  r: Math.min(29, span * 0.42); blades: 11; bladeColor: Tokens.light ? "#AEB7C3" : "#3E4756"
                  rps: sc.gpuFanRps * (1 + index * 0.06); hover: gpuP.lift }
        }
        Rectangle { x: 440; y: 282; width: 12; height: 94; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: sc.gpuX0 + sc.gpuW * 0.58; y: 279; width: 24; height: 10; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: sc.gpuX0 + 26; y: 291; width: 70; height: 2.5; radius: 1; color: Tokens.ypHot; opacity: 0.85 }
    }

    // ---- power supply under its shroud
    Part {
        id: psuP; order: 7; part: "psu"; box: [48, 418, 454, 154]
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 50; y: 420; width: 450; height: 150; radius: 10; color: Tokens.light ? "#E9EDF2" : "#0D1015"; border.width: 1; border.color: Tokens.ypInner }
        Rectangle { x: 300; y: 432; width: 190; height: 126; radius: 8; color: Tokens.light ? "#E1E6EC" : "#151A21"; border.width: 1; border.color: Tokens.ypLine }
        Sketch { d: D.dots(306, 438, 96, 114, 8, 1.6); fill: Tokens.ypHole }
        Fan { x: 354 - fr; y: 495 - fr; r: 40; blades: 9; bladeColor: Tokens.light ? "#B4BCC7" : "#2A313C"; rps: 1.6 }
        Text { x: 418; y: 467; text: Tr.t("PSU"); color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: 9; font.weight: Font.Bold; font.letterSpacing: 1 }
        Text { x: 418; y: 484; text: F.known(sc.lv.power) ? "≈ " + Math.round(sc.lv.power) + " W" : F.DASH
               color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.ExtraBold }
        Text { x: 418; y: 504; text: Tr.t("CPU + GPU"); color: Tokens.ypDim; font.family: Tokens.font; font.pointSize: 6.375 }
    }

    // ---- 2.5" SSD and 3.5" hard drive in the bays
    Part {
        id: ssdP; order: 8; part: "ssd"; box: [68, 438, 214, 52]; visible: sc.ssds.length > 0
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 70; y: 440; width: 130; height: 30; radius: 4; border.width: 1; border.color: Tokens.ypLineHi
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Tokens.light ? "#D9DEE5" : "#3A414C" }
                        GradientStop { position: 0.5; color: Tokens.light ? "#CBD1D9" : "#2A3039" }
                        GradientStop { position: 1; color: Tokens.light ? "#D4DAE1" : "#343B46" } } }
        Rectangle { x: 78; y: 448; width: 56; height: 14; radius: 2; color: Tokens.light ? "#C3CAD3" : "#20262F" }
        Text { x: 78; y: 450; width: 56; horizontalAlignment: Text.AlignHCenter; text: "SSD " + F.size(sc.ssds.length ? sc.ssds[0].size_gb : null).replace(" ", "")
               color: Tokens.ypSub; font.family: Tokens.font; font.pointSize: 4.875; font.weight: Font.Bold }
        Rectangle { x: 188; y: 453; width: 4; height: 4; radius: 2; color: Tokens.ypRead }
        Sketch { d: "M200,450 C230,450 240,470 280,470"; stroke: "#7A2F3A"; sw: 3 }
        Sketch { d: "M200,462 C226,462 236,486 280,486"; stroke: Tokens.light ? "#CBD1D9" : "#1D232B"; sw: 4 }
    }
    Part {
        id: hddP; order: 9; part: "hdd"; box: [68, 480, 214, 52]; visible: sc.hdds.length > 0
        hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
        Rectangle { x: 70; y: 484; width: 130; height: 42; radius: 4; color: Tokens.light ? "#D3D9E0" : "#262C35"; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: 80; y: 489; width: 32; height: 32; radius: 16; color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
        Rectangle { x: 92; y: 501; width: 8; height: 8; radius: 4; color: Tokens.ypChip }
        Text { x: 122; y: 495; text: "HDD " + F.size(sc.hdds.length ? sc.hdds[0].size_gb : null).replace(" ", "")
               color: Tokens.ypSub; font.family: Tokens.font; font.pointSize: 4.875; font.weight: Font.Bold }
        Sketch { d: "M200,498 C226,498 236,512 280,512"; stroke: "#7A2F3A"; sw: 3 }
    }

    // ---- rear exhaust fan
    Part {
        id: rearFan; order: 10; part: "fans"; box: [448, 188, 52, 52]
        Fan { x: 474 - fr; y: 214 - fr; r: 22; blades: 9; frame: true; bladeColor: Tokens.light ? "#B0B9C4" : "#323A46"
              rps: sc.fanRps(3, 1.25) }
    }

    // ---- air: in through the front fans, past the parts, out at the back and the top;
    // the graphics card's own hot air rises
    Repeater {
        model: [{d: "M70,105 C170,105 300,150 470,210", c: 0}, {d: "M70,220 C190,220 330,215 470,214", c: 0},
                {d: "M70,335 C200,330 280,240 300,24", c: 0}, {d: "M300,286 C300,250 360,120 380,24", c: 1}]
        Airflow { d: modelData.d; count: 5; duration: 3.2 + index * 0.3; speed: sc.airSpeed
                  visible: (modelData.c === 0 || sc.hasGpu) && !Motion.reduced
                  reveal: sc.flowReveal * (1 - 0.88 * sc.focusK)
                  cool: modelData.c ? Tokens.ypWarm : Tokens.ypRead; warm: Tokens.ypHot }
    }

    // ---- labels (right column)
    readonly property var ssdD: ssds.length ? ssds[0] : hdds.length ? hdds[0] : null
    readonly property var want: [92, 170, 248, 330, 424, 512]
    readonly property var ly: D.spread(want, 62, 40, 548)
    LeaderLabel {
        lx: 570
        px: 395; py: 100; ly: sc.ly[0]; name: "Memory"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK); hover: ramP.lift
        value: sc.lv.ram ? sc.lv.ram.used.toFixed(1) + " / " + Math.round(sc.lv.ram.total) + " GB" : F.DASH
        sub: sc.sticks.length ? F.join([sc.sticks.length + " × " + sc.sticks[0].gb + " GB",
                                        sc.sticks[0].type && sc.sticks[0].speed ? sc.sticks[0].type + "-" + sc.sticks[0].speed : ""]) : ""
    }
    LeaderLabel {
        lx: 570
        px: 316; py: 165; ly: sc.ly[1]; name: "CPU"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK); hover: cpuP.lift; valueColor: Tokens.ypHeat
        value: F.temp(sc.cpuL.temp)
        sub: F.join([F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : "", F.ghz(sc.cpuL.clock)])
    }
    LeaderLabel {
        lx: 570
        visible: sc.nvmes.length > 0
        readonly property var dd: sc.nvmes.length ? sc.nvmes[0] : ({})
        readonly property var dl: sc.driveLive(dd)
        px: 310; py: 240; ly: sc.ly[2]; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK); hover: nvmeP.lift
        name: "NVMe" + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
        value: F.temp(dl.temp)
        sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)
    }
    LeaderLabel {
        lx: 570
        visible: sc.hasGpu
        px: 452; py: 328; ly: sc.ly[3]; name: "GPU"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK); hover: gpuP.lift; valueColor: Tokens.ypHot
        value: F.temp(sc.gpuL.temp)
        sub: F.join([F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : "", F.ghz(sc.gpuL.clock)])
    }
    LeaderLabel {
        lx: 570
        visible: sc.ssdD !== null
        readonly property var dd: sc.ssdD || ({})
        readonly property var dl: sc.driveLive(sc.ssdD)
        px: 204; py: dd.kind === "hdd" ? 500 : 455; ly: sc.ly[4]; ex: 516; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
        hover: dd.kind === "hdd" ? hddP.lift : ssdP.lift
        name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
        value: F.temp(dl.temp)
        sub: F.join([dd.model || "", F.size(dd.size_gb)])
    }
    LeaderLabel {
        lx: 570
        px: 494; py: 495; ly: sc.ly[5]; name: "Power"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK); hover: psuP.lift
        value: F.known(sc.lv.power) ? "≈ " + Math.round(sc.lv.power) + " W" : F.DASH
        sub: Tr.t("CPU + GPU, estimated")
    }

    // ---- where the pointer can open a part
    Repeater {
        model: [["cpu", 230, 120, 90, 90, true], ["ram", 340, 80, 56, 180, sc.slots > 0],
                ["nvme", 178, 228, 136, 24, sc.nvmes.length > 0], ["gpu", sc.gpuX0 - 4, 276, sc.gpuW + 16, 96, sc.hasGpu],
                ["psu", 296, 428, 198, 134, true], ["ssd", 66, 436, 138, 38, sc.ssds.length > 0], ["hdd", 66, 480, 138, 50, sc.hdds.length > 0]]
        MouseArea {
            visible: modelData[5]
            x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]
            hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onContainsMouseChanged: sc.hovered(containsMouse ? modelData[0] : "")
            onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked(modelData[0], q.x, q.y) }
        }
    }
}
