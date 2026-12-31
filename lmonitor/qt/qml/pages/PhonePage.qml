import QtQuick
import Lmonitor
import "../components"

// Settings > Phone (1.45.0): "Lmonitor on your phone". Left: turn it on, connect a phone: the code for the app on Android with the small code that
// gives the app itself, or the page for the iPhone. Right: the phones that
// may look, what they may do, and what this is and is not. The server is in the part that is always on (native/core/phone.h).
Item {
    id: page
    readonly property Item scroller: flick
    readonly property var s: backend.settings
    readonly property var link: backend.phone
    readonly property var st: link.state
    readonly property bool on: s.phone_on === true
    readonly property bool ready: on && st.here === true && st.state === "on" && st.why !== "blocked"
    readonly property bool code: ready && !!st.code
    readonly property bool closed: on && st.here === true && !st.why && st.state === "public"      // Windows calls the network public
    // the list of phones is made anew only when a phone comes or goes: with a code on the screen "state" is new every second, and the question "Are you sure?" was gone before the "Yes"
    readonly property string ids: (st.phones || []).map(function (p) { return p.id }).join(" ")
    property bool iphone: false
    // the first phone: the code is there at once. Later only when asked for, so that nobody is let in by a page that was only opened to look
    property bool offered: false
    function offer() { if (visible && ready && !offered) { offered = true; if ((st.phones || []).length === 0 && !st.code) link.newCode() } }
    onReadyChanged: { if (!ready) offered = false; Qt.callLater(offer) }
    Timer { interval: 1000; running: page.visible && Qt.application.state !== Qt.ApplicationHidden; repeat: true; triggeredOnStart: true; onTriggered: page.link.look() }
    onVisibleChanged: if (!visible) { link.hideCode(); offered = false } else Qt.callLater(offer)
    Component.onDestruction: link.hideCode()
    component Txt: Text { width: parent ? parent.width : 0; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.12 }
    component Step: Row {
        id: step
        property string n: ""
        property string text: ""
        width: parent ? parent.width : 0; spacing: 10
        Rectangle { width: 22; height: 22; radius: 11; color: Tokens.accentA(0.16)
                    Text { anchors.centerIn: parent; text: step.n; color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } }
        Txt { width: parent.width - 32; text: step.text; color: Tokens.text; font.pointSize: 9.4 }
    }
    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Item {
            id: col
            readonly property bool two: parent.width >= 1000
            readonly property real cw: two ? (width - 24) / 2 : width
            width: two ? Math.min(parent.width, 1560) : Math.min(parent.width, 760); x: (parent.width - width) / 2
            height: two ? Math.max(colA.height, colB.height) : colA.height + 28 + colB.height
            Column {
                id: colA
                width: col.cw; spacing: 28
                Spot { name: "phone"; part: onGroup }
                ListGroup {
                    id: onGroup
                    width: parent.width; title: "Lmonitor on your phone"
                    ListRow { objectName: "phoneOn"; icon: "phone"; title: "Show Lmonitor on your phone"; noteLines: 4
                              note: "See FPS, temperatures and the map of your PC on your phone. No internet needed, only the same Wi-Fi."
                              ToggleSwitch { checked: page.on; onToggled: function (v) { if (!v) page.link.hideCode(); backend.setSetting("phone_on", v) } } }
                    ListRow { visible: page.on
                              readonly property string why: page.st.why || ""          // never an endless "One moment...": phonelink.py
                              readonly property bool wait: page.st.here === true && !why && (page.st.state === "off" || page.st.state === "start")
                              icon: page.ready ? "check" : wait ? "refresh" : "alert"; iconTint: page.ready ? Tokens.goodText : wait ? "transparent" : Tokens.warnText; noteLines: 6
                              title: why === "missing" ? "A file of Lmonitor is missing" : why === "late" ? "It does not start" : why === "blocked" ? "A program on this PC blocks the phone" : !page.st.here ? "The part of Lmonitor beside the clock is not running" : page.ready ? (page.st.live > 0 ? "A phone is connected" : "Ready") : wait ? "One moment..."
                                     : page.st.state === "public" ? "Off, because this network is public" : page.st.state === "busy" ? "It could not start" : "No Wi-Fi or network cable"
                              note: why === "missing" ? "LmonitorCore.exe is not in Lmonitor's folder. An antivirus program may have taken it away. Allow Lmonitor there, then install it again."
                                    : why === "late" ? "Something on this PC holds it back, maybe an antivirus or firewall program. Start Lmonitor again. If that does not help, restart the PC."
                                    : why === "blocked" ? "Most often it is a VPN that closes the home network. In the VPN's settings turn on \"Allow LAN traffic\", or turn the VPN off. It then goes on by itself."
                                    : !page.st.here ? "The phone needs it. Start Lmonitor again. If this comes back, an antivirus program may be blocking LmonitorCore.exe." : page.ready ? (page.st.net ? Tr.t("Network:") + " \u2068" + page.st.net + "\u2069" : "Only phones on the same network can connect.") : wait ? ""
                                    : page.st.state === "public" ? "Windows calls this network \"public\", like the Wi-Fi of a café, so Lmonitor stays closed there. Is it your home network or your own phone's hotspot? Then tell Windows so, as shown below."
                                    : page.st.state === "busy" ? "Another program uses the ports it needs. Restart the PC and try again." : "Connect the PC to the network your phone uses. It starts by itself."
                              // one button, not one for each case: a hidden one kept its place at the edge
                              Pill { objectName: "phoneAgain"; readonly property string why: page.st.why || ""; readonly property bool net: !why && page.st.state === "public"
                                     visible: page.on && (net || why !== "") && why !== "blocked"; small: true; label: why === "" ? "Open network settings" : why === "missing" ? "Open the download page" : "Start again"
                                     onClicked: net ? page.link.openNetwork() : why === "missing" ? page.link.openDownload() : page.link.startAgain() } }
                }
                Card {                                     // many people do not know that Windows has this setting at all
                    objectName: "phonePrivate"; width: parent.width; visible: page.closed; height: how.height + 36
                    Column {
                        id: how
                        x: 18; y: 18; width: parent.width - 36; spacing: 12
                        Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t("How to make this network private"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.8; font.weight: Font.DemiBold }
                        Step { n: "1"; text: Tr.t("Press \"Open network settings\" above.") }
                        Step { n: "2"; text: Tr.t("Next to the name of your network, click \"Properties\".") }
                        Step { n: "3"; text: Tr.t("Choose \"Private network\". Lmonitor sees it by itself, a few seconds later.") }
                        Txt { text: Tr.t("Do this only at home or on your own phone's hotspot. In a café, hotel or airport leave it on public.") }
                    }
                }
                Column {
                    width: parent.width; spacing: 10; visible: page.ready
                    Item { width: parent.width; height: 34
                           Text { x: 6; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Connect a phone"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                           Segmented { objectName: "phoneKind"; anchors.right: parent.right; model: ["Android", "iPhone"]; index: page.iphone ? 1 : 0; onPicked: function (i) { page.iphone = i === 1 } } }
                    Card {
                        width: parent.width; height: Math.max(steps.height, qr.visible ? qr.height : 0) + 36
                        Rectangle {                        // always white: a phone's camera reads dark on light best
                            id: qr; objectName: "phoneQr"
                            x: 18; y: 18; width: 220; height: 220; radius: 12; color: "white"; visible: page.code
                            transform: Scale { origin.x: 110; xScale: Tr.rtl ? -1 : 1 }        // the page is mirrored in Persian; a code must not be
                            Accessible.role: Accessible.Graphic; Accessible.name: Tr.t("QR code")
                            Image { id: pic; anchors.centerIn: parent; source: page.st.code || ""; smooth: false; fillMode: Image.PreserveAspectFit
                                    width: sourceSize.width * Math.max(1, Math.floor(212 / Math.max(1, sourceSize.width))); height: width }
                            Rectangle { anchors.centerIn: parent; width: 34; height: 34; radius: 8; color: "white"          // 4 % of the code: it corrects 15 %
                                        Image { anchors.centerIn: parent; width: 28; height: 28; source: "../Lmonitor/logo_small.png"; sourceSize.width: 56; sourceSize.height: 56 } }
                        }
                        Column {
                            id: steps
                            x: qr.visible ? 258 : 18; y: 18; width: parent.width - x - 18; spacing: 12
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.iphone ? "Scan with the iPhone's camera" : "Scan with the Lmonitor app"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.8; font.weight: Font.DemiBold }
                            Step { n: "1"; text: Tr.t(page.iphone ? "Connect the iPhone to the same Wi-Fi as this PC." : "Open the Lmonitor app on the phone. Both must be on the same Wi-Fi, or this PC on the phone's hotspot.") }
                            Step { n: "2"; text: Tr.t(page.iphone ? "Point the iPhone's camera at the code and open the link in Safari." : "Tap \"Scan QR code\" in the app and point it at this code. The phone's own camera cannot connect with it.") }
                            Step { visible: page.iphone; n: "3"; text: Tr.t("Tap Share in Safari, then \"Add to Home Screen\". From then on it opens like an app.") }
                            Txt { visible: page.code; text: Tr.t("Works once, for this long:") + " \u2066" + Math.floor(page.st.left / 60) + ":" + ("0" + page.st.left % 60).slice(-2) + "\u2069" }
                            Txt { visible: page.code && page.st.slow === true; color: Tokens.warnText
                                  text: Tr.t("No phone has reached this PC yet. Check that the phone is not on mobile data or a guest Wi-Fi, and that no VPN is on. Some routers keep devices apart: look for \"AP isolation\" or \"Client isolation\" in the router's settings and turn it off.") }
                            Row { visible: !page.code && !!page.st.came; spacing: 8
                                  Icon { name: "check"; color: Tokens.goodText; anchors.verticalCenter: parent.verticalCenter }
                                  Text { text: Tr.t("Connected:") + " \u2068" + (page.st.came || "") + "\u2069"; color: Tokens.goodText; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold } }
                            Row { spacing: 8
                                  Pill { objectName: "phoneCode"; primary: !page.code; small: page.code; label: page.code ? "New code" : page.st.came ? "Connect another phone" : "Show the QR code"; onClicked: page.link.newCode() }
                                  Pill { visible: page.code; small: true; label: "Close"; onClicked: page.link.hideCode() } }
                            Txt { visible: page.iphone; text: Tr.t("There is no separate app for the iPhone. There, alerts work only while Lmonitor is open.") }
                        }
                    }
                    Card {                                 // the app comes from this PC: no internet, no shop
                        width: parent.width; visible: !page.iphone; height: Math.max(getText.height, 96) + 28
                        Rectangle { objectName: "phoneAppQr"; x: 18; y: 14; width: 96; height: 96; radius: 9; color: "white"; transform: Scale { origin.x: 48; xScale: Tr.rtl ? -1 : 1 }
                                    Accessible.role: Accessible.Graphic; Accessible.name: Tr.t("QR code for the app")
                                    Image { anchors.centerIn: parent; source: page.st.app || ""; smooth: false; fillMode: Image.PreserveAspectFit; width: sourceSize.width * Math.max(1, Math.floor(92 / Math.max(1, sourceSize.width))); height: width } }
                        Column { id: getText; x: 132; width: parent.width - x - 18; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                                 Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t("Don't have the app?"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                 Txt { text: Tr.t("Scan this small code with the phone's own camera. The app comes straight from this PC, without the internet. Android asks once whether to allow it, because it does not come from Google Play.") } }
                    }
                }
            }
            Column {
                id: colB
                x: col.two ? col.cw + 24 : 0; y: col.two ? 0 : colA.height + 28
                width: col.cw; spacing: 28
                ListGroup {
                    width: parent.width; title: "Phones with access"; visible: page.on || (page.st.phones || []).length > 0
                    ListRow { visible: (page.st.phones || []).length === 0; icon: "phone"; title: "No phone yet"; note: page.on ? "A phone appears here after it scanned the code." : "Turn it on first, then connect your phone." }
                    Repeater {
                        model: page.ids ? page.ids.split(" ") : []
                        ListRow { readonly property var one: (page.st.phones || []).find(function (p) { return p.id === modelData }) || ({name: "", seen: ""})
                                  objectName: "phoneRow"; icon: "phone"; iconTint: one.live ? Tokens.goodText : "transparent"; title: "\u2068" + one.name + "\u2069"
                                  note: one.live ? Tr.t("Connected now") : Tr.t("Last seen:") + " " + Tr.t(one.seen)
                                  ConfirmButton { objectName: "phoneRemove"; small: true; danger: true; label: "Remove access"; onConfirmed: page.link.revoke(modelData) } }
                    }
                    ListRow { objectName: "phoneControl"; icon: "sliders"; title: "Allow control"; noteLines: 4
                              note: page.s.phone_control !== false ? "Phones may mark a moment, pause or end the recording, and change the overlay. Nothing else on your PC."
                                                                   : "Phones may only look."
                              ToggleSwitch { checked: page.s.phone_control !== false; onToggled: function (v) { backend.setSetting("phone_control", v) } } }
                    ListRow { id: appsRow; objectName: "phoneApps"; Spot { name: "phoneapps"; part: appsRow }
                              icon: "chip"; title: "Show programs"; noteLines: 4
                              note: page.s.phone_apps === true ? "Tap the processor, RAM or graphics card on the phone's map to see the five programs that use it the most. Their names are visible on your phones."
                                                               : "Phones do not see which programs are open on your PC."
                              ToggleSwitch { checked: page.s.phone_apps === true; onToggled: function (v) { backend.setSetting("phone_apps", v) } } }
                }
                ListGroup {
                    width: parent.width; title: "Good to know"
                    ListRow { icon: "check"; title: "Only with your QR code"; note: "Each phone gets a key of its own. You can take it back here at any time." }
                    ListRow { icon: "wifi"; title: "Stays inside your home"; noteLines: 5; note: "The numbers go straight from the PC to the phone and are encrypted. The page and the app's file come over plain HTTP, so use it on a Wi-Fi you trust." }
                    ListRow { icon: "game"; title: "Light for your games"; note: "Without a phone it does nothing. With one, it sends the numbers once a second." }
                }
            }
        }
    }
}
