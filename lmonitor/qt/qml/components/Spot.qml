import QtQuick
import Lmonitor

// Put this inside a part of a page to give it a name the guided tour can point at: Spot { name: "looks" }. It draws nothing.
// `part`: another item than the one it stands in (a ListGroup or a ListRow keeps its children in a box of its own).
Item {
    property string name: ""
    property Item part: null
    visible: false
    Component.onCompleted: { if (!part) part = parent; Spots.put(name, part) }
    Component.onDestruction: Spots.drop(name, part)
}
