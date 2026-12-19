import QtQuick
import Lmonitor
import "."

// 1.40.0: an overlay shown where it sits on the screen, over a game picture (16:9). fx / fy: 0 =
// left / top, 1 = right / bottom of the free room - always as you see it, also in Persian (the
// window is drawn mirrored there, so the x is turned around here). Drag it to place it.
Item {
    id: root
    property Component overlay
    property real fx: 0
    property real fy: 0
    property real minScale: 0.45
    readonly property Item item: ld.item
    signal placed(real fx, real fy)
    GameScene { anchors.fill: parent }
    Item {
        id: box
        readonly property real iw: ld.item ? ld.item.implicitWidth : 0
        readonly property real ih: ld.item ? ld.item.implicitHeight : 0
        readonly property real k: iw > 0 && ih > 0 ? Math.max(root.minScale, Math.min(1, (root.width * 0.94) / iw, (root.height * 0.9) / ih)) : 1
        readonly property real mx: root.width * 0.025
        readonly property real my: root.height * 0.04
        readonly property real roomX: Math.max(1, root.width - 2 * mx - iw * k)
        readonly property real roomY: Math.max(1, root.height - 2 * my - ih * k)
        property bool dragging: false
        property real dx: 0                        // while dragged: the place as fractions
        property real dy: 0
        property real px: dragging ? dx : root.fx
        property real py: dragging ? dy : root.fy
        Behavior on px { enabled: !box.dragging; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Behavior on py { enabled: !box.dragging; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        width: iw; height: ih
        transformOrigin: Item.TopLeft
        scale: k
        readonly property real vx: mx + roomX * px      // as seen
        x: Tr.rtl ? root.width - vx - iw * k : vx
        y: my + roomY * py
        Loader { id: ld; sourceComponent: root.overlay }
        MouseArea {
            anchors.fill: parent
            // 1.41.0 fix: the page around it scrolls - without this the page took over a mostly vertical
            // drag (it scrolled and bounced, the overlay stayed behind half way)
            preventStealing: true
            cursorShape: box.dragging ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            property point from: Qt.point(0, 0)
            property point at: Qt.point(0, 0)
            onPressed: function (m) { from = mapToItem(root, m.x, m.y); at = Qt.point(root.fx, root.fy); box.dx = at.x; box.dy = at.y; box.dragging = true }
            onPositionChanged: function (m) {
                if (!box.dragging) return
                var p = mapToItem(root, m.x, m.y), s = Tr.rtl ? -1 : 1
                box.dx = Math.max(0, Math.min(1, at.x + s * (p.x - from.x) / box.roomX))
                box.dy = Math.max(0, Math.min(1, at.y + (p.y - from.y) / box.roomY))
            }
            onReleased: {
                var moved = Math.abs(box.dx - at.x) > 0.004 || Math.abs(box.dy - at.y) > 0.004
                if (moved) root.placed(box.dx, box.dy)
                box.dragging = false
            }
            onCanceled: box.dragging = false        // back to the saved place

        }
    }
}
