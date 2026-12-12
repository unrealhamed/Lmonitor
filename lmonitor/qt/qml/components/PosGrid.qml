import QtQuick
import Lmonitor

// 1.40.0: pick a place on the screen - a small grid of spots, the chosen one filled.
// cells: the value of each spot, row by row ("" = not a spot); the grid is always drawn as you see
// the screen (not mirrored in Persian).
Rectangle {
    id: root
    property int columns: 3
    property var cells: []
    property string value: ""
    signal picked(string v)
    readonly property int rows: Math.ceil(cells.length / columns)
    width: columns * 26 + (columns - 1) * 4 + 12; height: rows * 18 + (rows - 1) * 4 + 12
    radius: 9; color: Tokens.well; border.width: 1; border.color: Tokens.line
    Grid {
        x: 6; y: 6; columns: root.columns; spacing: 4
        LayoutMirroring.enabled: false
        Repeater {
            model: root.cells.length
            Rectangle {
                // the stage is drawn mirrored in Persian: read the cells from the other end of each row
                readonly property int col: index % root.columns
                readonly property string v: root.cells[Tr.rtl ? index - col + (root.columns - 1 - col) : index] || ""
                width: 26; height: 18; radius: 4
                color: v === "" ? "transparent" : v === root.value ? Tokens.accent : ma.containsMouse ? Tokens.fg(0.18) : Tokens.fg(0.09)
                MouseArea { id: ma; anchors.fill: parent; enabled: parent.v !== ""; hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor; onClicked: root.picked(parent.v) }
            }
        }
    }
}
