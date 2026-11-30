import QtQuick
import Lmonitor
import "../components"
import "parts"
import "draw.js" as D
import "fmt.js" as F

// The laptop seen from below with the bottom cover off (HANDOFF section 4): two fans with
// fin stacks at the back, copper heatpipes over the CPU and GPU, the memory sticks, the
// M.2 drive and the battery. Only parts that were detected are drawn; every label is a live
// reading. Scene coordinates: 820 x 640 (the design's), drawing moved down by 90.
Item {
    id: sc
    width: 820; height: 640
    property var hw: ({})                    // backend.hardwareLayout
    property var live: null                 // backend.dashboard.yp
    property var cards: ({})                // backend.dashboard.cards
    property string hoverPart: ""
    property string openPart: ""
    signal picked(string part, real x, real y)
    signal hovered(string part)
    // what the stage zooms to for each part (scene coordinates)
    readonly property var boxes: ({cpu: [210, 200, 90, 90], gpu: [306, 180, 90, 130], ram: [170, 296, 130, 60],
                                   nvme: [310, 306, 120, 40], battery: [90, 396, 420, 100], fans: [56, 170, 490, 120]})
    readonly property var bounds: [14, 122, 750, 414]          // what is drawn (fit to the stage)
    readonly property var boundsTight: [14, 122, 724, 414]     // a smaller window: the labels' real width (no spare)

    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property int slots: hw.ram ? Math.min(2, Math.max(hw.ram.slots, sticks.length)) : 0
    readonly property var drives: (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    readonly property var bat: hw.battery || null
    readonly property var batL: lv.battery || null
    readonly property var fansL: lv.fans || []
    readonly property var firstDrive: drives.length ? drives[0] : null
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }

    // fan speed: the sensor's RPM -> 0.5 .. 2 turns a second; not reported: a slow even turn
    // undefined = speed not reported: an even, slow turn; 0 = the fan really stands still
    function fanRps(rpm) { return rpm === undefined || rpm === null ? 0.55 : rpm <= 0 ? 0 : Math.max(0.5, Math.min(2, rpm / 2400 * 1.6)) }
    readonly property real fanAvg: F.avg(fansL) || 0

    function introAll() {
        var k = [caseOutline, board, fans, pipes, cpuP, gpuP, ramP, nvmeP, batP]
        for (var i = 0; i < k.length; ++i) if (k[i]) k[i].intro(0)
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
    readonly property real airSpeed: !fansL.length ? 1 : fanAvg <= 0 ? 0.35 : Math.max(0.6, Math.min(1.8, fanAvg / 2400))

    Item {
        id: g
        y: 90
        width: 820; height: 550

        // ---- the case (bottom view) and the vents along the back
        Part {
            id: caseOutline; order: 0; box: [18, 38, 564, 384]
            Rectangle { x: 20; y: 40; width: 560; height: 380; radius: 26; color: Tokens.ypCase
                        border.width: 1.6; border.color: Tokens.ypLine }
            Rectangle { x: 32; y: 52; width: 536; height: 356; radius: 18; color: "transparent"
                        border.width: 1; border.color: Tokens.ypInner }
            Sketch { d: { var s = ""; for (var i = 0; i < 30; ++i) s += D.rect(70 + i * 16, 44, 8, 5); return s }
                   fill: Tokens.ypHole }
            // rubber feet
            Rectangle { x: 40; y: 320; width: 44; height: 70; radius: 10; color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
            Rectangle { x: 516; y: 320; width: 44; height: 70; radius: 10; color: "transparent"; border.width: 1; border.color: Tokens.ypLine }
        }

        // ---- main board with its traces
        Part {
            id: board; order: 1; box: [58, 68, 484, 234]
            readonly property var poly: [[60, 70], [540, 70], [540, 250], [430, 250], [430, 300], [170, 300], [170, 250], [60, 250]]
            Sketch { d: D.poly(board.poly); fill: Tokens.ypBoard; stroke: Tokens.ypLine }
            Sketch { d: D.traces(60, 70, 480, 230, 24, D.tileIn(board.poly)); stroke: Tokens.ypTrace; sw: 1 }
        }

        // ---- heat glows (strength from the temperatures)
        Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); x: 250 - radius; y: 160 - radius; radius: 100; color: Tokens.ypHeat; period: 3000
               strength: F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3 }
        Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu; x: 350 - radius; y: 160 - radius; radius: 100; color: Tokens.ypWarm; period: 4200
               strength: F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25 }

        // ---- fans and fin stacks at the back
        Part {
            id: fans; order: 2; part: "fans"; box: [60, 72, 480, 124]
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Sketch { d: D.rect(66, 74, 104, 14) + D.rect(430, 74, 104, 14); fill: Tokens.ypPart; stroke: Tokens.ypLine }
            Sketch { d: D.fins(68, 75, 100, 12, 4, 1.3, true) + D.fins(432, 75, 100, 12, 4, 1.3, true); fill: Tokens.ypChip }
            Fan { x: 118 - fr; y: 140 - fr; r: 52; blades: 13; rps: sc.fanRps(sc.fansL.length ? sc.fansL[0] : undefined)
                  hover: fans.lift }
            Fan { x: 482 - fr; y: 140 - fr; r: 52; blades: 13; hover: fans.lift
                  rps: sc.fanRps(sc.fansL.length > 1 ? sc.fansL[1] : sc.fansL.length ? sc.fansL[0] : undefined) * 1.05 }
        }

        // ---- heatpipes from the dies to the fins
        Part {
            id: pipes; order: 3; part: "pipes"; box: [160, 112, 280, 90]
            dimmed: sc.openPart !== ""; selected: sc.openPart === "cpu" || sc.openPart === "gpu"
            Repeater {
                model: sc.hasGpu ? ["M168,120 C210,120 215,150 250,150 L350,150 C385,150 390,120 432,120",
                                    "M168,138 C215,138 225,168 250,168 L350,168 C375,168 385,138 432,138",
                                    "M168,156 C200,156 205,190 250,190 C300,190 300,205 350,195"]
                                 : ["M168,120 C210,120 215,150 250,150 C300,150 300,120 432,120",
                                    "M168,138 C215,138 225,168 250,168 C300,168 330,138 432,138"]
                Item {
                    Sketch { d: modelData; stroke: Tokens.ypCopperB; sw: 6 }
                    Sketch { d: modelData; stroke: Tokens.ypCopperA; sw: 3.4; opacity: 0.85 }
                    Sketch { id: dashes; d: modelData; stroke: Tokens.ypDash; sw: 2; dash: [2.5, 7.5]; opacity: 0.9; moving: true
                           // heat moving along the pipe (updated ~30 times a second, only while shown)
                           property real acc: 0
                           Connections { target: Motion; enabled: dashes.visible
                                         function onStepped(dt) { dashes.acc += dt
                                             if (dashes.acc >= 0.033) { dashes.dashOffset = (dashes.dashOffset - dashes.acc * 40 / 1.1 / 2) % 20; dashes.acc = 0 } } } }
                }
            }
        }

        // ---- the processor die
        Part {
            id: cpuP; order: 4; part: "cpu"; box: [220, 120, 60, 66]
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Rectangle { x: 222; y: 122; width: 56; height: 62; radius: 6; color: Tokens.ypPart; opacity: 0.95
                        border.width: 1; border.color: Tokens.ypLineHi }
            Rectangle { x: 234; y: 136; width: 32; height: 34; radius: 3; color: Tokens.ypChip }
            Text { x: 234; y: 146; width: 32; horizontalAlignment: Text.AlignHCenter; text: "CPU"
                   color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
        }

        // ---- the graphics die and its memory chips (laptops with a graphics chip of their own)
        Part {
            id: gpuP; order: 5; part: "gpu"; box: [316, 96, 70, 112]; visible: sc.hasGpu
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Rectangle { x: 318; y: 118; width: 66; height: 70; radius: 6; color: Tokens.ypPart; opacity: 0.95
                        border.width: 1; border.color: Tokens.ypLineHi }
            Rectangle { x: 332; y: 132; width: 38; height: 42; radius: 3; color: Tokens.ypChip }
            Text { x: 332; y: 147; width: 38; horizontalAlignment: Text.AlignHCenter; text: "GPU"
                   color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
            Repeater {
                model: [[320, 98], [352, 98], [320, 192], [352, 192]]
                Rectangle { x: modelData[0]; y: modelData[1]; width: 26; height: 14; radius: 2
                            color: Tokens.light ? "#D6DCE4" : "#20262F"; border.width: 1; border.color: Tokens.light ? "#BCC4CF" : "#2F3743" }
            }
        }

        // ---- memory: one stick per detected module, an outline for an empty slot
        Part {
            id: ramP; order: 6; part: "ram"; box: [178, 210, 114, 48]; visible: sc.slots > 0
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Repeater {
                model: sc.slots
                Item {
                    readonly property bool filled: index < sc.sticks.length
                    readonly property real yy: 212 + index * 24
                    Rectangle { x: 180; y: parent.yy; width: 110; height: 20; radius: 3
                                color: parent.filled ? Tokens.ypPartHi : "transparent"
                                border.width: 1; border.color: parent.filled ? Tokens.ypLineHi : Tokens.ypLine }
                    Sketch { visible: !parent.filled; d: D.rect(180, parent.yy, 110, 20); stroke: Tokens.ypLine; dash: [3, 3] }
                    Repeater { model: parent.filled ? 4 : 0
                               Rectangle { x: 186 + index * 26; y: parent.yy + 4; width: 20; height: 12; radius: 1.5
                                           color: Tokens.light ? "#C7CED8" : "#1A1F28" } }
                }
            }
        }

        // ---- the M.2 drive(s)
        Part {
            id: nvmeP; order: 7; part: "nvme"; box: [318, 220, 104, 48]; visible: sc.drives.length > 0
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Repeater {
                model: Math.min(2, sc.drives.length)
                Item {
                    readonly property real yy: 222 + index * 28
                    Rectangle { x: 320; y: parent.yy; width: 100; height: 16; radius: 3; color: Tokens.ypPartHi
                                border.width: 1; border.color: Tokens.ypLineHi }
                    Rectangle { x: 324; y: parent.yy + 4; width: 34; height: 8; radius: 1; color: Tokens.light ? "#C7CED8" : "#1A1F28" }
                    Rectangle { id: led; x: 410; y: parent.yy + 6; width: 3.6; height: 3.6; radius: 1.8; color: Tokens.ypRead
                                // blinks while the drive is reading or writing
                                readonly property var dl: sc.driveLive(sc.drives[index])
                                readonly property bool busy: (dl.read || 0) + (dl.write || 0) > 0.5
                                // blinks while reading / writing (from the page clock)
                                opacity: led.busy && Motion.wave(0.5) < 0 ? 0.15 : 1 }
                }
            }
        }

        // ---- the battery
        Part {
            id: batP; order: 8; part: "battery"; box: [98, 310, 404, 88]; visible: sc.bat !== null
            hovered: sc.hoverPart === part; dimmed: sc.openPart !== ""; selected: sc.openPart === part
            Rectangle { x: 100; y: 312; width: 400; height: 84; radius: 12; color: Tokens.light ? "#E6EAF0" : "#161B22"
                        border.width: 1; border.color: Tokens.ypLineHi }
            Repeater { model: 4
                       Rectangle { x: 112 + index * 96; y: 322; width: 88; height: 64; radius: 8
                                   color: Tokens.light ? "#DDE2E9" : "#1C222B"; border.width: 1; border.color: Tokens.ypPartHi } }
            Rectangle { x: 112; y: 378; width: 376; height: 4; radius: 2; color: Tokens.ypPartHi }
            Rectangle { id: chargeBar; x: 112; y: 378; height: 4; radius: 2; color: Tokens.accent; opacity: 0.9
                        width: sc.batL && F.known(sc.batL.pct) ? 376 * sc.batL.pct / 100 : 0
                        Behavior on width { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } } }
        }

        // ---- air: in from the bottom, through the fans, out of the back vents
        Repeater {
            model: ["M118,290 C118,240 118,200 118,150 L118,40", "M482,290 C482,240 482,200 482,150 L482,40",
                    "M300,300 C250,250 150,200 120,140 L110,40"]
            Airflow { d: modelData; count: 5; duration: 2.6; speed: sc.airSpeed; reveal: sc.flowReveal * (1 - 0.88 * sc.focusK)
                      cool: Tokens.ypRead; warm: Tokens.ypHot }
        }

        // ---- the labels (right column), never crossing
        readonly property var want: [70, 138, 206, 274, 342, 410]
        readonly property var ly: D.spread(want, 64, 46, 440)
        LeaderLabel {
            px: 534; py: 140; ly: g.ly[0]; lx: 606; ex: 588; name: "Fans"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: fans.lift
            value: sc.fansL.length ? F.rpm(sc.fanAvg) : F.DASH
            sub: sc.fansL.length ? (sc.fanAvg <= 0 ? Tr.t("stopped: the laptop is cool")
                                                   : Tr.line(sc.fansL.map(function (v) { return Math.round(v) }).join(" / ") + " rpm"))
                                 : (sc.lv.fan_info && sc.lv.fan_info.count > 0 ? Tr.line(sc.lv.fan_info.count + Tr.t(sc.lv.fan_info.count === 1 ? " fan" : " fans") + " · ") : "")
                                   + Tr.t("Speed not reported")
        }
        LeaderLabel {
            px: 278; py: 153; ly: g.ly[1]; lx: 606; ex: 588; name: "CPU"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: cpuP.lift; valueColor: Tokens.ypHeat
            value: F.temp(sc.cpuL.temp)
            sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""])
        }
        LeaderLabel {
            visible: sc.hasGpu
            px: 384; py: 182; ly: g.ly[2]; lx: 606; ex: 588; name: "GPU"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: gpuP.lift; valueColor: Tokens.ypWarm
            value: F.temp(sc.gpuL.temp)
            sub: F.join([F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : ""])
        }
        LeaderLabel {
            visible: sc.drives.length > 0
            px: 420; py: 230; ly: g.ly[3]; lx: 606; ex: 588; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: nvmeP.lift
            readonly property var dd: sc.firstDrive || ({})
            readonly property var dl: sc.driveLive(sc.firstDrive)
            name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? "  " + dd.letters[0] : "")
            value: F.temp(dl.temp)
            sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)
        }
        LeaderLabel {
            visible: sc.slots > 0
            px: 290; py: 246; ly: g.ly[4]; lx: 606; ex: 588; name: "Memory"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: ramP.lift
            value: lv.ram ? lv.ram.used.toFixed(1) + " / " + Math.round(lv.ram.total) + " GB" : F.DASH
            sub: sc.sticks.length ? F.join([sc.sticks.length + " × " + sc.sticks[0].gb + " GB", sc.sticks[0].form || ""]) : ""
        }
        LeaderLabel {
            visible: sc.bat !== null
            px: 500; py: 370; ly: g.ly[5]; lx: 606; ex: 588; name: "Battery"; reveal: sc.labelReveal * (1 - 0.88 * sc.focusK)
            hover: batP.lift; valueColor: Tokens.accent
            value: sc.batL ? F.pct(sc.batL.pct) : F.DASH
            sub: !sc.batL ? "" : sc.batL.plugged
                 ? (F.known(sc.batL.rate_w) && sc.batL.rate_w > 0 ? Tr.line(Tr.t("Charging") + " · +" + Math.round(sc.batL.rate_w) + " W")
                                                                    : Tr.t(sc.batL.pct >= 99 ? "Plugged in · full" : "Plugged in"))
                 : Tr.line(F.join([Tr.t("On battery"), sc.batL.secs_left ? F.duration(sc.batL.secs_left) + Tr.t(" left") : ""]))
        }

        // ---- where the pointer can open a part (on top of the drawing)
        Repeater {
            model: [["cpu", 218, 116, 64, 72, true], ["gpu", 314, 94, 74, 116, sc.hasGpu], ["ram", 176, 208, 118, 52, sc.slots > 0],
                    ["nvme", 316, 218, 108, 52, sc.drives.length > 0], ["battery", 96, 308, 408, 92, sc.bat !== null],
                    ["fans", 60, 84, 114, 112, true], ["fans", 426, 84, 114, 112, true]]
            MouseArea {
                visible: modelData[5]
                x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]
                hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onContainsMouseChanged: sc.hovered(containsMouse ? modelData[0] : "")
                onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked(modelData[0], q.x, q.y) }
            }
        }
    }
}
