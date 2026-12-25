import QtQuick
import Lmonitor

// Small specks moving along one path: data on a wire, charge, or the warm air that leaves the PC. One shared clock (Motion);
// nothing runs while the page is not on screen or motion is reduced.
// reach > 0: only the last part of the path, from `reach` units before its end (the warm air on its way out; 1.43.0: the cool
// air coming in is not drawn any more).
Item {
    id: af
    property string d: ""                   // SVG path
    property int count: 5
    property real duration: 3.2             // seconds for one speck to travel its way
    property color color: Tokens.ypHot
    property real speed: 1                  // faster when the fans turn faster
    property real reveal: 1
    property real reach: 0
    visible: !Motion.reduced && d !== ""
    opacity: reveal

    Sketch { visible: af.reach <= 0; d: visible ? af.d : ""; stroke: Tokens.tint(af.color, Tokens.light ? 0.08 : 0.05); sw: 8 }

    property real phase: 0
    Connections { target: Motion; enabled: af.visible
                  function onStepped(dt) { af.phase = (af.phase + dt * af.speed / af.duration) % 1 } }

    PathInterpolator { id: probe; path: Path { PathSvg { path: af.d } } }
    property real from: 0
    function findStart() {
        if (reach <= 0 || d === "") { from = 0; return }
        probe.progress = 1
        var ex = probe.x, ey = probe.y, p = 1
        do { p -= 0.02; probe.progress = p } while (p > 0 && Math.hypot(probe.x - ex, probe.y - ey) < reach)
        from = Math.max(0, p)
    }
    onDChanged: Qt.callLater(findStart)
    Component.onCompleted: findStart()

    Repeater {
        model: af.count
        Item {
            id: speck
            readonly property real p: (af.phase + index / af.count) % 1
            PathInterpolator { id: pi; path: probe.path; progress: af.from + (1 - af.from) * speck.p }
            x: pi.x; y: pi.y
            opacity: p < 0.15 ? p / 0.15 * 0.95 : p > 0.85 ? (1 - p) / 0.15 * 0.95 : 0.95          // fade in, travel, fade out
            Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Tokens.tint(af.color, 0.22) }
            Rectangle { x: -2.2; y: -2.2; width: 4.4; height: 4.4; radius: 2.2; color: af.color }
        }
    }
}
