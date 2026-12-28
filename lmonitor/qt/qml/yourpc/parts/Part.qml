import QtQuick
import QtQuick.Effects
import Lmonitor

// One part of the picture (its children are drawn in scene coordinates). It fades up into
// place when the page opens (staggered by `order`), lifts and gets a glow when pointed at,
// and steps back (dim) while another part is opened.
Item {
    id: p
    property string part: ""
    property int order: 0
    property bool hovered: false
    property bool dimmed: false                 // another part is open
    property bool selected: false               // this part is open
    property real lift: hovered && !dimmed ? 1 : 0
    Behavior on lift { NumberAnimation { duration: Motion.ms(300); easing.type: Easing.OutCubic } }
    property real dim: dimmed && !selected ? 1 : 0
    Behavior on dim { NumberAnimation { duration: Motion.ms(450); easing.type: Easing.InOutQuad } }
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
    Item { id: content; x: -p.box[0]; y: -p.box[1]; width: p.width; height: p.height }      // (its size only lets the glow take its picture)
    opacity: enter * (1 - 0.88 * dim)
    transform: Translate { x: p.ox; y: 14 * (1 - p.enter) - 4 * p.lift + p.oy }

    // light: a soft accent glow behind the part while it is pointed at or open. The part itself is always drawn as it is: until
    // 1.44.0 it became a picture with the glow in it, which was blurred, pale and jagged (user, 2026-12-28). Only the glow is made from a
    // picture, taken once, so turning fans are not drawn twice. Not with the software renderer (no effects there).
    readonly property real light: Math.max(lift, selected ? 1 : 0)
    readonly property bool fx: GraphicsInfo.api !== GraphicsInfo.Software
    Loader {
        z: -1; width: p.width; height: p.height
        active: p.fx && p.light > 0.01
        sourceComponent: Item {
            ShaderEffectSource { id: shape; anchors.fill: parent; sourceItem: content; live: false
                                 sourceRect: Qt.rect(p.box[0], p.box[1], p.box[2], p.box[3]) }
            Connections { target: Tokens                    // light / dark while a part is lit: a new picture
                          function onLightChanged() { shape.scheduleUpdate() } }
            MultiEffect {
                anchors.fill: parent; source: shape
                shadowEnabled: true; shadowBlur: 0.5; shadowColor: Tokens.accentA(0.75 * p.light)
                shadowHorizontalOffset: 0; shadowVerticalOffset: 0; autoPaddingEnabled: true
            }
        }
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
