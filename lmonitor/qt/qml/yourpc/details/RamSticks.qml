import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../fmt.js" as F

// The memory sticks that were detected, one under the other: they rise into place, then the
// heat spreader (desktop) or the sticker (laptop) lifts to show the memory chips.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [40, 80, 760, 500]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property bool laptop: hw.kind === "laptop"
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property int n: Math.min(4, sticks.length)
    readonly property real sw: laptop ? 300 : 440
    readonly property int chips: laptop ? 4 : 8
    readonly property real sh: n > 2 ? 92 : 110
    readonly property real step: n > 2 ? 118 : 190
    readonly property real y0: n > 2 ? 100 : 150
    readonly property real x0: 300 - sw / 2
    function slotName(s) {
        var m = /Channel\s*([A-Z])/i.exec(s) || /DIMM[_\s-]?([A-Z]\d?)/i.exec(s) || /([A-Z]\d)\s*$/i.exec(s)
        return m ? m[1].toUpperCase() : s
    }
    // the names the board gives, when they tell the sticks apart ("A2", "B2"); else just their number
    readonly property var names: { var a = sticks.map(function (s) { return slotName(s.slot || "") }), ok = a.every(function (x, i) { return x !== "" && x.length <= 3 && a.indexOf(x) === i })
                                   return ok ? a : a.map(function (x, i) { return String(i + 1) }) }
    function channels() {
        var ch = {}
        sticks.forEach(function (s) { var c = /Controller\s*(\d)/i.exec(s.slot), m = /Channel\s*([A-Z])/i.exec(s.slot) || /DIMM[_\s-]?([A-Z])/i.exec(s.slot); if (c || m) ch[(c ? c[1] : "") + (m ? m[1] : "")] = 1 })
        return Object.keys(ch).length
    }

    property real rise: 0
    property real lift: 0
    function enter() { closeAnim.stop(); openAnim.restart(); lSpeed.show(); for (var i = 0; i < rep.count; ++i) rep.itemAt(i).lab.show() }
    function leave() { openAnim.stop(); closeAnim.restart(); lSpeed.hide(); for (var i = 0; i < rep.count; ++i) rep.itemAt(i).lab.hide() }
    SequentialAnimation { id: openAnim
        ScriptAction { script: { dv.rise = 0; dv.lift = 0 } }
        NumberAnimation { target: dv; property: "rise"; to: 1; duration: Motion.reduced ? 200 : 700 + dv.n * 120
                          easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.85, 0.25, 1, 1, 1] }
        NumberAnimation { target: dv; property: "lift"; to: 1; duration: Motion.reduced ? 1 : 800; easing.type: Easing.OutCubic } }
    SequentialAnimation { id: closeAnim
        NumberAnimation { target: dv; property: "lift"; to: 0; duration: 300; easing.type: Easing.InCubic }
        NumberAnimation { target: dv; property: "rise"; to: 0; duration: 250; easing.type: Easing.InCubic } }

    Repeater {
        id: rep
        model: dv.n
        Item {
            id: st
            property alias lab: lab
            readonly property var s: dv.sticks[index]
            readonly property real yy: dv.y0 + index * dv.step
            readonly property real k: Math.max(0, Math.min(1, dv.rise * (1 + dv.n * 0.15) - index * 0.15))
            Item {
                opacity: st.k
                transform: Translate { y: 40 * (1 - st.k) }
                Rectangle { x: dv.x0; y: st.yy; width: dv.sw; height: dv.sh; radius: 6; color: Tokens.ypPcb; border.width: 1; border.color: Tokens.ypPcbLine }
                Repeater {
                    model: dv.chips
                    Rectangle { readonly property real cw: (dv.sw - 60) / dv.chips
                                x: dv.x0 + 20 + index * cw + (index >= dv.chips / 2 ? 10 : 0); y: st.yy + dv.sh * 0.2
                                width: cw - 12; height: dv.sh * 0.4; radius: 3
                                color: Tokens.light ? "#C3CAD3" : "#1A1D22"; border.width: 1; border.color: Tokens.ypLineHi }
                }
                Rectangle { x: dv.x0 + dv.sw * 0.5; y: st.yy + dv.sh * 0.69; width: 22; height: 14; radius: 2; color: Tokens.ypChip; border.width: 1; border.color: Tokens.ypLineHi }
                Repeater { model: 40
                           Rectangle { x: dv.x0 + 10 + index * (dv.sw - 20) / 40; y: st.yy + dv.sh - 14; width: (dv.sw - 20) / 40 - 4; height: 12; color: "#C9A24A" } }
                // desktop: the colored top edge of the heat spreader
                Rectangle { visible: !dv.laptop; x: dv.x0; y: st.yy - 10; width: dv.sw; height: 10; radius: 4
                            gradient: Gradient { orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: Tokens.ypWrite } GradientStop { position: 1; color: Tokens.ypRead } } }
                // the cover: heat spreader (desktop) or sticker (laptop), lifted away
                Item {
                    id: cover
                    readonly property real kl: Math.max(0, Math.min(1, dv.lift * (1 + dv.n * 0.15) - index * 0.15))
                    opacity: 1 - kl; visible: opacity > 0.01
                    transform: Translate { y: -70 * cover.kl }
                    Rectangle { visible: !dv.laptop; x: dv.x0 - 4; y: st.yy - 4; width: dv.sw + 8; height: dv.sh * 0.87; radius: 8
                                color: Tokens.light ? "#D6DCE3" : "#232A35"; border.width: 1; border.color: Tokens.ypLineHi }
                    Text { visible: !dv.laptop; x: dv.x0; y: st.yy + dv.sh * 0.3; width: dv.sw; horizontalAlignment: Text.AlignHCenter
                           text: st.s.type || "DIMM"; color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.ExtraBold; font.letterSpacing: 4 }
                    Rectangle { visible: dv.laptop; x: dv.x0 + dv.sw * 0.08; y: st.yy + dv.sh * 0.15; width: dv.sw * 0.5; height: dv.sh * 0.5; radius: 3; color: "#D8DCE3" }
                    Text { visible: dv.laptop; x: dv.x0 + dv.sw * 0.08; y: st.yy + dv.sh * 0.33; width: dv.sw * 0.5; horizontalAlignment: Text.AlignHCenter
                           text: Tr.t(st.s.form || "RAM") + " " + (st.s.gb || "") + "GB"; color: "#2A303A"; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.ExtraBold }
                }
            }
            DLabel {
                id: lab
                ly: st.yy + dv.sh * 0.45; px: dv.x0 + dv.sw; py: st.yy + dv.sh * 0.45; delay: 1000 + index * 100
                name: Tr.line(Tr.t("Slot") + " " + (dv.names[index] || index + 1) + " · " + (st.s.gb || "?") + " GB")
                value: st.s.maker || F.DASH
                sub: F.join([st.s.type && st.s.speed ? st.s.type + "-" + st.s.speed : st.s.type || "", Tr.t(st.s.form || "")])
            }
        }
    }
    DLabel {
        id: lSpeed
        ly: dv.y0 + dv.n * dv.step - (dv.n > 2 ? 10 : 40); px: dv.x0 + dv.sw; py: dv.y0 + (dv.n - 1) * dv.step + dv.sh * 0.8
        delay: 1000 + dv.n * 100; name: "Speed"; valueColor: Tokens.accent
        value: dv.n && dv.sticks[0].speed ? dv.sticks[0].speed + " MT/s" : F.DASH
        sub: F.join([dv.n ? dv.sticks[0].type : "", dv.n > 1 && dv.channels() > 1 ? Tr.t("two sticks together (faster)") : dv.n === 1 ? Tr.t("one stick alone") : ""])
    }
}
