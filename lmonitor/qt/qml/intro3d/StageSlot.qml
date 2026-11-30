import QtQuick

// Home's laptop stage when the live 3D view is on (intro3d/Intro3D.qml draws the laptop here, from
// the window's top layer). It only tells where the stage is; it keeps the interface the Your PC
// page expects from a scene.
Item {
    id: slot
    readonly property bool is3d: true
    readonly property bool ownDetail: true             // a part opens in the 3D scene itself (Intro3D); its facts: the side panel
    readonly property bool slot3d: true
    property var hw: ({})
    property var live: null
    property var cards: ({})
    property string hoverPart: ""
    property string openPart: ""
    property real labelReveal: 1
    property real flowReveal: 1
    property real apart: 0
    signal picked(string part, real x, real y)
    signal hovered(string part)
    signal closeAsked()                  // a click on the stage while a part is open: back
    readonly property var bounds: [0, 0, width, height]
    readonly property var boxes: ({})
    readonly property var anchorsAt: ({})
    function focusPart(k) {}
    function introAll() {}
    function delayedLabels() {}
    // tell the window's 3D layer where Home's stage is
    Component.onCompleted: if (Window.window) Window.window.stageSlot = slot
    Component.onDestruction: if (Window.window && Window.window.stageSlot === slot) Window.window.stageSlot = null
}
