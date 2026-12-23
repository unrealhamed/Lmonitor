import QtQuick
import Lmonitor

// The body of everything that opens in place (1.42.0): the accordion rows, "All numbers", "More" - one movement for all.
// Put the content inside; `built` is true while it is open or still closing (for content that is made only when needed).
Item {
    id: root
    property bool open: false
    property real gap: 0                         // room under the content
    default property alias body: inner.data
    property real k: open ? 1 : 0
    Behavior on k { NumberAnimation { duration: Motion.ms(300); easing.type: Easing.OutCubic } }
    readonly property bool built: k > 0 || open
    width: parent ? parent.width : 400
    height: Math.round((inner.height + gap) * k)
    visible: k > 0; clip: k < 1; opacity: k
    Column { id: inner; width: root.width }
}
