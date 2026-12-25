import QtQuick
import Lmonitor

// The copper plate of a laptop's cooler on one chip, with its four arms and screws.
Item {
    id: pl
    property var chip: [0, 0, 50, 50]       // the chip under it
    property real rise: 0                   // the map leans back: how much of its edge is seen (parts/Lift.qml)
    property real loose: 0                  // how far the screws stand out
    readonly property real px: chip[0] - 8
    readonly property real py: chip[1] - 8
    readonly property real pw: chip[2] + 16
    readonly property real ph: chip[3] + 16
    Rectangle { visible: pl.rise > 0.001; x: px; y: py; width: pw; height: ph + 2.6 * pl.rise; radius: 5; color: Tokens.ypCuEdge }
    Rectangle { x: px; y: py; width: pw; height: ph; radius: 5; border.width: 1; border.color: Tokens.ypPlateL
                gradient: Gradient { GradientStop { position: 0; color: Tokens.ypPlateA } GradientStop { position: 1; color: Tokens.ypPlateB } } }
    Sketch { stroke: Tokens.ypPlateL; sw: 3; opacity: 0.7
             d: "M" + (px - 5) + "," + (py + 6) + " L" + (px + 4) + "," + (py + 14) + " M" + (px + pw + 5) + "," + (py + 6) + " L" + (px + pw - 4) + "," + (py + 14)
                + " M" + (px - 5) + "," + (py + ph - 6) + " L" + (px + 4) + "," + (py + ph - 14) + " M" + (px + pw + 5) + "," + (py + ph - 6) + " L" + (px + pw - 4) + "," + (py + ph - 14) }
    Repeater {
        model: 4
        Item {
            x: index % 2 ? pl.px + pl.pw + 5 : pl.px - 5; y: index < 2 ? pl.py + 6 : pl.py + pl.ph - 6
            Rectangle { visible: pl.loose > 0; x: -1.3; y: -pl.loose * pl.rise; width: 2.6; height: pl.loose * pl.rise; color: Tokens.ypEdge }
            Rectangle { x: -4; y: -4 - pl.loose * pl.rise; width: 8; height: 8; radius: 4; color: Tokens.light ? Tokens.ypBody : Tokens.ypPart; border.width: 1; border.color: Tokens.ypEdge
                        Rectangle { anchors.centerIn: parent; width: 2.8; height: 2.8; radius: 1.4; color: Tokens.ypEdge } }
        }
    }
}
