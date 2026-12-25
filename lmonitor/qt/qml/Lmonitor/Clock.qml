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
    // Lite mode, Power saver, Windows' animations off: no beat at all; a chart takes one step with every new reading (4 a second)
    property bool calm: false
    readonly property bool running: active && _n > 0 && !calm
    // The one beat of the window: the chart lines and what moves on Home (Motion.qml) step together with every other
    // animation, so they share a picture. How often: qt/pace.py - at most 60 a second whatever the screen, an even share
    // of its refreshes, 30 with Lite mode / Power saver (1.43.0; before, a 144 Hz screen drew 78 a second).
    readonly property bool beating: running || Motion.moving
    // New readings come in between two steps: they wait for the next one, or they cost a picture of their own.
    property var _next: null
    function feed(v) { if (beating) _next = v; else { live = v; _next = null; if (calm) now = Date.now() } }
    onBeatingChanged: if (!beating && _next) { live = _next; _next = null }
    property FrameAnimation frames: FrameAnimation {
        running: clk.beating
        onTriggered: {
            if (clk._next) { clk.live = clk._next; clk._next = null }
            if (clk.running) clk.now = Date.now()
            if (Motion.moving) Motion.step(Math.min(frameTime, 0.1))         // after a hiccup: no jump
        }
    }
}
