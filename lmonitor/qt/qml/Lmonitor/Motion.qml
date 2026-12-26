pragma Singleton
import QtQuick

// The Your PC page's one clock for everything that moves on its own (fans, air, heat).
// It runs only while that page is on screen (window shown, no full-screen game in front);
// otherwise nothing ticks and nothing is redrawn. stepped(dt) = seconds since the last step.
QtObject {
    id: m
    property bool active: false
    property bool reduced: false        // Lite mode, Power saver, animations off in Windows: nothing moves by itself
    property bool nearby: false         // a part of the map is open, seen close up: every beat counts (Clock.qml)
    property real t: 0                  // seconds, only grows while running
    property real sceneScale: 1         // screen pixels per drawing unit (sharp highlight layers)
    signal sceneMoved()                 // the drawing may lie elsewhere on the window now (parts/Still.qml)
    // 1.42.0: the movements of the window itself (menus, accordions, the sidebar, page changes). still = none of them:
    // Lite mode, Animations > Power saver, or animations switched off in Windows (Main.qml)
    property bool still: false
    function ms(n) { return still ? 0 : n }
    property bool keys: false           // the keyboard moves the focus now (Tab, arrows): only then a focus line is drawn
    signal stepped(real dt)
    // -1..1 slow wave (period in seconds); 0 while motion is reduced
    function wave(period, phase) { return reduced ? 0 : Math.sin((t / period + (phase || 0)) * 2 * Math.PI) }
    // 0..1 color mix that breathes (for chips warming and cooling)
    function breathe(period, phase) { return reduced ? 0 : 0.5 - 0.5 * Math.cos((t / period + (phase || 0)) * 2 * Math.PI) }
    function mix(a, b, k) { return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.a + (b.a - a.a) * k) }
    // The steps come from the window's one beat (Clock.qml): what moves here is only moved or turned, never drawn again
    // (see HeatDash).
    readonly property bool moving: active && !reduced
    function step(dt) { m.t += dt; m.stepped(dt) }
}
