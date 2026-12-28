import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../draw.js" as D

// A fan seen from the front. It turns at `rps` turns a second (from the sensor's RPM, or a
// slow even turn when the speed is not reported), speeding up and down smoothly; it starts
// from standing still when the page opens. Nothing turns while the page is not on screen.
Item {
    id: f
    property real r: 28
    property int blades: 11
    property color bladeColor: Tokens.ypBlade
    property color disc: Tokens.ypHole
    property color edge: Tokens.ypLine
    property color hub: Tokens.ypHub
    property color ring: Tokens.ypLineHi    // on the motor's cap: a graphics card's own colour
    property bool frame: false              // square case fan frame with screw holes
    property color shade: Tokens.ypDie      // the lower edge of those blades
    property real rps: 0.8
    property real rise: 0                   // the map leans back: how much of its edge is seen (parts/Lift.qml)
    property real high: 3                   // ... of an edge this high
    property real hover: 0                  // 0..1 lit when the part is pointed at
    readonly property real fr: frame ? r * 1.12 : r
    width: 2 * fr; height: 2 * fr
    property real angle: Math.random() * 360
    property real cur: 0                    // the speed now (follows rps smoothly)

    Rectangle { visible: f.rise > 0.001 && f.frame; width: 2 * f.fr; height: width + f.high * f.rise; radius: f.fr * 0.22; color: Tokens.ypUnder }
    Rectangle {
        visible: f.frame; anchors.fill: parent; radius: f.fr * 0.22
        color: Tokens.light ? "#E8ECF1" : "#13171D"; border.width: 1; border.color: Tokens.ypLine
        Repeater {
            model: [[-1, -1], [1, -1], [-1, 1], [1, 1]]
            Rectangle { width: f.fr * 0.14; height: width; radius: width / 2
                        x: f.fr + modelData[0] * f.fr * 0.8 - width / 2; y: f.fr + modelData[1] * f.fr * 0.8 - width / 2
                        color: Tokens.ypHole; border.width: 1; border.color: Tokens.ypLine }
        }
    }
    Rectangle { visible: f.rise > 0.001 && !f.frame; x: f.fr - f.r; y: x; width: 2 * f.r; height: width + f.high * f.rise; radius: f.r; color: Tokens.ypUnder }
    Rectangle {
        anchors.centerIn: parent; width: 2 * f.r; height: width; radius: f.r
        color: f.disc; border.width: 1.2; border.color: f.edge
    }
    readonly property real br: r * 0.93                     // the blades end at their rim
    readonly property bool fx: GraphicsInfo.api !== GraphicsInfo.Software
    Sketch {                                                // the well under the blades: deep at the motor and under the rim
        x: f.fr - f.br; y: x; width: 2 * f.br; height: width
        d: D.circle(f.br, f.br, f.br)
        shade: RadialGradient {
            centerX: f.br; centerY: f.br; focalX: f.br; focalY: f.br; centerRadius: f.br
            GradientStop { position: 0.36; color: Qt.darker(f.disc, Tokens.light ? 1.22 : 1.6) }
            GradientStop { position: 0.62; color: f.disc }
            GradientStop { position: 0.88; color: f.disc }
            GradientStop { position: 1; color: Qt.darker(f.disc, Tokens.light ? 1.16 : 1.5) }
        }
    }
    // The blades are drawn once, with twice the screen's dots, and only that picture turns: sharp at every angle, and light although
    // each blade has a lit face and a bright edge like the pipes and chips beside it (user, 2026-12-28: the fans looked poorer).
    component Rotor: Item {
        readonly property real sharp: Math.min(5, Math.floor(4 * Math.max(1, Motion.sceneScale)) / 2)      // never above two (its edges would look dotted); in steps: not a new picture for every step of a zoom
        x: f.fr - f.br; width: 2 * f.br; height: width
        rotation: f.angle
        layer.enabled: f.fx; layer.smooth: true
        layer.textureSize: Qt.size(Math.ceil(width * sharp), Math.ceil(height * sharp))
    }
    readonly property string vanes: D.blades(br, br, br, blades)
    Rotor {                                                 // their lower edge
        y: f.fr - f.br + f.r * 0.05
        Sketch { d: f.vanes; fill: f.shade }
    }
    Rotor {
        y: f.fr - f.br
        Sketch {
            d: f.vanes
            shade: RadialGradient {
                centerX: f.br; centerY: f.br; focalX: f.br; focalY: f.br; centerRadius: f.br
                GradientStop { position: 0.3; color: Qt.darker(f.bladeColor, 1.3) }
                GradientStop { position: 0.6; color: f.bladeColor }
                GradientStop { position: 0.95; color: Qt.lighter(f.bladeColor, Tokens.light ? 1.12 : 1.4) }
            }
        }
        Sketch { d: D.bladeEdges(f.br, f.br, f.br, f.blades); stroke: Qt.lighter(f.bladeColor, Tokens.light ? 1.45 : 1.75); sw: Math.max(0.9, f.r * 0.016) }
    }
    Rectangle { anchors.centerIn: parent; width: 2 * f.br + 1; height: width; radius: width / 2
                color: "transparent"; border.width: 1.2; border.color: Qt.lighter(Tokens.ypCaps, 1 + 0.25 * f.hover) }
    Sketch {                                                // the motor's cap, a little round
        id: cap
        readonly property real cr: f.r * 0.33
        x: f.fr - cr; y: x; width: 2 * cr; height: width
        d: D.circle(cr, cr, cr); stroke: Tokens.ypCaps; sw: 1
        shade: RadialGradient {
            centerX: cap.cr; centerY: cap.cr; centerRadius: cap.cr; focalX: cap.cr * 0.7; focalY: cap.cr * 0.6
            GradientStop { position: 0; color: Qt.lighter(f.hub, Tokens.light ? 1.06 : 1.35) }
            GradientStop { position: 1; color: Qt.darker(f.hub, Tokens.light ? 1.1 : 1.2) }
        }
    }
    Rectangle { anchors.centerIn: parent; width: f.r * 0.42; height: width; radius: width / 2
                color: "transparent"; border.width: 1.3; border.color: f.ring }
    Item {                                  // the cap's three holes turn with it, its axle stands still
        anchors.centerIn: parent; rotation: f.angle
        Repeater {
            model: 3
            Rectangle { width: f.r * 0.055; height: width; radius: width / 2; color: Tokens.ypHole
                        x: f.r * 0.145 * Math.sin(index * 2.0944) - width / 2; y: -f.r * 0.145 * Math.cos(index * 2.0944) - width / 2 }
        }
    }
    Rectangle { anchors.centerIn: parent; width: f.r * 0.09; height: width; radius: width / 2; color: Tokens.ypCaps }

    Connections {
        target: Motion
        enabled: f.visible
        function onStepped(dt) {
            f.cur += (f.rps - f.cur) * Math.min(1, dt * 1.9)        // ~1.6 s to full speed
            if (f.cur > 0.002) f.angle = (f.angle + dt * 360 * f.cur) % 360
        }
    }
}
