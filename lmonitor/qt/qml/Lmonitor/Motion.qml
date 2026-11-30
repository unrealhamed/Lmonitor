pragma Singleton
import QtQuick

// The Your PC page's one clock for everything that moves on its own (fans, air, heat).
// It runs only while that page is on screen (window shown, no full-screen game in front);
// otherwise nothing ticks and nothing is redrawn. stepped(dt) = seconds since the last step.
QtObject {
    id: m
    property bool active: false
    property bool reduced: false        // "Reduced motion": no ambient movement at all
    property real t: 0                  // seconds, only grows while running
    property real sceneScale: 1         // screen pixels per drawing unit (sharp highlight layers)
    property bool plainShapes: false    // 3D view: shapes use the renderer that works in perspective
    property bool lowEnd: false         // a weak PC (backend.lowEnd): the clock steps 30 times a second, not 50
    property bool slow: false           // the 3D view is on Home: everything (3D scene, panel) steps on this one 30/s clock
    signal stepped(real dt)
    // -1..1 slow wave (period in seconds); 0 while motion is reduced
    function wave(period, phase) { return reduced ? 0 : Math.sin((t / period + (phase || 0)) * 2 * Math.PI) }
    // 0..1 color mix that breathes (for chips warming and cooling)
    function breathe(period, phase) { return reduced ? 0 : 0.5 - 0.5 * Math.cos((t / period + (phase || 0)) * 2 * Math.PI) }
    function mix(a, b, k) { return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.a + (b.a - a.a) * k) }
    property real _last: 0
    // A plain timer, not a per-frame animation: a per-frame animation makes Qt draw the window
    // at the screen's full refresh rate (144 Hz on many laptops) even when nothing changed;
    // with the timer the window is drawn at most 50 times a second.
    property Timer ticker: Timer {
        interval: m.lowEnd || m.slow ? 33 : 20; repeat: true
        running: m.active && !m.reduced
        onRunningChanged: m._last = 0
        onTriggered: {
            var now = Date.now() / 1000
            if (m._last === 0) { m._last = now; return }
            var dt = Math.min(now - m._last, 0.1)          // after a hiccup: no jump
            m._last = now
            m.t += dt
            m.stepped(dt)
        }
    }
}
