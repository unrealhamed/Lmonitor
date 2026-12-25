import QtQuick
import QtQuick.Window
import Lmonitor

// The parts of the map that stand still, drawn once and kept as one picture (1.43.0). Before, all their shapes were drawn again
// for every step of the fans. The picture lies exactly on the screen's own dots, so it is as sharp as the shapes themselves;
// it is made anew only when something in it changes. Not while the map is zoomed: then the shapes are drawn as they are.
Item {
    id: st
    property var box: [0, 0, 820, 640]
    property bool still: false              // the drawing lies there whole, nothing zooms or moves it
    default property alias drawing: inner.data
    readonly property bool fx: GraphicsInfo.api !== GraphicsInfo.Software
    property var at: box                    // the box, grown to whole dots of the screen
    property size dots: Qt.size(0, 0)
    readonly property bool kept: fx && still && dots.width > 0
    // kept: this item is as many units large as the picture has dots and is made smaller again by `ux` / `uy` (two: a lifted map is seen at an angle); the picture itself lies at
    // 0,0 in it. Qt makes a picture that starts at a fraction (14.67) one unit larger: the right end of the map lay 1-2 dots too far
    // out, so the fans looked uneven beside the case.
    readonly property real ux: kept ? at[2] / dots.width : 1
    readonly property real uy: kept ? at[3] / dots.height : 1
    x: at[0]; y: at[1]; width: kept ? dots.width : at[2]; height: kept ? dots.height : at[3]
    transform: Scale { xScale: st.ux; yScale: st.uy }
    function align() {
        var p = st.parent, k = Screen.devicePixelRatio
        if (!p || !still || !fx) return
        var a = p.mapToItem(null, box[0], box[1]), b = p.mapToItem(null, box[0] + box[2], box[1] + box[3])
        var x0 = Math.floor(Math.min(a.x, b.x) * k + 0.01), x1 = Math.ceil(Math.max(a.x, b.x) * k - 0.01)
        var y0 = Math.floor(Math.min(a.y, b.y) * k + 0.01), y1 = Math.ceil(Math.max(a.y, b.y) * k - 0.01)
        var c = p.mapFromItem(null, x0 / k, y0 / k), d = p.mapFromItem(null, x1 / k, y1 / k)
        if (!(x1 > x0 && y1 > y0) || !isFinite(c.x + d.x + c.y + d.y)) return
        var n = [Math.min(c.x, d.x), Math.min(c.y, d.y), Math.abs(d.x - c.x), Math.abs(d.y - c.y)]
        if (n.some(function (v, i) { return Math.abs(v - st.at[i]) > 0.02 })) at = n
        if (dots.width !== x1 - x0 || dots.height !== y1 - y0) dots = Qt.size(x1 - x0, y1 - y0)
    }
    onBoxChanged: { at = box; align() }
    onStillChanged: align()
    Component.onCompleted: align()
    Connections { target: Motion
                  function onSceneMoved() { st.align() } }
    Item {
        width: st.width; height: st.height
        layer.enabled: st.kept
        layer.textureSize: st.dots
        layer.smooth: true
        Item { id: inner; x: -st.at[0] / st.ux; y: -st.at[1] / st.uy; transform: Scale { xScale: 1 / st.ux; yScale: 1 / st.uy } }
    }
}
