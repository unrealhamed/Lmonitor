import QtQuick
import Lmonitor

// Air moving through the PC along one path: a faint trail and a few small specks that warm
// up (cool color -> warm color) on the way and fade in / out at the ends. Few specks, one
// shared clock (Motion); nothing runs while the page is not on screen or motion is reduced.
Item {
    id: af
    property string d: ""                   // SVG path of the air
    property int count: 5
    property real duration: 3.2             // seconds for one speck to travel the path
    property color cool: Tokens.ypRead
    property color warm: Tokens.ypHot
    property real speed: 1                  // faster when the fans turn faster
    property real reveal: 1
    visible: !Motion.reduced && d !== ""
    opacity: reveal

    Sketch { d: af.d; stroke: Tokens.tint(af.cool, Tokens.light ? 0.08 : 0.05); sw: 8 }

    property real phase: 0
    Connections { target: Motion; enabled: af.visible
                  function onStepped(dt) { af.phase = (af.phase + dt * af.speed / af.duration) % 1 } }

    PathInterpolator { id: probe; path: Path { PathSvg { path: af.d } } }

    Repeater {
        model: af.count
        Item {
            id: speck
            readonly property real p: (af.phase + index / af.count) % 1
            PathInterpolator { id: pi; path: probe.path; progress: speck.p }
            x: pi.x; y: pi.y
            // fade in, travel, fade out; the color turns warm in the second half
            opacity: p < 0.15 ? p / 0.15 * 0.95 : p > 0.85 ? (1 - p) / 0.15 * 0.95 : 0.95
            readonly property real w: Math.round(Math.max(0, Math.min(1, (p - 0.45) / 0.3)) * 10) / 10     // in steps: a color change costs more than a move
            readonly property color c: Qt.rgba(af.cool.r + (af.warm.r - af.cool.r) * w, af.cool.g + (af.warm.g - af.cool.g) * w,
                                               af.cool.b + (af.warm.b - af.cool.b) * w, 1)
            Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Qt.rgba(speck.c.r, speck.c.g, speck.c.b, 0.22) }
            Rectangle { x: -2.2; y: -2.2; width: 4.4; height: 4.4; radius: 2.2; color: speck.c }
        }
    }
}
