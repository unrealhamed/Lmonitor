import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// Desktop graphics card, taken apart (HANDOFF section 5): shroud with its fans on top, the
// heatsink with heatpipes, the board with the chip, memory and power stages, the backplate.
// The layers fly apart one after the other and settle back when closing.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [120, 50, 700, 560]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var g: lv.gpu || ({})
    readonly property var gd: page && page.hw ? page.hw.gpu || ({}) : ({})
    readonly property var spec: gd.spec || ({fans: 2})
    readonly property int nf: Math.max(1, Math.min(3, spec.fans || 2))
    readonly property real fanRps: {
        if (g.fans && g.fans.length) return Math.max(0.3, Math.min(2, g.fans[0] / 1500))
        if (F.known(g.fan_pct)) return g.fan_pct < 1 ? 0 : Math.max(0.3, g.fan_pct / 50)
        return 0.6
    }
    readonly property bool hot: F.known(g.temp) && g.temp >= 75

    readonly property var layers: [shroud, sink, pcb, back]
    readonly property var labels: [lFans, lSink, lDie, lMem, lPow]
    function enter() { for (var i = 0; i < layers.length; ++i) layers[i].explode()
                       for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { for (var i = 0; i < layers.length; ++i) layers[i].implode()
                       for (var j = 0; j < labels.length; ++j) labels[j].hide() }

    readonly property real plL: 300
    readonly property real plW: 130
    component Plate: Rectangle { x: -dv.plL / 2; y: -dv.plW / 2; width: dv.plL; height: dv.plW; radius: 10; border.width: 1.2; border.color: Tokens.ypLineHi }

    // ---- backplate
    Iso {
        id: back; dy: 150; delay: 150; side: Tokens.light ? "#C9D0D8" : "#0B0E12"
        Plate { color: Tokens.light ? "#DDE2E8" : "#1E232B" }
        Sketch { d: { var s = ""; for (var i = 0; i < 11; ++i) s += D.rect(-120 + i * 22, -40, 10, 80); return s }
                 fill: Tokens.light ? "#CBD1D9" : "#14181E" }
    }
    // ---- the board: chip, video memory, power stages, the slot's gold contacts
    Iso {
        id: pcb; dy: 55; delay: 100; side: Tokens.light ? "#9CC9B7" : "#07130F"; plateR: 6
        Plate { color: Tokens.ypPcb; border.color: Tokens.ypPcbLine; radius: 6 }
        Sketch { d: D.traces(-150, -65, 300, 130, 18); stroke: Tokens.light ? "#A9D3C2" : "#1F4A3C"; opacity: 0.7 }
        Rectangle { x: -34; y: -22; width: 44; height: 44; radius: 4; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
        Rectangle {
            id: die; x: -26; y: -14; width: 28; height: 28; radius: 2
            // the chip glows warmer and back (from the page clock)
            color: Motion.mix(Qt.color("#6B7380"), dv.hot ? Tokens.ypRed : Tokens.ypHot, Motion.breathe(2))
        }
        Repeater { model: [[-70, -40], [-70, -8], [-70, 24], [24, -40], [24, -8], [24, 24]]
                   Rectangle { x: modelData[0]; y: modelData[1]; width: 22; height: 16; radius: 2
                               color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi } }
        Repeater { model: 7
                   Item { Rectangle { x: 62 + index * 11; y: -50; width: 8; height: 8; radius: 1; color: Tokens.ypChip }
                          Rectangle { x: 62 + index * 11; y: -38; width: 8; height: 10; radius: 2; color: Tokens.light ? "#B5BDC8" : "#3A3F48" } } }
        Rectangle { x: -110; y: 58; width: 130; height: 7; radius: 1; color: "#C9A24A" }
        Rectangle { x: 112; y: -62; width: 24; height: 12; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
    }
    // ---- heatsink: fins, copper pipes carrying heat away from the chip
    Iso {
        id: sink; dy: -45; delay: 50; thick: 16; side: Tokens.light ? "#C9D0D8" : "#0C0F13"; plateR: 8
        Plate { color: Tokens.light ? "#E4E8EE" : "#151920"; radius: 8 }
        Sketch { d: D.fins(-146, -60, 294, 120, 4.2, 1.6, true); fill: Tokens.light ? "#C3CAD4" : "#3A414C" }
        Repeater {
            model: [-30, -10, 10, 30]
            Item {
                Sketch { d: "M-140," + modelData + " L140," + modelData; stroke: Tokens.ypCopperB; sw: 5 }
                Sketch { d: "M-140," + modelData + " L140," + modelData; stroke: Tokens.ypCopperA; sw: 2.6; opacity: 0.8 }
                HeatDash { d: "M-12," + modelData + " L140," + modelData + " M-12," + modelData + " L-140," + modelData }
            }
        }
        Rectangle { x: -34; y: -22; width: 44; height: 44; radius: 3; color: "#A86B42"; opacity: 0.9 }
    }
    // ---- shroud and fans
    Iso {
        id: shroud; dy: -150; thick: 10; side: Tokens.light ? "#C9D0D8" : "#0C0F13"; plateR: 14
        Plate { radius: 14; border.color: Tokens.light ? "#A8B1BD" : "#4A5260"
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Tokens.light ? "#E8ECF1" : "#2E3540" }
                    GradientStop { position: 1; color: Tokens.light ? "#D6DCE3" : "#1C2129" } } }
        Rectangle { x: -dv.plL / 2 + 8; y: -dv.plW / 2 + 6; width: dv.plL - 16; height: 4; radius: 2; color: Tokens.ypHot; opacity: 0.7 }
        Repeater {
            model: dv.nf
            Fan { readonly property real span: (dv.plL - 40) / dv.nf
                  x: -dv.plL / 2 + 20 + span * (index + 0.5) - fr; y: -fr
                  r: Math.min(54, span * 0.42); blades: 11; bladeColor: Tokens.light ? "#A9B2BE" : "#4A5363"
                  rps: dv.fanRps * (1 + index * 0.05) }
        }
    }

    // ---- air pushed down through the fins
    Repeater {
        model: [[268, 215], [392, 287]]
        Item {
            opacity: lFans.k * 0.7
            HeatDash { d: "M" + modelData[0] + "," + modelData[1] + " l0,70"; color: Tokens.ypRead; dashLen: 4; gapLen: 8; speed: 14 }
            Sketch { d: "M" + (modelData[0] - 4) + "," + (modelData[1] + 66) + " L" + modelData[0] + "," + (modelData[1] + 74) + " L" + (modelData[0] + 4) + "," + (modelData[1] + 66) + " Z"
                     fill: Tokens.ypRead }
        }
    }

    // ---- labels
    DLabel { id: lFans; ly: 190; px: 392; py: 218; delay: 850; name: "Fans"
             value: dv.g.fans && dv.g.fans.length ? F.rpm(dv.g.fans[0]) : F.known(dv.g.fan_pct) ? F.pct(dv.g.fan_pct) : F.DASH
             sub: Tr.line(dv.nf + Tr.t(dv.nf === 1 ? " fan" : " fans") + (dv.g.fans && dv.g.fans.length && F.known(dv.g.fan_pct) ? " · " + F.pct(dv.g.fan_pct) : "")) }
    readonly property var sinkT: F.heatsink(null, null, g.temp, g.power)
    DLabel { id: lSink; ly: 280; px: 391; py: 352; delay: 950; name: "Heatsink"; valueColor: Tokens.ypTemp(dv.sinkT, "gpu")
             value: F.known(dv.sinkT) ? "≈ " + dv.sinkT + " °C" : F.DASH
             sub: Tr.line(Tr.t("estimated") + " · " + Tr.t(dv.g.limit === "power" ? "Power limit" : dv.g.limit === "thermal" ? "Slowed by heat" : dv.g.limit === "none" ? "Nothing holds it back" : "")) }
    DLabel { id: lDie; ly: 370; px: 320; py: 381; delay: 1050; name: "GPU chip"; valueColor: Tokens.ypHot
             value: F.temp(dv.g.temp); sub: F.join([F.known(dv.g.use) ? F.pct(dv.g.use) : "", F.ghz(dv.g.clock)]) }
    DLabel { id: lMem; ly: 450; px: 333; py: 420; delay: 1150; name: "VRAM"; valueColor: Tokens.ypWrite
             value: dv.g.vram ? dv.g.vram[0].toFixed(1) + " / " + Math.round(dv.g.vram[1]) + " GB" : F.DASH
             sub: dv.g.vram ? Tr.line(Math.round(dv.g.vram[0] / dv.g.vram[1] * 100) + Tr.t("% in use")) : "" }
    DLabel { id: lPow; ly: 530; px: 447; py: 410; delay: 1250; name: "Power"; valueColor: Tokens.ypHeat
             value: F.watts(dv.g.power); sub: Tr.t("the whole card, now") }
}
