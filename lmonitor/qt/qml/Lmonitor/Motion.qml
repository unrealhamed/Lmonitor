pragma Singleton
import QtQuick

// The Your PC page's one clock for everything that moves on its own (fans, air, heat).
// It runs only while that page is on screen (window shown, no full-screen game in front);
// otherwise nothing ticks and nothing is redrawn. stepped(dt) = seconds since the last step.
QtObject {
    id: m
    property bool active: false
    property bool reduced: false        // "Reduced motion": no ambient movement at all
    property bool saver: false          // Animations > Power saver: no air specks and no heat dashes (1.42.0)
    property real t: 0                  // seconds, only grows while running
    property real sceneScale: 1         // screen pixels per drawing unit (sharp highlight layers)
    // 1.42.0: the movements of the window itself (menus, accordions, the sidebar, page changes). still = none of them:
    // Lite mode, Animations > Power saver, or animations switched off in Windows (Main.qml)
    property bool still: false
    function ms(n) { return still ? 0 : n }
    property bool keys: false           // the keyboard moves the focus now (Tab, arrows): only then a focus line is drawn
    property bool lowEnd: false         // a weak PC (backend.lowEnd): 30 steps a second instead of every frame
    signal stepped(real dt)
    // -1..1 slow wave (period in seconds); 0 while motion is reduced
    function wave(period, phase) { return reduced ? 0 : Math.sin((t / period + (phase || 0)) * 2 * Math.PI) }
    // 0..1 color mix that breathes (for chips warming and cooling)
    function breathe(period, phase) { return reduced ? 0 : 0.5 - 0.5 * Math.cos((t / period + (phase || 0)) * 2 * Math.PI) }
    function mix(a, b, k) { return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.a + (b.a - a.a) * k) }
    property real _last: 0
    function step(dt) { m.t += dt; m.stepped(dt) }
    // One step for every frame of the window (1.40.0): 30 steps a second on a 144 Hz screen made the
    // fans, the air and the heat move in visible jerks. The live lines of the page draw every frame
    // anyway, and what moves here is only moved or turned, never drawn again (see HeatDash).
    // ...but about 60 steps a second at most (1.40.4, see Clock.qml): on a 144 Hz screen every second
    // frame (72 a second, evenly spaced); the time of the skipped frames is added to the next step.
    property int _skip: 0
    property real _dt: 0
    property FrameAnimation frames: FrameAnimation {
        running: m.active && !m.reduced && !m.lowEnd
        onTriggered: {
            m._dt += Math.min(smoothFrameTime, 0.05)                  // after a hiccup: no jump
            var every = Math.max(1, Math.round(0.0166 / Math.max(0.001, smoothFrameTime)))
            if (++m._skip < every) return
            m._skip = 0
            var dt = Math.min(m._dt, 0.1)
            m._dt = 0
            m.step(dt)
        }
    }
    property Timer ticker: Timer {
        interval: 33; repeat: true
        running: m.active && !m.reduced && m.lowEnd
        onRunningChanged: m._last = 0
        onTriggered: {
            var now = Date.now() / 1000
            if (m._last === 0) { m._last = now; return }
            var dt = Math.min(now - m._last, 0.1)          // after a hiccup: no jump
            m._last = now
            m.step(dt)
        }
    }
}
