import QtQuick
import Lmonitor

// A glass panel (1.40.0): translucent over the window's still wallpaper, a fine edge, a faint
// highlight along the top and a soft shadow around it (never under it: the panel is see-through).
// Nothing here is blurred live, so a panel costs no more to draw than a plain one. flat: a list
// inside another panel. (`accent` and `tint` are kept so older callers still work.)
Item {
    id: root
    property color accent: Tokens.accent
    property bool tint: false
    property bool flat: false
    property real radius: flat ? 12 : Tokens.radiusCard
    default property alias content: inner.data
    Repeater {                                    // soft shadow: rings that fade outwards and down
        model: root.flat ? 0 : 5
        Rectangle {
            readonly property int k: 2 * (index + 1)
            x: -k; y: 3 - index; width: root.width + 2 * k; height: root.height + k + 2 * index
            radius: root.radius + k; color: "transparent"; border.width: 2
            border.color: Tokens.light ? Qt.rgba(0.12, 0.16, 0.27, 0.020 - index * 0.0036) : Qt.rgba(0, 0, 0, 0.10 - index * 0.018)
        }
    }
    Rectangle {
        id: face
        anchors.fill: parent
        radius: root.radius
        color: Tokens.card
        border.width: root.flat ? 0 : 1; border.color: Tokens.light ? Qt.rgba(0.08, 0.12, 0.2, 0.05) : Tokens.line
        gradient: root.flat ? wellFill : sheen
        Gradient { id: wellFill
            GradientStop { position: 0; color: Tokens.well }
            GradientStop { position: 1; color: Tokens.well } }
        Gradient { id: sheen                      // a touch lighter at the top
            GradientStop { position: 0; color: Qt.tint(Tokens.card, Tokens.sheen) }
            GradientStop { position: 0.46; color: Tokens.card }
            GradientStop { position: 1; color: Tokens.card } }
    }
    Rectangle {                                   // the highlight along the top edge
        visible: !root.flat
        x: root.radius; y: 1; width: parent.width - root.radius * 2; height: 1
        color: Tokens.glassHi
    }
    Item { id: inner; anchors.fill: parent }
}
