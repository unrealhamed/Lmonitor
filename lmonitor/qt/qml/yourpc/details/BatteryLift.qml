import QtQuick
import Lmonitor
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F
import "../lift.js" as L

// The laptop's battery without its cover: its cells are filled as far as they are charged; the striped part is what the battery
// has lost since it was new and does not fill any more.
Opened {
    id: ba
    readonly property var b: scene.batL || ({})
    readonly property var hb: scene.bat || ({})
    readonly property var health: F.batHealth(b, hb)
    readonly property var made: F.known(b.design_wh) ? b.design_wh : hb.design_wh
    readonly property real worn: F.known(health) ? 1 - health / 100 : 0
    readonly property real pct: F.known(b.pct) ? b.pct / 100 : 0
    readonly property var rate: F.known(b.rate_w) ? b.rate_w : null                // + into the battery
    readonly property bool out: b.plugged === false
    readonly property bool into: rate !== null && rate > 0.05
    readonly property int cells: scene.lay.cells || 4
    readonly property real cw: (box[2] - 24 - (cells - 1) * 8) / cells
    readonly property real ch: box[3] - 20
    readonly property real high: L.mix(3, 8, detail)
    readonly property real cellX: box[0] + 12 + (cells - 1) * (cw + 8)              // the last one

    grow: [14, 14]; round: 18
    ys: [52, 166, 280, 394]
    of: [0, 1, 1, 4]
    from: 0
    place: Item {
        x: ba.box[0]; y: ba.box[1]
        Rectangle { width: ba.box[2]; height: ba.box[3]; radius: 12; color: Tokens.ypSlot; border.width: 1; border.color: Tokens.ypEdge }
        Sketch { stroke: Tokens.ypTrace; sw: 2; d: { var s = ""; for (var x = 24; x < ba.box[2] - 20; x += 22) s += "M" + x + ",12 V" + (ba.box[3] - 12) + " "; return s } }
        Rectangle { x: ba.box[2] / 2 - 20; y: -3; width: 40; height: 9; radius: 2; color: Tokens.ypPartHi; border.width: 0.8; border.color: Tokens.ypEdge
                    Sketch { fill: Tokens.ypCuHi; d: D.row(4, 3, 3, 3.6, 6, 5.6) } }
    }
    // ---- the electricity between the battery and the laptop
    readonly property var way: { var x = box[0] + box[2] / 2, a = at(1, x, box[1] + box[3]), d = at(4, x, box[1] + 1); return [[a[0], a[1] + 4], [d[0], d[1] - 3]] }
    readonly property bool moves: out || into
    Sketch { visible: opacity > 0; opacity: ba.moves ? ba.alive : 0; d: ba.line(ba.way); stroke: Tokens.ypDeep; sw: 9 }
    Sketch { visible: opacity > 0; opacity: ba.moves ? ba.alive : 0; d: ba.line(ba.way); stroke: Tokens.ypPartHi; sw: 6 }
    Airflow { reach: 999; d: ba.line(ba.out ? ba.way : ba.way.slice().reverse()); color: ba.out ? Tokens.ypWarm : Tokens.accent; count: 4; duration: 1.8; reveal: ba.moves ? ba.alive : 0 }

    Level {
        rig: ba.rig; n: 1
        Slab { rig: ba.rig; box: ba.box; high: ba.high; r: 12; fill: Tokens.light ? Tokens.ypBody : "#161B22"; line: Tokens.ypEdge }
        Repeater {
            model: ba.cells
            Slab {
                id: cell
                rig: ba.rig; box: [ba.box[0] + 12 + index * (ba.cw + 8), ba.box[1] + 10, ba.cw, ba.ch]; z0: ba.high; high: 6 * ba.detail; r: 8; fill: Tokens.light ? Tokens.ypDie : "#1C222B"
                Item {
                    x: cell.box[0]; y: cell.box[1]; width: ba.cw; height: ba.ch
                    readonly property real lost: ba.ch * ba.worn * ba.shown
                    readonly property real full: ba.ch * (1 - ba.worn) * ba.pct * ba.shown
                    Rectangle { visible: height > 0.5; x: 1; width: ba.cw - 2; height: parent.full; y: ba.ch - height - 0.5; bottomLeftRadius: 7; bottomRightRadius: 7; topLeftRadius: Math.max(0, height - ba.ch + 8); topRightRadius: topLeftRadius
                                color: Motion.mix(cell.fill, Tokens.accent, Tokens.light ? 0.9 : 0.72)
                                Rectangle { width: parent.width; height: 1.4; color: Qt.lighter(Tokens.accent, 1.35); visible: ba.pct < 0.995 } }
                    Sketch { visible: ba.worn > 0; opacity: ba.shown; stroke: Tokens.tint(Tokens.ypWarm, 0.55); sw: 1.4
                             readonly property real w: ba.ch * ba.worn
                             d: w > 1 ? D.hatch([[6, 1.5], [ba.cw - 6, 1.5], [ba.cw - 1.5, Math.min(w, 6)], [ba.cw - 1.5, w], [1.5, w], [1.5, Math.min(w, 6)]], 7) : "" }
                    Rectangle { visible: ba.worn > 0; opacity: ba.shown; y: parent.lost; x: 1; width: ba.cw - 2; height: 1; color: Tokens.tint(Tokens.ypWarm, 0.8) }
                    Rectangle { width: ba.cw; height: ba.ch; radius: 8; color: "transparent"; border.width: 1; border.color: Tokens.light ? Tokens.ypEdge : Tokens.ypPartHi }
                }
            }
        }
        Item {                              // the bar of the small drawing gives its place to the cells
            visible: ba.shown < 1; opacity: 1 - ba.shown; x: ba.box[0] + 12; y: ba.box[1] + ba.box[3] - 18 - ba.high * ba.rig.rise
            Rectangle { width: ba.box[2] - 24; height: 4; radius: 2; color: Tokens.light ? "#E4E9F0" : Tokens.ypPartHi }
            Rectangle { width: (ba.box[2] - 24) * ba.pct; height: 4; radius: 2; color: Tokens.accent }
        }
    }
    Level {
        rig: ba.rig; n: 0; show: L.cl(ba.c.z * 2.4 - 0.5)
        Slab {
            rig: ba.rig; box: ba.box; z0: 15; high: 3; r: 12; fill: Tokens.ypPartHi; line: Tokens.ypLineHi
            Rectangle { x: ba.box[0] + 10; y: ba.box[1] + 10; width: ba.box[2] - 20; height: ba.ch; radius: 8; color: "transparent"; border.width: 1; border.color: Tokens.ypEdge }
            Text { x: ba.box[0]; y: ba.box[1]; width: ba.box[2]; height: ba.box[3]; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                   text: F.known(ba.made) ? Math.round(ba.made) + " Wh" : Tr.t("Battery"); color: Tokens.ypText; font.family: Tokens.font; font.pixelSize: 17; font.weight: Font.Bold }
        }
    }
    words: [
        LiftTag { op: ba; i: 0; dot: ba.at(0, ba.box[0] + ba.box[2] - 14, ba.box[1] + 40, 18); name: "When new"; value: F.wh(ba.made); sub: F.known(ba.made) ? Tr.t("Written on the cover") : Tr.t("administrator rights are needed") },
        LiftTag { op: ba; i: 1; dot: ba.at(1, ba.cellX + ba.cw - 8, ba.box[1] + 14, 14); name: "Lost since new"; valueColor: ba.worn > 0.2 ? Tokens.ypWarm : Tokens.ypText
                  value: F.known(ba.health) ? 100 - ba.health + "%" : F.DASH; sub: !F.known(ba.health) ? Tr.t("administrator rights are needed") : ba.worn > 0 ? Tr.t("The striped part does not fill any more") : Tr.t("As good as new") },
        LiftTag { op: ba; i: 2; dot: ba.at(1, ba.cellX + ba.cw - 8, ba.box[1] + Math.max(24, ba.box[3] - 24), 14); name: "Charge"; valueColor: Tokens.accent; value: F.pct(ba.b.pct)
                  sub: ba.out && ba.b.secs_left ? Tr.line(Tr.t(F.duration(ba.b.secs_left)) + Tr.t(" left")) : ba.into ? Tr.t("Filling up") : ba.b.plugged ? Tr.t("Held at this level") : "" },
        LiftTag { op: ba; i: 3; dot: ba.at(4, ba.box[0] + ba.box[2] / 2 + 18, ba.box[1] + 2, 2); name: ba.out ? "From the battery" : ba.into ? "Into the battery" : "In and out"; valueColor: ba.out ? Tokens.ypWarm : ba.into ? Tokens.accent : Tokens.ypText
                  value: F.rateW(ba.rate); sub: Tr.t(ba.out ? "The laptop runs on this" : ba.into ? "It comes from the charger" : ba.b.plugged ? "The laptop runs on its charger" : "") }
    ]
}
