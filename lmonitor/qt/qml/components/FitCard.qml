import QtQuick
import Lmonitor

// The card design of the overlay (1.31.0) over the same colourful backdrop as FitBar, scaled down
// to fit the preview box (width and height). As in FitBar the card sits in its own scaled box,
// so the Persian upright turn happens around the card's full size and it stays in view.
Rectangle {
    id: root
    property var model: ({groups: [], graph: null})
    property var style: ({})
    radius: 10; clip: true
    border.width: 1; border.color: Tokens.line
    gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0.0; color: "#1f3b5c" }
        GradientStop { position: 0.5; color: "#5a3d7a" }
        GradientStop { position: 1.0; color: "#7a4a3a" }
    }
    Rectangle { x: parent.width * 0.18; y: -parent.height * 0.3; width: parent.height * 1.4; height: width; radius: width / 2
                color: Qt.rgba(1, 1, 1, 0.10) }
    Rectangle { x: parent.width * 0.62; y: parent.height * 0.35; width: parent.height * 1.1; height: width; radius: width / 2
                color: Qt.rgba(1, 0.8, 0.4, 0.18) }
    Item {
        id: box
        readonly property real k: oc.implicitWidth > 0 && oc.implicitHeight > 0
            ? Math.max(0.45, Math.min(1, (root.width - 20) / oc.implicitWidth, (root.height - 12) / oc.implicitHeight)) : 1
        width: oc.implicitWidth; height: oc.implicitHeight
        transformOrigin: Item.TopLeft
        scale: k
        x: Tr.rtl ? root.width - 10 - width * k : 10
        y: Math.max(6, (root.height - height * k) / 2)
        OverlayCard { id: oc; objectName: "previewCard"; anchors.fill: parent; model: root.model; style: root.style }
    }
}
