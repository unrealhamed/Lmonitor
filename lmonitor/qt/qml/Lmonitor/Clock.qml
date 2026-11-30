pragma Singleton
import QtQuick

// One shared per-frame clock for every moving chart (instead of one animation per chart).
// It only runs while a page with moving charts is on screen, so a minimized window or a
// page without charts costs nothing.
QtObject {
    id: clk
    property real now: Date.now()
    property bool active: true
    // A plain ~60-a-second timer, not a per-frame animation: a per-frame animation makes Qt draw
    // the window at the screen's full refresh rate (144 / 165 Hz laptops) - twice the work for
    // the same picture. (Was a FrameAnimation capped at ~70 steps, which still drew every frame.)
    property Timer ticker: Timer {
        interval: 16; repeat: true
        running: clk.active
        onTriggered: clk.now = Date.now()
    }
}
