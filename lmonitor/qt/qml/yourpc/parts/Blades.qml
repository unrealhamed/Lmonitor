import QtQuick
import QtQuick.Shapes
import Lmonitor
import "../draw.js" as D

// The lit face of a fan's blades with their bright edges, on the map (Fan.qml) and in the opened fan (details/FanOpen.qml).
Item {
    id: b
    property real r: 28
    property int n: 11
    property real sw: Math.max(0.9, r * 0.017)      // the bright edge
    width: 2 * r; height: width
    Sketch {
        d: D.blades(b.r, b.r, b.r, b.n)
        shade: RadialGradient {
            centerX: b.r; centerY: b.r; focalX: b.r; focalY: b.r; centerRadius: b.r
            GradientStop { position: 0.3; color: Qt.darker(Tokens.ypBlade, 1.3) }
            GradientStop { position: 0.6; color: Tokens.ypBlade }
            GradientStop { position: 0.95; color: Qt.lighter(Tokens.ypBlade, Tokens.light ? 1.12 : 1.4) }
        }
    }
    Sketch { d: D.bladeEdges(b.r, b.r, b.r, b.n); stroke: Qt.lighter(Tokens.ypBlade, Tokens.light ? 1.45 : 1.75); sw: b.sw }
}
