import QtQuick
import Lmonitor
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F
import "../lift.js" as L

// The memory taken out of its slots: its chips fill up one after the other, a colour for each who uses it (the game, the
// biggest other program, the rest). How much is taken, never where it lies.
Opened {
    id: ra
    readonly property var lv: scene.lv
    readonly property var stv: scene.sticks
    readonly property var spots: laptop ? stv.slice(0, scene.slots).map(function (s, i) { return i }) : scene.filled
    readonly property int n: Math.max(1, spots.length)
    readonly property int per: laptop ? 4 : 8                               // chips drawn on one
    readonly property real total: lv.ram ? lv.ram.total : 0
    readonly property real used: lv.ram ? lv.ram.used : 0
    readonly property var by: lv.ram_by || []
    readonly property var seg: { var a = by.map(function (q) { return q.gb }), s = 0
                                 if (!a.length) return [used, 0, 0]
                                 a = a.map(function (v) { v = Math.min(v, used - s); s += v; return v }); return [a[0], a[1] || 0, Math.max(0, used - s)] }
    readonly property color full: Tokens.memTone(total ? used / total : 0, Tokens.ram)
    readonly property var cols: [by.length ? Tokens.accent : full, Tokens.ypRead, Tokens.ram]
    readonly property real cap: total / (n * per)                           // what one chip stands for
    readonly property real apart: L.io((rig.t / 2 - 0.42) / 0.45)            // a desktop's sticks turn their face to you
    function fx(i) { return 342 - (n * 53 - 9) / 2 + i * 53 }
    Component.onCompleted: backend.setRamOpen(true)
    Component.onDestruction: backend.setRamOpen(false)

    board: true; round: 6; from: 1; grow: laptop ? [12, 12] : [10, 10]
    ys: laptop ? [52, 138, 224, 310, 396] : [118, 220, 322, 424, 526]
    of: [1, 1, 1, 1, 4]
    areas: [[0, 0, 0, 0], laptop ? box : [fx(0), 74, n * 53 - 9, 142]]
    corners: laptop ? [[box[0] + 3, box[1] + box[3] - 3, box[0] + 3, box[1] + box[3] - 3], [box[0] + 107, box[1] + box[3] - 3, box[0] + 107, box[1] + box[3] - 3]]
                    : [[fx(0) + 2, 214, scene.slotX(spots[0] || 0) + 2, 84], [fx(n - 1) + 42, 214, scene.slotX(spots[n - 1] || 0) + 10, 84]]
    place: Repeater {
        model: ra.scene.slots
        Item {
            readonly property real x0: ra.laptop ? ra.box[0] : ra.scene.slotX(index)
            readonly property real y0: ra.box[1] + index * 24
            Rectangle { x: parent.x0; y: ra.laptop ? parent.y0 : 74; width: ra.laptop ? 110 : 12; height: ra.laptop ? 20 : 142; radius: 2.5; color: Tokens.ypSlot; border.width: 0.7; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypCopperB; d: ra.laptop ? D.row(parent.x0 + 5, parent.y0 + 15.6, 1.1, 2.2, 50, 2, false, 21) : D.row(parent.x0 + 4.6, 80, 2.8, 2.2, 33, 4, true, 17) }
            Sketch { fill: Tokens.ypFinL; d: ra.laptop ? D.rect(parent.x0 + 1, parent.y0 + 4, 2, 10) + D.rect(parent.x0 + 107, parent.y0 + 4, 2, 10) : D.rect(parent.x0 + 1.5, 70, 9, 6) + D.rect(parent.x0 + 1.5, 214, 9, 6) }
        }
    }

    component Chip: Rectangle {             // filled from its left, each part in its colour
        id: ch
        property int j: 0
        radius: 1.5; color: Tokens.ypDie; border.width: 0.35; border.color: Tokens.tint(Tokens.ypEdge, ra.detail)
        function level(v) { return ra.cap > 0 ? L.cl((v * ra.shown - j * ra.cap) / ra.cap) : 0 }
        Repeater {
            model: ra.shown > 0 ? 3 : 0
            Rectangle {
                readonly property real a: ch.level(index ? index > 1 ? ra.seg[0] + ra.seg[1] : ra.seg[0] : 0)
                readonly property real b: ch.level(ra.seg[0] + (index ? ra.seg[1] : 0) + (index > 1 ? ra.seg[2] : 0))
                visible: b > a; x: 0.3 + a * (ch.width - 0.6); y: 0.3; width: (b - a) * (ch.width - 0.6); height: ch.height - 0.6; radius: 1
                color: Motion.mix(Tokens.ypDie, Tokens.light && index === 2 ? Tokens.ypPartHi : ra.cols[index], Tokens.light ? 0.92 : 0.8)
            }
        }
    }
    Level {
        rig: ra.rig; n: 1; visible: opacity > 0.004 && ra.laptop
        Repeater {
            model: ra.laptop ? ra.n : 0
            Slab {
                id: st
                readonly property int s: index
                rig: ra.rig; box: [ra.box[0], ra.box[1] + index * 24, 110, 20]; high: 2.4; r: 3; fill: Tokens.ypBody; line: Tokens.ypEdge; lw: L.mix(1, 0.5, ra.detail)
                Sketch { opacity: ra.detail; visible: opacity > 0; fill: Tokens.ypCopperA; d: D.row(st.box[0] + 5, st.box[1] + 17.2, 1.1, 2.4, 50, 2, false, 21) }
                Repeater { model: 4
                           Chip { x: st.box[0] + 6 + index * 26; y: st.box[1] + 4; width: 20; height: 12; j: st.s * 4 + index } }
            }
        }
    }
    Level {
        rig: ra.rig; n: 1; visible: opacity > 0.004 && !ra.laptop
        Repeater {
            model: ra.laptop ? 0 : ra.spots
            Item {
                id: sd
                readonly property int s: index
                readonly property real x0: ra.scene.slotX(modelData)
                readonly property real w: L.mix(12, 44, ra.apart)
                Item {
                    x: L.mix(sd.x0, ra.fx(sd.s), ra.apart); visible: ra.apart > 0
                    transform: Scale { xScale: sd.w / 44 }
                    Slab {
                        rig: ra.rig; box: [0, 74, 44, 142]; z0: 2.4; high: 3; r: 2.5; fill: Tokens.ypBody; line: Tokens.ypEdge; lw: 0.8
                        Sketch { fill: Tokens.ypCopperA; d: D.row(1, 77, 4.4, 2.5, 35, 3.95, true, 18) }
                        Repeater { model: 8
                                   Chip { x: 10.6; y: 79 + index * 17 + (index > 3 ? 2 : 0); width: 27.3; height: 13; j: sd.s * 8 + index } }
                    }
                }
                RamEdge { rig: ra.rig; visible: opacity > 0; opacity: 1 - L.cl(ra.apart * 1.6); transform: Translate { x: L.mix(0, ra.fx(sd.s) + 16 - sd.x0, ra.apart) }
                          xx: sd.x0; part: ra.total ? ra.used / ra.total : 0; tone: ra.full }
            }
        }
    }
    Level {                                                // its metal cover goes up and away
        rig: ra.rig; n: 0; visible: opacity > 0.004 && !ra.laptop; show: L.cl((ra.rig.t / 2 - 0.45) * 4) * (1 - L.cl((ra.rig.t / 2 - 0.72) * 5))
        Repeater { model: ra.laptop ? 0 : ra.spots
                   Slab { rig: ra.rig; box: [L.mix(ra.scene.slotX(modelData), ra.fx(index), ra.apart), 74, L.mix(12, 44, ra.apart), 142]; z0: 8; high: 2; r: 4; fill: Tokens.light ? "#D5DCE5" : "#39424F"; line: Tokens.ypEdge; lw: 0.8 } }
    }

    function spot(v, o) {                   // on the picture: where this many GB are reached (o: a little higher or lower, so two lines never lie on each other)
        var q = cap > 0 ? L.cl(v / cap, 0, n * per - 0.01) : 0, i = Math.floor(q / per), k = Math.floor(q % per)
        return laptop ? at(1, box[0] + 6 + k * 26 + (q % 1) * 20, box[1] + i * 24 + 10 + o, 2.4) : at(1, fx(i) + 10.6 + (q % 1) * 27, 85 + k * 17 + (k > 3 ? 2 : 0) + o, 6)
    }
    readonly property real free: Math.max(0, total - used)
    readonly property var none: ({name: "", gb: null})
    readonly property bool play: by.length > 0 && by[0].game === true
    words: [
        LiftTag { op: ra; i: 0; mine: ra.by.length > 0; dot: ra.spot(ra.seg[0] * 0.92, -4.5); name: ra.play ? "Game" : (ra.by[0] || ra.none).name; value: F.gb((ra.by[0] || ra.none).gb); valueColor: ra.cols[0]
                  sub: ra.play ? ra.by[0].name : Tr.t("Uses the most RAM now") },
        LiftTag { op: ra; i: 1; mine: ra.by.length > 1; dot: ra.spot(ra.seg[0] + ra.seg[1] * 0.6, -1.5); name: (ra.by[1] || ra.none).name; value: F.gb((ra.by[1] || ra.none).gb); valueColor: ra.cols[1]
                  sub: Tr.t(ra.play ? "The biggest other program" : "The second biggest") },
        LiftTag { op: ra; i: 2; dot: ra.spot(ra.seg[0] + ra.seg[1] + ra.seg[2] * 0.6 - (ra.by.length ? 0 : ra.seg[0] * 0.3), 1.5); name: ra.by.length ? "The rest" : "In use"; value: ra.lv.ram ? F.gb(ra.by.length ? ra.seg[2] : ra.used) : F.DASH
                  valueColor: ra.by.length ? Tokens.ram : ra.full; sub: ra.by.length ? Tr.t("Windows and small programs") : "" },
        LiftTag { op: ra; i: 3; dot: ra.spot(ra.used + ra.free * 0.75, 4.5); name: "Free"; value: ra.lv.ram ? F.gb(ra.free) : F.DASH; valueColor: Tokens.memTone(ra.total ? ra.used / ra.total : 0, Tokens.ypText)
                  sub: !ra.total ? "" : Tr.t(ra.used / ra.total >= Tokens.memLimits[1] ? "Little room is left" : "There is enough room") },
        LiftTag { op: ra; i: 4; dot: ra.laptop ? ra.at(4, ra.box[0] + 108, ra.box[1] + 34, 0) : ra.at(4, ra.scene.slotX(ra.scene.slots - 1) + 8, 190, 3); name: "RAM slots"
                  value: Tr.line(ra.spots.length + " / " + ra.scene.slots + Tr.t(" used"))
                  sub: { var e = ra.scene.slots - ra.spots.length; return e > 0 ? Tr.line(e + Tr.t(e === 1 ? " empty slot" : " empty slots")) : Tr.t("No empty slot") } }
    ]
}
