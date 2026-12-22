import QtQuick
import Lmonitor

// The small light of a drive on the drawing: it blinks while Windows reads or writes (from the page's one clock).
Rectangle {
    id: led
    property var dl: ({})                    // the drive's live readings
    readonly property bool busy: !!dl && (dl.read || 0) + (dl.write || 0) > 0.5
    width: 3.6; height: 3.6; radius: 1.8; color: Tokens.ypRead
    opacity: busy && Motion.wave(0.5) < 0 ? 0.15 : 1
}
