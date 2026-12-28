// Text, zlib and SQLite: just enough to write a session in the same form as Lmonitor's sessions.db (a file of its own, never the app's).
#pragma once
#include <windows.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Buf {
    char* p = 0; size_t n = 0, cap = 0;
    void need(size_t k) { if (n + k + 1 > cap) { cap = (n + k + 1) * 3 / 2 + 256; p = (char*)realloc(p, cap); } }
    void add(const char* s, size_t k) { need(k); memcpy(p + n, s, k); n += k; p[n] = 0; }
    void add(const char* s) { add(s, strlen(s)); }
    void f(const char* fmt, ...) { need(512); va_list a; va_start(a, fmt); int k = vsnprintf(p + n, 512, fmt, a); va_end(a); if (k > 0) n += k < 511 ? k : 511; }
    void num(double v, int digits = 7) { if (isfinite(v)) f("%.*g", digits, v); else add("null"); }
    void str(const char* s) { add("\""); for (; *s; ++s) { if (*s == '"' || *s == '\\') add("\\"); if ((unsigned char)*s >= 32) add(s, 1); } add("\""); }
    void free_() { free(p); p = 0; n = cap = 0; }
};
static void utf8(const wchar_t* w, char* out, int n) { if (!WideCharToMultiByte(CP_UTF8, 0, w, -1, out, n, 0, 0)) out[0] = 0; }

// ---- zlib (RFC 1950 / 1951): repeats are looked for in the last 32 KB, written with the fixed code table
struct Deflate {
    Buf* o; unsigned acc = 0; int bits = 0;
    void put(unsigned v, int n) { acc |= v << bits; bits += n; while (bits >= 8) { char c = (char)acc; o->add(&c, 1); acc >>= 8; bits -= 8; } }
    void code(unsigned v, int n) { unsigned r = 0; for (int i = 0; i < n; ++i) r |= ((v >> i) & 1) << (n - 1 - i); put(r, n); }      // code words go in from their first bit
    void sym(int s) { if (s < 144) code(48 + s, 8); else if (s < 256) code(400 + s - 144, 9); else if (s < 280) code(s - 256, 7); else code(192 + s - 280, 8); }
    void match(int len, int dist) {
        static const short lb[] = {3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258}; static const char le[] = {0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0};
        static const unsigned short db[] = {1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577};
        int i = 28; while (lb[i] > len) --i; sym(257 + i); put(len - lb[i], le[i]);
        i = 29; while (db[i] > dist) --i; code(i, 5); put(dist - db[i], i < 4 ? 0 : i / 2 - 1);
    }
    static void run(const char* s, size_t n, Buf& out) {
        Deflate d; d.o = &out; out.add("\x78\x9c", 2); d.put(1, 1); d.put(1, 2);
        const int H = 1 << 14, W = 1 << 15; int* head = (int*)malloc(sizeof(int) * (H + W)); int* prev = head + H; for (int i = 0; i < H + W; ++i) head[i] = -1;
        auto key = [&](size_t i) { unsigned v = (unsigned char)s[i] | (unsigned char)s[i + 1] << 8 | (unsigned char)s[i + 2] << 16; return (v * 2654435761u) >> 18; };
        for (size_t i = 0; i < n;) {
            int best = 0, at = 0;
            if (i + 3 <= n) for (int c = head[key(i)], tries = 24; c >= 0 && (int)i - c < W && tries--; c = prev[c & (W - 1)]) {
                int k = 0, most = n - i < 258 ? int(n - i) : 258; while (k < most && s[c + k] == s[i + k]) ++k;
                if (k > best) { best = k; at = c; if (k == most) break; }
            }
            int step = best >= 4 ? best : 1; if (best >= 4) d.match(best, int(i) - at); else d.sym((unsigned char)s[i]);
            for (; step--; ++i) if (i + 3 <= n) { unsigned k = key(i); prev[i & (W - 1)] = head[k]; head[k] = (int)i; }
        }
        d.sym(256); if (d.bits) d.put(0, 8 - d.bits);
        unsigned a = 1, b = 0; for (size_t i = 0; i < n; ++i) { a = (a + (unsigned char)s[i]) % 65521; b = (b + a) % 65521; }
        char sum[4] = {(char)(b >> 8), (char)b, (char)(a >> 8), (char)a}; out.add(sum, 4); free(head);
    }
};

// ---- SQLite: the copy that comes with Windows (winsqlite3.dll)
struct Store {
    int (*open_)(const char*, void**, int, const char*) = 0; int (*exec)(void*, const char*, void*, void*, char**) = 0; int (*prep)(void*, const char*, int, void**, const char**) = 0;
    int (*text)(void*, int, const char*, int, void*) = 0; int (*real)(void*, int, double) = 0; int (*blob)(void*, int, const void*, int, void*) = 0; int (*i64)(void*, int, long long) = 0;
    int (*step)(void*) = 0; int (*fin)(void*) = 0; int (*close)(void*) = 0; int (*wait)(void*, int) = 0; long long (*row)(void*) = 0;
    char path[MAX_PATH * 3] = ""; bool ok = false; int error = 0;
    void init(const wchar_t* file) {
        utf8(file, path, sizeof path); HMODULE m = LoadLibraryExW(L"winsqlite3.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); if (!m) return;
        #define G(v, n) if (!(v = (decltype(v))GetProcAddress(m, "sqlite3_" n))) return
        G(open_, "open_v2"); G(exec, "exec"); G(prep, "prepare_v2"); G(text, "bind_text"); G(real, "bind_double"); G(blob, "bind_blob"); G(i64, "bind_int64");
        G(step, "step"); G(fin, "finalize"); G(close, "close"); G(wait, "busy_timeout"); G(row, "last_insert_rowid");
        #undef G
        ok = true;
    }
    // a new row (id 0) or the same one again; -> its id, 0 = not saved
    long long save(long long id, const char* game, double start, double secs_, const Buf& summary, const Buf& samples) {
        void* db = 0; void* q = 0; if (!ok) return 0;
        if ((error = open_(path, &db, 6, 0))) { if (db) close(db); return 0; }
        wait(db, 3000); exec(db, "CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT, start REAL, duration REAL, summary TEXT, samples BLOB)", 0, 0, 0);
        error = prep(db, id ? "UPDATE sessions SET game=?1, start=?2, duration=?3, summary=?4, samples=?5 WHERE id=?6" : "INSERT INTO sessions (game, start, duration, summary, samples) VALUES (?1,?2,?3,?4,?5)", -1, &q, 0);
        if (!error) {
            text(q, 1, game, -1, 0); real(q, 2, start); real(q, 3, secs_); text(q, 4, summary.p, (int)summary.n, 0); blob(q, 5, samples.p, (int)samples.n, 0); if (id) i64(q, 6, id);
            error = step(q) == 101 ? 0 : 1; fin(q); if (!error && !id) id = row(db);
        }
        close(db); return error ? 0 : id;
    }
};

// ---- the few values wanted out of Lmonitor's settings.json (only read)
struct Json {
    const char* s = 0;
    static const char* skip(const char* p) {                 // over one value
        if (*p == '"') { for (++p; *p && *p != '"'; ++p) if (*p == '\\' && p[1]) ++p; return *p ? p + 1 : p; }
        if (*p == '{' || *p == '[') { int d = 0; for (; *p; ) { if (*p == '"') { p = skip(p); continue; } if (*p == '{' || *p == '[') ++d; if (*p == '}' || *p == ']') { if (--d == 0) return p + 1; } ++p; } return p; }
        while (*p && !strchr(",]} \r\n\t", *p)) ++p; return p;
    }
    static const char* ws(const char* p) { while (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t' || *p == ',' || *p == ':') ++p; return p; }
    Json get(const char* key) const {
        if (!s || *s != '{') return {}; size_t k = strlen(key);
        for (const char* p = ws(s + 1); *p == '"'; ) { const char* e = skip(p); const char* v = ws(e); if (size_t(e - p) == k + 2 && !strncmp(p + 1, key, k)) return {v}; p = ws(skip(v)); }
        return {};
    }
    template <class F> void each(F f) const { if (s && *s == '[') for (const char* p = ws(s + 1); *p && *p != ']'; ) { const char* e = skip(p); f(Json{p}); if (e == p) break; p = ws(e); } }
    double num(double d) const { return s && (*s == '-' || (*s >= '0' && *s <= '9')) ? atof(s) : d; }
    bool yes(bool d) const { return !s ? d : *s == 't' ? true : *s == 'f' ? false : d; }
    bool is(const char* v) const { size_t k = strlen(v); return s && *s == '"' && !strncmp(s + 1, v, k) && s[k + 1] == '"'; }
};
