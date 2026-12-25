import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../draw.js" as D

// The side of a graphics card with its fans, drawn the way this card looks (hardware_layout.gpu_look, data/gpu_looks.json):
// a cover cut open between the fans, one smooth frame, a closed cover with one fan, or an open frame. The fans that turn are
// drawn over it (DesktopScene). Its other pieces: Ports (the metal plate with the plugs), Edge (what goes into the long slot), Plug.
Item {
    id: cv
    property var rig
    property var box: [0, 0, 290, 94]
    property var fans: []                   // [[x, y, r], ...]
    property var look: ({})
    property color accent: Tokens.gpu
    property string name: ""
    property real z0: 10
    readonly property real lid: z0 + 9
    readonly property bool cut: look.style === "gaming" || !look.style
    readonly property bool blower: look.style === "blower"
    readonly property bool flow: look.style === "flow"
    readonly property var c: tones(look.sure === "general" || !look.sure ? (Tokens.light ? "white" : "dark") : look.tone)
    // light, middle, dark, edge, words
    function tones(t) {
        var l = Tokens.light
        return t === "white" ? ["#F6F8FB", l ? "#CFD7E1" : "#D5DCE5", "#AAB5C3", l ? "#7C899C" : "#FFFFFF", "#2B3440"]
             : t === "silver" ? (l ? ["#EDF0F4", "#C3CBD6", "#9AA6B6", "#66748A", "#2B3440"] : ["#A9B4C2", "#7C8796", "#4F5966", "#C6CFDA", "#14181E"])
             : t === "black" ? (l ? ["#56627A", "#39455A", "#28313F", "#1F2733", "#F2F5F9"] : ["#2A313B", "#191D24", "#0D1014", "#59636F", "#E1E6EE"])
             : l ? ["#7C899C", "#5B687C", "#465266", "#3A4655", "#F2F5F9"] : ["#39424F", "#232932", "#161A21", "#59636F", "#E1E6EE"]
    }
    readonly property color dark: Tokens.light ? "#3A4454" : "#12161C"
    readonly property color fin: Tokens.light ? "#8D9AAC" : "#56606E"

    component Ports: Slab {
        id: po
        property var card: [0, 0, 0, 0]
        readonly property real px: card[0] + card[2]
        box: [px - 1, card[1] - 7, 8, card[3] + 14]; high: 20; r: 2; fill: Tokens.light ? "#C9D1DB" : "#39424F"; line: Tokens.ypEdge
        Repeater {                                          // its plugs look out of the case
            model: [[14, 15], [33, 15], [52, 15], [71, 13]]
            Rectangle { x: po.px + 7; y: po.card[1] + modelData[0]; width: 7; height: modelData[1]; radius: 1.5; color: Tokens.light ? Tokens.ypPartHi : Tokens.ypPart; border.width: 0.8; border.color: Tokens.ypEdge
                        Rectangle { x: 4; y: 3; width: 2.4; height: parent.height - 6; radius: 1; color: Tokens.light ? Tokens.ypDie : Tokens.ypCopperA } }
        }
        Sketch { fill: Tokens.ypHole; d: D.circle(po.px + 3, po.card[1] - 3.4, 1.7) + D.circle(po.px + 3, po.card[1] + po.card[3] + 3.4, 1.7) }
    }
    component Edge: Slab {
        id: ed
        property var card: [0, 0, 0, 0]
        readonly property int n: Math.min(41, Math.floor((card[2] - 60) / 4.1))
        box: [card[0] + card[2] - 50 - n * 4.1 - 8, card[1] - 6, n * 4.1 + 8, 9]; high: 1.6; r: 1.5; fill: Tokens.ypPcb; line: Tokens.ypPcbLine; lw: 0.6
        Sketch { fill: Tokens.ypCopperA; d: D.row(ed.box[0] + 4, ed.box[1] + 1, 2.5, 6, ed.n, 4.1, false, 5) }
    }
    component Plug: Slab {
        id: pl
        property var card: [0, 0, 0, 0]
        box: [card[0] + card[2] * 0.78, card[1] + card[3] - 5, 32, 9]; high: 5; r: 2; fill: Tokens.light ? Tokens.ypDie : "#0A0D11"; line: Tokens.ypEdge; lw: 0.9
        Sketch { fill: Tokens.light ? "#E4E9F0" : Tokens.ypLineHi; d: D.row(pl.box[0] + 3.4, pl.box[1] + 2.4, 2.9, 2, 6, 4.4) + D.row(pl.box[0] + 3.4, pl.box[1] + 5.8, 2.9, 2, 6, 4.4) }
    }
    component Words: Text { text: cv.name; color: cv.c[4]; font.family: Tokens.font; font.weight: Font.Bold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 4 }

    // ---- cut open between the fans: the fins under it show
    Item {
        visible: cv.cut
        Slab { rig: cv.rig; z0: cv.z0 - 7; high: 8; r: 3; box: [cv.box[0] + 5, cv.box[1] + 3, cv.box[2] - 10, cv.box[3] - 6]; fill: Tokens.light ? Tokens.ypAluB : "#20262F"; line: Tokens.ypEdge; lw: 0.9; side: Tokens.light ? Tokens.ypDie : Tokens.ypAluB
               Sketch { fill: Tokens.tint(Tokens.ypFinL, 0.85); d: cv.cut ? D.fins(cv.box[0] + 7, cv.box[1] + 4.5, cv.box[2] - 14, cv.box[3] - 9, 3.1, 1.3, true) : "" } }
        readonly property string d: cv.cut ? D.cutCover(cv.box, cv.fans) : ""
        id: open
        Repeater { model: 4                                 // its edge, seen from the front
                   Sketch { visible: cv.rig.rise > 0.001; y: -(cv.z0 + index * 2.6) * cv.rig.rise; d: open.d; fill: Tokens.ypUnder } }
        Item {
            y: -cv.lid * cv.rig.rise
            Sketch { d: open.d; stroke: cv.c[3]; sw: 1.3
                     shade: LinearGradient { x1: cv.box[0]; y1: cv.box[1]; x2: cv.box[0] + cv.box[2] * 0.18; y2: cv.box[1] + cv.box[3]
                         GradientStop { position: 0; color: cv.c[0] } GradientStop { position: 0.5; color: cv.c[1] } GradientStop { position: 1; color: cv.c[2] } } }
            Sketch { d: cv.cut ? D.facets(cv.box, cv.fans) : ""; stroke: Tokens.tint(cv.c[3], 0.55); sw: 1.1 }
            Sketch { d: cv.cut ? D.cutLight(cv.box, cv.fans) : ""; stroke: Tokens.tint(cv.accent, 0.25); sw: 4.5 }
            Sketch { d: cv.cut ? D.cutLight(cv.box, cv.fans) : ""; stroke: cv.accent; sw: 1.5 }
            Rectangle { visible: cv.fans.length === 1; x: cv.box[0] + 16; y: cv.box[1] + 4; width: cv.box[2] - 32; height: 1.8; radius: 0.9; color: cv.accent }
        }
    }
    // ---- one frame around all of it
    Slab {
        visible: !cv.cut; rig: cv.rig; box: cv.box; z0: cv.z0 - 6; high: 15; r: cv.blower ? 6 : 14; line: cv.c[3]; lw: 1.2
        shade: Gradient { GradientStop { position: 0; color: cv.c[0] } GradientStop { position: 0.5; color: cv.c[1] } GradientStop { position: 1; color: cv.c[2] } }
        Item {                                              // fins, or a cover with holes, between the fans
            visible: !cv.blower
            Rectangle { x: cv.box[0] + 4.5; y: cv.box[1] + 4.5; width: cv.box[2] - 9; height: cv.box[3] - 9; radius: 10; color: cv.look.holes ? cv.c[2] : cv.dark; border.width: 0.9; border.color: Tokens.tint(cv.c[3], 0.5) }
            Sketch { fill: cv.look.holes ? Tokens.tint(cv.c[3], 0.7) : cv.fin
                     d: cv.cut || cv.blower ? "" : cv.look.holes ? D.dots(cv.box[0] + 9, cv.box[1] + 8, cv.box[2] - 18, cv.box[3] - 16, 5.2, 1.3) : D.fins(cv.box[0] + 10, cv.box[1] + 7, cv.box[2] - 20, cv.box[3] - 14, 3.4, 1.4, true) }
            Repeater { model: cv.cut || cv.blower ? [] : cv.fans
                       Rectangle { x: modelData[0] - modelData[2] - 5; y: modelData[1] - modelData[2] - 2.5; width: 2 * modelData[2] + 10; height: 2 * modelData[2] + 5; radius: height / 2; color: cv.c[1] } }
            Repeater {                                      // its name on a plate, where there is room for one
                model: cv.cut || cv.blower || cv.flow ? [] : D.between(cv.fans)
                Rectangle { readonly property real gap: cv.fans[1][0] - cv.fans[0][0] - 2 * cv.fans[0][2]
                            visible: gap > 40; x: modelData - gap / 2 + 7; y: cv.box[1] + cv.box[3] / 2 - 10; width: gap - 14; height: 20; radius: 5; color: cv.c[1]; border.width: 0.9; border.color: cv.c[3]
                            Words { anchors.fill: parent; anchors.margins: 3; font.pixelSize: 10 } }
            }
            Rectangle { visible: !cv.flow; x: cv.box[0] + 18; y: cv.box[1] + 1.4; width: cv.box[2] - 36; height: 1.8; radius: 0.9; color: cv.accent }
            Sketch { visible: cv.flow; stroke: cv.accent; sw: 2.6                // two crossing bars between the fans
                     d: { if (!cv.flow) return ""; var m = cv.box[0] + cv.box[2] / 2, y = cv.box[1] + 6, b = cv.box[1] + cv.box[3] - 6, c = cv.box[1] + cv.box[3] / 2
                          return "M" + (m - 24) + "," + y + " L" + (m - 5) + "," + c + " L" + (m - 24) + "," + b + " M" + (m + 24) + "," + y + " L" + (m + 5) + "," + c + " L" + (m + 24) + "," + b } }
        }
        Item {                                              // closed: the one fan blows the air out at the back
            id: shut
            visible: cv.blower
            readonly property real x0: cv.fans.length ? cv.fans[0][0] + cv.fans[0][2] + 14 : cv.box[0]
            readonly property real w: cv.box[0] + cv.box[2] - 12 - x0
            readonly property bool metal: cv.look.tone === "silver"
            Sketch { visible: shut.metal; fill: cv.dark; stroke: cv.c[3]; d: cv.blower ? D.poly([[shut.x0 + 12, cv.box[1] + 16], [shut.x0 + shut.w - 26, cv.box[1] + 16], [shut.x0 + shut.w - 8, cv.box[1] + 47], [shut.x0 + shut.w - 26, cv.box[1] + 78], [shut.x0 + 12, cv.box[1] + 78], [shut.x0 - 2, cv.box[1] + 47]]) : "" }
            Sketch { visible: shut.metal; fill: cv.fin; d: cv.blower ? D.fins(shut.x0 + 14, cv.box[1] + 20, shut.w - 42, 54, 4, 1.5, true) : "" }
            Sketch { visible: !shut.metal; fill: Tokens.tint(cv.c[3], 0.6); d: cv.blower ? D.dots(shut.x0, cv.box[1] + 10, shut.w, cv.box[3] - 20, 7, 1.7) : "" }
            Rectangle { x: shut.x0 + 6; y: cv.box[1] + 5; width: shut.w - 12; height: 2; radius: 1; color: cv.accent }
            Rectangle { visible: !shut.metal; x: shut.x0 + shut.w / 2 - 38; y: cv.box[1] + 36; width: 76; height: 22; radius: 4; color: cv.c[1]; border.width: 0.9; border.color: cv.accent
                        Words { anchors.fill: parent; anchors.margins: 3; font.pixelSize: 12 } }
        }
    }
    Repeater { model: cv.fans                               // the ring each fan sits in
               Rectangle { readonly property real q: modelData[2] + 2.6; x: modelData[0] - q; y: modelData[1] - q - cv.lid * cv.rig.rise; width: 2 * q; height: 2 * q; radius: q; color: cv.dark; border.width: 1.2; border.color: Tokens.light ? "#66748A" : "#4B5563" } }
}
