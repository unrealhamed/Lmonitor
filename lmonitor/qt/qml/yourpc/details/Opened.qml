import QtQuick
import Lmonitor
import "../parts"
import "../draw.js" as D
import "../lift.js" as L

// What RAM, a drive, the battery and the power supply share when they are taken out of the map (1.43.0, approved pictures
// docs/design/parts-lift.html, drives-lift.html, desktop-parts.html): the piece of the PC under them, thin lines to the place they
// go back into, and what lies under the pointer. Made when a part is opened, gone after.
Item {
    id: op
    property var scene
    property Item under                     // behind the map
    property Item front                     // in front of it
    property Item over                      // the words
    readonly property var rig: scene.rig
    readonly property var c: rig.c
    readonly property var end: rig.view(2)
    readonly property bool laptop: scene.laptopMap === true
    readonly property var box: scene.partR(rig.part)
    readonly property real near: L.io(c.z * 2.4)                            // 0..1 the part takes the place of its small drawing
    readonly property real detail: c.z                                      // 0..1 what is only seen close up
    readonly property real shown: L.cl((rig.t / 2 - 0.5) * 2.6)             // 0..1 the numbers fill in
    readonly property bool up: rig.goal === 2 && rig.t > 1.74
    readonly property real alive: up ? L.cl((c.lift - 0.8) * 5) : 0         // what moves between the layers
    property bool board: false                                              // lies on the motherboard, not in the case
    property var grow: [12, 12]
    property var piece: [box[0] - grow[0], box[1] - grow[1], box[2] + 2 * grow[0], box[3] + 2 * grow[1]]
    property real round: 12
    property int from: 0                                                    // the layer the thin lines start at
    property var corners: [[box[0] + 3, box[1] + box[3] - 3, box[0] + 3, box[1] + box[3] - 3], [box[0] + box[2] - 3, box[1] + box[3] - 3, box[0] + box[2] - 3, box[1] + box[3] - 3]]
    property var ys: [120, 248, 372, 500]                                   // the height of each word, and the layer it is about
    property var of: [0, 1, 1, 4]
    // 1.46.0: which height each word really gets, in the order of the places they point at, and where its line starts (two places at the
    // same height: a little apart). So two lines never cross and never lie on each other
    readonly property var laid: { var at = [], out = {row: ys.slice(), py: ys.slice()}, k = tags.children
                                 for (var i = 0; i < k.length; ++i) if (k[i].mine === true && k[i].dot !== undefined) at.push([k[i].i, k[i].dot[1]])
                                 var free = at.map(function (a) { return a[0] }).sort(function (a, b) { return a - b }), last = -1e9
                                 at.sort(function (a, b) { return Math.abs(a[1] - b[1]) > 0.5 ? a[1] - b[1] : a[0] - b[0] })
                                 at.forEach(function (a, n) { out.row[a[0]] = ys[free[n]]; last = out.py[a[0]] = Math.max(a[1], last + 6) })
                                 return out }
    readonly property var row: laid.row
    property var areas: [box, box]                                          // layers 0 and 1, for the pointer
    default property alias drawing: stack.data
    property alias place: floor.data
    property alias words: tags.data
    function at(i, x, y, h) { return L.pt(end, i, x, y, h || 0) }
    function line(a) { return "M" + a.map(function (p) { return D.f(p[0]) + "," + D.f(p[1]) }).join(" L") }

    Level {
        parent: op.under; rig: op.rig; n: 4; show: L.io(op.c.z / 0.4)
        Slab {
            id: cut
            rig: op.rig; box: op.piece; z0: op.board ? 0.8 : -4; high: op.board ? 1.6 : 4; r: op.round; lw: op.board ? 0.5 : 1; line: Tokens.ypEdge; fill: op.board ? op.scene.boardC : Tokens.ypCase
            Item {
                visible: op.board; x: cut.box[0] + 3; y: cut.box[1] + 3; width: cut.box[2] - 6; height: cut.box[3] - 6; clip: true
                readonly property real gx: op.scene.traceO[0] + Math.floor((x - op.scene.traceO[0]) / 24) * 24
                readonly property real gy: op.scene.traceO[1] + Math.floor((y - op.scene.traceO[1]) / 24) * 24
                Sketch { x: -parent.x; y: -parent.y; stroke: op.scene.traceC; sw: 0.8; d: op.board ? D.traces(parent.gx, parent.gy, parent.width + 48, parent.height + 48, 24) : "" }
            }
        }
        Item { id: floor; y: -(op.board ? 2.4 : 0.2) * op.rig.rise }
    }
    Item { id: stack; parent: op.front }
    Sketch {
        parent: op.front; visible: opacity > 0.01; opacity: 0.5 * L.cl((op.c.lift - 0.4) * 2) * (op.rig.hot < 0 ? 1 : 0.35); stroke: Tokens.ypDim; dash: [3, 5]
        d: op.c.lift < 0.4 ? "" : op.corners.map(function (q) { return op.line([L.pt(op.c, op.from, q[0], q[1], 0), L.pt(op.c, 4, q[2], q[3], 0)]) }).join(" ")
    }
    Item { id: tags; parent: op.over }

    function hit(x, y) {
        if (rig.t !== 2) return {}
        var i, best = -1
        if (x > 575) { for (i = 0; i < row.length; ++i) if (Math.abs(y - row[i]) < 46 && (best < 0 || Math.abs(y - row[i]) < Math.abs(y - row[best]))) best = i
                       return best < 0 ? {} : {layer: of[best]} }
        function on(n, b) { var p = L.pt(rig.c, n, b[0], b[1], 8), q = L.pt(rig.c, n, b[0] + b[2], b[1] + b[3], 0); return x >= p[0] && x <= q[0] && y >= p[1] && y <= q[1] }
        for (i = 0; i < areas.length; ++i) if (of.indexOf(i) >= 0 && on(i, areas[i])) return {layer: i}
        return on(4, piece) ? {layer: 4} : {}
    }
}
