import QtQuick
import Lmonitor
import "../../components"
import "../parts"
import "../fmt.js" as F

// Laptop battery opened up: its cells fill to the charge level (with a slow wave on top),
// and energy runs from the charger into the battery while it charges, or from the battery
// to the rest of the laptop while it runs on battery.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [10, 110, 800, 330]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var b: lv.battery || ({})
    readonly property var bd: hw.battery || ({})
    readonly property real pct: F.known(b.pct) ? b.pct : 0
    // Windows does not say if a plugged-in battery is really charging (many laptops hold it at
    // 80%): only a reported charge rate counts
    readonly property bool charging: b.plugged === true && F.known(b.rate_w) && b.rate_w > 0
    readonly property bool draining: b.plugged === false

    property real fill: 0
    readonly property var labels: [lSys, lIn, lHealth]
    function enter() { fillAnim.restart(); for (var j = 0; j < labels.length; ++j) labels[j].show() }
    function leave() { fillAnim.stop(); emptyAnim.restart(); for (var j = 0; j < labels.length; ++j) labels[j].hide() }
    SequentialAnimation { id: fillAnim
        ScriptAction { script: dv.fill = 0 }
        PauseAnimation { duration: Motion.reduced ? 0 : 500 }
        NumberAnimation { target: dv; property: "fill"; to: 1; duration: Motion.reduced ? 1 : 1100; easing.type: Easing.OutCubic } }
    NumberAnimation { id: emptyAnim; target: dv; property: "fill"; to: 0; duration: 400; easing.type: Easing.InCubic }

    // ---- charger, wires, the rest of the laptop
    Rectangle { x: 20; y: 176; width: 46; height: 28; radius: 6; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLineHi; opacity: dv.b.plugged ? 1 : 0.4 }
    Text { x: 0; y: 214; width: 86; horizontalAlignment: Text.AlignHCenter; text: Tr.rtl ? Tr.t("Charger") : "CHARGER"; color: Tokens.ypCaps
           font.family: Tokens.font; font.pointSize: 7.125; font.weight: Font.Bold; font.letterSpacing: Tr.rtl ? 0 : 1 }
    Text { x: 0; y: 230; width: 86; horizontalAlignment: Text.AlignHCenter; text: dv.b.plugged === undefined ? "" : Tr.t(dv.b.plugged ? "plugged in" : "not plugged in")
           color: dv.b.plugged ? Tokens.accent : Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold }
    Sketch { d: "M66,190 C120,190 160,200 220,200 L300,200 L300,252 M300,200 C360,200 420,160 520,160"; stroke: Tokens.light ? "#CBD1D9" : "#1D232B"; sw: 5 }
    Rectangle { x: 520; y: 136; width: 70; height: 48; radius: 8; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLineHi }
    Text { x: 520; y: 154; width: 70; horizontalAlignment: Text.AlignHCenter; text: Tr.rtl ? Tr.t("Laptop") : "SYSTEM"; color: Tokens.light ? "#2B3440" : "#C7CDD8"
           font.family: Tokens.font; font.pixelSize: 9; font.weight: Font.Bold }

    // ---- the pack and its cells
    Rectangle { x: 108; y: 248; width: 396; height: 154; radius: 16; color: Tokens.light ? "#E6EAF0" : "#161B22"; border.width: 1; border.color: Tokens.light ? "#A8B1BD" : "#4A5260" }
    Repeater {
        model: 4
        Item {
            readonly property real cx0: 120 + index * 96
            Rectangle { x: parent.cx0; y: 260; width: 84; height: 130; radius: 12; color: Tokens.light ? "#F3F5F8" : "#12161D"; border.width: 1; border.color: Tokens.ypLineHi }
            Item {
                id: inner
                x: parent.cx0 + 4; y: 264; width: 76; height: 122; clip: true
                readonly property real level: inner.height * dv.pct / 100 * dv.fill
                Rectangle { x: 0; y: inner.height - inner.level; width: inner.width; height: inner.level + 2
                            color: Tokens.accentA(0.85); radius: 0 }
                // the wave on top of the charge (moves only while on screen)
                Sketch {
                    id: wave
                    property real off: -index * 19
                    x: off - 76; y: inner.height - inner.level - 4
                    visible: inner.level > 2
                    d: "M0,4 q19,-7 38,0 t38,0 t38,0 t38,0 t38,0 t38,0 v8 h-228 z"
                    fill: Qt.rgba(0.72, 1, 0.9, 0.55)
                    Connections { target: Motion; enabled: wave.visible
                                  function onStepped(dt) { wave.off = (wave.off + dt * 76 / 2.4) % 76 } }
                }
            }
            Text { x: parent.cx0; y: 364; width: 84; horizontalAlignment: Text.AlignHCenter; text: Tr.line(Tr.t("Cell") + " " + (index + 1))
                   color: dv.pct > 20 ? "#06120D" : Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.ExtraBold; opacity: dv.fill }
        }
    }
    Sketch { d: "M300,300 l-14,26 h12 l-6,22 l22,-30 h-13 l7,-18 z"; fill: "#06120D"; opacity: dv.charging ? 0.525 + 0.225 * Motion.wave(2.4) : 0 }

    // ---- energy on the move
    Airflow { d: "M40,190 C120,190 160,200 220,200 L300,200"; count: 6; duration: 1.4; cool: Tokens.accent; warm: Tokens.accent
              visible: !Motion.reduced && dv.b.plugged === true; reveal: dv.fill }
    Airflow { d: "M300,200 L300,252"; count: 3; duration: 0.8; cool: Tokens.accent; warm: Tokens.accent
              visible: !Motion.reduced && dv.charging; reveal: dv.fill }
    Airflow { d: "M300,252 L300,200"; count: 3; duration: 0.8; cool: Tokens.ypWarm; warm: Tokens.ypWarm
              visible: !Motion.reduced && dv.draining; reveal: dv.fill }
    Airflow { d: "M300,200 C360,200 420,160 520,160"; count: 4; duration: 1.6; cool: Tokens.ypWarm; warm: Tokens.ypWarm
              visible: !Motion.reduced && dv.b.plugged !== undefined; reveal: dv.fill }

    DLabel { id: lSys; ly: 150; px: 590; py: 160; lx: 630; delay: 1000; name: "Power source"; valueColor: Tokens.ypWarm
             value: dv.b.plugged === undefined ? F.DASH : Tr.t(dv.b.plugged ? "Charger" : "Battery")
             sub: dv.draining && dv.b.secs_left ? Tr.line(Tr.t(F.duration(dv.b.secs_left)) + Tr.t(" left")) : "" }
    DLabel { id: lIn; ly: 290; px: 504; py: 300; lx: 630; delay: 1100; valueColor: Tokens.accent
             name: dv.draining ? "From the battery" : "Into the battery"
             value: F.known(dv.b.rate_w) ? (dv.b.rate_w > 0 ? "+" : "") + Math.round(dv.b.rate_w) + " W" : F.pct(dv.b.pct)
             sub: F.known(dv.b.rate_w) ? Tr.line(F.pct(dv.b.pct) + (dv.charging ? Tr.t(" · charging") : "")) : dv.b.plugged === undefined ? "" : Tr.t(dv.b.plugged ? "plugged in" : "on battery") }
    DLabel { id: lHealth; ly: 390; px: 504; py: 380; lx: 630; delay: 1200; name: "Health"
             readonly property var h: F.batHealth(dv.b, dv.bd)
             value: F.known(h) ? h + "%" : F.DASH
             sub: dv.bd.full_wh && dv.bd.design_wh ? Tr.line(Math.round(dv.bd.full_wh) + Tr.t(" of ") + Math.round(dv.bd.design_wh) + " Wh" + (F.known(dv.bd.cycles) ? " · " + dv.bd.cycles + Tr.t(" times charged") : ""))
                                                 : Tr.t("administrator rights are needed") }
}
