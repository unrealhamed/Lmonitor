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
    property bool frame: false              // square case fan frame with screw holes
    property real rps: 0.8
    property real hover: 0                  // 0..1 lit when the part is pointed at
    readonly property real fr: frame ? r * 1.12 : r
    width: 2 * fr; height: 2 * fr
    property real angle: Math.random() * 360
    property real cur: 0                    // the speed now (follows rps smoothly)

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
    Rectangle {
        anchors.centerIn: parent; width: 2 * f.r; height: width; radius: f.r
        color: f.disc; border.width: 1.2; border.color: f.edge
    }
    Sketch {
        id: rotor
        x: f.fr - f.r; y: f.fr - f.r; width: 2 * f.r; height: 2 * f.r
        d: D.blades(f.r, f.r, f.r, f.blades)
        fill: Qt.lighter(f.bladeColor, 1 + 0.35 * f.hover)
        transformOrigin: Item.Center
        rotation: f.angle
    }
    Rectangle { anchors.centerIn: parent; width: f.r * 0.58; height: width; radius: width / 2
                color: f.hub; border.width: 1; border.color: f.edge }
    Rectangle { anchors.centerIn: parent; width: f.r * 0.24; height: width; radius: width / 2
                color: "transparent"; border.width: 1; border.color: Tokens.ypLineHi }

    Connections {
        target: Motion
        enabled: f.visible
        function onStepped(dt) {
            f.cur += (f.rps - f.cur) * Math.min(1, dt * 1.9)        // ~1.6 s to full speed
            if (f.cur > 0.002) f.angle = (f.angle + dt * 360 * f.cur) % 360
        }
    }
}
