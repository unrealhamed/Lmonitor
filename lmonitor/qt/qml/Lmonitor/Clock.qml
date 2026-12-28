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
    function want(key) { if (!_req[key]) { _req[key] = true; _n++ } }
    function drop(key) { if (_req[key]) { delete _req[key]; _n-- } }
    // Lite mode, Power saver, Windows' animations off: no beat at all; a chart takes one step with every new reading (4 a second)
    property bool calm: false
    // 1.44.0: another program has been in front for some seconds (Main.qml `away`): the fans run down within a second, then nothing
    // moves by itself and the numbers and charts take one step a second. A click, a key, the pointer over the window: all is back.
    property bool away: false
    property real _even: 0.02               // seconds of a usual beat
    property real _pace: 1                  // 1 = full speed .. 0 = at rest
    readonly property bool resting: away && _pace <= 0
    onAwayChanged: { if (!away) { _pace = 1; if (_next) take(_next) } else if (!beating) _pace = 0 }
    onRestingChanged: Motion.resting = resting
    readonly property bool running: active && _n > 0 && !calm && !resting
    // The one beat of the window: the chart lines and what moves on Home (Motion.qml) step together with every other
    // animation, so they share a picture. How often: qt/pace.py - at most 60 a second whatever the screen, an even share
    // of its refreshes, 30 with Lite mode / Power saver (1.43.0; before, a 144 Hz screen drew 78 a second).
    readonly property bool beating: running || Motion.moving
    // (1.44.0 tried half of it for the map by itself and for slow lines: it looked jerky to the user and saved about 1 % of the processor.)
    function beat(dt) {
        if (_next) { live = _next; _next = null } else turn()
        if (running) now = Date.now()
        // An even step: the measured time jitters by some ms from beat to beat, the pictures stand equally long. After a hiccup: no jump
        dt = Math.min(dt, 0.1); _even += (Math.min(dt, 1.5 * _even) - _even) * 0.15
        if (Motion.moving) Motion.step((Math.abs(dt - _even) < 0.5 * _even ? _even : Math.min(dt, 1.5 * _even)) * _pace)
        if (away) _pace = Math.max(0, _pace - Math.min(dt, 0.1) / 0.8)
    }
    // backend.dashboard, once a second: read here once for the whole window (every read of it copies all of it), and taken in turns. All at
    // once it held the window up for 16 ms, longer than a beat has left, and the fans on Home stuttered every second.
    property var told: ({})
    property var dash: ({})                 // for every page
    property var map: null                  // its readings of the parts, for the drawing on Home: they come in with the next beat
    property int _turn: 0                   // 2 = both wait, 1 = the drawing waits
    onToldChanged: {
        var stuck = _turn > 0               // no beat came since the last numbers: do not wait for one again
        _turn = 2
        if (stuck || !beating || !dash.ready) { turn(); turn() }
    }
    function turn() {
        if (_turn === 2) dash = told || ({})
        else if (_turn === 1) map = dash.ready === true && dash.yp ? dash.yp : null
        if (_turn > 0) --_turn
    }
    // New readings come in between two steps: they wait for the next one, or they cost a picture of their own.
    property var _next: null
    function take(v) { live = v; _next = null; if (calm || resting) now = Date.now() }
    function feed(v) { if (beating) _next = v; else take(v) }
    onBeatingChanged: if (!beating) { turn(); turn(); if (away) _pace = 0; if (_next) take(_next) }
    property FrameAnimation frames: FrameAnimation {
        running: clk.beating
        onTriggered: clk.beat(frameTime)
    }
}
