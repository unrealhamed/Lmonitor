// Numbers and times as the window writes them (fmt_* in lmonitor/engine/appinfo.py, dates in lmonitor/backend.py).
#pragma once
#include "sys.h"

inline QString fx(double v, int digits = 0) { char b[400]; auto e = std::to_chars(b, b + 400, v, std::chars_format::fixed, digits); return QString::fromLatin1(b, int(e.ptr - b)); }      // f"{v:.1f}" (Qt's own rounds 2.5 up)
inline QString fxs(double v, int digits = 0) { QString s = fx(v, digits); return s.startsWith('-') ? s : "+" + s; }      // f"{v:+.1f}"
inline QString thousands(double v, int digits = 0) { QString s = fx(v, digits); int end = s.indexOf('.'); if (end < 0) end = s.size(); for (int i = end - 3; i > (s.startsWith('-') ? 1 : 0); i -= 3) s.insert(i, ','); return s; }      // f"{v:,.0f}"
inline QString fmtValue(double v, int digits, const char* unit, const char* na = "n/a") { return std::isfinite(v) ? fx(v, digits) + QString::fromUtf8(unit) : QString::fromUtf8(na); }
inline QString fmtSize(double n) { struct { const char* u; double d; } k[] = {{" TB", 1099511627776.0}, {" GB", 1073741824.0}, {" MB", 1048576.0}}; for (auto& x : k) if (n >= x.d) return fx(n / x.d, 1) + x.u; return fx(n / 1024) + " KB"; }
inline QString fmtRate(double b) { if (!std::isfinite(b)) return "n/a"; if (b >= 1048576) return fx(b / 1048576, 1) + " MB/s"; if (b >= 1024) return fx(b / 1024, 1) + " KB/s"; return fx(b) + " B/s"; }
inline QString fmtNet(double b, bool bits) { if (!std::isfinite(b)) return "--"; if (bits) return b * 8 >= 1e6 ? fx(b * 8 / 1e6, 1) + "Mbps" : fx(b * 8 / 1e3) + "Kbps"; return b >= 1048576 ? fx(b / 1048576, 1) + "MB/s" : fx(b / 1024) + "KB/s"; }
inline QString sizeOr0(double n) { return n ? fmtSize(n) : QString("0 MB"); }
inline QString hm(double t) { return stamp(t, "%H:%M"); }
inline QString hoursText(int a, int b) { return QChar(0x2066) + QString::asprintf("%02d:00 ", a) + QChar(0x2013) + QString::asprintf(" %02d:00", b) + QChar(0x2069); }
inline QString dateText(double t, bool fa, bool brief = false) {
    static const char* days[] = {"دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"}; static const char* months[] = {"ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن", "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر"}; static const char* en[] = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"}; static const char* wd[] = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"};
    tm l = local(t); int w = (l.tm_wday + 6) % 7; QString d = QString::number(l.tm_mday); auto u = [](const char* s) { return QString::fromUtf8(s); }; if (fa) return brief ? d + " " + u(months[l.tm_mon]) : u(days[w]) + " " + d + " " + u(months[l.tm_mon]) + " " + QString::number(l.tm_year + 1900); return brief ? d + " " + u(en[l.tm_mon]).left(3) : u(wd[w]) + " " + d + " " + en[l.tm_mon] + " " + QString::number(l.tm_year + 1900);
}
inline QString dayName(double t, double today, bool fa) { int ago = (int)py::round((today - t) / 86400); if (ago == 0) return fa ? QString::fromUtf8("امروز") : "Today"; if (ago == 1) return fa ? QString::fromUtf8("دیروز") : "Yesterday"; QString s = dateText(t, fa); return s.left(s.lastIndexOf(' ')); }
