import QtQuick
import Lmonitor

// The glass itself (1.42.0): the face of every panel, menu and dialog - a soft fall of light from the top, a fine edge
// that is brighter where the light comes from, and nothing blurred or drawn again, so it costs no more than a plain
// rectangle. Lite mode (Tokens.solid): one solid colour and a plain edge.
Item {
    id: root
    property color fill: Tokens.card
    property color line: Tokens.light ? Qt.rgba(0.08, 0.12, 0.2, 0.07) : Tokens.line
    property real radius: Tokens.radiusCard
    property real warmth: 1                      // how much of the accent the light carries
    readonly property bool lit: !Tokens.solid
    Rectangle {
        anchors.fill: parent; radius: root.radius; color: root.fill
        border.width: 1; border.color: root.line
        gradient: root.lit ? light : null
        Gradient { id: light
            GradientStop { position: 0; color: Qt.tint(Qt.tint(root.fill, Tokens.sheenTop), Tokens.accentA((Tokens.light ? 0.030 : 0.045) * root.warmth)) }
            GradientStop { position: 0.38; color: Qt.tint(root.fill, Tokens.sheen) }
            GradientStop { position: 1; color: Qt.tint(root.fill, Tokens.shade) } }
    }
    Item {                                        // the lit edge: the top and its corners ...
        visible: root.lit; x: 0; y: 0; width: root.width; height: Math.min(root.radius, root.height / 2); clip: true
        Rectangle { x: 1; y: 1; width: root.width - 2; height: root.height - 2; radius: Math.max(0, root.radius - 1); color: "transparent"
                    border.width: 1; border.color: Tokens.glassEdge }
    }
    Repeater {                                    // ... fading out down both sides
        model: root.lit && root.height > root.radius * 2 ? 2 : 0
        Rectangle { x: index ? root.width - 2 : 1; y: root.radius; width: 1; height: Math.min(140, (root.height - root.radius) * 0.6)
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.glassEdge }
                                         GradientStop { position: 1; color: Tokens.tint(Tokens.glassEdge, 0) } } }
    }
}
