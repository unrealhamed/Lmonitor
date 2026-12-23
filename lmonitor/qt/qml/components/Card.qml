import QtQuick
import Lmonitor
import "."

// A glass panel (1.40.0): translucent over the window's still wallpaper, with the light of components/Glass.qml (1.42.0)
// and a soft shadow around it (never under it: the panel is see-through).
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
        model: root.flat || Tokens.solid ? 0 : 5
        Rectangle {
            readonly property int k: 2 * (index + 1)
            x: -k; y: 3 - index; width: root.width + 2 * k; height: root.height + k + 2 * index
            radius: root.radius + k; color: "transparent"; border.width: 2
            border.color: Tokens.light ? Qt.rgba(0.12, 0.16, 0.27, 0.024 - index * 0.0043) : Qt.rgba(0, 0, 0, 0.12 - index * 0.022)
        }
    }
    Rectangle { visible: root.flat; anchors.fill: parent; radius: root.radius; color: Tokens.well }
    Glass { visible: !root.flat; anchors.fill: parent; radius: root.radius }
    Item { id: inner; anchors.fill: parent }
}
