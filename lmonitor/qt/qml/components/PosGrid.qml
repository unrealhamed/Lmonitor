import QtQuick
import Lmonitor

// 1.40.0: pick a place on the screen - a small grid of spots, the chosen one filled.
// cells: the value of each spot, row by row ("" = not a spot); the grid is always drawn as you see
// the screen (not mirrored in Persian). 1.41.1: the overlay's place is always marked - one that was dragged ("custom")
// marks the nearest spot (at: where it rests, 0..1 across and down); Tab reaches the grid, the arrows and Space / Enter pick.
Rectangle {
    id: root
    property int columns: 3
    property var cells: []
    property string value: ""
    property var at: null
    signal picked(string v)
    readonly property int rows: Math.ceil(cells.length / columns)
    readonly property string shown: cells.indexOf(value) >= 0 ? value : nearest()
    property int focusCell: 0                    // the spot the keyboard is on (counted as on the screen)
    function nearest() {
        if (!at || at.x === undefined) return ""
        var c = Math.max(0, Math.min(columns - 1, Math.round(at.x * (columns - 1)))), r = Math.max(0, Math.min(rows - 1, Math.round(at.y * (rows - 1))))
        return cells[r * columns + c] || ""
    }
    function move(dx, dy) {
        Motion.keys = true
        var c = focusCell % columns + dx, r = Math.floor(focusCell / columns) + dy
        if (c >= 0 && c < columns && r >= 0 && r < rows) focusCell = r * columns + c
    }
    function pick(i) { if (cells[i]) { focusCell = i; picked(cells[i]) } }
    activeFocusOnTab: true
    onActiveFocusChanged: if (activeFocus) focusCell = Math.max(0, cells.indexOf(shown))
    Keys.onLeftPressed: move(-1, 0)
    Keys.onRightPressed: move(1, 0)
    Keys.onUpPressed: move(0, -1)
    Keys.onDownPressed: move(0, 1)
    Keys.onSpacePressed: pick(focusCell)
    Keys.onReturnPressed: pick(focusCell)
    Keys.onEnterPressed: pick(focusCell)
    width: columns * 26 + (columns - 1) * 4 + 12; height: rows * 18 + (rows - 1) * 4 + 12
    radius: 9; color: Tokens.well; border.width: 1; border.color: activeFocus && Motion.keys ? Tokens.accentA(0.6) : Tokens.line
    Grid {
        x: 6; y: 6; columns: root.columns; spacing: 4
        LayoutMirroring.enabled: false
        Repeater {
            model: root.cells.length
            Rectangle {
                // the stage is drawn mirrored in Persian: read the cells from the other end of each row
                readonly property int col: index % root.columns
                readonly property int cell: Tr.rtl ? index - col + (root.columns - 1 - col) : index
                readonly property string v: root.cells[cell] || ""
                readonly property bool on: v !== "" && v === root.shown
                objectName: "pos_" + v
                width: 26; height: 18; radius: 4
                color: v === "" ? "transparent" : on ? Tokens.accent : ma.containsMouse ? Tokens.fg(0.18) : Tokens.fg(0.09)
                border.width: root.activeFocus && Motion.keys && root.focusCell === cell ? 2 : 0
                border.color: on ? Tokens.text : Tokens.accent
                MouseArea { id: ma; anchors.fill: parent; enabled: parent.v !== ""; hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor; onClicked: { root.forceActiveFocus(); root.pick(parent.cell) } }
            }
        }
    }
}
