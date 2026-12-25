import QtQuick
import QtQuick.Shapes
import Lmonitor

// The glass itself: the face of every panel, menu and dialog (1.43.0: "coloured light", chosen by the user). The light behind the glass has a colour. The accent glows in from one upper corner and a second, quiet
// colour from the opposite lower one, so every panel follows the chosen colour. The edge takes the same two colours. Nothing
// is blurred or drawn again. Lite mode (Tokens.solid): one solid colour and a plain edge.
Item {
    id: root
    property color fill: Tokens.card
    property color line: Tokens.light ? Qt.rgba(0.08, 0.12, 0.2, 0.07) : Tokens.line
    property real radius: Tokens.radiusCard
    property real warmth: 1                      // how much colour the light carries
    readonly property bool lit: !Tokens.solid
    readonly property real far: Math.min(Math.max(width * 0.7, 160), 620)
    readonly property color second: Tokens.violet
    Rectangle { anchors.fill: parent; radius: root.radius; color: root.fill; border.width: 1; border.color: root.line }
    Loader {
        anchors.fill: parent; active: root.lit
        sourceComponent: Shape {
            preferredRendererType: Shape.CurveRenderer            // smooth round corners
            ShapePath { strokeWidth: -1; PathRectangle { width: root.width; height: root.height; radius: root.radius }
                fillGradient: RadialGradient { centerX: 0; centerY: 0; focalX: 0; focalY: 0; centerRadius: root.far
                    GradientStop { position: 0; color: Tokens.accentA((Tokens.light ? 0.26 : 0.34) * root.warmth) }
                    GradientStop { position: 0.5; color: Tokens.accentA((Tokens.light ? 0.08 : 0.10) * root.warmth) }
                    GradientStop { position: 1; color: Tokens.accentA(0) } } }
            ShapePath { strokeWidth: -1; PathRectangle { width: root.width; height: root.height; radius: root.radius }
                fillGradient: RadialGradient { centerX: root.width; centerY: root.height; focalX: root.width; focalY: root.height; centerRadius: root.far * 0.8
                    GradientStop { position: 0; color: Tokens.tint(root.second, (Tokens.light ? 0.16 : 0.20) * root.warmth) }
                    GradientStop { position: 1; color: Tokens.tint(root.second, 0) } } }
        }
    }
    Rectangle { visible: root.lit; x: root.radius; width: (root.width - 2 * root.radius) * 0.7; height: 1
                gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Tokens.accentA(0) } GradientStop { position: 0.12; color: Qt.lighter(Tokens.accentA(0.9), 1.3) } GradientStop { position: 1; color: Tokens.accentA(0) } } }
    Rectangle { visible: root.lit; x: root.radius + (root.width - 2 * root.radius) * 0.4; y: root.height - 1; width: (root.width - 2 * root.radius) * 0.6; height: 1
                gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Tokens.tint(root.second, 0) } GradientStop { position: 0.86; color: Tokens.tint(root.second, 0.7) } GradientStop { position: 1; color: Tokens.tint(root.second, 0) } } }
}
