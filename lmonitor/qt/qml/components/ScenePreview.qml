import QtQuick
import Lmonitor
import "."

// 1.40.0: an overlay shown where it sits on the screen, over a game picture (16:9). fx / fy: 0 =
// left / top, 1 = right / bottom of the free room - always as you see it, also in Persian (the
// window is drawn mirrored there, so the x is turned around here). A fixed picture: nothing in it moves.
Item {
    id: root
    property Component overlay
    property real fx: 0
    property real fy: 0
    property real minScale: 0.45
    property real sceneRadius: 14
    // the picture behind it: its own, or (shared) the one another preview of this size has painted already
    property bool shared: false
    property Item picture: null
    readonly property bool lends: shared && GraphicsInfo.api !== GraphicsInfo.Software
    readonly property Item scenery: own.item
    Loader { id: own; anchors.fill: parent; active: !root.lends; sourceComponent: GameScene { radius: root.sceneRadius } }
    Loader {
        anchors.fill: parent; active: root.lends && root.picture !== null
        sourceComponent: ShaderEffectSource {
            sourceItem: root.picture
            transform: Scale { origin.x: root.width / 2; xScale: Tr.rtl ? -1 : 1 }      // as GameScene turns itself
        }
    }
    Item {
        id: box
        readonly property real k: width > 0 && height > 0 ? Math.max(root.minScale, Math.min(1, (root.width * 0.94) / width, (root.height * 0.9) / height)) : 1
        readonly property real mx: root.width * 0.025
        readonly property real my: root.height * 0.04
        width: ld.item ? ld.item.implicitWidth : 0; height: ld.item ? ld.item.implicitHeight : 0
        transformOrigin: Item.TopLeft
        scale: k
        readonly property real vx: mx + Math.max(1, root.width - 2 * mx - width * k) * root.fx      // as seen
        x: Tr.rtl ? root.width - vx - width * k : vx
        y: my + Math.max(1, root.height - 2 * my - height * k) * root.fy
        Loader { id: ld; sourceComponent: root.overlay }
    }
}
