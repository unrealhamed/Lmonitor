// A small program with a window of its own is watched for a few seconds; the saved session has to say what it used. Run it through tools/desk.py (a hidden desktop).
#include "watch.h"
static int child() {
    WNDCLASSW c = {}; c.lpfnWndProc = DefWindowProcW; c.lpszClassName = L"LmWatched"; c.hInstance = GetModuleHandleW(0); RegisterClassW(&c); CreateWindowExW(0, L"LmWatched", L"Watched", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 0, 0, 300, 200, 0, 0, 0, 0);
    std::vector<char> m(200 << 20, 1); double end = steady() + 60; while (steady() < end) { MSG g; while (PeekMessageW(&g, 0, 0, 0, PM_REMOVE)) DispatchMessageW(&g); double t = steady(); while (steady() - t < .05) m[rand() % m.size()]++; Sleep(50); } return 0;
}
int main(int argc, char** argv) {
    if (argc > 1 && !strcmp(argv[1], "--child")) return child(); QCoreApplication a(argc, argv); QDir().mkpath(Paths::dir()); QFile::remove(Paths::in("sessions.db")); wchar_t exe[MAX_PATH]; GetModuleFileNameW(0, exe, MAX_PATH); std::wstring cmd = L"\"" + std::wstring(exe) + L"\" --child"; STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi; int bad = 0; auto ok = [&](const char* w, bool v) { printf("%s: %s\n", w, v ? "ok" : "BAD"); fflush(stdout); bad += !v; };
    CreateProcessW(exe, cmd.data(), 0, 0, FALSE, 0, 0, 0, &si, &pi); Sleep(1500); static Engine e; static History h; e.open(); static ProgramWatch w(e, h);
    w.look(); V v = w.view(); bool found = false; for (auto& x : v["programs"].items()) found = found || x["pid"].whole() == (qint64)pi.dwProcessId; ok("in the list", found); ok("no other one twice", !w.start(1)); ok("begins", w.start(pi.dwProcessId) && w.view()["on"]);
    HANDLE m = OpenMutexW(SYNCHRONIZE, FALSE, W(QString("Local\\LmonitorWatch%1").arg(pi.dwProcessId))); ok("the core is told", m); if (m) CloseHandle(m); for (int i = 0; i < 8; ++i) { e.sample(); w.step(); Sleep(2000); } w.stop(); w.step(); v = w.view(); int sid = (int)v["done"].num(); ok("ended and saved", !v["on"] && sid > 0);
    auto l = h.every(); ok("one session, not among the games", l.size() == 1 && h.list().empty()); if (!l.empty()) { V s = l[0].sum; printf("%s\n", s["prog"].json().constData()); V c = s["prog"]["cpu"], r = s["prog"]["ram"]; double one = 100.0 / Pc::threads(); ok("about half a processor thread", c[0].num() > .2 * one && c[0].num() < 1.3 * one); ok("about 200 MB", r[1].num() > .19 && r[1].num() < .3); ok("no FPS", s["avg_fps"].none()); ok("its report", bool(ProgramReport::build(s["prog"])["level"])); V k = h.samples(l[0].id); ok("the readings are kept", k["p_use"].size() >= 7 && !k["c_use"][3].none()); }
    for (auto& x : l) if (x.sum["apps"].has("test_watch.exe")) ok("it is not among the other programs", false);
    w.look(); w.start(pi.dwProcessId); w.step(); TerminateProcess(pi.hProcess, 0); Sleep(300); w.step(); ok("too short: not saved", w.view()["done"].num() == 0 && h.every().size() == 1); e.close(); printf("%d bad\n", bad); return bad;
}
