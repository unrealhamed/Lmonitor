import QtQuick
import Lmonitor
import "../lift.js" as L

// Lifts a part out of the map and back: t runs 0 (the map) .. 1 (the cooler or the card is up) .. 2 (one part in its layers).
// Nothing runs while the map lies there; turning back in the middle of a movement starts from where it is.
Item {
    id: li
    property string part: ""                // what is lifted: pipes, cpu, gpu, ram, a drive, battery, psu
    property real t: 0
    property int goal: 0
    property bool brisk: false              // a part that opens in one movement (RAM, a drive, the battery, the power supply): 2 s
    property var view: function (v) { return L.look(v, [0, 0], 1, 0, [0, 0], 1, 0) }       // t -> how it is looked at (lift.js)
    readonly property var c: view(t)
    readonly property real rise: c.up / c.f                                                // a height of 1, in the map's own units
    readonly property bool resting: t === 0 && goal === 0
    property int hot: -1                    // the layer that is pointed at: the others step back
    signal arrived(int at)

    function go(p, to) {
        hot = -1; part = p; run.stop(); goal = to
        if (Motion.reduced || t === to) { t = to; arrived(to); return }
        var up = to > t
        one.to = up ? Math.max(t, Math.min(1, to)) : to
        one.duration = up ? Math.max(1, (brisk ? 1000 : 1650) * (one.to - t)) : Math.max(1, 480 * (t - to))
        two.to = to; two.duration = up ? Math.max(1, (brisk ? 1000 : 1450) * (to - one.to)) : 1
        run.restart()
    }
    function bob(i) { return c.sway[i] > 0 ? 2 * Motion.wave(7.2, i * 0.12) * c.sway[i] : 0 }    // what hangs in the air is never quite still
    SequentialAnimation {
        id: run
        NumberAnimation { id: one; target: li; property: "t" }
        NumberAnimation { id: two; target: li; property: "t" }
        ScriptAction { script: li.arrived(li.goal) }
    }
}
