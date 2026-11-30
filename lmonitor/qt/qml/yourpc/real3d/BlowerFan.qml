import QtQuick
import QtQuick3D

// A laptop blower fan: bottom and top covers with round intakes, the wall around it (open where
// the air leaves toward the fins: a0..a1 is the closed part), 59 curved blades, the hub with its
// sticker. angle: how far it has turned (from the real speed). topLift: the cover lifts (opened).
Node {
    id: bf
    property var mats
    property real rr: 42
    property real a0: 0
    property real a1: 270
    property real angle: 0
    property real topLift: 0
    readonly property real r1: rr - 4.5
    Part { y: 4.9; s: ({kind: "shroud", R: bf.rr + 1, hole: bf.rr * 0.52, e: 3}); materials: mats ? mats.plasticDark : [] }
    Part { y: 12.7 + bf.topLift; s: ({kind: "shroud", R: bf.rr + 1, hole: bf.rr * 0.66, e: 3}); materials: mats ? mats.plasticDark : [] }
    Part { y: 5.3; materials: mats ? mats.plasticDark : []
           s: ({kind: "lathe", prof: [[bf.rr - 1.4, 0], [bf.rr - 0.4, 0], [bf.rr - 0.4, 0], [bf.rr - 0.4, 7.2], [bf.rr - 0.4, 7.2], [bf.rr - 1.4, 7.2], [bf.rr - 1.4, 7.2], [bf.rr - 1.4, 0]],
                seg: 64, a0: bf.a0, a1: bf.a1}) }
    Node {
        y: 8.8
        eulerRotation.y: -bf.angle
        Part { s: ({kind: "blades", n: 59, r0: bf.rr * 0.33, r1: bf.r1, h: 6.8, th: 0.42, sweep: 40}); materials: mats ? mats.blade : [] }
        Part { y: -3.6; s: ({kind: "lathe", prof: [[0, 0], [bf.r1 + 0.3, 0], [bf.r1 + 0.3, 0], [bf.r1 + 0.3, 0.5], [bf.r1 + 0.3, 0.5], [0, 0.5]], seg: 64}); materials: mats ? mats.blade : [] }
        Part { y: -3.6; materials: mats ? mats.blade : []
               s: ({kind: "lathe", prof: [[0, 0], [bf.rr * 0.34, 0], [bf.rr * 0.34, 0], [bf.rr * 0.34, 6.2], [bf.rr * 0.31, 7.1], [bf.rr * 0.26, 7.4], [0, 7.4]], seg: 48}) }
        Decal { y: 3.85; w: bf.rr * 0.5; d: bf.rr * 0.5; tex: "tex/fan.png"; rough: 0.55 }
    }
}
