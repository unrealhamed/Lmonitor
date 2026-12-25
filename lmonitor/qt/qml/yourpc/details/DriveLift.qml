import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F
import "../lift.js" as L

// A drive taken out of its place: a stick under its label (NVMe, SATA M.2) or a metal case (SATA SSD, hard disk) with what is
// inside. The coloured part is the space that is taken. A drive Windows does not name stays closed: nothing says what is in it.
Opened {
    id: dr
    readonly property string kind: rig.part
    readonly property var dd: scene.liftDrive(kind) || ({})
    readonly property var dl: scene.driveLive(dd)
    readonly property bool m2: kind === "nvme" || kind === "m2sata"
    readonly property bool hdd: kind === "hdd"
    readonly property bool shut: kind === "drive"
    readonly property real rd: dl.read || 0
    readonly property real wr: dl.write || 0
    readonly property real most: ({nvme: 2400, hdd: 140})[kind] || 550             // MB/s that count as "busy" for the picture only
    readonly property real busy: Math.min(1, Math.max(rd, wr) / most)
    readonly property bool quiet: rd < 1 && wr < 1
    readonly property real size: dd.size_gb ? dd.size_gb / 1.0737 : 0              // as Windows counts
    readonly property bool known: size > 0 && F.known(dl.free_gb)
    readonly property real taken: known ? L.cl(1 - dl.free_gb / size) : 0
    readonly property real fill: taken * shown
    readonly property color fillC: Motion.mix(Tokens.ypDie, Tokens.cyan, Tokens.light ? 0.85 : 0.7)
    readonly property color hotC: Motion.mix(Tokens.ypDie, Tokens.ypHeat, 0.12 + 0.4 * busy)
    // a box is drawn in units of its own (parts/DriveBox.qml)
    readonly property real vw: hdd ? 146 : 150
    readonly property real k: m2 ? 1 : box[2] / vw
    readonly property real vh: m2 ? 16 : box[3] / k
    function vt(i, x, y, h) { return at(i, box[0] + x * k, box[1] + y * k, (h || 0) * k) }
    readonly property var disc: [vh * 0.435 + 7, vh / 2, vh * 0.435]
    readonly property var pin: [vw * 0.735, vh * 0.8]
    readonly property var chips: { var a = vw * 0.3 + 7, h = vh / 2 - 20; return [[a, 15, 26, h], [a + 31, 15, 26, h], [a, vh / 2 + 5, 26, h], [a + 31, vh / 2 + 5, 26, h]] }
    readonly property var ctrl: [vw * 0.3 + 70, vh / 2 - 9, 20, 18]

    board: m2; round: m2 ? 6 : 12; grow: m2 ? [14, 15] : [12, 12]
    ys: laptop ? [52, 166, 280, 394] : [128, 252, 372, 500]
    of: shut ? [0, 0, 0, 4] : [0, 1, 1, 4]
    from: shut ? 0 : 1

    component InBox: Item { x: dr.box[0]; y: dr.box[1]; scale: dr.k; transformOrigin: Item.TopLeft }
    component Screw: Rectangle { property real cx: 0; property real cy: 0; property real q: 3; x: cx - q; y: cy - q; width: 2 * q; height: 2 * q; radius: q; color: Tokens.ypFinL
                                 Rectangle { anchors.centerIn: parent; width: parent.q * 0.84; height: width; radius: width / 2; color: Tokens.ypHole } }
    // the contacts of a drive with a cable: a short row and a long one
    function plug(x, y, w, h) { var s = "", st = h / 15.6; for (var i = 0; i < 14; ++i) s += D.rect(x, y + (i + (i >= 5 ? 1.6 : 0.3)) * st, w, st * 0.58); return s }

    place: [
        Item {
            visible: dr.m2; x: dr.box[0]; y: dr.box[1]
            Rectangle { width: 100; height: 16; radius: 2; color: Tokens.ypSlot; border.width: 0.6; border.color: Tokens.ypEdge }
            Rectangle { x: 92; y: -1.5; width: 8; height: 19; radius: 1.4; color: Tokens.ypPartHi; border.width: 0.5; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypCuHi; d: D.row(93, 1, 4.5, 0.75, 10, 1.45, true, 2) }
            Screw { cx: 4; cy: 8; q: 2.6 }
        },
        InBox {
            visible: !dr.m2
            Rectangle { width: dr.vw; height: dr.vh; radius: 5; color: Tokens.ypSlot; border.width: 0.8; border.color: Tokens.ypEdge }
            Sketch { stroke: Tokens.ypTrace; sw: 1.4; d: { var s = ""; for (var x = 26; x < dr.vw - 28; x += 14) s += "M" + x + ",10 V" + (dr.vh - 10) + " "; return s } }
            Rectangle { x: dr.vw - 11; y: dr.vh * 0.16; width: 8; height: dr.vh * 0.68; radius: 1.5; color: Tokens.ypPartHi; border.width: 0.6; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypCuHi; d: dr.plug(dr.vw - 9.4, dr.vh * 0.2, 4.6, dr.vh * 0.6) }
            Screw { cx: 9; cy: 9 } Screw { cx: 9; cy: dr.vh - 9 } Screw { cx: dr.vw - 20; cy: 9 } Screw { cx: dr.vw - 20; cy: dr.vh - 9 }
        }
    ]

    // ---- what goes in and out: between its contacts and its place, and inside it
    readonly property var gate: { var x = m2 ? 97 : vw - 7, a = vt(1, x, m2 ? 8 : vh), b = vt(4, x, m2 ? 8 : vh * 0.2); return [[a[0], a[1] + (m2 ? 10 : 4)], [b[0], b[1] - 4]] }
    readonly property var inside: m2 ? [38, 70, 96].map(function (x) { return dr.vt(1, x, 8, 2) })
                                : hdd ? [vt(1, disc[0] + disc[2] * 0.6, disc[1] - disc[2] * 0.42, 9), vt(1, pin[0], pin[1], 9), vt(1, vw - 10, pin[1] - 4, 9)]
                                : [vt(1, chips[1][0] + 13, chips[1][1] + chips[1][3] - 4, 9), vt(1, ctrl[0] + 10, ctrl[1] + 9, 9), vt(1, vw - 10, ctrl[1] + 9, 9)]
    function side(a, dx) { return a.map(function (p) { return [p[0] + dx, p[1]] }) }
    component Flow: Airflow { property bool on: false; property real v: 0; reach: 999; speed: 0.3 + 0.7 * Math.min(1, v); duration: 1; reveal: on ? dr.alive * Math.max(0.6, Math.min(1, v)) : 0 }
    Flow { d: dr.line(dr.side(dr.gate, -7)); color: Tokens.cyan; count: 5; on: dr.rd >= 1; v: dr.rd / dr.most; opacity: reveal * (dr.rig.hot < 0 || dr.rig.hot === 4 ? 1 : 0.3) }
    Flow { d: dr.line(dr.side(dr.gate, 7).reverse()); color: Tokens.orange; count: 5; on: dr.wr >= 1; v: dr.wr / dr.most; opacity: reveal * (dr.rig.hot < 0 || dr.rig.hot === 4 ? 1 : 0.3) }
    IdleDots { way: dr.gate; opacity: dr.quiet ? dr.alive * (dr.rig.hot < 0 || dr.rig.hot === 4 ? 1 : 0.3) : 0 }

    Level {
        rig: dr.rig; n: 1; show: dr.shut ? 0 : dr.near
        Slab {                              // ---- the stick
            visible: dr.m2; rig: dr.rig; box: dr.box; high: 2; r: 3; fill: Tokens.ypBody; line: Tokens.ypEdge; lw: L.mix(1, 0.45, dr.detail)
            Item {
                x: dr.box[0]; y: dr.box[1]
                Repeater {
                    model: [[4, 34, 0], [42, 24, 34]]
                    Rectangle { x: modelData[0]; y: 4; width: modelData[1]; height: 8; radius: 1; color: Tokens.ypDie; border.width: 0.35; border.color: Tokens.ypEdge; opacity: index ? dr.detail : 1
                                Rectangle { x: 0.3; y: 0.3; height: 7.4; radius: 0.8; color: dr.fillC; width: (parent.width - 0.6) * L.cl((dr.fill * 58 - modelData[2]) / modelData[1]) } }
                }
                Rectangle { opacity: dr.detail; x: 71; y: 3.5; width: 13; height: 9; radius: 1.2; color: dr.hotC; border.width: 0.5; border.color: Motion.mix(Tokens.ypEdge, Tokens.ypHeat, dr.busy) }
                Sketch { opacity: dr.detail; fill: Tokens.ypCopperA; d: D.row(94.5, 1.4, 5, 0.85, 9, 1.5, true, 2) }
                Sketch { opacity: dr.detail; stroke: Tokens.ypFinRail; sw: 0.4; d: "M66,6 h5 M84,6 h10 M66,8 h5 M84,8 h10 M66,10 h5 M84,10 h10" }
                DriveLed { x: 88; y: 2.4; width: 2.2; height: 2.2; radius: 1.1; dl: dr.dl }
            }
        }
        InBox {                             // ---- the inside of a box
            visible: !dr.m2
            Slab {
                rig: dr.rig; box: [0, 0, dr.vw, dr.vh]; high: L.mix(3, 9, dr.detail); r: 5; fill: Tokens.ypBody; line: Tokens.ypEdge; lw: 0.6
                Rectangle { x: 3.5; y: 3.5; width: dr.vw - 7; height: dr.vh - 7; radius: 3.5; color: Tokens.ypSlot; border.width: 0.5; border.color: Tokens.ypEdge }
                Item {                      // a hard disk: the platter, filled from its edge as Windows does; the arm that reads it
                    id: pl
                    visible: dr.hdd
                    readonly property real rr: dr.disc[2]
                    readonly property real r0: rr * 0.3
                    readonly property real ri: Math.sqrt(rr * rr - (rr * rr - r0 * r0) * dr.fill)
                    x: dr.disc[0]; y: dr.disc[1]
                    Sketch { d: D.circle(0, 0, pl.rr); stroke: Tokens.light ? "#8492A5" : "#59636F"; sw: 0.6
                             shade: ConicalGradient { GradientStop { position: 0; color: pl.a } GradientStop { position: 0.12; color: pl.b } GradientStop { position: 0.25; color: pl.a } GradientStop { position: 0.37; color: pl.b } GradientStop { position: 0.5; color: pl.a }
                                                      GradientStop { position: 0.62; color: pl.b } GradientStop { position: 0.75; color: pl.a } GradientStop { position: 0.87; color: pl.b } GradientStop { position: 1; color: pl.a } } }
                    readonly property color a: Tokens.light ? "#DBE2EA" : "#4A5360"
                    readonly property color b: Tokens.light ? "#AAB5C3" : "#2B323C"
                    Rectangle { visible: dr.fill > 0; x: -pl.rr; y: x; width: 2 * pl.rr; height: width; radius: pl.rr; color: "transparent"; border.width: pl.rr - pl.ri; border.color: Tokens.tint(Tokens.cyan, 0.58) }
                    Item {
                        id: turn
                        Sketch { stroke: Tokens.tint(Tokens.light ? "#FFFFFF" : "#DFE7F1", 0.5); sw: 0.8; d: D.arc(pl.rr * 0.52, 0, 43) + " " + D.arc(pl.rr * 0.69, 120, 43) + " " + D.arc(pl.rr * 0.86, 240, 43) }
                        Rectangle { x: -pl.r0; y: x; width: 2 * pl.r0; height: width; radius: pl.r0; color: Tokens.ypPartHi; border.width: 0.6; border.color: Tokens.ypEdge }
                        Sketch { fill: Tokens.ypDie; d: { var s = ""; for (var i = 0; i < 5; ++i) s += D.circle(Math.cos(i * 1.2566) * pl.r0 * 0.62, Math.sin(i * 1.2566) * pl.r0 * 0.62, 1); return s } }
                        Connections { target: Motion; enabled: dr.hdd && dr.up; function onStepped(dt) { turn.rotation = (turn.rotation + dt * (120 + 300 * dr.busy)) % 360 } }
                    }
                }
                Item {
                    visible: dr.hdd; x: dr.pin[0]; y: dr.pin[1]
                    readonly property real reach: Math.hypot(dr.disc[0] + pl.rr * 0.6 - dr.pin[0], dr.disc[1] - pl.rr * 0.43 - dr.pin[1])
                    Item {
                        // over the taken part while it works, almost still at the edge while it rests
                        rotation: Math.atan2(dr.disc[1] - pl.rr * 0.43 - dr.pin[1], dr.disc[0] + pl.rr * 0.6 - dr.pin[0]) * 180 / Math.PI + (dr.quiet ? 9 + 0.8 * Motion.wave(12) : 9 * Motion.wave(2.4) * Motion.wave(5.7, 0.2))
                        Sketch { fill: Tokens.ypFinL; stroke: Tokens.ypUnder; sw: 0.4; d: D.poly([[0, -4.4], [parent.parent.reach, -1.1], [parent.parent.reach, 1.1], [0, 4.4]]) }
                        Rectangle { x: parent.parent.reach - 2; y: -2; width: 4; height: 4; radius: 2; color: Motion.mix(Tokens.ypFinL, dr.wr > dr.rd ? Tokens.orange : Tokens.cyan, 0.35 + 0.65 * dr.busy) }
                    }
                    Rectangle { x: -6.4; y: -6.4; width: 12.8; height: 12.8; radius: 6.4; color: Tokens.ypPartHi; border.width: 0.8; border.color: Tokens.ypFinL
                                Rectangle { anchors.centerIn: parent; width: 4.4; height: 4.4; radius: 2.2; color: Tokens.ypDie } }
                }
                Item {                      // an SSD: a small board that fills only the half beside its plug
                    visible: !dr.hdd
                    Rectangle { x: dr.vw * 0.3; y: 9; width: dr.vw * 0.7 - 12; height: dr.vh - 18; radius: 3; color: dr.scene.boardC; border.width: 0.5; border.color: Tokens.ypEdge }
                    Screw { cx: 11; cy: 11; q: 2.6 } Screw { cx: 11; cy: dr.vh - 11; q: 2.6 }
                    Repeater { model: dr.chips
                               Rectangle { x: modelData[0]; y: modelData[1]; width: modelData[2]; height: modelData[3]; radius: 1.4; color: Tokens.ypDie; border.width: 0.4; border.color: Tokens.ypEdge
                                           Rectangle { x: 0.4; y: 0.4; height: parent.height - 0.8; radius: 1; color: dr.fillC; width: (parent.width - 0.8) * L.cl(dr.fill * 4 - index) } } }
                    Rectangle { x: dr.ctrl[0]; y: dr.ctrl[1]; width: 20; height: 18; radius: 1.6; color: dr.hotC; border.width: 0.6; border.color: Motion.mix(Tokens.ypEdge, Tokens.ypHeat, dr.busy) }
                }
                Rectangle { x: dr.vw - 10; y: dr.vh * 0.17; width: 8; height: dr.vh * 0.66; radius: 1.2; color: Tokens.ypDie }
                Sketch { fill: Tokens.ypCopperA; d: dr.plug(dr.vw - 8.4, dr.vh * 0.2, 5.4, dr.vh * 0.6) }
            }
        }
    }
    Flow { d: dr.line(dr.inside); color: Tokens.cyan; count: 4; on: !dr.shut && dr.rd >= 1; v: dr.rd / dr.most; opacity: reveal * (dr.rig.hot < 0 || dr.rig.hot === 1 ? 1 : 0.2) }
    Flow { d: dr.line(dr.inside.slice().reverse()); color: Tokens.orange; count: 4; on: !dr.shut && dr.wr >= 1; v: dr.wr / dr.most; opacity: reveal * (dr.rig.hot < 0 || dr.rig.hot === 1 ? 1 : 0.2) }
    IdleDots { way: dr.inside; opacity: dr.quiet && !dr.shut ? dr.alive * (dr.rig.hot < 0 || dr.rig.hot === 1 ? 0.9 : 0.2) : 0 }

    Level {                                 // ---- its label, or the lid of the box
        rig: dr.rig; n: 0; show: dr.m2 ? L.cl(dr.c.z * 2 - 0.6) : dr.near
        Slab {
            visible: dr.m2; rig: dr.rig; box: [dr.box[0] + 3, dr.box[1] + 2.4, 83, 11.2]; z0: 2.4; high: 0.7; r: 1.2; fill: Tokens.ypPartHi; line: Tokens.ypLineHi; lw: 0.4
            Row { x: dr.box[0] + 7; y: dr.box[1] + 4.6; spacing: 40; scale: 0.1; transformOrigin: Item.TopLeft       // sizes are whole numbers: written large, drawn small
                  Text { id: sz; text: F.size(dr.dd.size_gb); color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 50; font.weight: Font.Bold }
                  Text { anchors.baseline: sz.baseline; width: Math.min(implicitWidth, 720 - sz.width); elide: Text.ElideRight; text: dr.dd.model || ""; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 37; font.weight: Font.DemiBold } }
        }
        DriveBox { visible: !dr.m2; rig: dr.rig; at: dr.box; kind: dr.kind; z0: dr.shut ? 0 : 9; high: dr.shut ? (dr.laptop ? 5 : 6) : 3; label: dr.shut ? Tr.t("Drive") : dr.hdd ? "HDD" : "SSD"; sub: dr.kind === "ssd" ? "SATA" : "" }
    }

    readonly property string health: dl.health ? Tr.line(Tr.t("Health: ") + Tr.t(dl.health)) : ""
    words: [
        LiftTag { op: dr; i: 0; dot: dr.m2 ? dr.vt(0, 84, 8, 3) : dr.vt(0, dr.vw - 14, dr.vh * 0.5, dr.shut ? 6 : 12); name: dr.shut ? "Detected" : dr.m2 ? "Label" : "Lid"
                  value: F.size(dr.dd.size_gb) || F.DASH; sub: dr.shut ? Tr.t("Windows does not say what kind of drive this is") : dr.dd.model || "" },
        LiftTag { op: dr; i: dr.m2 ? 2 : 1; dot: dr.shut ? dr.vt(0, dr.vw - 30, dr.vh * 0.8, 6) : dr.m2 ? dr.vt(1, 30, 12, 2) : dr.hdd ? dr.vt(1, dr.disc[0] + dr.disc[2] * 0.8, dr.disc[1] - dr.disc[2] * 0.42, 9) : dr.vt(1, dr.chips[1][0] + 22, dr.chips[1][1] + 5, 9)
                  name: dr.shut ? "Storage" : dr.hdd ? "Platter" : "Memory chips"; valueColor: dr.known ? Tokens.cyan : Tokens.ypText
                  value: dr.known ? Tr.line(F.size(dr.size - dr.dl.free_gb) + Tr.t(" full")) : F.DASH; sub: dr.known ? Tr.line(F.size(dr.dl.free_gb) + Tr.t(" free")) : "" },
        LiftTag { op: dr; i: dr.m2 ? 1 : 2; dot: dr.shut ? dr.vt(0, dr.vw - 60, dr.vh * 0.9, 6) : dr.m2 ? dr.vt(1, 83, 6, 2) : dr.hdd ? dr.vt(1, dr.pin[0] + 3, dr.pin[1] - 3, 9) : dr.vt(1, dr.ctrl[0] + 17, dr.ctrl[1] + 15, 9)
                  name: dr.shut || dr.hdd ? "Temperature" : "Controller"; value: F.temp(dr.dl.temp); valueColor: Tokens.ypTemp(dr.dl.temp, "drive"); sub: dr.health },
        LiftTag { op: dr; i: 3; readonly property bool r: dr.rd >= dr.wr; readonly property bool any: F.known(dr.dl.read) || F.known(dr.dl.write)
                  dot: dr.m2 ? dr.vt(4, 99, 10, 0) : dr.vt(4, dr.vw - 5, dr.vh * 0.55, 0); name: dr.quiet ? "Right now" : r ? "Read" : "Write"
                  value: !any ? F.DASH : F.mbs(dr.quiet ? dr.rd + dr.wr : Math.max(dr.rd, dr.wr)); valueColor: dr.quiet ? Tokens.ypText : r ? Tokens.cyan : Tokens.orange
                  sub: !any ? "" : dr.quiet ? Tr.t("resting") : Tr.line(Tr.t(r ? "Write" : "Read") + " " + F.mbs(r ? dr.wr : dr.rd)) }
    ]
}
