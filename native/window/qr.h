// A QR code (lmonitor/engine/qr.py): bytes, error correction M, versions 1 to 6; as a small PNG with one point per square.
#pragma once
#include <QBuffer>
#include <QImage>
#include <array>
#include <vector>

struct Qr {
    typedef std::vector<int> Line; typedef std::vector<Line> Rows;
    static const std::array<int, 512>& exp() { static const auto e = [] { std::array<int, 512> a; a[0] = 1; for (int i = 1; i < 512; ++i) { int v = a[i - 1] << 1; a[i] = v > 255 ? v ^ 0x11D : v; } return a; }(); return e; } static int log(int v) { static const auto l = [] { std::array<int, 256> a{}; for (int i = 0; i < 255; ++i) a[exp()[i]] = i; return a; }(); return l[v]; }
    static int mul(int a, int b) { return a && b ? exp()[log(a) + log(b)] : 0; }
    static Line correction(const Line& d, int n) { Line g{1}; for (int i = 0; i < n; ++i) { Line k(g.size() + 1); for (size_t j = 0; j < k.size(); ++j) k[j] = (j < g.size() ? g[j] : 0) ^ (j ? mul(g[j - 1], exp()[i]) : 0); g = k; } Line r = d; r.resize(d.size() + n); for (size_t i = 0; i < d.size(); ++i) for (int j = 1, k = r[i]; j <= n; ++j) r[i + j] ^= mul(g[j], k); return Line(r.begin() + d.size(), r.end()); }
    static bool mask(int k, int r, int c) { switch (k) { case 0: return (r + c) % 2; case 1: return r % 2; case 2: return c % 3; case 3: return (r + c) % 3; case 4: return (r / 2 + c / 3) % 2; case 5: return r * c % 2 + r * c % 3; case 6: return (r * c % 2 + r * c % 3) % 2; } return ((r + c) % 2 + r * c % 3) % 2; }
    static Rows rows(const QByteArray& data) {      // empty: too long
        static const int sizes[6][4] = {{10, 1, 16, 0}, {16, 1, 28, 18}, {26, 1, 44, 22}, {18, 2, 32, 26}, {24, 2, 43, 30}, {16, 4, 27, 34}}; int ver = 0; while (ver < 6 && data.size() + 2 > sizes[ver][1] * sizes[ver][2]) ++ver; if (ver == 6) return {}; const int ec = sizes[ver][0], blocks = sizes[ver][1], per = sizes[ver][2], small = sizes[ver][3], n = 21 + 4 * ver;
        Line bits; auto put = [&](int v, int k) { for (int i = k - 1; i >= 0; --i) bits.push_back(v >> i & 1); }; put(4, 4); put((int)data.size(), 8); for (char c : data) put((unsigned char)c, 8); for (int i = 0; i < 4 && (int)bits.size() < blocks * per * 8; ++i) bits.push_back(0); while (bits.size() % 8) bits.push_back(0);
        Line words; for (size_t i = 0; i < bits.size(); i += 8) { int w = 0; for (int j = 0; j < 8; ++j) w = w << 1 | bits[i + j]; words.push_back(w); } for (int i = 0; (int)words.size() < blocks * per; ++i) words.push_back(i % 2 ? 0x11 : 0xEC); Rows parts, fix; for (int i = 0; i < blocks; ++i) { parts.push_back(Line(words.begin() + i * per, words.begin() + (i + 1) * per)); fix.push_back(correction(parts.back(), ec)); }
        bits.clear(); for (int i = 0; i < per; ++i) for (auto& p : parts) put(p[i], 8); for (int i = 0; i < ec; ++i) for (auto& p : fix) put(p[i], 8); Rows m(n, Line(n, -1));
        for (auto [top, left] : {std::pair(0, 0), std::pair(0, n - 7), std::pair(n - 7, 0)}) for (int r = -1; r < 8; ++r) for (int c = -1; c < 8; ++c) if (top + r >= 0 && top + r < n && left + c >= 0 && left + c < n) m[top + r][left + c] = (r >= 0 && r <= 6 && (c == 0 || c == 6)) || (c >= 0 && c <= 6 && (r == 0 || r == 6)) || (r >= 2 && r <= 4 && c >= 2 && c <= 4);
        for (int i = 8; i < n - 8; ++i) m[6][i] = m[i][6] = 1 - i % 2; if (small) for (int r = -2; r < 3; ++r) for (int c = -2; c < 3; ++c) m[small + r][small + c] = std::max(std::abs(r), std::abs(c)) != 1;
        std::vector<std::pair<int, int>> a, b, room; for (int i : {0, 1, 2, 3, 4, 5, 7, 8}) a.push_back({8, i}); for (int i : {7, 5, 4, 3, 2, 1, 0}) a.push_back({i, 8}); for (int i = 0; i < 7; ++i) b.push_back({n - 1 - i, 8}); for (int i = 0; i < 8; ++i) b.push_back({8, n - 8 + i}); for (auto* s : {&a, &b}) for (auto [r, c] : *s) m[r][c] = 1; m[n - 8][8] = 1;
        bool up = true; for (int c = n - 1; c > 0; c -= 2) { if (c == 6) --c; for (int i = 0; i < n; ++i) { int r = up ? n - 1 - i : i; for (int x : {c, c - 1}) if (m[r][x] < 0) room.push_back({r, x}); } up = !up; }
        Rows best; int least = 1 << 30; for (int k = 0; k < 8; ++k) { Rows q = m; for (size_t i = 0; i < room.size(); ++i) { auto [r, x] = room[i]; q[r][x] = (i < bits.size() ? bits[i] : 0) ^ !mask(k, r, x); } int f = k << 10, v = f; for (int i = 14; i > 9; --i) if (v >> i & 1) v ^= 0x537 << (i - 10); int w = (f | v) ^ 0x5412; for (auto* s : {&a, &b}) for (int i = 0; i < 15; ++i) q[(*s)[i].first][(*s)[i].second] = w >> (14 - i) & 1; q[n - 8][8] = 1; int p = penalty(q); if (p < least) { least = p; best = q; } }
        return best;
    }
    static int penalty(const Rows& q) {
        int n = (int)q.size(), out = 0, dark = 0; for (int way = 0; way < 2; ++way) for (int y = 0; y < n; ++y) { QByteArray s; for (int x = 0; x < n; ++x) s += (way ? q[x][y] : q[y][x]) ? '1' : '0'; int run = 1; for (int i = 1; i <= n; ++i) if (i < n && s[i] == s[i - 1]) ++run; else { if (run >= 5) out += run - 2; run = 1; } for (int i = 0; i < n - 10; ++i) { auto p = QByteArrayView(s).mid(i, 11); if (p == "10111010000" || p == "00001011101") out += 40; } }
        for (int r = 0; r < n; ++r) for (int c = 0; c < n; ++c) { dark += q[r][c]; if (r < n - 1 && c < n - 1 && q[r][c] == q[r][c + 1] && q[r][c] == q[r + 1][c] && q[r][c] == q[r + 1][c + 1]) out += 3; } return out + 10 * int(std::abs(dark * 100.0 / (n * n) - 50) / 5);
    }
    static QString url(const QString& text, int edge = 4) {      // as a picture QML can show
        Rows q = rows(text.toUtf8()); int n = (int)q.size() + 2 * edge; QImage i(n, n, QImage::Format_Grayscale8); i.fill(255); for (int y = 0; y < (int)q.size(); ++y) for (int x = 0; x < (int)q.size(); ++x) if (q[y][x]) i.scanLine(y + edge)[x + edge] = 0; QByteArray b; QBuffer f(&b); f.open(QIODevice::WriteOnly); i.save(&f, "PNG"); return q.empty() ? QString() : "data:image/png;base64," + QString::fromLatin1(b.toBase64());
    }
};
