import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// Laptop: the cooler lifted off the board (HANDOFF section 5). Below, the board with the
// processor and graphics chips; above, the shared heatpipes, the copper pads and the two
// fans. A turning ring marks the chip that was clicked (CPU or GPU).
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [80, 90, 720, 500]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var c: lv.cpu || ({})
    readonly property var g: lv.gpu || ({})
    readonly property var cd: hw.cpu || ({})
    readonly property var gd: hw.gpu || ({})
    readonly property bool hasGpu: gd.discrete === true
    readonly property var fans: lv.fans || []
    function rpsOf(v) { return v === undefined ? 0.55 : v <= 0 ? 0 : Math.max(0.5, Math.min(2, v / 2400 * 1.6)) }
    // as many fans as this laptop's layout has (one, two, or two and a small one between them); a
    // layout that is only a guess shows dashed places until a speed is read
    readonly property var ch: hw.chassis || ({})
    readonly property int fanN: ch.laptop && ch.laptop.fans ? ch.laptop.fans.length : 2
    readonly property bool fansSure: ch.level !== "estimate" || fans.length > 0
    readonly property real plL: 330
    readonly property real plW: 170

    property real ring: 0
    readonly property var labels: hasGpu ? [lFans, lPipes, lCpu, lGpu] : [lFans, lPipes, lCpu]
    function enter() { board.explode(); cool.explode(); ringIn.restart(); for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { board.implode(); cool.implode(); ringIn.stop(); dv.ring = 0; for (var j = 0; j < labels.length; ++j) labels[j].hide() }
    SequentialAnimation { id: ringIn
        ScriptAction { script: dv.ring = 0 }
        PauseAnimation { duration: Motion.reduced ? 0 : 900 }
        NumberAnimation { target: dv; property: "ring"; to: 1; duration: 400 } }

    component Plate: Rectangle { x: -dv.plL / 2; y: -dv.plW / 2; width: dv.plL; height: dv.plW; radius: 12; border.width: 1.2; border.color: Tokens.ypLineHi }

    Iso {
        id: board; cx: 320; cy: 320; dy: 70; delay: 80; plateW: dv.plL; plateH: dv.plW; plateR: 12
        side: Tokens.light ? "#9CC9B7" : "#07130F"
        Plate { color: Tokens.ypPcb; border.color: Tokens.ypPcbLine }
        Sketch { d: D.traces(-160, -80, 320, 160, 18); stroke: Tokens.light ? "#A9D3C2" : "#1F4A3C"; opacity: 0.7 }
        Rectangle { x: -80; y: -24; width: 50; height: 50; radius: 4; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: -72; y: -16; width: 34; height: 34; radius: 2
                    color: Motion.mix(Qt.color("#6B7380"), Tokens.ypHeat, Motion.breathe(2)) }
        Item {
            visible: dv.hasGpu
            Rectangle { x: 10; y: -28; width: 62; height: 58; radius: 4; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
            Rectangle { x: 20; y: -18; width: 42; height: 38; radius: 2
                        color: Motion.mix(Qt.color("#6B7380"), Tokens.ypWarm, Motion.breathe(2, 0.3)) }
            Repeater { model: [[12, -50], [42, -50], [12, 36], [42, 36]]
                       Rectangle { x: modelData[0]; y: modelData[1]; width: 24; height: 12; radius: 2; color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi } }
        }
        Rectangle { x: -70; y: 48; width: 90; height: 16; radius: 2; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle { x: 40; y: 48; width: 70; height: 12; radius: 2; color: Tokens.ypPartHi; border.width: 1; border.color: Tokens.ypLineHi }
    }
    Iso {
        id: cool; cx: 320; cy: 320; dy: -110; thick: 0; plateW: dv.plL; plateH: dv.plW
        Sketch { d: D.rect(-dv.plL / 2, -dv.plW / 2, dv.plL, dv.plW); stroke: Tokens.ypChip; dash: [4, 5] }
        Repeater {
            model: dv.fanN === 1 ? [125] : [-125, 125]
            Item {
                Rectangle { x: modelData - 45; y: -82; width: 90; height: 16; radius: 3; color: Tokens.light ? "#D3D9E0" : "#232A35" }
                Sketch { d: D.fins(modelData - 43, -81, 88, 14, 4, 1.5, true); fill: Tokens.light ? "#AEB7C3" : "#4A5260" }
                Sketch { visible: !dv.fansSure; d: D.circle(modelData, -15, 40); stroke: Tokens.ypLineHi; dash: [4, 4] }
                Fan { visible: dv.fansSure; x: modelData - fr; y: -15 - fr; r: 42; blades: 13; bladeColor: Tokens.light ? "#A9B2BE" : "#4A5363"
                      rps: dv.rpsOf(dv.fans.length ? dv.fans[Math.min(index, dv.fans.length - 1)] : undefined) }
            }
        }
        Fan { visible: dv.fanN >= 3 && dv.fansSure; x: -fr; y: -62 - fr; r: 18; blades: 9; bladeColor: Tokens.light ? "#A9B2BE" : "#4A5363"
              rps: dv.rpsOf(dv.fans.length > 2 ? dv.fans[2] : dv.fans.length ? dv.fans[0] : undefined) }
        Repeater {
            model: dv.fanN === 1 ? (dv.hasGpu ? ["M-55,-2 L40,-2 C80,-2 90,-60 120,-60", "M-55,10 L40,10 C85,10 95,-48 120,-48"]
                                              : ["M-55,-2 C0,-2 80,-60 120,-60", "M-55,10 C0,10 85,-48 120,-48"])
                 : dv.hasGpu ? ["M-120,-60 C-90,-60 -80,-10 -55,-2 L40,-2 C80,-2 90,-60 120,-60",
                                "M-120,-48 C-95,-48 -85,8 -55,10 L40,10 C85,10 95,-48 120,-48",
                                "M-118,-36 C-100,-36 -90,24 -50,24 C0,24 20,20 40,20"]
                             : ["M-120,-60 C-90,-60 -80,-10 -55,-2 C0,-2 80,-60 120,-60",
                                "M-120,-48 C-95,-48 -85,8 -55,10 C0,10 85,-48 120,-48"]
            Item {
                Sketch { d: modelData; stroke: Tokens.ypCopperB; sw: 7 }
                Sketch { d: modelData; stroke: Tokens.ypCopperA; sw: 3.8; opacity: 0.85 }
                HeatDash { d: modelData; sw: 2.4 }
            }
        }
        Rectangle { x: -80; y: -24; width: 50; height: 50; radius: 4; color: "#A86B42"; opacity: 0.85 }
        Rectangle { visible: dv.hasGpu; x: 10; y: -28; width: 62; height: 58; radius: 4; color: "#A86B42"; opacity: 0.85 }
    }

    // ---- the ring around the chip that is open. Clicking the other chip moves it there
    // (it glides along an arc, takes the chip's color and size, and a pulse marks the arrival)
    signal pick(string part)
    readonly property bool onGpu: part === "gpu" && hasGpu
    readonly property var cpuAt: [272, 363]
    readonly property var gpuAt: [355, 411]
    property real travel: onGpu ? 1 : 0                     // 0 = on the CPU .. 1 = on the GPU
    Behavior on travel { NumberAnimation { duration: Motion.reduced ? 0 : 650; easing.type: Easing.InOutCubic } }
    Item {
        id: ringHolder
        // along a small arc between the two chips (lifts up on the way)
        x: dv.cpuAt[0] + (dv.gpuAt[0] - dv.cpuAt[0]) * dv.travel
        y: dv.cpuAt[1] + (dv.gpuAt[1] - dv.cpuAt[1]) * dv.travel - 46 * Math.sin(Math.PI * dv.travel)
        opacity: dv.ring; visible: dv.part !== "pipes"        // the cooler itself: no chip is marked
        Sketch {
            id: ringS
            readonly property real r: 30 + 4 * dv.travel + 6 * Math.sin(Math.PI * dv.travel)
            x: -r; y: -r; width: 2 * r; height: 2 * r
            d: "M" + (2 * r) + "," + r + " A" + r + "," + r + " 0 1 1 0," + r + " A" + r + "," + r + " 0 1 1 " + (2 * r) + "," + r
            stroke: Motion.mix(Tokens.ypHeat, Tokens.ypWarm, dv.travel); sw: 2; dash: [2.5, 2]
            transformOrigin: Item.Center
            rotation: (Motion.t * 45 + dv.travel * 270) % 360
        }
    }
    Rectangle {                                             // the arrival pulse
        id: pulse
        property real k: 1
        readonly property var at: dv.onGpu ? dv.gpuAt : dv.cpuAt
        width: 2 * (24 + 40 * k); height: width; radius: width / 2
        x: at[0] - width / 2; y: at[1] - height / 2
        color: "transparent"; border.width: 2; border.color: dv.onGpu ? Tokens.ypWarm : Tokens.ypHeat
        opacity: (1 - k) * 0.9 * dv.ring
        visible: opacity > 0.01 && dv.part !== "pipes"
    }
    SequentialAnimation {
        id: pulseAnim
        PauseAnimation { duration: 520 }
        NumberAnimation { target: pulse; property: "k"; from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
    }
    onOnGpuChanged: if (ring > 0.5 && !Motion.reduced) pulseAnim.restart()
    // the chips can be clicked (the one not open), with a soft hover ring
    Repeater {
        model: dv.hasGpu ? [["cpu", dv.cpuAt], ["gpu", dv.gpuAt]] : []
        MouseArea {
            id: chipHit
            readonly property bool other: dv.part !== modelData[0]
            x: modelData[1][0] - 38; y: modelData[1][1] - 30; width: 76; height: 60
            enabled: other && dv.ring > 0.9
            hoverEnabled: true; cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: dv.pick(modelData[0])
            Rectangle { anchors.centerIn: parent; width: 64; height: 64; radius: 32; color: "transparent"
                        border.width: 1.5; border.color: modelData[0] === "gpu" ? Tokens.ypWarm : Tokens.ypHeat
                        opacity: chipHit.enabled && chipHit.containsMouse ? 0.7 : 0
                        Behavior on opacity { NumberAnimation { duration: 180 } } }
        }
    }

    DLabel { id: lFans; ly: 270; px: 441; py: 265; delay: 900; name: "Fans"
             value: dv.fans.length ? F.rpm(F.avg(dv.fans)) : F.DASH
             sub: !dv.fans.length ? Tr.t("Speed not reported") : F.avg(dv.fans) <= 0 ? Tr.t("stopped: the laptop is cool")
                                  : Tr.line(dv.fans.map(function (v) { return Math.round(v) }).join(" / ") + " rpm") }
    // the heatsink has no sensor: estimated from the chips (fmt.js heatsink), always marked so
    readonly property var sinkT: F.heatsink(c.temp, c.power, hasGpu ? g.temp : null, hasGpu ? g.power : null)
    DLabel { id: lPipes; ly: 170; px: 322; py: 209; delay: 1000; name: "Heatsink"; valueColor: Tokens.ypTemp(dv.sinkT, "gpu")
             value: F.known(dv.sinkT) ? "≈ " + dv.sinkT + " °C" : F.DASH
             sub: Tr.line(Tr.t("estimated") + " · " + Tr.t(dv.hasGpu ? "one cooler for both chips" : "one cooler")) }
    DLabel { id: lCpu; ly: 360; px: 272; py: 363; delay: 1100; valueColor: Tokens.ypHeat
             opacity: dv.hasGpu && dv.onGpu ? 0.45 : 1
             Behavior on opacity { NumberAnimation { duration: 400 } }
             name: "CPU" + (dv.cd.model ? " · " + dv.cd.model : ""); value: F.temp(dv.c.temp)
             sub: F.join([F.known(dv.c.use) ? F.pct(dv.c.use) : "", dv.cd.cores ? Tr.line(dv.cd.cores + Tr.t(" cores")) : ""]) }
    DLabel { id: lGpu; visible: dv.hasGpu; ly: 450; px: 355; py: 411; delay: 1200; valueColor: Tokens.ypWarm
             opacity: dv.onGpu ? 1 : 0.45
             Behavior on opacity { NumberAnimation { duration: 400 } }
             name: "GPU · " + F.shortGpu(dv.gd.name); value: F.temp(dv.g.temp)
             sub: F.join([F.known(dv.g.use) ? F.pct(dv.g.use) : "", dv.g.vram ? Math.round(dv.g.vram[1]) + " GB" : ""]) }
}
