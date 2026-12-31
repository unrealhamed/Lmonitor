// LmonitorStart.exe (Program Files\Lmonitor): what the tasks "Lmonitor open" and "Lmonitor" start. It looks whether Lmonitor's folder is
// still as the installer left it (safe.h), starts Lmonitor.exe and is gone. A normal program that calls it gets nothing: it has no rights of its own.
#include "safe.h"

static bool raised() { HANDLE t = 0; TOKEN_ELEVATION e = {}; DWORD n; bool y = OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &t) && GetTokenInformation(t, TokenElevation, &e, sizeof e, &n) && e.TokenIsElevated; if (t) CloseHandle(t); return y; }
static void say(const wchar_t* name) { if (HANDLE h = OpenEventW(EVENT_MODIFY_STATE, FALSE, name)) { SetEvent(h); CloseHandle(h); } }

// The person's own variables can name libraries to load (Qt, .NET, PowerShell, the search path). None of them comes along
static void clean() {
    std::vector<std::wstring> gone; wchar_t* all = GetEnvironmentStringsW(); static const wchar_t* bad[] = {L"QT", L"QML", L"QSG", L"QV4", L"LMONITOR", L"COR_", L"CORECLR", L"COMPLUS", L"DOTNET", L"__COMPAT", L"OPENSSL", L"SSL", L"VK_", L"PSMODULE"};
    for (wchar_t* p = all; p && *p; p += wcslen(p) + 1) if (wchar_t* e = wcschr(p + 1, L'=')) for (auto* b : bad) if (!_wcsnicmp(p, b, wcslen(b))) { gone.emplace_back(p, e - p); break; }
    if (all) FreeEnvironmentStringsW(all); for (auto& g : gone) SetEnvironmentVariableW(g.c_str(), 0); wchar_t s[MAX_PATH], w[MAX_PATH]; GetSystemDirectoryW(s, MAX_PATH); GetWindowsDirectoryW(w, MAX_PATH); std::wstring q = s;
    SetEnvironmentVariableW(L"PATH", (q + L";" + w + L";" + q + L"\\Wbem;" + q + L"\\WindowsPowerShell\\v1.0").c_str()); SetEnvironmentVariableW(L"SystemRoot", w); SetEnvironmentVariableW(L"windir", w);
}

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR line, int) {
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32); std::wstring dir = safe::folder(); if (!raised() || dir.empty()) return say(safe::NO), 5;
    safe::Folder f; if (!f.take(dir)) return say(safe::NO), 6;
    clean(); std::wstring exe = dir + L"\\Lmonitor.exe", cmd = L"\"" + exe + L"\"" + (!wcscmp(line, L"--startup") ? L" --startup" : L""); STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi;
    if (!CreateProcessW(exe.c_str(), cmd.data(), 0, 0, FALSE, NORMAL_PRIORITY_CLASS, 0, dir.c_str(), &si, &pi)) return say(safe::NO), 7;
    say(safe::YES); WaitForSingleObject(pi.hProcess, 4000); CloseHandle(pi.hThread); CloseHandle(pi.hProcess); return 0;      // (held until its files are loaded)
}
