pragma Singleton
import QtQuick
import "fa.js" as Fa

// The interface language. English text is the key; a text without a translation
// is shown in English, so a missing entry can never leave an empty label.
// Texts made by the engine with numbers in them ("Free space on C:") are matched by
// patterns (Fa.patterns); a long text that has no entry as a whole is translated
// sentence by sentence.
QtObject {
    property string lang: "en"
    readonly property bool rtl: lang === "fa"       // the main window is drawn right-to-left
    property int rev: 0                            // +1 when a part of the window turns itself back

    function one(s) {
        var v = Fa.strings[s]
        if (v !== undefined) return v
        for (var i = 0; i < Fa.patterns.length; ++i) {
            var p = Fa.patterns[i], m = s.match(p[0])
            if (!m) continue
            if (typeof p[1] === "function") {
                var self = this
                var tr = function (x) { if (x === undefined || x === "") return x || ""; var r = self.one(x); return r !== undefined ? r : x }
                return p[1].apply(null, [tr].concat(m.slice(1)))
            }
            return s.replace(p[0], p[1])
        }
        return undefined
    }
    // A Persian sentence with English words / numbers in it ("275 GB آزاد از 352 GB"):
    // the sentence is marked right-to-left, and every English / number group is kept in
    // one piece (Unicode isolates), so "275.3 GB" never shows as "GB 275.3".
    readonly property var _persian: /[\u0600-\u06FF]/
    // (a range too: "110–120 FPS" was drawn as "120 FPS–110", 1.41.1)
    // (letters with accents too: "God of War Ragnarök" was cut at the ö and turned around, 1.41.1; a unit alone too: "دما · °C" was drawn as "C°", 1.43.0)
    readonly property var _ltrRun: /(?:[+\u2212\u2248~]|°(?=[CF](?![A-Za-z])))?[A-Za-z0-9\u00C0-\u024F][A-Za-z0-9\u00C0-\u024F.,:\/+°%_\-\u2013]*(?:\s+[A-Za-z0-9\u00C0-\u024F.,:\/+°%_\-][A-Za-z0-9\u00C0-\u024F.,:\/+°%_\-]*)*/g
    function bidi(v) {
        if (!_persian.test(v) || v.charAt(0) === "\u200F") return v
        // (a full stop, comma or colon after the group belongs to the Persian sentence: "100." was drawn as ".100",
        // "GPU:" as ":GPU" - a drive's "C:" stays whole, 1.41.1)
        return "\u200F" + v.replace(_ltrRun, function (m) { var e = m.match(/[.,]*$/)[0] || (/[^ ]{2,}:$/.test(m) ? ":" : ""); return "\u2066" + m.slice(0, m.length - e.length) + "\u2069" + e })
    }
    // a whole line put together from pieces ("275 GB" + " free of " + "352 GB")
    // (its pieces may be marked already: the marks are taken off and set once for the whole line - "33%" after a
    // translated word was drawn as "%33", 1.41.1)
    function line(v) { return lang === "fa" && v ? bidi(digits(String(v).replace(/[\u200F\u2066\u2069]/g, ""))) : v }
    // One kind of numerals in the whole window (1.41.1): the live readings, units and hardware names are in Latin
    // digits, so the Persian sentences are too (a sentence saved by an older version may still hold Persian ones).
    function digits(v) {
        if (!/[\u06F0-\u06F9\u066A]/.test(v)) return v
        return v.replace(/([\u06F0-\u06F9])\u066B(?=[\u06F0-\u06F9])/g, "$1.").replace(/\u066A/g, "%")
                .replace(/[\u06F0-\u06F9]/g, function (c) { return String(c.charCodeAt(0) - 0x06F0) })
    }
    // A date in the window's language: "22 Dec 2026" / "22 دسامبر 2026" (secs: seconds since 1970). year: false leaves
    // the year out; clock: true adds the time.
    readonly property var _mon: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    readonly property var _monFa: ["ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن", "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر"]
    function date(secs, year, clock) {
        if (!secs) return ""
        var d = new Date(secs * 1000), two = function (n) { return ("0" + n).slice(-2) }
        var s = d.getDate() + " " + (lang === "fa" ? _monFa : _mon)[d.getMonth()] + (year === false ? "" : " " + d.getFullYear())
        return line(s + (clock ? (lang === "fa" ? "، " : ", ") + two(d.getHours()) + ":" + two(d.getMinutes()) : ""))
    }
    // a moment near now, the same on every page: "today 02:08" / "yesterday 21:10" / "22 Dec, 02:08"
    function near(secs) {
        if (!secs) return ""
        var d = new Date(secs * 1000), now = new Date(), two = function (n) { return ("0" + n).slice(-2) }
        var day0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()), day1 = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1)
        var hm = " " + two(d.getHours()) + ":" + two(d.getMinutes())
        return d >= day0 ? line(t("today") + hm) : d >= day1 ? line(t("yesterday") + hm) : date(secs, false, true)
    }
    // English as people write it: "1 change" / "3 changes" (the engine says "change(s)"), and a real arrow
    function en(s) {
        if (s.indexOf("(s)") > 0) s = s.replace(/(\d+)((?: [a-z]+){1,2})\(s\)/g, function (m, n, w) { return n + w + (n === "1" ? "" : "s") })
        if (s.indexOf(" %") > 0) s = s.replace(/(\d) %/g, "$1%")
        return s.indexOf(" -> ") > 0 ? s.replace(/ -> /g, " \u2192 ") : s
    }
    function t(s) {
        if (s === undefined || s === null) return ""
        if (lang !== "fa") return en(String(s))
        s = String(s)
        var r = tRaw(s)
        // a piece of a line (" free of ") stays as it is; the whole line is marked by line()
        return /^\s|\s$/.test(s) ? digits(r) : bidi(digits(r))
    }
    // the value of a row ("14 %", "5.2 GB (33 %)", "2300 MHz"): a value without a Persian word keeps its own left-to-right
    // order in a Persian page ("14 %" was drawn as "% 14"), and % stands beside its number
    function val(v) {
        var x = t(v === undefined || v === null ? "" : String(v)).replace(/(\d) %/g, "$1%")
        return x === "" || lang !== "fa" ? x : _persian.test(x) ? line(x) : "\u200E" + x + "\u200E"
    }
    function tRaw(s) {
        var v = one(s)
        if (v !== undefined) return v
        var lead = s.match(/^\s*/)[0], body = s.trim()   // keep indentation of row labels
        if (body !== s) {
            v = one(body)
            if (v !== undefined) return lead + v
        }
        // sentence by sentence (". " / " - " joins); untranslated parts stay English
        var parts = body.replace(/([.!?])\s+/g, "$1\u0001").split("\u0001")
        if (parts.length > 1) {
            var out = [], any = false
            for (var k = 0; k < parts.length; ++k) {
                var w = one(parts[k])
                if (w === undefined && /[.!?]$/.test(parts[k])) w = one(parts[k].slice(0, -1))
                any = any || w !== undefined
                out.push(w !== undefined ? w : parts[k])
            }
            if (any) return lead + out.join(" ")
        }
        return s
    }
    // Is this item drawn mirrored on screen (inside the right-to-left main window)?
    function mirrored(item) {
        if (!item) return false
        var a = item.mapToItem(null, 0, 0), b = item.mapToItem(null, 10, 0)
        return b.x < a.x
    }
}
