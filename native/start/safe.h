// "Open without asking" (1.47.0): a task of Windows' Task Scheduler starts Lmonitor with administrator rights and no question. So nothing a normal
// program can change may be started that way. Two parts see to it:
//   - the task starts LmonitorStart.exe in Program Files, never the program's own folder: that one may lie anywhere (D:\App\Lmonitor), and
//     whoever may rename D:\App can put another folder in its place;
//   - before the start every file of the program must belong to Windows or the administrators and be writable for nobody else, and the folder
//     is held open meanwhile, so that it cannot be swapped between the look and the start.
#pragma once
#include <winsock2.h>
#include <windows.h>
#include <aclapi.h>
#include <shlobj.h>
#include <string>
#include <vector>

namespace safe {
constexpr const wchar_t *TASK = L"Lmonitor open", *YES = L"Local\\LmonitorStarted", *NO = L"Local\\LmonitorRefused";

inline bool trusted(PSID s) {
    if (!s || !IsValidSid(s)) return false;
    if (IsWellKnownSid(s, WinBuiltinAdministratorsSid) || IsWellKnownSid(s, WinLocalSystemSid)) return true;
    SID_IDENTIFIER_AUTHORITY nt = SECURITY_NT_AUTHORITY; PSID ti = 0; if (!AllocateAndInitializeSid(&nt, 6, 80, 956008885, 3418522649, 1831038044, 1853292631, 2271478464, 0, 0, &ti)) return false;      // Windows' own installer
    bool is = EqualSid(s, ti); FreeSid(ti); return is;
}
// one file or folder: really there (no link), changed by nobody but an administrator, not even by its owner. The handle keeps it from being renamed or replaced
inline HANDLE hold(const std::wstring& p, bool folder) {
    HANDLE h = CreateFileW(p.c_str(), READ_CONTROL | FILE_READ_ATTRIBUTES | (folder ? FILE_LIST_DIRECTORY : FILE_READ_DATA), FILE_SHARE_READ | (folder ? FILE_SHARE_WRITE : 0), 0, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, 0);
    if (h == INVALID_HANDLE_VALUE) return 0;
    PSID owner = 0; PACL acl = 0; PSECURITY_DESCRIPTOR sd = 0; BY_HANDLE_FILE_INFORMATION f; bool ok = GetFileInformationByHandle(h, &f) && !(f.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) && !!(f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) == folder
        && GetSecurityInfo(h, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, &owner, 0, &acl, 0, &sd) == ERROR_SUCCESS && owner && acl; bool mine = ok && trusted(owner);      // mine: an administrator's. What Setup or Lmonitor makes later belongs to the person, and an owner may open any lock - unless the folder has an entry for "whoever owns it"
    const DWORD change = FILE_WRITE_DATA | FILE_APPEND_DATA | FILE_WRITE_EA | FILE_WRITE_ATTRIBUTES | FILE_DELETE_CHILD | DELETE | WRITE_DAC | WRITE_OWNER | GENERIC_WRITE | GENERIC_ALL;
    for (DWORD i = 0; ok && i < acl->AceCount; ++i) {
        ACE_HEADER* a = 0; if (!GetAce(acl, i, (void**)&a)) { ok = false; break; } if (a->AceFlags & INHERIT_ONLY_ACE) continue;
        if (a->AceType == ACCESS_DENIED_ACE_TYPE) continue; if (a->AceType != ACCESS_ALLOWED_ACE_TYPE) { ok = false; break; }      // a kind this does not know: not safe
        auto* w = (ACCESS_ALLOWED_ACE*)a; if (IsWellKnownSid(&w->SidStart, WinCreatorOwnerRightsSid)) mine = true; if ((w->Mask & change) && !trusted(&w->SidStart)) ok = false;
    }
    if (sd) LocalFree(sd); if (!ok || !mine) { CloseHandle(h); return 0; } return h;
}
struct Folder {                                 // the whole program, held as long as this lives
    std::vector<HANDLE> held; ~Folder() { for (HANDLE h : held) CloseHandle(h); } Folder() = default; Folder(const Folder&) = delete;
    bool add(const std::wstring& p, bool dir, int deep = 0) {
        HANDLE h = hold(p, dir); if (!h || held.size() > 4000 || deep > 12) { if (h) CloseHandle(h); return false; } held.push_back(h); if (!dir) return true;
        WIN32_FIND_DATAW f; HANDLE s = FindFirstFileW((p + L"\\*").c_str(), &f); if (s == INVALID_HANDLE_VALUE) return false; bool ok = true;
        do { if (wcscmp(f.cFileName, L".") && wcscmp(f.cFileName, L"..")) ok = add(p + L"\\" + f.cFileName, f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY, deep + 1); } while (ok && FindNextFileW(s, &f)); FindClose(s); return ok;
    }
    bool take(const std::wstring& p) {
        if (!add(p, true)) return false; wchar_t b[1024]; DWORD n = GetFinalPathNameByHandleW(held[0], b, 1024, FILE_NAME_NORMALIZED); return n && n < 1024 && !_wcsicmp(b, (L"\\\\?\\" + p).c_str());      // (no link anywhere on the way)
    }
};

inline std::wstring start() { PWSTR p = 0; std::wstring r; if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_ProgramFilesX64, 0, 0, &p))) r = std::wstring(p) + L"\\Lmonitor\\LmonitorStart.exe"; CoTaskMemFree(p); return r; }
inline std::wstring folder() { wchar_t b[MAX_PATH] = L""; DWORD z = sizeof b; if (RegGetValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\Lmonitor", L"Dir", RRF_RT_REG_SZ, 0, b, &z)) return L""; std::wstring r = b; while (!r.empty() && r.back() == L'\\') r.pop_back(); return r; }      // written by the installer
}
