import QtQuick
import QtQuick.Effects
import Lmonitor

// One part of the picture (its children are drawn in scene coordinates). It fades up into
// place when the page opens (staggered by `order`), lifts and lights up when pointed at,
// and steps back (dim, a little blurred) while another part is opened.
Item {
    id: p
    property string part: ""
    property int order: 0
    property bool hovered: false
    property bool dimmed: false                 // another part is open
    property bool selected: false               // this part is open
    property bool introRun: false
    property real lift: hovered && !dimmed ? 1 : 0
    Behavior on lift { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
    property real dim: dimmed && !selected ? 1 : 0
    Behavior on dim { NumberAnimation { duration: 450; easing.type: Easing.InOutQuad } }
    property real enter: 1                      // 0 = not shown yet (intro)
    property real ox: 0                         // moved out of place (the launch intro's exploded view)
    property real oy: 0
    // the area the part's drawing covers (scene coordinates); the children are drawn in scene
    // coordinates too (they sit in `content`, moved back by the box corner)
    property var box: [0, 0, 10, 10]
    default property alias drawing: content.data
    readonly property real cx: box[0] + box[2] / 2
    readonly property real cy: box[1] + box[3] / 2

    x: box[0]; y: box[1]; width: box[2]; height: box[3]
    Item { id: content; x: -p.box[0]; y: -p.box[1] }
    opacity: enter * (1 - 0.88 * dim)
    transform: Translate { x: p.ox; y: 14 * (1 - p.enter) - 4 * p.lift + p.oy }

    // light: brighter + a soft accent glow while pointed at or open. The extra layer exists only
    // then (one part at a time), drawn at the zoomed size so it stays sharp. Stepping back is a
    // plain fade (no layer: cheap). Not with the software renderer (no effects there).
    readonly property real light: Math.max(lift, selected ? 1 : 0)
    readonly property bool fx: GraphicsInfo.api !== GraphicsInfo.Software
    layer.enabled: fx && light > 0.01
    layer.smooth: true
    layer.textureSize: Qt.size(Math.ceil(width * Motion.sceneScale), Math.ceil(height * Motion.sceneScale))
    layer.effect: MultiEffect {
        brightness: 0.18 * p.light
        shadowEnabled: true
        shadowColor: Tokens.accentA(0.55 * p.light)
        shadowBlur: 0.5
        shadowHorizontalOffset: 0; shadowVerticalOffset: 0
        autoPaddingEnabled: true
    }

    function intro(delayBase) {
        enter = 0
        introAnim.stop()
        introPause.duration = Motion.reduced ? 0 : (delayBase || 0) + order * 85
        introRise.duration = Motion.reduced ? 250 : 700
        introAnim.start()
    }
    SequentialAnimation {
        id: introAnim
        PauseAnimation { id: introPause; duration: 0 }
        NumberAnimation { id: introRise; target: p; property: "enter"; from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
    }
}
