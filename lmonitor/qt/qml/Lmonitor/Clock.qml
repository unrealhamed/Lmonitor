pragma Singleton
import QtQuick

// One shared clock for every moving chart (instead of one animation per chart).
// 1.28.2: each chart on screen asks for the step it needs (want / drop): the time its line
// takes to move about 0.6 px. The clock ticks at the fastest of those, and not at all while no
// chart is on screen. Before, it ticked 62 times a second always - also under the overlay bar's
// small FPS graph over a game and for 1-minute charts that move 5 px a second.
QtObject {
    id: clk
    property real now: Date.now()
    property bool active: true
    property bool lowEnd: false     // a weak PC: never faster than 30 steps a second
    property var _req: ({})
    property int _n: 0
    property int _seq: 0
    property int stepMs: 100
    function newKey() { return ++_seq }
    function want(key, ms) { _req[key] = Math.max(1, ms); _update() }
    function drop(key) { if (_req[key] !== undefined) { delete _req[key]; _update() } }
    function _update() {
        var m = 1e9, n = 0
        for (var k in _req) { n++; m = Math.min(m, _req[k]) }
        _n = n
        stepMs = n ? Math.max(lowEnd ? 33 : 16, Math.min(100, Math.round(m))) : 100
    }
    onLowEndChanged: _update()
    // A plain timer, not a per-frame animation: a per-frame animation makes Qt draw the window
    // at the screen's full refresh rate (144 / 165 Hz laptops) - twice the work for the same picture.
    property Timer ticker: Timer {
        interval: clk.stepMs; repeat: true
        running: clk.active && clk._n > 0
        onTriggered: clk.now = Date.now()
    }
}
