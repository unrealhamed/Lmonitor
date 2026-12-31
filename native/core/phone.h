// "Lmonitor on your phone" (1.45.0): a small web server for the phones of the house. Off by default. Without a phone its one thread sleeps in a
// wait and nothing else in the core does anything for it; with one, they
// are read once a second; each answer says how old it is, so that the phone asks again just after the next ones. The last five minutes are kept here (Past),
// so that a phone that comes, comes back or was in a pocket gets what it missed: its lines have no holes.
//   - Only on the PC's own home network: it listens on that one address, answers only that subnet, and is closed when Windows calls the network public.
//   - The page itself (html, css, js, no data in it) goes out as plain HTTP. Everything else is sealed with NaCl's secretbox (nacl/, TweetNaCl;
//     tweetnacl-js on the phone): nobody without the key can read it, change it, or play it again.
//   - A phone gets in only with the QR code in Settings > Phone: a secret for one use, for five minutes. It gets a key of its own, which can be taken away.
//   - The app for Android (android/) comes from here too, without the internet: /lmonitor.apk, the file the setup puts beside this program. While the app is
//     closed it asks one question ("watch") that is answered when something happened (guard.h), or after 50 seconds.
//   - The names of the programs that use the most (top.h) go out only when the person allowed it ("Show programs", off by default).
//   - It steers Lmonitor and nothing else: the recording and the overlay; and not even that when "Allow control" is off.
#pragma once
#include "change.h"
#include "guard.h"
#include "top.h"
#include <bcrypt.h>
#include <iptypes.h>
#include <iphlpapi.h>
#include <netlistmgr.h>
extern "C" {
#include "nacl/tweetnacl.h"
BOOLEAN NTAPI SystemFunction036(PVOID, ULONG);      // RtlGenRandom
void randombytes(unsigned char* p, unsigned long long n) { while (n) { ULONG k = n > 65536 ? 65536 : (ULONG)n; if (!SystemFunction036(p, k)) ExitProcess(9); p += k; n -= k; } }      // no chance, no secrets
}
static void hex(const BYTE* p, int n, char* o) { for (int i = 0; i < n; ++i) sprintf(o + 2 * i, "%02x", p[i]); }
static bool unhex(const char* s, BYTE* o, int n) { for (int i = 0; i < 2 * n; ++i) { char c = s[i]; int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; if (v < 0) return false; o[i / 2] = BYTE(i & 1 ? o[i / 2] | v : v << 4); } return true; }
static bool text_of(Json j, char* o, int n) { *o = 0; if (!j.s || *j.s != '"') return false; int k = 0; for (const char* p = j.s + 1; *p && *p != '"' && k < n - 1; ++p) { if (*p == '\\' || (unsigned char)*p < 32) return false; o[k++] = *p; } o[k] = 0; return true; }
static double changed_at(const wchar_t* p) { WIN32_FILE_ATTRIBUTE_DATA a; return GetFileAttributesExW(p, GetFileExInfoStandard, &a) ? ft(a.ftLastWriteTime) / 1e7 - 11644473600.0 : 0; }

struct Past {                                   // the last five minutes, one reading a second: only what was read anyway
    enum { MOST = 300, COLS = 12 }; struct Row { double t; float v[COLS]; } row[MOST]; long long count = 0, first = 0;      // first: a number that grows from one start of the core to the next, too
    void add(double t, const double* v) { if (!count) first = (long long)t; Row& r = row[count++ % MOST]; r.t = t; for (int i = 0; i < COLS; ++i) r.v[i] = (float)v[i]; }
    long long last() const { return first + count; }
    void write(Buf& b, long long since) const {      // everything after the number `since`; a number from the future (the clock was set back): everything
        long long k = since > last() || since < first ? 0 : since - first; if (k < count - MOST) k = count - MOST; b.add("["); bool one = true;
        for (; k < count; ++k) { const Row& r = row[k % MOST]; b.f("%s[%.2f", one ? "" : ",", r.t); for (int i = 0; i < COLS; ++i) { b.add(","); if (isfinite(r.v[i])) b.f("%.*f", i == 2 ? 2 : i < 2 || i == COLS - 1 ? 1 : 0, r.v[i]); else b.add("null"); } b.add("]"); one = false; } b.add("]");
    }
};
struct Phone {
    enum State { OFF, ON, PUBLIC, NONET, BUSY, START }; enum { MOST = 8, CONNS = 16, PORT = 47600 }; enum Do { MARK = 1, PAUSE = 2, RESUME = 4, STOP = 8 };
    struct Dev { BYTE id[8], key[32]; char name[40]; double added, seen; BYTE sid[2][16]; double last[2]; int turn; bool live; } dev[MOST] = {}; int nd = 0;
    struct Conn { SOCKET s; char in[16384]; int n; Buf out; size_t sent; double at; bool known, close; HANDLE map; const char* tail; size_t tailN; double hold, hn; int want; long long seen; BYTE hid[8], hkey[32]; char hsid[9]; } con[CONNS] = {};
    HANDLE thread = 0, poke = 0, net = 0, addr = 0, reg = 0, job = 0; OVERLAPPED over = {}; HKEY key = 0; CRITICAL_SECTION cs; bool tests = false, want = false, control = true, ruled = false; volatile bool stop = false; bool reached = false; State state = OFF; const char* step = ""; int kind = 0; double jobAt = 0, failed[2] = {-1e9, -1e9};
    BYTE pair[32]; double until = 0; wchar_t dir[MAX_PATH] = L"", netName[80] = L""; const wchar_t* command = L""; ULONG ip = 0, mask = 0; int port = 0; SOCKET ear = INVALID_SOCKET;
    volatile double asked = -1e9;               // the last time a phone wanted the readings (secs)
    volatile LONG todo = 0; void (*steer)(int what, int arg) = 0; HANDLE wake = 0; volatile bool playing = false;      // todo: for the worker; steer: the overlay (0: on / off, 1: which look)
    Top top; bool apps = false; volatile bool hush = false;      // apps: allowed; hush: safe mode, other programs are not looked at
    Guard guard; volatile double armedTo = -1e9;      // under cs, stepped by the worker; armedTo: a phone waits until then
    bool watched() const { return secs() < armedTo; }
    Buf now; Past past; double madeAt = 0;                         // made by the worker, under cs
    static const char* look_key(int i) { static const char* k[] = {"minimal", "custom", "card", "graph"}; return k[i]; }

    bool active() const { return secs() - asked < 4; }
    wchar_t* file(const wchar_t* n, wchar_t* b) const { _snwprintf(b, MAX_PATH - 1, L"%ls\\%ls", dir, n); return b; }

    // ---- which network: the one real adapter with a gateway and a private address, and what Windows calls that network
    static bool home(ULONG a) { a = ntohl(a); return a >> 24 == 10 || a >> 20 == 0xac1 || a >> 16 == 0xc0a8; }
    State network() {
        ip = mask = 0; *netName = 0; wchar_t p[MAX_PATH]; at("network");
        if (tests) { char* t = load(file(L"phone_net.txt", p)); if (t && strstr(t, "hangs")) Sleep(60000); State s = !t || strstr(t, "private") ? ON : strstr(t, "public") ? PUBLIC : NONET; free(t); ip = htonl(0x7f000001); mask = 0xffffffff; wcscpy(netName, L"HOME-WIFI"); return s; }
        ULONG z = 32768, r = ERROR_BUFFER_OVERFLOW; IP_ADAPTER_ADDRESSES* a = 0; for (int i = 0; i < 4 && r == ERROR_BUFFER_OVERFLOW; ++i) { free(a); a = (IP_ADAPTER_ADDRESSES*)malloc(z); r = GetAdaptersAddresses(AF_INET, GAA_FLAG_INCLUDE_GATEWAYS | GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER, 0, a, &z); } if (r) { free(a); return NONET; }      // (many adapters: it says how much it needs)
        ULONG best = ~0u; GUID id = {}; for (auto* q = a; q; q = q->Next) {
            if (q->OperStatus != IfOperStatusUp || (q->IfType != 6 && q->IfType != 71) || !q->FirstGatewayAddress) continue; bool other = false; for (const wchar_t* w : {L"Virtual", L"VPN", L"TAP-", L"Hyper-V", L"Wintun", L"WireGuard", L"Tunnel"}) other = other || wcsstr(q->Description, w); if (other) continue;
            for (auto* u = q->FirstUnicastAddress; u; u = u->Next) { ULONG v = ((sockaddr_in*)u->Address.lpSockaddr)->sin_addr.s_addr; if (home(v) && q->Ipv4Metric < best) { best = q->Ipv4Metric; ip = v; mask = u->OnLinkPrefixLength ? htonl(~0u << (32 - u->OnLinkPrefixLength)) : 0xffffffff; wchar_t g[48]; MultiByteToWideChar(CP_ACP, 0, q->AdapterName, -1, g, 48); IIDFromString(g, &id); } }
        }
        free(a); if (!ip) return NONET;
        static const GUID CL = {0xDCB00C01, 0x570F, 0x4A9B, {0x8D, 0x69, 0x19, 0x9F, 0xDB, 0xA5, 0x72, 0x3B}}, II = {0xDCB00000, 0x570F, 0x4A9B, {0x8D, 0x69, 0x19, 0x9F, 0xDB, 0xA5, 0x72, 0x3B}}; State s = PUBLIC;      // not known = not trusted
        INetworkListManager* m = 0; IEnumNetworkConnections* e = 0; if (SUCCEEDED(CoCreateInstance(CL, 0, CLSCTX_ALL, II, (void**)&m)) && SUCCEEDED(m->GetNetworkConnections(&e))) {
            INetworkConnection* c = 0; ULONG got = 0; while (e->Next(1, &c, &got) == S_OK && got) { GUID g; INetwork* w = 0; if (SUCCEEDED(c->GetAdapterId(&g)) && !memcmp(&g, &id, sizeof g) && SUCCEEDED(c->GetNetwork(&w))) { NLM_NETWORK_CATEGORY k = NLM_NETWORK_CATEGORY_PUBLIC; if (SUCCEEDED(w->GetCategory(&k)) && k != NLM_NETWORK_CATEGORY_PUBLIC) s = ON; BSTR b = 0; if (SUCCEEDED(w->GetName(&b)) && b) { wcsncpy(netName, b, 79); SysFreeString(b); } w->Release(); } c->Release(); }
        }
        if (e) e->Release(); if (m) m->Release(); return s;
    }
    // Windows' firewall: let in only this program, only on this port, only on private networks, only from the same subnet. Needs administrator, which the core has
    void firewall(bool on) {
        if (tests || on == ruled) return; ruled = on; at("firewall"); wchar_t me[MAX_PATH], c[1200], sys[MAX_PATH]; GetModuleFileNameW(0, me, MAX_PATH); GetSystemDirectoryW(sys, MAX_PATH);
        for (int i = 0; i < (on ? 2 : 1); ++i) {
            if (i) _snwprintf(c, 1199, L"\"%ls\\netsh.exe\" advfirewall firewall add rule name=\"Lmonitor phone\" dir=in action=allow enable=yes profile=private protocol=TCP localport=%d-%d remoteip=localsubnet program=\"%ls\"", sys, (int)PORT, (int)PORT + 9, me); else _snwprintf(c, 1199, L"\"%ls\\netsh.exe\" advfirewall firewall delete rule name=\"Lmonitor phone\"", sys);
            STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi; if (CreateProcessW(0, c, 0, 0, FALSE, CREATE_NO_WINDOW, 0, 0, &si, &pi)) { if (WaitForSingleObject(pi.hProcess, 8000) == WAIT_TIMEOUT) TerminateProcess(pi.hProcess, 1); CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
        }
    }

    static void fresh(Dev& d) { randombytes(d.sid[0], 16); randombytes(d.sid[1], 16); }      // no run of the page is open yet: numbers nobody knows

    // ---- the files the window shares with the core
    void keep() {
        Buf b; b.add("{\"phones\": ["); for (int i = 0; i < nd; ++i) { char d[17], k[65]; hex(dev[i].id, 8, d); hex(dev[i].key, 32, k); b.f("%s{\"id\": \"%s\", \"key\": \"%s\", \"added\": %.0f, \"seen\": %.0f, \"name\": ", i ? ", " : "", d, k, dev[i].added, dev[i].seen); b.str(dev[i].name); b.add("}"); } b.add("]}"); wchar_t p[MAX_PATH]; write_whole(file(L"phones.json", p), b); b.free_();
    }
    void recall() { wchar_t p[MAX_PATH]; nd = 0; if (char* t = load(file(L"phones.json", p))) { Json{Json::ws(t)}.get("phones").each([&](Json j) { char d[17], k[65]; if (nd == MOST || !text_of(j.get("id"), d, 17) || !text_of(j.get("key"), k, 65)) return; Dev x = {}; if (!unhex(d, x.id, 8) || !unhex(k, x.key, 32)) return; text_of(j.get("name"), x.name, 40); x.added = j.get("added").num(0); x.seen = j.get("seen").num(0); fresh(x); dev[nd++] = x; }); free(t); } }
    void tell() {                               // for the window's page
        static const char* w[] = {"off", "on", "public", "nonet", "busy", "start"}; in_addr a; a.s_addr = ip; char u[240]; utf8(netName, u, sizeof u); Buf b; b.f("{\"state\": \"%s\", \"step\": \"%s\", \"ip\": \"%s\", \"port\": %d, \"until\": %.0f, \"reached\": %s, \"net\": ", w[state], state == START ? step : "", ip ? inet_ntoa(a) : "", port, until, reached ? "true" : "false"); b.str(u); b.add(", \"phones\": [");
        for (int i = 0; i < nd; ++i) { char d[17]; hex(dev[i].id, 8, d); b.f("%s{\"id\": \"%s\", \"added\": %.0f, \"seen\": %.0f, \"live\": %s, \"name\": ", i ? ", " : "", d, dev[i].added, dev[i].seen, dev[i].live ? "true" : "false"); b.str(dev[i].name); b.add("}"); } b.add("]}"); wchar_t p[MAX_PATH]; write_whole(file(L"phone_state.json", p), b); b.free_();
    }
    bool forget(const BYTE* d) { for (int i = 0; i < nd; ++i) if (!memcmp(dev[i].id, d, 8)) { memmove(dev + i, dev + i + 1, sizeof(Dev) * (nd - i - 1)); --nd; for (auto& c : con) if (c.s && c.hold && !memcmp(c.hid, d, 8)) drop(c); return true; } return false; }
    void at(const char* s) { step = s; if (state == START) tell(); }      // while it starts: what it is busy with. If that never ends, the window knows where (phonelink.py)
    void orders() {                             // what the window asks for: {"pair": hex, "until": s} or {"revoke": id}; read once and gone
        wchar_t p[MAX_PATH]; char* t = load(file(L"phone_ask.json", p)); if (!t) return; DeleteFileW(p); Json j{Json::ws(t)}; char k[65];
        if (text_of(j.get("pair"), k, 65) && unhex(k, pair, 32)) { until = fmin(j.get("until").num(0), epoch() + 300); reached = false; }
        if (text_of(j.get("revoke"), k, 17)) { BYTE d[8]; if (unhex(k, d, 8) && forget(d)) keep(); }
        SecureZeroMemory(t, strlen(t)); free(t);
    }

    // ---- open and closed
    void drop(Conn& c) { if (c.s) closesocket(c.s); c.out.free_(); if (c.tail) UnmapViewOfFile(c.tail); if (c.map) CloseHandle(c.map); c.tail = 0; c.map = 0; c.tailN = 0; c.hold = 0; c.s = 0; c.n = 0; c.sent = 0; c.known = c.close = false; }
    void shut() { for (auto& c : con) if (c.s) drop(c); if (ear != INVALID_SOCKET) closesocket(ear); ear = INVALID_SOCKET; port = 0; for (int i = 0; i < nd; ++i) dev[i].live = false; asked = -1e9; }
    void settle() {                             // the settings, the network or the window's wishes changed
        ULONG was = ip; State s = want ? network() : OFF; if (s != ON || was != ip) shut();
        if (s == ON && ear == INVALID_SOCKET) {
            firewall(true); ear = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP); BOOL yes = TRUE; setsockopt(ear, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, (char*)&yes, sizeof yes); sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_addr.s_addr = ip; bool ok = false;
            for (int i = 0; i < 10 && !ok; ++i) { a.sin_port = htons(u_short(PORT + (tests ? 100 : 0) + i)); ok = !bind(ear, (sockaddr*)&a, sizeof a); } if (ok) port = ntohs(a.sin_port);
            if (!ok || listen(ear, 8) || WSAEventSelect(ear, net, FD_ACCEPT)) { closesocket(ear); ear = INVALID_SOCKET; port = 0; s = BUSY; }
        }
        if (s != ON) until = 0; if (!want) firewall(false); state = s; tell();
    }

    // ---- one request
    void send_(Conn& c) {
        for (;;) {
            bool tail = c.sent >= c.out.n; const char* p = tail ? c.tail + (c.sent - c.out.n) : c.out.p + c.sent; size_t left = tail ? c.tailN - (c.sent - c.out.n) : c.out.n - c.sent; if (!left) break;
            int k = ::send(c.s, p, int(left < 65536 ? left : 65536), 0); if (k <= 0) { if (WSAGetLastError() != WSAEWOULDBLOCK) { c.close = true; c.sent = c.out.n + c.tailN; } return; } c.sent += k; c.at = secs();
        }
        c.out.n = c.sent = 0; c.tailN = 0;
    }
    void answer(Conn& c, const char* code, const char* type, const void* body, size_t n) {
        c.out.f("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %llu\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\nReferrer-Policy: no-referrer\r\n", code, type, (unsigned long long)n);
        c.out.add("Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'\r\n\r\n"); c.out.add((const char*)body, n);
    }
    // sealed: nonce + box. The first letter of what is inside says who wrote it: '>' a phone, '<' the PC (an answer can never be sent back as a question)
    static bool open_(const BYTE* p, int n, const BYTE* key, Buf& o) {
        if (n < 24 + 17) return false; int m = n - 24 + 16; BYTE *c = (BYTE*)calloc(1, m), *t = (BYTE*)calloc(1, m); memcpy(c + 16, p + 24, n - 24); bool ok = !crypto_secretbox_open(t, c, m, p, key) && t[32] == '>'; if (ok) { o.n = 0; o.add((char*)t + 33, m - 33); } free(c); free(t); return ok;
    }
    void sealed(Conn& c, const Buf& b, const BYTE* key) {
        size_t m = 33 + b.n; BYTE *t = (BYTE*)calloc(1, m), *o = (BYTE*)calloc(1, m + 8); t[32] = '<'; memcpy(t + 33, b.p, b.n); BYTE nonce[24]; randombytes(nonce, 24); crypto_secretbox(o, t, m, nonce, key); memmove(o + 24, o + 16, m - 16); memcpy(o, nonce, 24); answer(c, "200 OK", "application/octet-stream", o, m + 8); free(t); free(o);
    }
    bool start(const wchar_t* what) {           // the app's own code does it (lmonitor/jobs.py), without a window, in a second or two; never beside a game
        if (job || playing) return false; const wchar_t* at = wcsstr(command, L"--window"); if (!at) return false; wchar_t c[2 * MAX_PATH + 32]; _snwprintf(c, 2 * MAX_PATH + 31, L"%.*ls--job %ls%ls", int(at - command), command, what, at + 8);
        STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi; if (!CreateProcessW(0, c, 0, 0, FALSE, CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS, 0, 0, &si, &pi)) return false; CloseHandle(pi.hThread); job = pi.hProcess; jobAt = secs(); return true;
    }
    // a desktop's map draws the fans that turn: their names go to the job with the readings, and the map is made again when more of them were found since
    bool more_fans(const wchar_t* map) {
        int n = 0, seen = 99; EnterCriticalSection(&cs); if (now.n) { Json{Json::ws(now.p)}.get("fans").each([&](Json) { ++n; }); wchar_t p[MAX_PATH]; if (secs() - told > 5) { told = secs(); write_whole(file(L"phone_now.json", p), now); } } LeaveCriticalSection(&cs);
        if (char* s = load(map)) { seen = int(Json{Json::ws(s)}.get("seen").num(99)); free(s); } return n > seen;
    }
    double told = -1e9;
    void sheet(const wchar_t* name, const wchar_t* from, const wchar_t* what, Buf& b) {      // a file such a job writes; made again when `from` is newer
        wchar_t p[MAX_PATH], q[MAX_PATH]; file(name, p); file(from, q); double is = changed_at(p); static double tried[2] = {}; bool map = wcsstr(what, L"map") != 0; int i = map ? 0 : 1; double& t = tried[i]; bool old = is < changed_at(q) || (map && more_fans(p)), bad = secs() - failed[i] < 300; if (old && !bad && secs() - t > 20 && start(what)) t = secs(), kind = i;
        if (old && !bad && job) { b.add(", \"wait\": true"); return; } if (is <= 0 && (bad || playing)) { b.add(bad ? ", \"failed\": true" : ", \"later\": true"); return; } if (char* s = load(p)) { b.add(", \"file\": "); b.add(s); free(s); } else b.add(", \"none\": true");
    }
    void news(Conn& c) {                        // the answer to "watch", if it is time for one
        EnterCriticalSection(&cs); bool some = false; for (long long i = guard.told > c.seen + 16 ? guard.told - 16 : c.seen; i < guard.told; ++i) some = some || (guard.ev[i % 16].kind & c.want); bool idle = !Guard::worth(guard.live, c.want);
        if (!some && !(idle && guard.last >= 0 && secs() - armedTo > -72) && secs() < c.hold) { LeaveCriticalSection(&cs); return; }
        Buf b; b.f("{\"n\": %.0f, \"s\": \"%s\", \"e\": %lld, \"live\": %d, \"on\": %s, \"ev\": [", c.hn, c.hsid, guard.told, guard.live, idle ? "false" : "true"); bool one = true;
        for (long long i = guard.told > c.seen + 16 ? guard.told - 16 : c.seen; i < guard.told; ++i) { const Guard::Event& v = guard.ev[i % 16]; if (!(v.kind & c.want)) continue; b.f("%s{\"k\": \"%s\", \"a\": ", one ? "" : ", ", Guard::name(v.kind)); one = false; b.num(v.a, 4); b.add(", \"b\": "); b.num(v.b, 4); b.add("}"); }
        b.add("]}"); LeaveCriticalSection(&cs); c.hold = 0; sealed(c, b, c.hkey); SecureZeroMemory(c.hkey, 32); b.free_(); send_(c);
    }
    // the app for Android beside this program: its size and what it must add up to (told under seal, so that nobody on the way can put in another), or the file itself for c
    bool apk(Conn* c, size_t* size, char* sum) {
        wchar_t p[MAX_PATH]; GetModuleFileNameW(0, p, MAX_PATH); wcscpy(wcsrchr(p, L'\\') + 1, L"Lmonitor.apk"); if (tests) file(L"Lmonitor.apk", p);
        HANDLE f = CreateFileW(p, GENERIC_READ, 7, 0, OPEN_EXISTING, 0, 0); if (f == INVALID_HANDLE_VALUE) return false; LARGE_INTEGER z = {}; GetFileSizeEx(f, &z); HANDLE m = z.QuadPart > 0 && z.QuadPart < 1 << 28 ? CreateFileMappingW(f, 0, PAGE_READONLY, 0, 0, 0) : 0; FILETIME w = {}; GetFileTime(f, 0, 0, &w); CloseHandle(f); const char* v = m ? (const char*)MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0) : 0; if (!v) { if (m) CloseHandle(m); return false; }
        *size = size_t(z.QuadPart); if (c) { c->map = m; c->tail = v; c->tailN = *size; return true; }
        static FILETIME of = {}; static char is[65] = ""; if (CompareFileTime(&of, &w) || !*is) {      // (worked out once)
            BYTE h[32]; BCRYPT_ALG_HANDLE a = 0; BCRYPT_HASH_HANDLE d = 0; bool ok = !BCryptOpenAlgorithmProvider(&a, BCRYPT_SHA256_ALGORITHM, 0, 0) && !BCryptCreateHash(a, &d, 0, 0, 0, 0, 0) && !BCryptHashData(d, (BYTE*)v, ULONG(*size), 0) && !BCryptFinishHash(d, h, 32, 0); if (d) BCryptDestroyHash(d); if (a) BCryptCloseAlgorithmProvider(a, 0); if (ok) { hex(h, 32, is); of = w; } else *is = 0;
        }
        strcpy(sum, is); UnmapViewOfFile(v); CloseHandle(m); return *is != 0;
    }
    void talk(Conn& c, const BYTE* p, int n) {
        Buf in, b; double e = epoch();
        if (n > 9 && *p == 'P') {               // a phone with the QR code's secret
            if (e >= until || !open_(p + 1, n - 1, pair, in)) { in.free_(); answer(c, "403 Forbidden", "text/plain", e >= until ? "old" : "no", e >= until ? 3 : 2); return; }
            Json j{Json::ws(in.p)}; char r[40], w[40]; text_of(j.get("r"), r, 40); text_of(j.get("name"), w, 40);
            j.get("was").each([&](Json i) { char h[17]; BYTE d[8]; if (text_of(i, h, 17) && unhex(h, d, 8)) forget(d); });      // the same phone scans again: its old entry goes, it is not a second phone
            if (nd == MOST) { b.f("{\"r\": \"%s\", \"full\": true}", r); sealed(c, b, pair); }
            else { until = 0; Dev x = {}; randombytes(x.id, 8); randombytes(x.key, 32); strcpy(x.name, *w ? w : "Phone"); x.added = x.seen = e; fresh(x); char d[17], k[65]; hex(x.id, 8, d); hex(x.key, 32, k); b.f("{\"r\": \"%s\", \"id\": \"%s\", \"key\": \"%s\"}", r, d, k); sealed(c, b, pair); SecureZeroMemory(pair, 32); dev[nd++] = x; keep(); tell(); }      // used: gone
            SecureZeroMemory(b.p, b.n); b.free_(); in.free_(); return;
        }
        Dev* d = 0; if (n > 9 && *p == 'D') for (int i = 0; i < nd; ++i) if (!memcmp(dev[i].id, p + 1, 8)) d = dev + i;
        if (!d || !open_(p + 9, n - 9, d->key, in)) { in.free_(); answer(c, "403 Forbidden", "text/plain", "no", 2); return; }
        Json j{Json::ws(in.p)}; Json w = j.get("c"); char sid[33] = "", r[40]; c.known = true;
        if (w.is("hello")) {                    // a new run of the page: a number for this run, so that nothing older can be played again
            int i = d->turn = !d->turn; randombytes(d->sid[i], 16); d->last[i] = 0; hex(d->sid[i], 16, sid); text_of(j.get("r"), r, 40); b.f("{\"r\": \"%s\", \"s\": \"%s\"}", r, sid);
        } else {
            BYTE s[16]; int i = -1; if (text_of(j.get("s"), sid, 33) && unhex(sid, s, 16)) for (int k = 0; k < 2; ++k) if (!memcmp(s, d->sid[k], 16)) i = k; double k = j.get("n").num(0);
            if (i < 0 || !(k > d->last[i])) { in.free_(); b.add("{\"again\": true}"); sealed(c, b, d->key); b.free_(); return; } d->last[i] = k; b.f("{\"n\": %.0f, \"s\": \"%.8s\"", k, sid);
            bool quiet = w.is("watch") || w.is("app"), idle = !quiet && !active(); if (!quiet) asked = secs(); if (!d->live) { d->live = true; d->seen = e; tell(); } d->seen = e; if (idle) SetEvent(wake);
            if (w.is("now")) { EnterCriticalSection(&cs); b.f(", \"age\": %.3f, \"now\": ", now.n ? fmin(9, secs() - madeAt) : 0.0); if (now.n) b.add(now.p, now.n); else b.add("null"); if (j.get("h").s) { b.f(", \"hn\": %lld, \"hist\": ", past.last()); past.write(b, (long long)j.get("h").num(0)); } LeaveCriticalSection(&cs); }
            else if (w.is("watch")) {           // answered when there is news for this phone, when nothing is left to wait for, or after 50 seconds
                memcpy(c.hid, d->id, 8); memcpy(c.hkey, d->key, 32); strcpy(c.hsid, sid); c.hsid[8] = 0; c.hn = k; c.want = int(j.get("m").num(0)); double from = j.get("e").num(-1); if (!active() && !watched()) SetEvent(wake); armedTo = secs() + 75;
                EnterCriticalSection(&cs); c.seen = from < 0 || from > guard.told ? guard.told : (long long)from; LeaveCriticalSection(&cs); c.hold = from < 0 || j.get("q").num(0) ? secs() : secs() + (tests ? 6 : 50); in.free_(); b.free_(); news(c); return;
            }
            else if (w.is("app")) { char h[65]; size_t z = 0; if (apk(0, &z, h)) b.f(", \"app\": {\"ver\": \"%s\", \"size\": %llu, \"sha\": \"%s\"}", CORE_VERSION, (unsigned long long)z, h); else b.add(", \"app\": null"); }
            else if (w.is("map")) sheet(L"phone_map.json", L"hardware_layout.json", L"phone-map", b); else if (w.is("last")) sheet(L"phone_last.json", L"sessions.db", L"phone-last", b);
            else if (w.is("top")) { char p[8]; text_of(j.get("p"), p, 8); if (!apps) b.add(", \"off\": true"); else if (hush) b.add(", \"hush\": true"); else top.write(b, p); }
            else if (!control) b.add(", \"no\": true");
            else {
                int q = w.is("mark") ? MARK : w.is("pause") ? PAUSE : w.is("resume") ? RESUME : w.is("stop") ? STOP : 0; bool ok = q != 0; if (q) { InterlockedOr(&todo, q); SetEvent(wake); }
                if (w.is("overlay")) { ok = true; steer(0, j.get("on").yes(false)); } if (w.is("look")) for (int k = 0; k < 4; ++k) if (j.get("key").is(look_key(k))) { ok = true; steer(1, k); }
                b.add(ok ? ", \"ok\": true" : ", \"ok\": false");
            }
            b.add("}");
        }
        sealed(c, b, d->key); b.free_(); in.free_();
    }
    void page(Conn& c, const char* path, int n) {
        static const struct { const char *path, *type; int id; } all[] = {{"/", "text/html; charset=utf-8", 50}, {"/app.css", "text/css; charset=utf-8", 51}, {"/app.js", "text/javascript; charset=utf-8", 52}, {"/nacl.js", "text/javascript; charset=utf-8", 53}, {"/icon.png", "image/png", 54}, {"/words.js", "text/javascript; charset=utf-8", 55}, {"/map.js", "text/javascript; charset=utf-8", 56},
            {"/manifest.json", "application/manifest+json", 57}, {"/icon-180.png", "image/png", 58}, {"/icon-192.png", "image/png", 59}, {"/icon-512.png", "image/png", 60}, {"/mask-192.png", "image/png", 61}, {"/mask-512.png", "image/png", 62}, {"/more.js", "text/javascript; charset=utf-8", 64}, {"/chart.js", "text/javascript; charset=utf-8", 63}};
        for (auto& a : all) if (int(strlen(a.path)) == n && !strncmp(a.path, path, n)) { HRSRC r = FindResourceW(0, MAKEINTRESOURCEW(a.id), (LPCWSTR)RT_RCDATA); if (r) { answer(c, "200 OK", a.type, LockResource(LoadResource(0, r)), SizeofResource(0, r)); return; } }
        if (n == 4 && !strncmp(path, "/app", 4)) { page(c, "/", 1); return; }      // the small QR code: the same page, which then offers the app
        if (n == 9 && !strncmp(path, "/app.json", 9)) { size_t z = 0; char h[65], b[48]; int k = snprintf(b, 48, "{\"size\": %llu}", apk(0, &z, h) ? (unsigned long long)z : 0ull); answer(c, "200 OK", "application/json", b, k); return; }
        if (n == 13 && !strncmp(path, "/lmonitor.apk", 13)) { size_t z = 0; if (apk(&c, &z, 0)) { c.out.f("HTTP/1.1 200 OK\r\nContent-Type: application/vnd.android.package-archive\r\nContent-Length: %llu\r\nContent-Disposition: attachment; filename=\"Lmonitor.apk\"\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n", (unsigned long long)z); c.close = true; return; } }
        answer(c, "404 Not Found", "text/plain", "", 0);
    }
    void read(Conn& c) {
        for (;;) {
            if (c.hold) { char x; if (!recv(c.s, &x, 1, MSG_PEEK)) c.close = true; return; } if (c.out.n || c.tailN || c.close) return;     // one after the other
            c.in[c.n] = 0; char* e = c.n ? strstr(c.in, "\r\n\r\n") : 0;
            if (e) {
                int head = int(e - c.in) + 4, len = 0; char want_[48], *h = 0; in_addr a; a.s_addr = ip; snprintf(want_, sizeof want_, "%s:%d", inet_ntoa(a), port); bool ok = false, get = !strncmp(c.in, "GET ", 4), post = !strncmp(c.in, "POST /api ", 10);
                for (char* q = strstr(c.in, "\r\n"); q && q < e; q = strstr(q + 2, "\r\n")) { if (!_strnicmp(q + 2, "Host:", 5)) { h = q + 7; while (*h == ' ') ++h; ok = !strncmp(h, want_, strlen(want_)) && h[strlen(want_)] == '\r'; if (tests && (!strncmp(h, "10.0.2.2:", 9) || !strncmp(h, "192.168.43.50:", 14))) ok = true; } if (!_strnicmp(q + 2, "Content-Length:", 15)) len = atoi(q + 17); }
                if (len < 0 || len > 8192 || (!get && !post)) { c.close = true; answer(c, "400 Bad Request", "text/plain", "", 0); send_(c); return; }
                if (c.n < head + len) { if (head + len >= int(sizeof c.in)) { c.close = true; return; } } else {
                    if (!ok) answer(c, "421 Misdirected Request", "text/plain", "", 0);      // the name in the address is not ours: another page led the browser here
                    else if (get) { char* s = c.in + 4; int k = int(strcspn(s, " ?\r")); page(c, s, k); } else talk(c, (BYTE*)e + 4, len);
                    c.n -= head + len; memmove(c.in, c.in + head + len, c.n); send_(c); continue;
                }
            }
            if (c.n >= int(sizeof c.in) - 1) { c.close = true; return; } int k = recv(c.s, c.in + c.n, int(sizeof c.in) - 1 - c.n, 0); if (k <= 0) { if (k == 0 || WSAGetLastError() != WSAEWOULDBLOCK) c.close = true; return; } c.n += k; c.at = secs();
        }
    }
    void welcome() {
        for (;;) {
            sockaddr_in a; int z = sizeof a; SOCKET s = accept(ear, (sockaddr*)&a, &z); if (s == INVALID_SOCKET) return; if ((a.sin_addr.s_addr & mask) != (ip & mask)) { closesocket(s); continue; }
            Conn* f = 0; for (auto& c : con) if (!c.s) { f = &c; break; } if (!f) { for (auto& c : con) if (!c.known && (!f || c.at < f->at)) f = &c; if (!f) { closesocket(s); continue; } drop(*f); }      // full: a stranger that says nothing goes first
            f->s = s; f->at = secs(); BOOL y = TRUE; setsockopt(s, IPPROTO_TCP, TCP_NODELAY, (char*)&y, sizeof y); WSAEventSelect(s, net, FD_READ | FD_WRITE | FD_CLOSE); if (!reached) { reached = true; tell(); }
        }
    }
    void listen_net() { static HANDLE h; h = 0; over.hEvent = addr; NotifyAddrChange(&h, &over); if (key) RegNotifyChangeKeyValue(key, TRUE, REG_NOTIFY_CHANGE_LAST_SET | REG_NOTIFY_CHANGE_NAME, reg, TRUE); }
    void run() {
        CoInitializeEx(0, COINIT_MULTITHREADED); WSADATA w; WSAStartup(0x202, &w); addr = CreateEventW(0, FALSE, FALSE, 0); reg = CreateEventW(0, FALSE, FALSE, 0); if (!tests) RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\NetworkList\\Profiles", 0, KEY_NOTIFY | KEY_WOW64_64KEY, &key);
        recall(); state = START; tell(); orders(); settle(); listen_net(); double look[3] = {}; int nl = 0;
        while (!stop) {
            HANDLE h[] = {poke, net, addr, reg, job}; bool busy = false; for (auto& c : con) busy = busy || c.s; for (int i = 0; i < nd; ++i) busy = busy || dev[i].live; double t = secs(); DWORD ms = busy || job ? 1000 : INFINITE; if (nl) { double d = look[nl - 1] - t; DWORD k = d > 0 ? DWORD(d * 1000) + 1 : 1; if (k < ms) ms = k; } if (until > 0) { double d = until - epoch(); DWORD k = d > 0 ? DWORD(d * 1000) + 1 : 1; if (k < ms) ms = k; }
            DWORD r = WaitForMultipleObjects(job ? 5 : 4, h, FALSE, ms); if (stop) break; t = secs();
            if (r == 0) { orders(); settle(); if (!want) break; }
            if (r == 1) { ResetEvent(net); if (ear != INVALID_SOCKET) welcome(); for (auto& c : con) if (c.s) { send_(c); read(c); if (c.close && c.sent >= c.out.n + c.tailN) drop(c); } }
            if (r == 2 || r == 3) { if (r == 2) CancelIPChangeNotify(&over); listen_net(); settle(); look[0] = t + 12; look[1] = t + 4; look[2] = t + 1; nl = 3; }      // Windows needs a moment to call a new network by its name
            if (job && t - jobAt > (tests ? 12 : 45)) TerminateProcess(job, 9);      // one that hangs must not keep the phone (and the next job) waiting for ever
            if (r == 4) { DWORD e = 0; GetExitCodeProcess(job, &e); failed[kind] = e ? t : -1e9; CloseHandle(job); job = 0; }
            if (nl && t >= look[nl - 1]) { --nl; settle(); }
            if (until > 0 && epoch() >= until) { until = 0; SecureZeroMemory(pair, 32); tell(); }
            for (auto& c : con) if (c.s && c.hold) { c.at = t; for (int i = 0; i < nd; ++i) if (!memcmp(dev[i].id, c.hid, 8)) dev[i].seen = epoch(); if (c.close) drop(c); else news(c); } else if (c.s && t - c.at > (c.known ? 30 : 10)) drop(c);
            bool gone = false; for (int i = 0; i < nd; ++i) if (dev[i].live && epoch() - dev[i].seen > 6) { dev[i].live = false; gone = true; } if (gone) { keep(); tell(); }
        }
        shut(); if (want) { state = OFF; tell(); } if (key) RegCloseKey(key); key = 0; CancelIPChangeNotify(&over); CloseHandle(addr); CloseHandle(reg); if (job) CloseHandle(job); job = 0; WSACleanup(); CoUninitialize();
    }
    static DWORD WINAPI main_(void* a) { ((Phone*)a)->run(); return 0; }
    // from the thread of the messages: the settings as they are now. Nothing exists of it until it is switched on.
    void init(const wchar_t* d, const wchar_t* cmd, bool t, HANDLE wake_, void (*s)(int, int)) { InitializeCriticalSection(&cs); top.init(); wcscpy(dir, d); command = cmd; tests = t; wake = wake_; steer = s; poke = CreateEventW(0, FALSE, FALSE, 0); net = CreateEventW(0, TRUE, FALSE, 0); }
    void set(bool on, bool ctl, bool names) {
        control = ctl; apps = names; if (thread && WaitForSingleObject(thread, 0) == WAIT_OBJECT_0) { CloseHandle(thread); thread = 0; } if (on == want && (on == (thread != 0))) return; want = on;
        if (on) { if (thread) { SetEvent(poke); return; } stop = false; ResetEvent(poke); thread = CreateThread(0, 1 << 20, main_, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); } else if (thread) SetEvent(poke);
    }
    void end() { if (thread) { stop = true; SetEvent(poke); WaitForSingleObject(thread, 3000); } }
    int live() const { int n = 0; for (int i = 0; i < nd; ++i) n += dev[i].live; return n; }
};
