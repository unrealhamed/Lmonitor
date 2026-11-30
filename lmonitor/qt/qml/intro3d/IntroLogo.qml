import QtQuick
import "Timeline.mjs" as TL

// The startup intro without 3D (no Qt Quick 3D, or Windows draws without the graphics card):
// the logo and brand reveal only, then the app comes in. Esc / a click skips it.
Item {
    id: root
    property var plan: ({})
    property bool shown: true
    signal appEntrance()
    signal introDone()
    property real t: 0
    property bool entered: false
    property bool doneSent: false
    readonly property bool playing: t < 3.4
    FrameAnimation {
        running: root.playing && root.shown
        onTriggered: { root.t += Math.min(frameTime, .05); root.check() }
    }
    function check() {
        if (!entered && t >= 2.9) { entered = true; appEntrance() }
        if (!doneSent && t >= 3.4) { doneSent = true; introDone() }
    }
    function skip() { t = Math.max(t, 2.9); check() }
    IntroOverlay2D {
        anchors.fill: parent
        t: root.t
        plan: root.plan
        laptop: root.plan.laptop === true
        fadeK: TL.sm(TL.seg(root.t, 2.8, 3.3))
        fadeMark: 1 - TL.sm(TL.seg(root.t, 2.8, 3.3))
    }
    focus: true
    Keys.onPressed: function (e) { root.skip(); e.accepted = true }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onPressed: root.skip() }
}
