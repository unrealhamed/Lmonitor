import QtQuick
import QtQuick.Window
import Lmonitor
import "."

// The one floating menu of the app (1.42.0): "..." menus, the game picker, "Add" on Graphs, the narrow sidebar's lists.
// Put PopRow items inside and place it where it belongs. A click anywhere else or Esc closes it, Up / Down move through
// it, and the keyboard goes back to the button that opened it (`owner`).
FocusScope {
    id: root
    property bool open: false
    property Item owner: null
    property real room: 10000                    // the most height there is: a longer list scrolls
    property bool up: false                      // it opens upwards / sideways: where it grows from
    default property alias body: col.data
    property real k: open ? 1 : 0
    Behavior on k { NumberAnimation { duration: Motion.ms(root.open ? 190 : 110); easing.type: root.open ? Easing.OutBack : Easing.OutCubic; easing.overshoot: 0.8 } }
    readonly property bool built: k > 0 || open
    signal closed()
    visible: k > 0; z: 60
    opacity: Math.min(1, Math.max(0, k)); scale: 0.95 + 0.05 * k
    transformOrigin: up ? Item.Bottom : Item.Top
    width: 236; height: Math.min(col.height + 12, room)
    function show() { open = true }
    // where the pointer is (a right click), inside `area`; upwards when there is no room below
    property Item area: null
    property real spot: 0
    function openAt(it, mx, my) {
        room = area.height - 16
        var p = it.mapToItem(area, mx, my)
        spot = p.y; x = Math.max(8, Math.min(area.width - width - 8, p.x)); settle(); show()
    }
    function settle() { up = spot + height > area.height - 8; y = Math.max(8, up ? spot - height : spot) }
    onHeightChanged: if (open && area) settle()           // its lines have a height only once it is shown
    function close(back) { if (!open) return; open = false; closed(); if (back && owner) owner.forceActiveFocus() }
    function move(fwd) {
        var it = root.Window.activeFocusItem, inIt = false
        for (var p = it; p; p = p.parent) if (p === col) inIt = true
        var to = inIt ? it.nextItemInFocusChain(fwd) : col.nextItemInFocusChain(true)
        for (var q = to; q; q = q.parent) if (q === col) { Motion.keys = true; to.forceActiveFocus(); return }
    }
    onOpenChanged: if (open) { fl.contentY = 0; forceActiveFocus() }
    Keys.onEscapePressed: close(true)
    Keys.onUpPressed: move(false)
    Keys.onDownPressed: move(true)
    MouseArea { x: -6000; y: -6000; width: 12000; height: 12000; enabled: root.open; hoverEnabled: root.open; acceptedButtons: Qt.AllButtons
                onPressed: function (m) { root.close(false); m.accepted = m.button !== Qt.RightButton }       // the right button goes on: the next menu opens at once
                onWheel: function (w) { w.accepted = true } }
    Repeater {                                   // its shadow: it lies above the page
        model: Tokens.solid ? 0 : 6
        Rectangle { readonly property int g: 2 * index + 1; x: -g; y: 4 - index; width: root.width + 2 * g; height: root.height + 2 * g; radius: 14 + g; color: "transparent"
                    border.width: 2; border.color: Qt.rgba(0, 0, 0, (Tokens.light ? 0.05 : 0.17) * (1 - index / 6)) } }
    Glass { anchors.fill: parent; radius: 14; fill: Tokens.menu; line: Tokens.lineStrong; warmth: 0.6 }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    Flickable {
        id: fl
        anchors.fill: parent; anchors.margins: 6; contentHeight: col.height; clip: contentHeight > height; boundsBehavior: Flickable.StopAtBounds
        Column { id: col; width: fl.width; spacing: 1 }
    }
    Rectangle {                                  // there is more below / above
        visible: fl.contentHeight > fl.height + 1; x: parent.width - 5; width: 3; radius: 1.5; color: Tokens.lineStrong
        y: 6 + fl.visibleArea.yPosition * fl.height; height: Math.max(20, fl.visibleArea.heightRatio * fl.height) }
}
