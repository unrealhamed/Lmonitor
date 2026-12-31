// A value that can hold anything a JSON file can, and behaves as Python's do (order of a dict, 1 == 1.0 == true, what counts as empty, how a number is
// written): the parts moved here from Python give the same results, digit by digit.
#pragma once
#include <QByteArray>
#include <QJSValue>
#include <QRegularExpression>
#include <QString>
#include <QVariant>
#include <algorithm>
#include <charconv>
#include <cmath>
#include <initializer_list>
#include <memory>
#include <utility>
#include <vector>

struct V {
    enum T : char { N, B, I, D, S, L, M }; using List = std::vector<V>; using Pair = std::pair<QString, V>; using Map = std::vector<Pair>;
    T t = N; union { bool b; qint64 i; double d; }; QString str; std::shared_ptr<List> l; std::shared_ptr<Map> m;
    V() : i(0) {} V(bool x) : t(B), i(0) { b = x; } V(int x) : t(I), i(x) {} V(qint64 x) : t(I), i(x) {} V(unsigned x) : t(I), i(x) {} V(quint64 x) : t(I), i((qint64)x) {} V(double x) : t(D), d(x) {}
    V(const char* x) : t(S), i(0), str(QString::fromUtf8(x)) {} V(const QString& x) : t(S), i(0), str(x) {} V(const QByteArray& x) : t(S), i(0), str(QString::fromUtf8(x)) {}
    static V list(std::initializer_list<V> x = {}) { V r; r.t = L; r.l = std::make_shared<List>(x); return r; }
    static V list(List x) { V r; r.t = L; r.l = std::make_shared<List>(std::move(x)); return r; }
    static V map(std::initializer_list<std::pair<const char*, V>> x = {}) { V r; r.t = M; r.m = std::make_shared<Map>(); for (auto& p : x) r.set(QString::fromUtf8(p.first), p.second); return r; }
    static V opt(double x) { return std::isfinite(x) ? V(x) : V(); }      // NAN = nothing was read
    bool none() const { return t == N; } bool isStr() const { return t == S; } bool isList() const { return t == L; } bool isMap() const { return t == M; } bool isBool() const { return t == B; }
    bool isInt() const { return t == I; } bool isNum() const { return t == I || t == D; }      // (a bool is no number here)
    explicit operator bool() const { switch (t) { case N: return false; case B: return b; case I: return i != 0; case D: return d != 0; case S: return !str.isEmpty(); case L: return !l->empty(); default: return !m->empty(); } }
    double num(double other = NAN) const { return t == I ? (double)i : t == D ? d : t == B ? (double)b : other; }
    qint64 whole(qint64 other = 0) const { return t == I ? i : t == D ? (qint64)d : t == B ? (qint64)b : other; }
    const QString& s() const & { return str; } QString s() && { return str; } int size() const { return t == L ? (int)l->size() : t == M ? (int)m->size() : t == S ? (int)str.size() : 0; }
    static const V& null() { static const V n; return n; }
    // reading: a missing key or place is nothing
    const V* find(QStringView k) const { if (t == M) for (auto& p : *m) if (p.first == k) return &p.second; return 0; }
    bool has(QStringView k) const { return find(k) != 0; } bool has(const char* k) const { return has(QString::fromUtf8(k)); }
    const V& operator[](const QString& k) const & { const V* p = find(k); return p ? *p : null(); } const V& operator[](const char* k) const & { return (*this)[QString::fromUtf8(k)]; }
    const V& operator[](int n) const & { if (t != L) return null(); if (n < 0) n += (int)l->size(); return n >= 0 && n < (int)l->size() ? (*l)[n] : null(); }
    V get(const char* k, const V& other) const { const V* p = find(QString::fromUtf8(k)); return p ? *p : other; }
    const List& items() const & { static const List e; return t == L ? *l : e; } const Map& pairs() const & { static const Map e; return t == M ? *m : e; }
    // of a value that is about to go: a copy (a loop over it would read what is gone)
    V operator[](const QString& k) && { const V* p = find(k); return p ? *p : V(); } V operator[](const char* k) && { const V* p = find(QString::fromUtf8(k)); return p ? *p : V(); } V operator[](int n) && { const V& s = *this; return s[n]; }
    List items() && { return t == L ? *l : List(); } Map pairs() && { return t == M ? *m : Map(); }
    bool contains(const V& x) const { for (auto& q : items()) if (q == x) return true; return false; }
    // writing: what others hold of the same value stays as it is
    List& own() { if (t != L) *this = list(); if (l.use_count() > 1) l = std::make_shared<List>(*l); return *l; } Map& ownMap() { if (t != M) *this = map(); if (m.use_count() > 1) m = std::make_shared<Map>(*m); return *m; }
    V& at(const QString& k) { Map& x = ownMap(); for (auto& p : x) if (p.first == k) return p.second; x.emplace_back(k, V()); return x.back().second; } V& at(const char* k) { return at(QString::fromUtf8(k)); }
    V& set(const QString& k, const V& v) { V c = v; at(k) = std::move(c); return *this; } V& set(const char* k, const V& v) { return set(QString::fromUtf8(k), v); }
    V& push(const V& v) { V c = v; own().push_back(std::move(c)); return *this; }
    void del(const QString& k) { if (!has(k)) return; Map& x = ownMap(); x.erase(std::remove_if(x.begin(), x.end(), [&](auto& p) { return p.first == k; }), x.end()); } void del(const char* k) { del(QString::fromUtf8(k)); }
    V& update(const V& o) { Map from = o.pairs(); for (auto& p : from) at(p.first) = p.second; return *this; }
    bool operator==(const V& o) const {
        bool a = t == I || t == D || t == B, c = o.t == I || o.t == D || o.t == B; if (a && c) return t != D && o.t != D ? whole() == o.whole() : num() == o.num(); if (t != o.t) return false;
        if (t == S) return str == o.str; if (t == L) return l == o.l || *l == *o.l; if (t != M) return true; if (m == o.m) return true; if (m->size() != o.m->size()) return false;
        for (auto& p : *m) { const V* q = o.find(p.first); if (!q || !(p.second == *q)) return false; } return true;
    }
    bool operator!=(const V& o) const { return !(*this == o); } bool is(const QString& k) const { return t == S && str == k; } bool is(const char* x) const { return t == S && str == QString::fromUtf8(x); }
    bool in(std::initializer_list<V> x) const { for (auto& q : x) if (*this == q) return true; return false; }

    // ---- text
    static QByteArray repr(double x) {      // Python's repr(float): the shortest one that reads back the same
        if (std::isnan(x)) return "NaN"; if (std::isinf(x)) return x > 0 ? "Infinity" : "-Infinity"; if (x == 0) return std::signbit(x) ? "-0.0" : "0.0";
        char b[40]; auto e = std::to_chars(b, b + 40, x, std::chars_format::scientific); QByteArray a(b, int(e.ptr - b)); int k = a.indexOf('e'), ex = a.mid(k + 1).toInt(); QByteArray sign = a[0] == '-' ? "-" : "", g = a.left(k).replace("-", "").replace(".", "");
        if (ex < -4 || ex >= 16) { QByteArray r = sign + g.left(1); if (g.size() > 1) r += "." + g.mid(1); QByteArray q = QByteArray::number(std::abs(ex)); return r + (ex < 0 ? "e-" : "e+") + (q.size() < 2 ? "0" + q : q); }
        if (ex < 0) return sign + "0." + QByteArray(-ex - 1, '0') + g; if (g.size() <= ex + 1) return sign + g + QByteArray(ex + 1 - g.size(), '0') + ".0"; return sign + g.left(ex + 1) + "." + g.mid(ex + 1);
    }
    static void quote(QByteArray& o, const QString& s, bool ascii) {
        o += '"'; for (QChar q : s) { ushort c = q.unicode(); if (c == '"' || c == '\\') { o += '\\'; o += (char)c; } else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else if (c == '\t') o += "\\t"; else if (c == 8) o += "\\b"; else if (c == 12) o += "\\f"; else if (c < 32 || (ascii && c > 126)) { char b[8]; snprintf(b, 8, "\\u%04x", c); o += b; } else if (c < 128) o += (char)c; else if (QChar::isSurrogate(c)) { static QString half; if (QChar::isHighSurrogate(c)) half = q; else { o += (half + q).toUtf8(); half.clear(); } } else o += QString(q).toUtf8(); }
        o += '"';
    }
    void dump(QByteArray& o, bool ascii = true, bool tight = false) const {
        switch (t) { case N: o += "null"; return; case B: o += b ? "true" : "false"; return; case I: o += QByteArray::number(i); return; case D: o += repr(d); return; case S: quote(o, str, ascii); return;
            case L: { o += '['; bool c = false; for (auto& x : *l) { if (c) o += tight ? "," : ", "; c = true; x.dump(o, ascii, tight); } o += ']'; return; }
            case M: { o += '{'; bool c = false; for (auto& p : *m) { if (c) o += tight ? "," : ", "; c = true; quote(o, p.first, ascii); o += tight ? ":" : ": "; p.second.dump(o, ascii, tight); } o += '}'; } }
    }
    QByteArray json(bool ascii = true, bool tight = false) const { QByteArray o; dump(o, ascii, tight); return o; }
    // ok: could the whole text be read?
    static V parse(const QByteArray& a, bool* ok = 0) { struct P { const char *p, *e; bool bad = false; int deep = 0; } q{a.constData(), a.constData() + a.size()}; if (a.startsWith("\xef\xbb\xbf")) q.p += 3; V r = value(q); space(q); if (q.p != q.e) q.bad = true; if (ok) *ok = !q.bad; return q.bad ? V() : r; }
    template <class P> static void space(P& q) { while (q.p < q.e && (*q.p == ' ' || *q.p == '\n' || *q.p == '\r' || *q.p == '\t')) ++q.p; }
    template <class P> static bool word(P& q, const char* w) { size_t n = strlen(w); if (size_t(q.e - q.p) < n || memcmp(q.p, w, n)) return false; q.p += n; return true; }
    template <class P> static QString text(P& q) {
        QString r; ++q.p; const char* from = q.p; auto flush = [&] { if (q.p > from) r += QString::fromUtf8(from, q.p - from); };
        while (q.p < q.e && *q.p != '"') { if ((unsigned char)*q.p < 32) break; if (*q.p != '\\') { ++q.p; continue; } flush(); if (++q.p >= q.e) break; char c = *q.p++; static const char k[] = "\"\\/bfnrt", w[] = "\"\\/\b\f\n\r\t"; if (c == 'u') { bool g = q.e - q.p >= 4; ushort u = g ? QByteArray(q.p, 4).toUShort(&g, 16) : 0; if (!g) { q.bad = true; return r; } r += QChar(u); q.p += 4; } else if (const char* f = strchr(k, c); f && c) r += QChar(w[f - k]); else { q.bad = true; return r; } from = q.p; }
        flush(); if (q.p >= q.e || *q.p != '"') q.bad = true; else ++q.p; return r;
    }
    template <class P> static V value(P& q) {
        space(q); if (q.bad || q.p >= q.e || q.deep > 900) { q.bad = true; return {}; } char c = *q.p;
        if (c == '"') return text(q); if (word(q, "null")) return {}; if (word(q, "true")) return true; if (word(q, "false")) return false; if (word(q, "NaN")) return NAN; if (word(q, "Infinity")) return INFINITY; if (word(q, "-Infinity")) return -INFINITY;
        if (c == '[') { List r; ++q.p; ++q.deep; space(q); if (q.p < q.e && *q.p == ']') ++q.p; else for (;;) { r.push_back(value(q)); space(q); if (q.bad || q.p >= q.e) { q.bad = true; break; } char x = *q.p++; if (x == ']') break; if (x != ',') { q.bad = true; break; } } --q.deep; return list(std::move(r)); }
        if (c == '{') { V r = map(); ++q.p; ++q.deep; space(q); if (q.p < q.e && *q.p == '}') ++q.p; else for (;;) { space(q); if (q.p >= q.e || *q.p != '"') { q.bad = true; break; } QString k = text(q); space(q); if (q.bad || q.p >= q.e || *q.p++ != ':') { q.bad = true; break; } V v = value(q); r.at(k) = std::move(v); space(q); if (q.bad || q.p >= q.e) { q.bad = true; break; } char x = *q.p++; if (x == '}') break; if (x != ',') { q.bad = true; break; } } --q.deep; return r; }
        const char* f = q.p; bool real = false; if (*q.p == '-') ++q.p; const char* d0 = q.p; while (q.p < q.e && ((*q.p >= '0' && *q.p <= '9') || strchr(".eE+-", *q.p))) { real = real || !(*q.p >= '0' && *q.p <= '9'); ++q.p; } if (q.p == d0) { q.bad = true; return {}; }
        QByteArray n(f, int(q.p - f)); bool ok; if (!real) { qint64 v = n.toLongLong(&ok); if (ok) return v; } double v = n.toDouble(&ok); if (!ok) q.bad = true; return v;
    }
    // ---- QML
    QVariant q() const {
        switch (t) { case N: return QVariant::fromValue(nullptr); case B: return b; case I: return i >= INT_MIN && i <= INT_MAX ? QVariant((int)i) : QVariant((double)i); case D: return d; case S: return str;
            case L: { QVariantList r; r.reserve(size()); for (auto& x : *l) r.append(x.q()); return r; } default: { QVariantMap r; for (auto& p : *m) r.insert(p.first, p.second.q()); return r; } }
    }
    QVariantMap qm() const { return t == M ? q().toMap() : QVariantMap(); } QVariantList ql() const { return t == L ? q().toList() : QVariantList(); }
    static V from(const QVariant& x) {
        if (x.typeId() == qMetaTypeId<QJSValue>()) return from(x.value<QJSValue>().toVariant()); switch (x.typeId()) { case QMetaType::UnknownType: case QMetaType::Nullptr: return {}; case QMetaType::Bool: return x.toBool(); case QMetaType::Int: case QMetaType::UInt: case QMetaType::LongLong: case QMetaType::Long: return x.toLongLong();
            case QMetaType::Double: case QMetaType::Float: { double v = x.toDouble(); return v; } case QMetaType::QString: case QMetaType::QUrl: return x.toString(); case QMetaType::QStringList: { V r = list(); for (auto& s : x.toStringList()) r.push(s); return r; }
            case QMetaType::QVariantList: { V r = list(); for (auto& y : x.toList()) r.push(from(y)); return r; } case QMetaType::QVariantMap: { V r = map(); QVariantMap a = x.toMap(); for (auto i = a.begin(); i != a.end(); ++i) r.set(i.key(), from(i.value())); return r; } }
        if (x.canConvert<QVariantMap>()) { QVariantMap a = x.toMap(); if (!a.isEmpty()) return from(QVariant(a)); } if (x.canConvert<QVariantList>()) return from(QVariant(x.toList())); return {};
    }
};

namespace py {                                  // Python's own small helpers
inline double round(double x) { return std::nearbyint(x) + 0.0; }      // half to even
inline double round(double x, int n) { if (!std::isfinite(x)) return x; if (n < 0) { double p = std::pow(10, -n); return std::nearbyint(x / p) * p; } char b[400]; auto e = std::to_chars(b, b + 400, x, std::chars_format::fixed, n); return QByteArray(b, int(e.ptr - b)).toDouble(); }
inline V toInt(const V& v) { bool ok = true; switch (v.t) { case V::I: return v; case V::B: return (qint64)v.b; case V::D: return std::isfinite(v.d) ? V((qint64)std::clamp(v.d, -9e18, 9e18)) : V(); case V::S: { qint64 x = v.str.trimmed().toLongLong(&ok); return ok ? V(x) : V(); } default: return {}; } }      // int(v), nothing = it raises
inline QString toStr(const V& v) { return v.isStr() ? v.str : v.none() ? "None" : v.isBool() ? (v.b ? "True" : "False") : QString::fromUtf8(v.json(false)); }      // str(v)
inline QString words(const QString& s) { return s.split(QRegularExpression("[\\s\\x1c-\\x1f]+", QRegularExpression::UseUnicodePropertiesOption), Qt::SkipEmptyParts).join(' '); }      // " ".join(s.split())
}
