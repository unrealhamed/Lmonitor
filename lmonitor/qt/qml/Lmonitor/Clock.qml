pragma Singleton
import QtQuick

// One shared clock for every moving chart of the window. While a chart is on screen it steps with
// the window's own frames, so each frame shows the line where it belongs at that moment (1.40.0;
// before, a timer as slow as 10 steps a second moved the slow lines in visible jerks). It does not
// run at all while no chart is on screen, the window is hidden or a full-screen game is in front.
QtObject {
    id: clk
    property real now: Date.now()
    property bool active: true
    property bool lowEnd: false     // a weak PC: 30 steps a second
    property var live: ({})         // backend.live: the small live charts read it here (set by Main.qml)
    property var _req: ({})
    property int _n: 0
    property int _seq: 0
    function newKey() { return ++_seq }
    function want(key) { if (!_req[key]) { _req[key] = 1; _n++ } }
    function drop(key) { if (_req[key]) { delete _req[key]; _n-- } }
    readonly property bool running: active && _n > 0
    // The one beat of the window: the chart lines and what moves on Home (Motion.qml) step together, so they share a frame.
    // About 60 steps a second whatever the screen. A FrameAnimation makes the window draw every frame of the screen, also
    // the ones it skips: on a 144 Hz screen 148 pictures a second for 72 steps. So on a fast screen a timer gives the
    // beat (about 75 pictures, half the work: measured 2026-12-23); on a 60 Hz one the frames themselves do (1.42.0).
    property bool fast: false       // the window is on a screen with more than 90 Hz (set by Main.qml)
    readonly property bool beating: running || Motion.moving
    property int _skip: 0
    property real _dt: 0
    property real _last: 0
    onBeatingChanged: { _last = 0; _dt = 0 }
    function beat(dt) {
        if (running) now = Date.now()
        if (Motion.moving) Motion.step(Math.min(dt, 0.1))         // after a hiccup: no jump
    }
    property FrameAnimation frames: FrameAnimation {
        running: clk.beating && !clk.lowEnd && !clk.fast
        onTriggered: {
            clk._dt += Math.min(smoothFrameTime, 0.05)
            var every = Math.max(1, Math.round(0.0166 / Math.max(0.001, smoothFrameTime)))
            if (++clk._skip < every) return
            clk._skip = 0
            var dt = clk._dt
            clk._dt = 0
            clk.beat(dt)
        }
    }
    property Timer ticker: Timer {
        interval: clk.lowEnd ? 33 : 14; repeat: true
        running: clk.beating && (clk.lowEnd || clk.fast)
        onRunningChanged: clk._last = 0
        onTriggered: {
            var t = Date.now(), dt = clk._last > 0 ? (t - clk._last) / 1000 : 0
            clk._last = t
            clk.beat(Math.max(0, dt))
        }
    }
}
