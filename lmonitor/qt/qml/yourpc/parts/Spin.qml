import QtQuick
import Lmonitor

// How a drawn fan turns, on the map (Fan.qml) and opened (details/FanOpen.qml): softly up and down to `rps` turns a second
// (fmt.js fanRps). Below 0 = not reported: for four seconds the last speed stays (one reading that fails is no other
// speed, as with the air of Wind.qml), then a slow even turn.
Connections {
    property real rps: 0
    property real angle: 0
    property real cur: 0                    // the speed now
    property real last: 0.4                 // the last speed that was known
    property real silent: 99                // seconds without a reading
    target: Motion
    function onStepped(dt) {
        if (rps >= 0) { last = rps; silent = 0 } else silent += dt
        cur += ((silent <= 4 ? last : 0.4) - cur) * Math.min(1, dt * 1.9)      // ~1.6 s to full speed
        if (cur > 0.002) angle = (angle + dt * 360 * cur) % 360
    }
}
