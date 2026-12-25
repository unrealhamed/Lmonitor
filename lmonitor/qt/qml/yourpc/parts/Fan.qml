import QtQuick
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
    property bool close: false              // drawn like the opened fan (FanOpen.qml): blades with depth, a rim, the motor's cap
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
    readonly property real br: close ? r * 0.93 : r         // the blades end at their rim
    Sketch {
        visible: f.close
        x: f.fr - f.br; y: f.fr - f.br + f.r * 0.05; width: 2 * f.br; height: 2 * f.br
        d: f.close ? D.blades(f.br, f.br, f.br, f.blades) : ""
        fill: f.shade; transformOrigin: Item.Center; rotation: f.angle
    }
    Sketch {
        id: rotor
        x: f.fr - f.br; y: f.fr - f.br; width: 2 * f.br; height: 2 * f.br
        d: D.blades(f.br, f.br, f.br, f.blades)
        fill: Qt.lighter(f.bladeColor, 1 + 0.35 * f.hover)
        transformOrigin: Item.Center
        rotation: f.angle
    }
    Rectangle { visible: f.close; anchors.centerIn: parent; width: 2 * f.br + 1; height: width; radius: width / 2
                color: "transparent"; border.width: 1.2; border.color: Tokens.ypCaps }
    Rectangle { anchors.centerIn: parent; width: f.r * (f.close ? 0.66 : 0.58); height: width; radius: width / 2
                color: f.hub; border.width: 1; border.color: f.close ? Tokens.ypCaps : f.edge }
    Rectangle { anchors.centerIn: parent; width: f.r * (f.close ? 0.42 : 0.24); height: width; radius: width / 2
                color: "transparent"; border.width: f.close ? 1.3 : 1; border.color: f.ring }
    Item {                                  // the cap's three holes turn with it, its axle stands still
        visible: f.close; anchors.centerIn: parent; rotation: f.angle
        Repeater {
            model: f.close ? 3 : 0
            Rectangle { width: f.r * 0.055; height: width; radius: width / 2; color: Tokens.ypHole
                        x: f.r * 0.145 * Math.sin(index * 2.0944) - width / 2; y: -f.r * 0.145 * Math.cos(index * 2.0944) - width / 2 }
        }
    }
    Rectangle { visible: f.close; anchors.centerIn: parent; width: f.r * 0.09; height: width; radius: width / 2; color: Tokens.ypCaps }

    Connections {
        target: Motion
        enabled: f.visible
        function onStepped(dt) {
            f.cur += (f.rps - f.cur) * Math.min(1, dt * 1.9)        // ~1.6 s to full speed
            if (f.cur > 0.002) f.angle = (f.angle + dt * 360 * f.cur) % 360
        }
    }
}
