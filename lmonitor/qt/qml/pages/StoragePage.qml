import QtQuick
import Lmonitor
import "../components"

// What takes space. Cleaning is limited to known cache / temp folders (files
// older than a day, never anything through a link) and single large files go to
// the Recycle Bin. Everything else is only measured.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.storage
    readonly property bool busy: d.busy === true
    property var sel: ({})                       // cache id -> ticked
    property bool seeded: false
    property string job: "caches"                // what the page is reading: caches / folders / large

    function seed() {
        if (seeded || !d.caches || d.caches.length === 0 || !d.scanned) return
        var m = {}
        for (var i = 0; i < d.caches.length; ++i) m[d.caches[i].id] = d.caches[i].recommended && d.caches[i].present
        sel = m; seeded = true
    }
    onDChanged: seed()
    // the list after a check: the biggest first, without what is not on this PC or has (almost) nothing to clean
    readonly property var rows: {
        var l = (d.caches || []).filter(function (c) { return !c.scanned || (c.present && c.old_bytes >= 1048576) })
        return d.scanned ? l.slice().sort(function (a, b) { return b.old_bytes - a.old_bytes }) : l
    }
    function picked() { return rows.filter(function (c) { return sel[c.id] }).map(function (c) { return c.id }) }      // only what is on the screen
    function pickedBytes() {
        var b = 0, c = rows
        for (var i = 0; i < c.length; ++i) if (sel[c[i].id]) b += c[i].old_bytes
        return b
    }
    function fmt(b) { return b >= 1073741824 ? (b / 1073741824).toFixed(1) + Tr.t(" GB") : b >= 1048576 ? (b / 1048576).toFixed(1) + Tr.t(" MB") : Math.round(b / 1024) + Tr.t(" KB") }

    // 1.40.0: the approved design - the drives, then the cache list, then big folders / files
    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 22
            ResultBanner { id: banner; width: parent.width; result: page.d.last; onDismissed: tools.storDismiss() }
            Column {
                width: parent.width; spacing: 10
                SectionTitle { objectName: "drivesHead"; text: "Drives" }
                Flow {                                           // the drives
                    width: parent.width; spacing: 14
                    Repeater {
                        model: page.d.drives || []
                        Card {
                            readonly property int n: Math.max(1, Math.min((page.d.drives || []).length, Math.floor((body.width + 14) / 374)))
                            width: (body.width - 14 * (n - 1)) / n; height: 96
                            Icon { x: 18; y: 18; name: "disk"; color: Tokens.text }
                            Text { id: dn; x: 42; y: 16; width: Math.min(implicitWidth, parent.width - 18 - fr.width - 12 - x); elide: Text.ElideRight; text: modelData.mount + (modelData.label ? " · " + modelData.label : ""); color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                            Text { id: fr; anchors.right: parent.right; anchors.rightMargin: 18; y: 18; text: Tr.line(modelData.free + Tr.t(" free of ") + modelData.total); color: Tokens.sub
                                   font.family: Tokens.font; font.pointSize: 8.6 }
                            Rectangle { x: 18; y: 46; width: parent.width - 36; height: 10; radius: 5; color: Tokens.well
                                Rectangle { height: 10; radius: 5; width: Math.max(10, parent.width * Math.min(100, modelData.pct) / 100)
                                            color: modelData.pct > 90 ? Tokens.danger : modelData.pct > 80 ? Tokens.warn : Tokens.accent } }
                            Text { x: 18; y: 66; text: Tr.line(Tr.t("Used") + " " + Math.round(modelData.pct) + "%"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 }
                        }
                    }
                }
            }

            Grid {                                           // 1.41.1: the cache list and the big folders side by side when wide
                id: sGrid
                width: parent.width; columns: width >= 1240 ? 2 : 1; columnSpacing: 14; rowSpacing: 22
                readonly property real cw: (width - columnSpacing * (columns - 1)) / columns
                Column {
                    width: sGrid.cw; spacing: 10
                    Item {                                       // 1.42.0: "Check again" beside the name of the list it reads (it stood over the drives)
                        width: parent.width; height: 26
                        Text { id: tmpT; x: 6; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Temporary files"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                        Pill { id: rescan; objectName: "storRescan"; x: tmpT.x + tmpT.width + 10; small: true; icon: "refresh"; enabled: !page.busy
                               label: page.busy && page.job === "caches" ? Tr.t("Working…") : Tr.t("Check again"); onClicked: { page.job = "caches"; tools.storScanCaches() } }
                        Text { anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width - rescan.x - rescan.width - 16); elide: Text.ElideRight
                               color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold
                               text: page.busy && page.job === "caches" && page.d.progress ? Tr.line(Tr.t("Checking ") + page.d.progress)
                                         : page.d.scanned ? Tr.line(Tr.t("Can free about ") + page.d.reclaimable) : "" }
                    }
                    Card {                                       // the caches: tick, name, size; biggest first, nothing without a size
                        width: parent.width; height: cc.height
                        Column {
                            id: cc; width: parent.width
                            Text { visible: page.d.scanned === true && page.rows.length === 0; width: parent.width; padding: 16; wrapMode: Text.WordWrap; color: Tokens.sub
                                   font.family: Tokens.font; font.pointSize: 9.2; text: Tr.t("Nothing to clean. The temporary files take almost no space.") }
                            Repeater {
                                model: page.rows
                                Item {
                                    width: cc.width; height: 46
                                    Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                    Check { id: ck; x: 16; anchors.verticalCenter: parent.verticalCenter
                                            checked: !!page.sel[modelData.id]
                                            onToggled: function (v) { var m = {}; for (var k in page.sel) m[k] = page.sel[k]; m[modelData.id] = v; page.sel = m } }
                                    MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: ck.toggled(!ck.checked) }
                                    Column { x: 46; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 46 - 120; spacing: 1
                                        Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.title); color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                        Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.note); color: Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 8.2 } }
                                    Text { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
                                           text: !modelData.scanned ? "…" : modelData.old; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                                }
                            }
                        }
                    }
                    Item { width: parent.width; height: 38
                        ConfirmButton { id: cleanBtn; y: 4; primary: true; icon: "trash"
                                        label: Tr.line(Tr.t("Clean selected (") + page.fmt(page.pickedBytes()) + ")")
                                        ready: !page.busy && page.picked().length > 0
                                        question: Tr.t("Delete the old files?")
                                        onConfirmed: tools.storClean(page.picked()) }
                        Text { x: cleanBtn.width + 14; y: 4; height: 30; verticalAlignment: Text.AlignVCenter; width: parent.width - x; wrapMode: Text.Wrap
                               text: Tr.t("Only temporary files older than a day are deleted. You cannot undo it, but Windows and your programs make them again when needed.")
                               color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4 }
                    }
                }

                Column {
                    width: sGrid.cw; spacing: 10
                    Item { width: parent.width; height: 26; SectionTitle { anchors.verticalCenter: parent.verticalCenter; text: "Big folders and large files" } }      // as tall as the title beside it: the cards start on one line
                    Flow {                                       // side by side when there is room, else one under the other
                        width: parent.width; spacing: 14
                        readonly property real w: width >= 760 ? (width - 14) / 2 : width
                        Card {                                   // the biggest folders
                            width: parent.w; height: parent.w < parent.width ? Math.max(fc.height, lc.height) + 32 : fc.height + 32
                            Column {
                                id: fc; x: 18; y: 16; width: parent.width - 36; spacing: 8
                                Item { width: parent.width; height: Math.max(26, foldersT.height)      // the title wraps beside its button (1.41.1: they overlapped)
                                       Icon { id: foldersI; name: "folder"; color: Tokens.text; anchors.verticalCenter: parent.verticalCenter }
                                       Text { id: foldersT; x: foldersI.width + 8; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - foldersB.width - 12; wrapMode: Text.WordWrap
                                              text: Tr.t("Biggest folders"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                                       Pill { id: foldersB; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; enabled: !page.busy; label: page.busy && page.job === "folders" ? Tr.t("Working…") : Tr.t("Find big folders"); onClicked: if (!page.busy) page.job = "folders", tools.storScanFolders() } }
                                Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.1
                                       text: Tr.t("Looks in your own folder and your other drives.") + " " + Tr.t("This only measures. It never offers to delete Windows' or your programs' files.") }
                                Repeater {
                                    model: page.d.folders || []
                                    Item { width: fc.width; height: 36
                                        Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                        Text { width: parent.width - 150; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideMiddle
                                               text: Tr.t(modelData.path); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.9 }
                                        Text { anchors.right: showBtn.left; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                               text: modelData.size + (modelData.partial ? "+" : ""); color: Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold }
                                        Pill { id: showBtn; small: true; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                               label: Tr.t("Show"); onClicked: tools.storShow(modelData.path) } }
                                }
                            }
                        }
                        Card {                                   // large files
                            width: parent.w; height: parent.w < parent.width ? Math.max(fc.height, lc.height) + 32 : lc.height + 32
                            Column {
                                id: lc; x: 18; y: 16; width: parent.width - 36; spacing: 8
                                Item { width: parent.width; height: Math.max(26, filesT.height)      // the title wraps beside its button (1.41.1: they overlapped)
                                       Icon { id: filesI; name: "file"; color: Tokens.text; anchors.verticalCenter: parent.verticalCenter }
                                       Text { id: filesT; x: filesI.width + 8; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - filesB.width - 12; wrapMode: Text.WordWrap
                                              text: Tr.t("Large files"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                                       Pill { id: filesB; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; enabled: !page.busy; label: page.busy && page.job === "large" ? Tr.t("Working…") : Tr.t("Find large files"); onClicked: if (!page.busy) page.job = "large", tools.storScanLarge() } }
                                Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.1
                                       text: Tr.t("500 MB and up.") + " " + Tr.t("Only you can move these to the Recycle Bin. Lmonitor never deletes them by itself.") }
                                Text { visible: page.d.large_done === true && (page.d.large_partial === true || (page.d.large || []).length === 0); width: parent.width; wrapMode: Text.WordWrap
                                       text: page.d.large_partial === true ? ((page.d.large || []).length ? Tr.t("Not everything could be checked in time. There may be more.") : Tr.t("Not everything could be checked in time. Nothing of 500 MB or more so far."))
                                                                           : Tr.t("No file of 500 MB or more was found."); color: Tokens.dim
                                       font.family: Tokens.font; font.pointSize: 8.9 }
                                Repeater {
                                    model: page.d.large || []
                                    Item { width: lc.width; height: 46
                                        Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                        Column { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 230; spacing: 1
                                            Text { width: parent.width; elide: Text.ElideMiddle; text: Tr.t(modelData.path); color: Tokens.text
                                                   font.family: Tokens.font; font.pointSize: 8.9 }
                                            Text { visible: modelData.reason !== ""; width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.reason)
                                                   color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 } }
                                        Text { anchors.right: row2.left; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                               text: Tr.t(modelData.size); color: Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold }
                                        Row { id: row2; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                                            Pill { small: true; label: Tr.t("Show"); onClicked: tools.storShow(modelData.path) }
                                            ConfirmButton { small: true; visible: modelData.deletable; label: Tr.t("Move to the bin"); question: Tr.t("Move to Recycle Bin?")
                                                            ready: !page.busy; onConfirmed: tools.storRecycle(modelData.path) } } }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
