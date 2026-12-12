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
    property FrameAnimation frames: FrameAnimation {
        running: clk.running && !clk.lowEnd
        onTriggered: clk.now = Date.now()
    }
    property Timer ticker: Timer {
        interval: 33; repeat: true
        running: clk.running && clk.lowEnd
        onTriggered: clk.now = Date.now()
    }
}
