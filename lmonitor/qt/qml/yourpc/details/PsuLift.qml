import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F
import "../lift.js" as L

// The power supply without its lid: what is usually inside, and the two cables whose power is really measured - by the
// processor and the graphics card themselves. Most power supplies tell nothing about themselves.
Opened {
    id: ps
    readonly property real px: box[0]
    readonly property real py: box[1]
    readonly property var own: scene.psuL
    readonly property var cw: scene.cpuL.power
    readonly property var gw: scene.hasGpu ? scene.gpuL.power : null
    readonly property color wire: Tokens.light ? "#7E8B9E" : "#05070A"
    readonly property color wireHi: Tokens.light ? "#C3CCD8" : "#39424F"
    readonly property color block: Tokens.light ? "#46536A" : "#0A0D11"

    round: 10; ys: [130, 288, 444, 536]; of: [0, 1, 4, 4]
    place: [
        Rectangle { x: ps.px; y: ps.py; width: ps.box[2]; height: ps.box[3]; radius: 6; color: Tokens.ypSlot; border.width: 1; border.color: Tokens.ypEdge },
        Rectangle { x: ps.px + 14; y: ps.py + 12; width: ps.box[2] - 28; height: 10; radius: 3; color: Tokens.light ? "#C3CAD4" : "#1A1F27" },
        Rectangle { x: ps.px + 14; y: ps.py + ps.box[3] - 22; width: ps.box[2] - 28; height: 10; radius: 3; color: Tokens.light ? "#C3CAD4" : "#1A1F27" },
        Repeater {
            model: [["CPU", 40, 4], ["GPU", 80, 6]]
            Item {
                id: run
                readonly property var w: index ? ps.gw : ps.cw
                readonly property real yy: ps.py + modelData[1]
                readonly property int n: modelData[2]
                readonly property real x2: ps.px + ps.box[2] - 34
                readonly property real half: n * 2.5 + 4
                readonly property string d: { var s = ""; for (var j = 0; j < n; ++j) { var o = (j - (n - 1) / 2) * 4.6, x = ps.px, y = yy
                    s += "M" + (x + 26) + "," + D.f(y + o) + " C" + (x + 70) + "," + D.f(y + o) + " " + (x + 74) + "," + D.f(y + o * 0.55 - 7) + " " + (x + ps.box[2] * 0.48) + "," + D.f(y + o * 0.62)
                       + " C" + (x + ps.box[2] * 0.62) + "," + D.f(y + o * 0.7 + 7) + " " + (x2 - 44) + "," + D.f(y + o) + " " + x2 + "," + D.f(y + o) + " " } return s }
                visible: opacity > 0; opacity: L.cl((ps.c.lift - 0.5) * 2.5) * (index && !ps.scene.hasGpu ? 0 : 1)
                Slab { rig: ps.rig; box: [ps.px + 10, run.yy - run.half, 16, 2 * run.half]; z0: 2; high: 7; r: 2; fill: ps.block; line: Tokens.ypEdge; lw: 0.8 }
                Item {
                    y: -6 * ps.rig.rise
                    Sketch { d: run.d; stroke: ps.wire; sw: 4.2 }
                    Sketch { d: run.d; stroke: ps.wireHi; sw: 2.6 }
                    Sketch { d: run.d; stroke: Tokens.tint(Tokens.ypWarm, F.known(run.w) ? 0.28 + 0.4 * Math.min(1, run.w / 200) : 0.1); sw: 1 }
                    Airflow { reach: 999; color: Tokens.light ? "#8A5A00" : "#FFD27A"; count: F.known(run.w) ? Math.max(2, Math.min(9, Math.round(run.w / 34))) : 0; duration: F.known(run.w) ? 1 / (0.2 + Math.min(320, run.w) / 520) : 5; reveal: F.known(run.w) ? ps.alive : 0
                              d: "M" + (ps.px + 28) + "," + run.yy + " C" + (ps.px + 70) + "," + (run.yy - 7) + " " + (ps.px + 74) + "," + (run.yy - 5) + " " + (ps.px + ps.box[2] * 0.48) + "," + run.yy + " C" + (ps.px + ps.box[2] * 0.62) + "," + (run.yy + 7) + " " + (run.x2 - 44) + "," + run.yy + " " + run.x2 + "," + run.yy }
                }
                Slab { rig: ps.rig; box: [run.x2, run.yy - run.half, 30, 2 * run.half]; z0: 2; high: 9; r: 2.5; fill: Tokens.light ? "#46536A" : "#12161C"; line: Tokens.light ? "#2F3A4C" : "#7A8698"; lw: 0.9
                       Sketch { fill: Tokens.ypCopperA; d: D.row(run.x2 + 20, run.yy - (run.n - 1) * 2.3 - 1.4, 6, 2.8, run.n, 4.6, true) }
                       Text { x: run.x2 + 1; y: run.yy - 5; width: 19; height: 10; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: modelData[0]; color: Tokens.light ? "#E8EBF0" : "#C7CDD8"; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.Bold } }
            }
        }
    ]

    component Can: Slab { id: can; property color cap: "transparent"; rig: ps.rig; z0: 4; r: box[2] / 2
                          Rectangle { x: can.box[0] + 4; y: can.box[1] + 4; width: can.box[2] - 8; height: width; radius: width / 2; color: can.cap } }
    Level {
        rig: ps.rig; n: 1
        Slab { rig: ps.rig; box: ps.box; high: 14; r: 6; fill: Tokens.light ? "#C6CFDA" : "#1C2129"; line: Tokens.light ? "#66748A" : "#59636F"; lw: 1.2
               Rectangle { x: ps.px + 5; y: ps.py + 5; width: ps.box[2] - 10; height: ps.box[3] - 10; radius: 3; color: Tokens.light ? "#DDE8E2" : "#0F1D19"; border.width: 0.9; border.color: Tokens.ypPcbLine } }
        Repeater { model: [12, 96]          // two coolers of metal
                   Slab { id: sink; rig: ps.rig; box: [ps.px + 58, ps.py + modelData, 110, 13]; z0: 4; high: 26; r: 2; fill: Tokens.light ? "#AEB9C7" : "#39424F"; side: Tokens.light ? "#66748A" : "#1C222B"; line: Tokens.ypEdge; lw: 0.9
                          Sketch { fill: Tokens.light ? "#66748A" : "#7A8698"; d: D.fins(sink.box[0] + 3, sink.box[1] + 2, 104, 9, 4, 1.3, true) } } }
        Slab { rig: ps.rig; box: [ps.px + 92, ps.py + 34, 48, 52]; z0: 4; high: 24; r: 4; fill: Tokens.light ? "#E8C46A" : "#8F6F22"; side: Tokens.light ? "#A07A24" : "#5C4714"; line: Tokens.light ? "#8A6A1C" : "#D9AE45"        // the transformer
               Rectangle { x: ps.px + 92; y: ps.py + 42; width: 48; height: 8; color: Tokens.ypCopperB } Rectangle { x: ps.px + 92; y: ps.py + 70; width: 48; height: 8; color: Tokens.ypCopperB }
               Rectangle { x: ps.px + 104; y: ps.py + 34; width: 24; height: 52; radius: 2; color: Tokens.light ? "#5B6574" : "#20262F" } }
        Repeater { model: [36, 80]          // big capacitors
                   Can { box: [ps.px + 17, ps.py + modelData - 17, 34, 34]; high: 30; fill: Tokens.light ? "#56647A" : "#2A313B"; side: Tokens.light ? "#3A4655" : "#161B22"; line: Tokens.light ? "#3A4655" : "#7A8698"; cap: Tokens.light ? "#D5DCE5" : "#8B96A5"
                         Sketch { stroke: Tokens.light ? "#8492A5" : "#59636F"; sw: 1.1; d: "M" + (ps.px + 26) + "," + (ps.py + modelData) + " h16 M" + (ps.px + 34) + "," + (ps.py + modelData - 8) + " v16" } } }
        Repeater { model: [44, 76]          // coils of copper
                   Can { box: [ps.px + 152, ps.py + modelData - 12, 24, 24]; high: 14; fill: Tokens.ypCopperA; side: Tokens.ypCopperB; line: Tokens.ypCuEdge
                         Rectangle { x: ps.px + 159.2; y: ps.py + modelData - 4.8; width: 9.6; height: 9.6; radius: 4.8; color: Tokens.light ? "#DDE8E2" : "#0F1D19" } } }
        Repeater { model: 8
                   Can { box: [ps.px + 183 + (index % 2) * 13, ps.py + 29 + Math.floor(index / 2) * 17, 10, 10]; high: 16; fill: Tokens.light ? "#8492A5" : "#59636F"; side: Tokens.light ? "#56647A" : "#2A313B"; line: Tokens.ypEdge; lw: 0.7 } }
        Slab { rig: ps.rig; box: [ps.px + ps.box[2] - 22, ps.py + 20, 12, ps.box[3] - 40]; z0: 4; high: 12; r: 2; fill: ps.block; line: Tokens.ypEdge; lw: 0.9 }
    }
    Level {
        rig: ps.rig; n: 0
        PsuBox { rig: ps.rig; box: ps.box; z0: 20 * L.cl(ps.c.lift * 3); high: L.mix(14, 5, L.cl(ps.c.lift * 3)) }
        PsuBox.Front { box: ps.box; rps: ps.scene.psuRps; transform: Translate { y: -(ps.c.lift > 0 ? L.mix(14, 25, L.cl(ps.c.lift * 3)) : 14) * ps.rig.rise } }
    }
    words: [
        LiftTag { op: ps; i: 0; dot: ps.at(0, ps.px + ps.box[2] - 10, ps.py + 60, 25); name: "Lid and fan"; value: ps.own && F.known(ps.own.fan) ? F.rpm(ps.own.fan) : F.DASH; sub: ps.own && F.known(ps.own.fan) ? "" : Tr.t("This fan reports no speed") },
        LiftTag { op: ps; i: 1; dot: ps.at(1, ps.px + ps.box[2] - 16, ps.py + 60, 16); name: "Inside it"; value: ps.own && F.known(ps.own.out_w) ? Tr.line(Tr.t("Gives now") + " " + ps.own.out_w + " W") : Tr.t("Prepares the power"); sub: Tr.t("The usual inside; not of your model") },
        LiftTag { op: ps; i: 2; dot: ps.at(4, ps.px + ps.box[2] - 7, ps.py + 40, 11); name: "What the CPU takes"; valueColor: F.known(ps.cw) ? Tokens.ypWarm : Tokens.ypText; value: F.watts(ps.cw); sub: Tr.t(F.known(ps.cw) ? "The CPU's own number" : "administrator rights are needed") },
        LiftTag { op: ps; i: 3; mine: ps.scene.hasGpu; dot: ps.at(4, ps.px + ps.box[2] - 7, ps.py + 80, 11); name: "What the GPU takes"; valueColor: F.known(ps.gw) ? Tokens.ypWarm : Tokens.ypText; value: F.watts(ps.gw); sub: Tr.t(F.known(ps.gw) ? "The card's own number" : "Not reported") }
    ]
}
