import QtQuick
import QtQuick.Shapes
import Lmonitor

// Soft round heat glow behind a hot part. Its strength follows the temperature; it
// breathes slowly (drawn by the render thread, stopped when the page is not on screen).
Item {
    id: g
    property color color: Tokens.ypHeat
    property real strength: 0.6             // 0..1
    property real period: 3000              // ms for one breath
    property real radius: 100
    width: 2 * radius; height: 2 * radius
    property real reveal: 1                 // 0..1 with the parts (intro, another part opened)
    // in 5 % steps: the strength follows the temperature, which moves a little every second - a
    // 0.9 s animation on each of those small moves drew the window at the screen's full rate
    property real shown: Math.round(strength * 20) / 20
    Behavior on shown { NumberAnimation { duration: Motion.ms(900); easing.type: Easing.InOutQuad } }
    opacity: shown * reveal
    Shape {
        id: disc
        anchors.fill: parent
        transformOrigin: Item.Center
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: g.radius; centerY: g.radius; focalX: g.radius; focalY: g.radius
                centerRadius: g.radius; focalRadius: 0
                GradientStop { position: 0; color: Qt.rgba(g.color.r, g.color.g, g.color.b, 0.5) }
                GradientStop { position: 0.6; color: Qt.rgba(g.color.r, g.color.g, g.color.b, 0.1) }
                GradientStop { position: 1; color: Qt.rgba(g.color.r, g.color.g, g.color.b, 0) }
            }
            PathAngleArc { centerX: g.radius; centerY: g.radius; radiusX: g.radius; radiusY: g.radius
                           startAngle: 0; sweepAngle: 360 }
        }
        scale: 1 + 0.04 * Motion.wave(g.period / 1000)
    }
}
