pragma Singleton
import QtQuick

// The parts of the window the guided tour can point at, by name (components/Spot.qml puts them here, components/Tour.qml
// asks). Two parts may share a name (an empty page and a filled one): the one that is on screen is used.
QtObject {
    readonly property var all: ({})
    function put(name, item) { (all[name] = all[name] || []).push(item) }
    function drop(name, item) { all[name] = (all[name] || []).filter(function (x) { return x && x !== item }) }
    function find(names) {
        for (var i = 0; i < names.length; ++i) {
            var l = all[names[i]] || []
            for (var k = l.length - 1; k >= 0; --k) if (l[k] && l[k].visible && l[k].width > 8 && l[k].height > 8) return l[k]
        }
        return null
    }
}
