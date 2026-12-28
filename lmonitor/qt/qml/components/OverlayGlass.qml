import QtQuick
import Lmonitor

// The one material of every overlay (1.43.0): dark glass, a thin light edge and, on the dashboard and the graphs, a soft shadow
// (the bars have none: user, 2026-12-28). alarm: a soft orange
// glow around it - the only alarm the overlays have. Nothing is blurred: shadow and glow are a few rings that fade
// outwards, so it costs as much as a plain rectangle. The edge and the shadow go with the background: at 0% nothing
// is left of it but the numbers (and the glow of what is off).
Item {
    id: g
    property real alpha: 0.6
    property real radius: 12
    property real k: 1                           // the overlay's size
    property bool alarm: false
    property bool shadow: true                   // not on the bar, Simple and Custom (user, 2026-12-28)
    property bool still: false                   // a fixed picture: no fading in
    property color warm: "#ffb14a"               // the one alarm colour: what is off right now
    readonly property real edge: Math.min(1, alpha / 0.4)
    // Each layer reaches from the glass outwards, a little further than the one before: no seams between them.
    component Layer: Rectangle {
        property int n: 1
        property int of: 6
        readonly property real o: 10 * g.k * Math.pow(n / of, 1.5)
        x: -o; width: g.width + 2 * o; radius: g.radius + o; color: "transparent"; border.width: Math.max(1, o)
    }
    Repeater {                                   // the shadow, falling a little down
        model: g.shadow ? 5 : 0
        Layer { n: index + 1; of: 5; y: -o; height: g.height + 2 * o + n * 0.4 * g.k; border.color: Qt.rgba(0, 0, 0, 0.05 * g.edge) }
    }
    Item {
        id: glow
        anchors.fill: parent
        visible: opacity > 0; opacity: g.alarm ? 1 : 0
        Behavior on opacity { enabled: !g.still; NumberAnimation { duration: Motion.ms(300) } }
        Repeater {
            model: glow.visible ? 7 : 0
            Layer { n: index + 1; of: 7; y: -o; height: g.height + 2 * o; border.color: Qt.rgba(g.warm.r, g.warm.g, g.warm.b, 0.085) }
        }
    }
    Rectangle {
        anchors.fill: parent; radius: g.radius
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(19 / 255, 21 / 255, 27 / 255, g.alpha) }
            GradientStop { position: 1; color: Qt.rgba(11 / 255, 12 / 255, 16 / 255, g.alpha) } }
        border.width: 1
        border.color: g.alarm ? Qt.rgba(g.warm.r, g.warm.g, g.warm.b, 0.65) : Qt.rgba(1, 1, 1, 0.13 * g.edge)
    }
}
