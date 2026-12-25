import QtQuick
import Lmonitor

// The working parts of a chip, each filled as far as it works right now. `loads`: 0..100 for each (Windows' own per-core
// numbers); nothing read = empty. The small cores of an Intel chip (`small` of them) stand in columns of their own.
Item {
    id: co
    property var loads: []
    property int big: 4
    property int small: 0
    property int cols: 4                    // of the big ones
    property int smallCols: 2
    property color tone: Tokens.cpu
    property real gap: 1
    readonly property color base: Tokens.light ? "#26344A" : "#11161D"
    readonly property real bigW: small > 0 ? width * 0.58 : width
    component Cell: Rectangle {
        property real v: 0
        radius: 1; color: Motion.mix(co.base, co.tone, 0.14)
        border.width: 0.35; border.color: Tokens.tint(co.tone, 0.6)
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; radius: 1; color: Motion.mix(co.base, co.tone, 0.45 + 0.55 * parent.v)
                    height: parent.height * parent.v
                    Behavior on height { NumberAnimation { duration: Motion.ms(400); easing.type: Easing.OutCubic } } }
    }
    function load(i) { var v = loads[i]; return v === undefined || v === null || isNaN(v) ? 0 : Math.max(0.01, Math.min(1, v / 100)) }
    Repeater {
        model: co.big
        Cell { readonly property int rows: Math.ceil(co.big / co.cols)
               x: (index % co.cols) * co.bigW / co.cols + co.gap / 2; y: Math.floor(index / co.cols) * co.height / rows + co.gap / 2
               width: co.bigW / co.cols - co.gap; height: co.height / rows - co.gap; v: co.load(index) }
    }
    Repeater {
        model: co.small
        Cell { readonly property int rows: Math.ceil(co.small / co.smallCols)
               readonly property real w: (co.width - co.bigW) / co.smallCols
               x: co.bigW + (index % co.smallCols) * w + co.gap / 2; y: Math.floor(index / co.smallCols) * co.height / rows + co.gap / 2
               width: w - co.gap; height: co.height / rows - co.gap; v: co.load(co.big + index) }
    }
}
