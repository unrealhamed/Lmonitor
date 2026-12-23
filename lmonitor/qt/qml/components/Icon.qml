import QtQuick
import Lmonitor
import "../Lmonitor/icons.js" as I

// A line icon of the 1.40.0 design (Lmonitor/icons.js), drawn once and only again when its name,
// color or size changes. In Persian it turns itself back like a text does; `flip` icons (arrows)
// follow the reading direction instead.
Canvas {
    id: c
    property string name: "dots"
    property color color: Tokens.sub
    property real size: 16
    property real stroke: 1.6
    property bool flip: name === "chev" || name === "back" || name === "undo"
    property bool upright: false
    width: size; height: size
    transform: Scale { origin.x: c.width / 2; xScale: c.upright ? -1 : 1 }
    onVisibleChanged: if (visible) requestPaint()          // made while hidden (a page built ahead): never painted until now
    onNameChanged: requestPaint()
    onColorChanged: requestPaint()
    onSizeChanged: requestPaint()
    onStrokeChanged: requestPaint()
    function turn() {
        if (!Tr.rtl && !c.upright) return
        Qt.callLater(function () {
            if (c && c.parent !== null && c.parent !== undefined) c.upright = !c.flip && Tr.rtl && Tr.mirrored(c.parent)
        })
    }
    Component.onCompleted: { if (Tr.rtl && c.parent) c.upright = !c.flip && Tr.mirrored(c.parent); turn() }      // right away, as a text does
    onParentChanged: turn()
    Connections { target: Tr; function onLangChanged() { c.turn() } function onRevChanged() { c.turn() } }
    onPaint: {
        var x = getContext("2d"); x.reset()
        x.scale(width / 24, height / 24)
        x.strokeStyle = c.color; x.lineWidth = c.stroke; x.lineCap = "round"; x.lineJoin = "round"
        // a point written as "h.01" is too short for this painter: a touch longer, it shows as a dot
        x.path = (I.paths[c.name] || I.paths.dots).replace(/([hv])\.01/g, "$1.1")
        x.stroke()
    }
}
