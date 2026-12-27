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
    property int _fast: 0           // charts on screen whose lines move fast enough to need the full beat
    function want(key, fast) {
        if (!_req[key]) _n++
        if (fast !== (_req[key] === 2)) _fast += fast ? 1 : -1
        _req[key] = fast ? 2 : 1
    }
    function drop(key) { if (_req[key]) { if (_req[key] === 2) _fast--; delete _req[key]; _n-- } }
    // Lite mode, Power saver, Windows' animations off: no beat at all; a chart takes one step with every new reading (4 a second)
    property bool calm: false
    // 1.44.0: another program has been in front for some seconds (Main.qml `away`): the fans run down within a second, then nothing
    // moves by itself and the numbers and charts take one step a second. A click, a key, the pointer over the window: all is back.
    property bool away: false
    property real _pace: 1                  // 1 = full speed .. 0 = at rest
    readonly property bool resting: away && _pace <= 0
    onAwayChanged: { if (!away) { _pace = 1; if (_next) take(_next) } else if (!beating) _pace = 0 }
    onRestingChanged: Motion.resting = resting
    readonly property bool running: active && _n > 0 && !calm && !resting
    // The one beat of the window: the chart lines and what moves on Home (Motion.qml) step together with every other
    // animation, so they share a picture. How often: qt/pace.py - at most 60 a second whatever the screen, an even share
    // of its refreshes, 30 with Lite mode / Power saver (1.43.0; before, a 144 Hz screen drew 78 a second).
    readonly property bool beating: running || Motion.moving
    // The map on Home by itself (slow fans, air, lines) and charts whose lines creep (LiveLine.quick: a minute across the page) take a slower beat, about 30 a second: half the drawing (1.44.0). It is a
    // timer of its own (qt/bridge.py slowBeat), a whole number of the screen's refreshes long, so its steps are even. The full beat
    // comes back while the pointer moves, a page comes in or a part is open (`awake`, Motion.nearby): then other things move too.
    property bool slow: false               // set by Main.qml: there is such a timer
    property bool awake: true
    readonly property bool half: slow && !awake && beating && _fast === 0 && !Motion.nearby
    property Timer rest: Timer { interval: 1500; onTriggered: clk.awake = false }
    function wake() { awake = true; rest.restart() }
    property real _last: 0
    function beat(dt) {
        if (_next) { live = _next; _next = null }
        if (running) now = Date.now()
        if (Motion.moving) Motion.step(Math.min(dt, 0.1) * _pace)         // after a hiccup: no jump
        if (away) _pace = Math.max(0, _pace - Math.min(dt, 0.1) / 0.8)
    }
    function slowBeat() { if (!half) return; var t = Date.now(), dt = _last ? (t - _last) / 1000 : 0.033; _last = t; beat(dt) }
    onHalfChanged: _last = 0
    // New readings come in between two steps: they wait for the next one, or they cost a picture of their own.
    property var _next: null
    function take(v) { live = v; _next = null; if (calm || resting) now = Date.now() }
    function feed(v) { if (beating) _next = v; else take(v) }
    onBeatingChanged: if (!beating) { if (away) _pace = 0; if (_next) take(_next) }
    property FrameAnimation frames: FrameAnimation {
        running: clk.beating && !clk.half
        onTriggered: clk.beat(frameTime)
    }
}
