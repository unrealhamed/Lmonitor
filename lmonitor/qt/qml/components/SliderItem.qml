import QtQuick
import Lmonitor
import "."

// A slider as one row of a ListGroup (1.40.0).
Item {
    id: root
    property alias label: s.label
    property alias unit: s.unit
    property alias from: s.from
    property alias to: s.to
    property alias step: s.step
    property alias value: s.value
    property real indent: 16
    property bool line: true
    signal moved(real v)
    width: parent ? parent.width : 300; height: visible ? s.height + 18 : 0
    Rectangle { visible: root.line; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
    SliderRow { id: s; x: root.indent; y: 9; width: parent.width - root.indent - 16; onMoved: function (v) { root.moved(v) } }
}
