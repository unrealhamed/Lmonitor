import QtQuick
import Lmonitor

// Shows the overlay bar over a colourful backdrop (so the opacity is visible) and scales it
// down when it is wider than the box.
// The bar sits in its own box that is scaled; the bar itself is not. (Scaling the bar directly
// broke in Persian: the bar turns itself back inside the mirrored window around the middle of
// its FULL width, so the scaled bar slid partly or completely out of view.)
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
        // never below 60 % (smaller is unreadable); a bar longer than that is cut at its end, so
        // FPS and GPU - the start of the bar - always stay visible
        readonly property real k: bar.implicitWidth > 0 ? Math.max(0.6, Math.min(1, (root.width - 20) / bar.implicitWidth)) : 1
        width: bar.implicitWidth; height: bar.implicitHeight
        transformOrigin: Item.TopLeft
        scale: k
        // in Persian the window is drawn mirrored: start the bar at the visible left edge there too
        x: Tr.rtl ? root.width - 10 - width * k : 10
        y: (root.height - height * k) / 2
        OverlayBar { id: bar; model: root.model; style: root.style }
    }
}
