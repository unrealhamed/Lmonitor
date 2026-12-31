// This PC's parts: drives, graphics cards, fans, the laptop's or the case's shape. lmonitor/hardware/*.py in C++ (the reasons stand there).
#pragma once
#include "sys.h"
#include <setupapi.h>
#include <winioctl.h>
#include <batclass.h>
#include <dxgi1_2.h>
#include <powrprof.h>

struct Handle { HANDLE h; explicit Handle(HANDLE x) : h(x) {} Handle(const Handle&) = delete; ~Handle() { if (ok()) CloseHandle(h); } bool ok() const { return h && h != INVALID_HANDLE_VALUE; } };

// ---------------------------------------------------------------- what a name or an answer means (hw_ident.py)
struct Ident {
    static const char* bus(int n) { static const char* b[] = {"Unknown", "SCSI", "ATAPI", "ATA", "1394", "SSA", "Fibre Channel", "USB", "RAID", "iSCSI", "SAS", "SATA", "SD", "MMC", "Virtual", "File Backed Virtual", "Storage Spaces", "NVMe", "SCM", "UFS"}; return n >= 0 && n < 20 ? b[n] : "Unknown"; }
    static constexpr const char* NVME = R"((\bmzv[lkp]\w*|\bmz[1-9]l\w*|\bpm9[0-9]\w|\bsm9[0-9]\w|\b(pc|wd)\s?sn\d{3}|\bsn[57]\d0\b|\bsdbpn\w+|\bsdapn\w+|\bsddp\w+|\bhfs\d{3}gd\w+|\b(pc|bc|p)\d{3}\b.*(hynix|nvme)|hynix.*\b(pc|bc)\d{3}\b|\bssdpe\w+|\bssdpek\w+|\bintel.*\b(600p|660p|665p|670p|760p|h10|h20)\b|\bkxg\w+|\bkbg\w+|\bthnsn\w+|\bxg[3-8]\b|\bbg[3-6]\b|\bct\d{3,4}p\d\w*|\bmicron\s+(2[1-4]\d0|3400|3500)\b|\bsnv[s\d]\w*|\bsa2000\w*|\bkc[23]000\w*|\bom8\w+|\bsx[68]\d{3}\w*|\bgammix\b|\blegend\s?[789]\d0\b|\bmp[56]\d0\b|\b980\s?pro\b|\b970\s?(evo|pro)\b|\b960\s?(evo|pro)\b|\b950\s?pro\b|\b990\s?(evo|pro)\b))";
    static constexpr const char* M2 = R"(\bm\.2\b|\bmzn(ln|lh|ty|te|lf)\w*|\bmtfddav\w*|\bssdsck\w*|\bsm2280s3\w*|\bct\d+mx\d+ssd4\b|\bwds\d+[gt]\d?b0b\b)";
    static constexpr const char* SATA = R"(\b8[4-7]0\s?(evo|pro|qvo)\b|\bct\d+(mx|bx)\d+ssd\d\b|\bsa400\w*|\bsuv\d{3}\w*|\bssdsc2\w*|\bmtfddak\w*|\bmz7\w+|\bsdssd[ah]\w*|\bwds\d+[gt]\d?b0a\b)";
    static QString drive(const V& busV, const V& mediaV, const QString& name, const QString& pnp, const V& spindle, const QString& form) {
        QString bs = py::toStr(busV), ms = py::toStr(mediaV), b, m; bool num; int n = bs.toInt(&num); b = num && n >= 0 && n < 20 && QString::number(n) == bs ? bus(n) : busV ? bs : QString(); m = ms == "0" ? "Unspecified" : ms == "3" ? "HDD" : ms == "4" ? "SSD" : ms == "5" ? "SCM" : mediaV ? ms : QString(); QString p = pnp.toUpper();
        if (b == "USB" || p.startsWith("USBSTOR\\") || p.contains("\\USBSTOR")) return "usb"; if (b == "Virtual" || b == "File Backed Virtual" || p.contains("VEN_MSFT&PROD_VIRTUAL")) return "virtual";
        if (b == "NVMe" || p.contains("VEN_NVME") || p.startsWith("NVME\\") || (b != "SATA" && b != "ATA" && rxHas(name, "\\bnvme\\b"))) return "nvme"; if (b == "SD" || b == "MMC" || rxHas(name, "\\bemmc\\b|\\bmmc\\b") || p.contains("SD\\DISK")) return "emmc"; if (m == "HDD") return "hdd";
        V sp = spindle.is("") ? V() : py::toInt(spindle); if (!sp.none() && sp.whole() >= 0xFFFFFFFFLL) sp = {}; bool solid = m == "SSD" || m == "SCM" || (!sp.none() && sp.whole() == 0), stick = form == "M.2" || form == "mSATA" || (form.isEmpty() && rxHas(name, M2)); QString sata = stick ? "sata_m2" : "sata_ssd";
        if ((b == "RAID" || b == "SCSI" || b == "Unknown" || b.isEmpty() || b == "SAS" || b == "Storage Spaces") && (rxHas(name, "\\bpcie\\b|\\bm\\.2\\s*pcie") || rxHas(name, NVME))) return "nvme";
        if (solid) return b == "SATA" || b == "ATA" || !form.isEmpty() || stick || rxHas(name, SATA) ? sata : "other"; if (!sp.none() && sp.whole() > 0) return "hdd";
        if ((b == "SATA" || b == "ATA") && rxHas(name, "\\bssd\\b|solid") && !rxHas(name, "\\bsshd\\b|hybrid")) return sata; return "other";
    }
    static constexpr const char* VIRTUAL = R"(basic (display|render)|remote display|virtual|hyper-v|vmware|virtualbox|parsec|citrix|spacedesk|idd ?sample|meta virtual|displaylink|qxl|red hat|virtio|mirage)";
    static constexpr const char* AMD_IN = R"(radeon\s*(\(tm\))?\s*graphics\s*$|radeon\s*(\(tm\))?\s*(rx\s*)?vega\s*\d+\s*graphics|radeon\s*(\(tm\))?\s*r[2-7]\s*graphics|radeon\s*(\(tm\))?\s*hd\s*\d{4}[dg]\b|radeon\s*(\(tm\))?\s*[678]\d0m\b|radeon\s*(\(tm\))?\s*(610|660|680|740|760|780|880|890)m?\s*(graphics)?\s*$|radeon\s*(\(tm\))?\s*hd\s*(8[1-4]\d0|6[2-4]\d0)\b(?!m))";
    static constexpr const char* INTEL_OUT = R"(\barc\s*(\(tm\))?\s*(a|b|pro\s*a)\d{2,3}|iris\s*(\(r\))?\s*xe\s*max|\bdg[12]\b)";
    static QString vendorId(const QString& id) { static const QHash<QString, QString> v{{"10DE", "nvidia"}, {"1002", "amd"}, {"1022", "amd"}, {"8086", "intel"}, {"1414", "microsoft"}, {"5143", "qualcomm"}, {"1A03", "aspeed"}, {"102B", "matrox"}, {"15AD", "vmware"}, {"80EE", "virtualbox"}, {"1AB8", "parallels"}}; return v.value(id); }
    static QString vendor(const QString& name, const QString& pnp = {}, const V& id = {}) {
        if (id) { QString v = vendorId(QString::asprintf("%04X", (int)id.whole())); if (!v.isEmpty()) return v; } auto m = rx("VEN_([0-9A-F]{4})", false).match(pnp.toUpper()); if (m.hasMatch()) { QString v = vendorId(m.captured(1)); if (!v.isEmpty()) return v; } QString n = name.toLower();
        static const char* k[][2] = {{"nvidia", "nvidia"}, {"geforce", "nvidia"}, {"quadro", "nvidia"}, {"tesla", "nvidia"}, {"titan", "nvidia"}, {"radeon", "amd"}, {"firepro", "amd"}, {"amd", "amd"}, {"ati ", "amd"}, {"intel", "intel"}, {"iris", "intel"}, {"uhd graphics", "intel"}, {"hd graphics", "intel"}, {"adreno", "qualcomm"}, {"qualcomm", "qualcomm"}}; for (auto& x : k) if (n.contains(x[0])) return x[1]; return {};
    }
    static QString gpuClass(const QString& name, const QString& ven, const V& mb) {
        QString n = name.trimmed(); if (n.isEmpty() || rxHas(n, VIRTUAL) || ven == "microsoft" || ven == "vmware" || ven == "virtualbox" || ven == "parallels") return "virtual"; QString v = ven.isEmpty() ? vendor(n) : ven;
        if (v == "nvidia") return "discrete"; if (v == "intel") return rxHas(n, INTEL_OUT) ? "discrete" : "integrated"; if (v == "amd") return rxHas(n, AMD_IN) ? "integrated" : "discrete"; if (v == "qualcomm" || v == "aspeed" || v == "matrox") return "integrated"; if (!mb.none()) return mb.num() >= 1024 ? "discrete" : "integrated"; return "unknown";
    }
    static QString cleanGpu(const QString& n) { return rxSub(rxSub(n, "\\((tm|r|c)\\)|\u2122|\u00ae", ""), "\\s+", " ").trimmed(); }
    // [main, others]: the real cards, the discrete one first
    static V pick(const V& ads) {
        V::List real; int i = 0; for (auto& a : ads.items()) { QString n = cleanGpu(a["name"].s()), v = vendor(n, a["pnp"].s(), a["vendor_id"]), c = gpuClass(n, v, a["dedicated_mb"]); int at = i++; if (c == "virtual") continue; V x = a; x.set("name", n).set("vendor", v).set("cls", c).set("order", at); real.push_back(x); }
        if (real.empty()) return V::list({V(), V::list()}); auto rank = [](const V& a) { return a["cls"].is("discrete") ? 0 : a["cls"].is("unknown") ? 1 : 2; }; std::stable_sort(real.begin(), real.end(), [&](const V& a, const V& b) { int x = rank(a), y = rank(b); if (x != y) return x < y; double p = a["dedicated_mb"].num(0), q = b["dedicated_mb"].num(0); return p > q; });
        V main = real[0]; real.erase(real.begin()); return V::list({main, V::list(real)});
    }
    // asus: names or nothing; nvml: the card's fans or nothing; seen: {name: highest speed}
    static V fanCensus(const V& asus, const V& nvml, const V& seen, int acpi) {
        int turned = 0, idle = 0; bool card = false; for (auto& p : seen.pairs()) if (p.second.num(0) > 0) { ++turned; card = card || rxHas(p.first, "gpu"); } else ++idle;
        V o = V::map({{"count", V()}, {"source", V()}, {"sure", false}, {"spinning", turned}, {"idle", idle}, {"acpi", acpi}}); if (asus) { o.set("count", asus.size()).set("source", "asus").set("sure", true); return o; }
        int n = turned; if (nvml && !card) n += (int)nvml.whole(); if (n) { o.set("count", n).set("source", "sensors").set("sure", idle == 0); return o; } if (nvml) o.set("count", nvml).set("source", "gpu").set("sure", false); return o;
    }
    // ---- the firmware's table (SMBIOS)
    static QByteArray smbios() { UINT n = GetSystemFirmwareTable('RSMB', 0, 0, 0); if (n <= 8) return {}; QByteArray b((int)n, 0); return GetSystemFirmwareTable('RSMB', 0, b.data(), n) == n ? b.mid(8) : QByteArray(); }
    struct Struct { int type; QByteArray f; QStringList s; };
    static std::vector<Struct> structs(const QByteArray& r) {
        std::vector<Struct> out; int i = 0, n = r.size(); auto B = [&](int k) { return (unsigned char)r[k]; };
        while (i + 4 <= n) { int t = B(i), ln = B(i + 1); if (ln < 4 || i + ln > n) break; Struct s{t, r.mid(i, ln), {}}; int j = i + ln; while (j + 1 < n && !(!B(j) && !B(j + 1))) { int e = r.indexOf('\0', j); if (e < 0) return out; s.s << QString::fromLatin1(r.mid(j, e - j)).trimmed(); j = e + 1; if (j < n && !B(j)) break; } bool some = j > i + ln && j < n && !B(j); j = std::max(j, i + ln) + (some ? 1 : 2); out.push_back(s); if (t == 127) break; i = j; }
        return out;
    }
    static V psus(const QByteArray& raw) {
        V out = V::list(); static const QStringList none{"to be filled by o.e.m.", "default string", "not specified", "o.e.m.", "oem", "none", ""};
        for (auto& t : structs(raw)) { if (t.type != 39 || t.f.size() < 0x0E) continue; auto s = [&](int off) { int n = off < t.f.size() ? (unsigned char)t.f[off] : 0; QString v = n > 0 && n <= t.s.size() ? t.s[n - 1] : QString(); return none.contains(v.toLower()) ? QString() : v; }; int w = (unsigned char)t.f[0x0C] | (unsigned char)t.f[0x0D] << 8; V watts = w && w != 0x8000 ? V(w) : V();
            V p = V::map({{"maker", s(0x07)}, {"model", s(0x0A)}, {"name", s(0x06)}, {"watts", watts}}); if (p["maker"] || p["model"] || p["name"] || watts) out.push(p); } return out;
    }
    // every fan channel of the board with what is known about it. sensors: [[kind, device, type, name, value]]; memo is kept between calls
    static V channels(const V& sensors, V& memo) {
        memo.at("max"); memo.at("agree"); V &seen = memo.at("max"), &agree = memo.at("agree"); if (!seen.isMap()) seen = V::map(); if (!agree.isMap()) agree = V::map(); V::List out;
        for (auto& r : sensors.items()) { if (!r[2].is("Fan") || r[0].s().startsWith("Gpu") || r[0].is("Psu")) continue; QString key = r[0].s() + "/" + r[1].s() + "/" + r[3].s(); const V& v = r[4]; if (!v.none() && v.num() > 0) seen.set(key, seen[key].num(0) > v.num() ? seen[key] : v); bool had = seen[key].num(0) > 0;
            out.push_back(V::map({{"key", key}, {"hw", r[1]}, {"name", r[3]}, {"rpm", v.none() ? V() : V((qint64)py::round(v.num()))}, {"state", v.none() ? "unreadable" : v.num() > 0 ? "spinning" : had ? "stopped" : "idle"}, {"confirmed", had}, {"dup_of", V()}})); }
        for (size_t i = 0; i < out.size(); ++i) for (size_t j = i + 1; j < out.size(); ++j) { V &a = out[i], &b = out[j]; if (a["hw"] == b["hw"]) continue; QString k = a["key"].s() + "|" + b["key"].s(); double x = a["rpm"].num(0), y = b["rpm"].num(0); if (x > 300 && y > 300) agree.set(k, std::fabs(x - y) <= std::max(15.0, .01 * std::max(x, y)) ? agree[k].whole() + 1 : 0); if (agree[k].whole() >= 5 && b["dup_of"].none()) b.set("dup_of", a["key"]); }
        return V::list(out);
    }
};

// ---------------------------------------------------------------- asking Windows' drivers (disks_native.py, battery_native.py)
struct Ask {
    static QByteArray io(HANDLE h, DWORD code, const QByteArray& in, int size = 1024) { QByteArray o(size, 0); DWORD n = 0; if (!DeviceIoControl(h, code, in.isEmpty() ? 0 : (void*)in.constData(), (DWORD)in.size(), o.data(), (DWORD)size, &n, 0)) return {}; o.resize((int)n); return o; }
    template <class T> static T at(const QByteArray& b, int off) { T t; memcpy(&t, b.constData() + off, sizeof t); return t; }
    static QString text(const QByteArray& r, unsigned off) { if (!off || off >= (unsigned)r.size()) return {}; int e = r.indexOf('\0', off); return QString::fromLatin1(r.mid(off, (e >= 0 ? e : r.size()) - (int)off)).trimmed(); }
    static V device(const QByteArray& r) {      // [bus, name, removable]
        if (r.size() < 32) return {}; QString ven = text(r, at<unsigned>(r, 12)), p = text(r, at<unsigned>(r, 16)); QString name = ven.isEmpty() || ven.toUpper() == "ATA" || ven.toUpper() == "NVME" || p.toLower().startsWith(ven.toLower()) ? p : ven + " " + p; unsigned b = at<unsigned>(r, 28); return V::list({b < 20 ? Ident::bus((int)b) : "Unknown", name.trimmed(), r[10] != 0});
    }
    static V identify(const QByteArray& r) {    // [form, rpm]
        if (r.size() < 48) return V::list({"", V()}); unsigned off = at<unsigned>(r, 24), len = at<unsigned>(r, 28); QByteArray p = r.mid(8 + off, len); if (len < 512 || p.size() < 512 || p.count('\0') == p.size()) return V::list({"", V()}); int f = at<quint16>(p, 336) & 15, rate = at<quint16>(p, 434);
        return V::list({f == 2 ? "3.5" : f == 3 ? "2.5" : f == 4 ? "1.8" : f == 6 ? "mSATA" : f == 7 ? "M.2" : "", rate == 1 ? V(0) : rate >= 0x401 && rate <= 0xFFFE ? V(rate) : V()});
    }
    static QByteArray query(unsigned prop) { QByteArray q(12, 0); memcpy(q.data(), &prop, 4); return q; }
    // [disks, {letter: disk id}]
    static V disks() {
        V out = V::list(), letters = V::map(); for (int n = 0; n < 32; ++n) { Handle h(CreateFileW(W(QString("\\\\.\\PhysicalDrive%1").arg(n)), 0, 3, 0, OPEN_EXISTING, 0, 0)); if (!h.ok()) continue; V dev = device(io(h.h, 0x002D1400, query(0))); if (dev.none()) continue; QByteArray seek = io(h.h, 0x002D1400, query(7), 64); V id = V::list({"", V()});
            if (dev[0].in({"SATA", "ATA", "RAID"})) { unsigned w[12] = {50, 0, 2, 1, 0, 0, 40, 512, 0, 0, 0, 0}; id = identify(io(h.h, 0x002D1400, QByteArray((const char*)w, 48) + QByteArray(512, 0))); } QByteArray g = io(h.h, 0x000700A0, {}, 256); qint64 size = g.size() >= 32 ? at<qint64>(g, 24) : 0;
            out.push(V::map({{"id", QString::number(n)}, {"name", dev[1]}, {"bus", dev[0]}, {"media", seek.size() < 9 ? "" : seek[8] ? "HDD" : "SSD"}, {"size", size ? V(size) : V()}, {"spindle", id[1]}, {"form", id[0]}, {"pnp", ""}, {"health", ""}, {"state", ""}})); }
        DWORD m = GetLogicalDrives(); for (int i = 0; i < 26; ++i) if (m & 1u << i) { QString L(QChar('A' + i)); if (GetDriveTypeW(W(L + ":\\")) != DRIVE_FIXED) continue; Handle h(CreateFileW(W("\\\\.\\" + L + ":"), 0, 3, 0, OPEN_EXISTING, 0, 0)); if (!h.ok()) continue; QByteArray r = io(h.h, 0x002D1080, {}, 64); if (r.size() >= 8) letters.set(L, QString::number(at<unsigned>(r, 4))); }
        return V::list({out, letters});
    }
    // the battery's driver, in the sensor library's words: [["Battery", name, type, what, value]]
    static V batteryWords(const QString& name, unsigned caps, unsigned designed, unsigned full, unsigned cap, unsigned volt, int rate) {
        V o = V::list(); auto add = [&](const char* k, const char* w, double v) { o.push(V::list({"Battery", name, k, w, v})); }; auto known = [](unsigned v) { return v && v != 0xFFFFFFFFu; }; bool mwh = !(caps & 0x40000000);
        if (mwh && known(designed)) add("Energy", "Designed Capacity", designed); if (mwh && known(full)) add("Energy", "Fully-Charged Capacity", full); if (known(designed) && known(full)) add("Level", "Degradation Level", std::max(0.0, 100 - full * 100.0 / designed)); if (mwh && cap != 0xFFFFFFFFu) add("Energy", "Remaining Capacity", cap); if (known(volt)) add("Voltage", "Voltage", volt / 1000.0);
        if (mwh && rate != INT_MIN) add("Power", rate > 0 ? "Charge Rate" : rate < 0 ? "Discharge Rate" : "Charge/Discharge Rate", std::abs(rate) / 1000.0); return o;
    }
    static V battery() {
        V out = V::list(); static const GUID g = {0x72631E54, 0x78A4, 0x11D0, {0xBC, 0xF7, 0x00, 0xAA, 0x00, 0xB7, 0xB3, 0x2A}}; HDEVINFO s = SetupDiGetClassDevsW(&g, 0, 0, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE); if (s == INVALID_HANDLE_VALUE) return out;
        for (DWORD i = 0; i < 8; ++i) { SP_DEVICE_INTERFACE_DATA d; d.cbSize = sizeof d; if (!SetupDiEnumDeviceInterfaces(s, 0, &g, i, &d)) break; DWORD n = 0; SetupDiGetDeviceInterfaceDetailW(s, &d, 0, 0, &n, 0); QByteArray b((int)n + 8, 0); auto* p = (SP_DEVICE_INTERFACE_DETAIL_DATA_W*)b.data(); p->cbSize = sizeof *p; if (!SetupDiGetDeviceInterfaceDetailW(s, &d, p, n, 0, 0)) continue;
            Handle h(CreateFileW(p->DevicePath, GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0)); if (!h.ok()) continue; DWORD got, wait = 0; ULONG tag = 0; if (!DeviceIoControl(h.h, IOCTL_BATTERY_QUERY_TAG, &wait, 4, &tag, 4, &got, 0) || !tag) continue; BATTERY_QUERY_INFORMATION q = {}; q.BatteryTag = tag; BATTERY_INFORMATION in = {}; BATTERY_WAIT_STATUS w = {}; w.BatteryTag = tag; BATTERY_STATUS st = {};
            if (!DeviceIoControl(h.h, IOCTL_BATTERY_QUERY_INFORMATION, &q, sizeof q, &in, sizeof in, &got, 0) || !DeviceIoControl(h.h, IOCTL_BATTERY_QUERY_STATUS, &w, sizeof w, &st, sizeof st, &got, 0)) continue; wchar_t name[64] = L""; q.InformationLevel = BatteryDeviceName; DeviceIoControl(h.h, IOCTL_BATTERY_QUERY_INFORMATION, &q, sizeof q, name, sizeof name - 2, &got, 0); QString t = QString::fromWCharArray(name).trimmed();
            for (auto& r : batteryWords(t.isEmpty() ? "Battery" : t, in.Capabilities, in.DesignedCapacity, in.FullChargedCapacity, st.Capacity, st.Voltage, (int)st.Rate).items()) out.push(r); }
        SetupDiDestroyDeviceInfoList(s); return out;
    }
    // {adapter name: MB of its own memory}
    static V gpuMemory() { V o = V::map(); IDXGIFactory1* f = 0; typedef HRESULT(WINAPI * Make)(REFIID, void**); Make make = (Make)(void*)GetProcAddress(LoadLibraryW(L"dxgi.dll"), "CreateDXGIFactory1"); static const GUID iid = {0x770aae78, 0xf26f, 0x4dba, {0xa8, 0x29, 0x25, 0x3c, 0x83, 0xd1, 0xb3, 0x87}}; if (!make || make(iid, (void**)&f)) return o; IDXGIAdapter1* a; for (UINT i = 0; i < 16 && !f->EnumAdapters1(i, &a); ++i) { DXGI_ADAPTER_DESC1 d; if (!a->GetDesc1(&d)) o.set(QString::fromWCharArray(d.Description).trimmed(), (qint64)(d.DedicatedVideoMemory >> 20)); a->Release(); } f->Release(); return o; }
};

// ---------------------------------------------------------------- the partitions of each drive (partitions.py)
struct Partitions {
    static constexpr const char* SCRIPT = "Get-Partition -ErrorAction SilentlyContinue | ForEach-Object { $v = $_ | Get-Volume -ErrorAction SilentlyContinue; [pscustomobject]@{d=$_.DiskNumber; n=$_.PartitionNumber; l=\"$($_.DriveLetter)\"; s=$_.Size; t=\"$($_.Type)\"; sys=$_.IsSystem; boot=$_.IsBoot; lab=$v.FileSystemLabel; fs=$v.FileSystem; free=$v.SizeRemaining; vs=$v.Size} } | ConvertTo-Json -Compress";
    static V parse(const V& rows) {
        V out = V::map(); for (auto& r : rows.items()) { V n = py::toInt(r["d"]); if (n.none()) continue; QString disk = QString::number(n.whole()), L = r["l"].s().trimmed(); while (L.endsWith(':')) L.chop(1); if (L.size() != 1 || !L[0].isLetter()) L.clear(); const V &size = r["vs"] ? r["vs"] : r["s"], &free = r["free"]; QString t = py::toStr(r["t"]);
            QString kind = !L.isEmpty() ? "data" : t == "System" ? "efi" : t == "Reserved" ? "msr" : t == "Recovery" ? "recovery" : t == "Basic" || t == "IFS" || t == "FAT32" ? "data" : "other"; V& list = out.at(disk);
            list.push(V::map({{"n", r["n"]}, {"letter", L.isEmpty() ? "" : L + ":"}, {"label", r["lab"].s().trimmed()}, {"fs", r["fs"].s().trimmed()}, {"kind", kind}, {"size", size.isNum() && size.num() > 0 ? V(size.whole()) : V()}, {"free", free.isNum() && free.num() >= 0 && r["fs"] ? V(free.whole()) : V()}, {"system", bool(r["sys"])}, {"boot", bool(r["boot"])}})); }
        for (auto& p : out.ownMap()) { auto& l = p.second.own(); std::stable_sort(l.begin(), l.end(), [](const V& a, const V& b) { return (a["n"].isInt() ? a["n"].i : 99) < (b["n"].isInt() ? b["n"].i : 99); }); } return out;
    }
    static V live(const V& parts, bool ask = true) {
        V out = V::list(); for (V q : parts.items()) { if (ask && q["letter"]) { qint64 t, f; if (Pc::space(q["letter"].s() + "\\", t, f)) q.set("size", t).set("free", f); } bool k = !q["size"].none() && !q["free"].none(); V used = k ? V(q["size"].whole() - q["free"].whole()) : V(); q.set("used", used).set("pct", k && q["size"] ? V((qint64)py::round((double)used.whole() / q["size"].whole() * 100)) : V()); out.push(q); } return out;
    }
    std::mutex cs; V data; double at = 0; bool busy = false; std::function<void()> changed;      // changed is called on the reading thread
    void refresh(bool force = false) {
        { std::lock_guard g(cs); if (busy || (!force && !data.none() && wall() - at < 15)) return; busy = true; }
        std::thread([this] { bool ok; V r = V::parse(powershell(SCRIPT, 20, false, &ok).toUtf8()), got = ok ? parse(r.isList() ? r : r.none() ? V::list() : V::list({r})) : V(); bool diff; { std::lock_guard g(cs); diff = ok && got != data; if (ok) { data = got; at = wall(); } busy = false; } if (diff && changed) changed(); }).detach();
    }
    V one(const QString& disk) { std::lock_guard g(cs); return data.none() ? V() : live(data[disk]); }
};

// ---------------------------------------------------------------- the launch intro (intro_info.py)
struct Intro {
    static QString brand(const V& maker) {
        static const QStringList generic{"system manufacturer", "to be filled by o.e.m.", "default string", "o.e.m.", "oem", "not applicable", "system product name", ""}; QString m = maker.s().trimmed().toLower(); if (generic.contains(m)) return {};
        static const char* b[][2] = {{"asustek", "ASUS"}, {"asus", "ASUS"}, {"lenovo", "LENOVO"}, {"hewlett-packard", "HP"}, {"hp", "HP"}, {"dell", "DELL"}, {"alienware", "ALIENWARE"}, {"acer", "ACER"}, {"micro-star", "MSI"}, {"msi", "MSI"}, {"gigabyte", "GIGABYTE"}, {"aorus", "AORUS"}, {"razer", "RAZER"}, {"samsung", "SAMSUNG"}, {"microsoft", "MICROSOFT"}, {"apple", "APPLE"}, {"lg electronics", "LG"}, {"huawei", "HUAWEI"}, {"xiaomi", "XIAOMI"}, {"medion", "MEDION"}, {"toshiba", "TOSHIBA"}, {"dynabook", "DYNABOOK"}, {"fujitsu", "FUJITSU"}, {"gpd", "GPD"}, {"asrock", "ASROCK"}, {"biostar", "BIOSTAR"}, {"nzxt", "NZXT"}, {"framework", "FRAMEWORK"}, {"clevo", "CLEVO"}, {"tongfang", "TONGFANG"}, {"machenike", "MACHENIKE"}};
        for (auto& x : b) if (m.contains(x[0])) return x[1]; return rxSub(py::words(m).section(' ', 0, 0), "[^\\w-]", "").toUpper().left(14);
    }
    static QString family(const V& fam, const V& model, const QString& b) {
        for (const V* t0 : {&fam, &model}) { QString t = t0->s().trimmed(); static const QStringList generic{"system manufacturer", "to be filled by o.e.m.", "default string", "o.e.m.", "oem", "not applicable", "system product name", ""}; if (generic.contains(t.toLower())) continue; t = rxSub(t, "_.*$", ""); if (!b.isEmpty()) t.remove(QRegularExpression("^(" + QRegularExpression::escape(b) + "|asustek computer inc\\.?|asus)\\s+", QRegularExpression::CaseInsensitiveOption)); if (!t.isEmpty()) return t.left(40); } return {};
    }
    static QString cpuShort(const QString& cpu) { auto m = rx("(i[3579]-\\w+|ultra\\s+\\d\\s+\\w+)").match(cpu); if (!m.hasMatch()) m = rx("ryzen\\s+(\\d+\\s+[\\w-]+)").match(cpu); return (!m.hasMatch() ? cpu : cpu.toLower().contains("intel") ? "Core " + m.captured(1) : "Ryzen " + m.captured(1)).trimmed(); }
    static QString gpuShort(const QString& g0) {
        QString g = rxSub(rxSub(g0.trimmed(), "^(nvidia|amd|intel\\(r\\)|intel)\\s+(geforce\\s+)?", ""), "\\s+(laptop\\s+)?gpu$", ""); static const QStringList up{"rtx", "gtx", "rx", "xt", "xtx", "ti", "gt", "mx", "arc"}; QStringList r;
        for (auto& w : py::words(g).split(' ', Qt::SkipEmptyParts)) r << (up.contains(w.toLower()) || rxHas(w, "\\d") ? w.toUpper() : w.left(1).toUpper() + w.mid(1)); return r.join(' ');
    }
};

// ---------------------------------------------------------------- the drawing of the PC (hardware_layout.py)
struct Layout {
    static const V& chassisFile() { static const V t = resource("chassis.json"); return t; } static const V& specs() { static const V t = resource("gpu_specs.json"); return t; } static const V& looks() { static const V t = resource("gpu_looks.json"); return t; }
    static V many(const V& x) { return x.isList() ? x : x.none() ? V::list() : V::list({x}); }
    static bool portable(qint64 t) { for (int x : {8, 9, 10, 14, 30, 31, 32}) if (t == x) return true; return false; }
    // mobile, lid: yes / no / nothing
    static QString kind(const V& types, bool battery, const QString& gpu, const V& mobile, const V& lid, bool ups) {
        bool desk = false, lap = false, bat = battery && !ups; for (auto& x : types.items()) { V t = py::toInt(x); if (t.none()) continue; if (portable(t.whole())) lap = true; else if (t.whole() != 1 && t.whole() != 2 && t.whole() != 12) desk = true; }
        if (lap || (bat && (lid || gpu.toLower().contains("laptop"))) || (bat && mobile && !desk)) return "laptop"; if (desk) return "desktop"; if (lid && mobile) return "laptop"; bool shut = !lid.none() && bool(lid);
        if (!bat && !shut && (!mobile.none() || !lid.none())) return "desktop"; if (bat && !mobile.none() && !mobile && !shut) return "desktop"; return "unknown";
    }
    static V mobileOf(const V& a, const V& b) { bool no = false; for (const V* p : {&a, &b}) { V v = py::toInt(*p); if (v.none()) continue; if (v.whole() == 2 || v.whole() == 8) return true; no = no || v.in({1, 3, 4, 5, 6, 7}); } return no ? V(false) : V(); }
    // from the firmware, without WMI
    static V native() {
        V c = V::list(); for (auto& s : Ident::structs(Ident::smbios())) if (s.type == 3 && s.f.size() > 5) c.push((int)(s.f[5] & 0x7F)); V o = V::map({{"chassis", c}, {"role", V()}, {"lid", V()}, {"ups", false}}); HMODULE m = LoadLibraryExW(L"powrprof.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); typedef int(WINAPI * Role)(ULONG); typedef BOOLEAN(WINAPI * Caps)(void*);
        Role r = (Role)(void*)GetProcAddress(m, "PowerDeterminePlatformRoleEx"); Caps k = (Caps)(void*)GetProcAddress(m, "GetPwrCapabilities"); if (r) o.set("role", r(2)); unsigned char b[128] = {}; if (k && k(b)) o.set("lid", b[2] != 0).set("ups", b[12] || (b[30] && b[31])); return o;
    }
    static QString kindOf(const V& inv, bool battery, const QString& gpu) { const V& n = inv["native"]; V sys = many(inv["sys"])[0]; V t = many(inv["chassis"]); for (auto& x : n["chassis"].items()) t.push(x); return kind(t, battery, gpu, mobileOf(sys["PCSystemType"], n["role"]), n["lid"], bool(n["ups"])); }
    static V split(const QString& name, const V& c, const V& t) { if (!name.toLower().contains("intel") || !c || !t || t.whole() >= 2 * c.whole() || t.whole() <= c.whole()) return {}; qint64 p = t.whole() - c.whole(), e = c.whole() - p; return p > 0 && e > 0 ? V::list({p, e}) : V(); }
    static std::pair<QString, QString> cpuBrand(const QString& name) { QString n = name.trimmed(), low = n.toLower(); if (low.contains("ryzen")) { auto m = rx("ryzen\\s+(\\d+\\s+[\\w-]+)").match(n); return {"RYZEN", m.captured(1).toUpper()}; } if (low.contains("intel") || low.contains("core")) return {"CORE", rx("(i[3579]-\\w+|ultra\\s+\\d\\s+\\w+)").match(n).captured(1)}; return {py::words(n).section(' ', 0, 0).toUpper(), ""}; }
    static QString boardSize(const QString& p) { QString n = p.toLower(); if (n.contains("itx") || rxHas(n, "\\d{3}e?i\\b|\\d{3}e?i[-\\s]|-i\\b")) return "itx"; return rxHas(n, "(m-|\\bm\\b|m\\s*plus|m[-\\s]?a\\b|m[-\\s]?k\\b|m\\s*pro|matx|micro)") || rxHas(n, "\\d{3}m\\b|\\d{3}m[-\\s]") ? "matx" : "atx"; }
    // ---- a layout and its mirror image
    static double axis(const V& t) { return t["case"][0].num() + t["case"][2].num() / 2; }
    static V mirror(V t) {
        double both = 2 * axis(t); auto rects = [&](const V& l) { V o = V::list(); for (auto& r : l.items()) o.push(V::list({both - r[0].num() - r[2].num(), r[1], r[2], r[3]})); return o; };
        for (auto k : {"cpu", "gpu", "battery"}) if (t.has(k)) { V r = t[k]; r.own()[0] = both - r[0].num() - r[2].num(); t.set(k, r); } for (auto k : {"fins", "side_fins", "feet"}) t.set(k, rects(t[k])); V f = V::list(), b = V::list(); for (auto& x : t["fans"].items()) f.push(V::list({both - x[0].num(), x[1], x[2]})); for (auto& x : t["board"].items()) b.push(V::list({both - x[0].num(), x[1]})); t.set("fans", f).set("board", b);
        if (t.has("vents")) t.set("vents", V::list({both - t["vents"][1].num(), both - t["vents"][0].num()})); for (auto k : {"ram", "m2"}) if (t.has(k)) t.set(k, V::list({both - t[k][0].num() - (*k == 'r' ? 110 : 100), t[k][1]}));
        for (auto k : {"pipes", "pipes_igpu", "air"}) { V o = V::list(); for (auto& x : t[k].items()) { QString s = x.s(), r; int from = 0; auto i = rx("(-?\\d+(?:\\.\\d+)?),(-?\\d+(?:\\.\\d+)?)").globalMatch(s); while (i.hasNext()) { auto m = i.next(); r += s.mid(from, m.capturedStart() - from) + QString::asprintf("%g,", both - m.captured(1).toDouble()) + m.captured(2); from = m.capturedEnd(); } o.push(r + s.mid(from)); } t.set(k, o); }
        return t;
    }
    static V even(const V& t) {
        V r = mirror(t), o = t; for (auto k : {"fans", "fins", "side_fins", "pipes", "pipes_igpu", "air"}) { V l = t[k].isList() ? t[k] : V::list(); for (auto& x : r[k].items()) l.push(x); o.set(k, l); } const V &c = t["cpu"], &g = t["gpu"]; double move = axis(t) - (std::min(c[0].num(), g[0].num()) + std::max(c[0].num() + c[2].num(), g[0].num() + g[2].num())) / 2;
        for (auto k : {"cpu", "gpu"}) { V x = t[k]; x.own()[0] = x[0].num() + move; o.set(k, x); } return o;
    }
    static V shape(const V& lap, const QString& key) { const V& t = lap[key]; if (t && t["mirror"]) { V b = mirror(lap[t["mirror"].s()]); b.set("name", t.has("name") ? t["name"] : b["name"]); return b; } return t && t["even"] ? even(t) : t; }
    static V family(const QString& ident, const V& t) { for (auto& m : t["models"]["list"].items()) { bool all = true, any = !m["any"], no = false; for (auto& w : m["all"].items()) all = all && ident.contains(w.s()); for (auto& w : m["any"].items()) any = any || ident.contains(w.s()); for (auto& w : m["none"].items()) no = no || ident.contains(w.s()); if (all && any && !no) return V::list({m["layout"], m.get("name", "")}); } return V::list({V(), V()}); }
    // [key, layout, level, family]
    static V chassis(const QString& kind, const QString& ident, const V& fans) {
        if (kind != "laptop") return V::list({V(), V(), V(), V()}); const V &t = chassisFile(), &lap = t["laptop"]; V f = family(ident, t); QString key = f[0].s(), level; bool count = fans.in({1, 2, 3}); if (lap.has(key)) { level = "family"; if (fans && fans.whole() > shape(lap, key)["fans"].size() && count) { key = "neutral"; level = "reported"; } } else { key = "neutral"; level = count ? "reported" : "estimate"; } return V::list({key, shape(lap, key), level, f[1].s()});
    }
    static V gpuSpec(const QString& name) { QString low = name.toLower(), best; V v; for (auto& p : specs()["cards"].pairs()) if (low.contains(p.first) && (v.none() || p.first.size() > best.size())) { best = p.first; v = p.second; } V o = V::map({{"length", 300}, {"slots", 2}, {"connector", "8-pin x2"}, {"known", false}}); if (v) { o.update(v); o.set("known", true); } return o; }
    static V gpuLook(const QString& name, const QString& pnp, const V& spec, const V& reported) {
        const V& L = looks(); QString low = name.toLower(); V o = V::map({{"style", "gaming"}, {"tone", "dark"}, {"accent", ""}, {"fans", spec["fans"] ? spec["fans"] : V(2)}, {"length", spec["length"] ? spec["length"] : V(300)}, {"holes", false}, {"maker", ""}, {"name", ""}, {"sure", "general"}});
        auto m = rx("SUBSYS_([0-9A-F]{4})([0-9A-F]{4})", false).match(pnp.toUpper()); if (m.hasMatch()) o.set("maker", L["makers"][m.captured(2)].s()); auto find = [&](const V& p, const char* other) { return QRegularExpression(p ? p.s() : QString(other)).match(low).hasMatch(); }; bool big = find(L["big"], "$^");
        for (auto& row : L["looks"].items()) {
            if (row.has("ids")) { if (!m.hasMatch() || !row["ids"].contains(m.captured(2) + m.captured(1))) continue; } else if (!o["maker"] || row["maker"] != o["maker"] || !find(row["cards"], "")) continue; else o.set("fans", big ? V(3) : V(std::min<qint64>(2, o["fans"].whole()))).set("length", big ? V(std::max<qint64>(o["length"].whole(), 300)) : V(std::min<qint64>(o["length"].whole(), 250)));
            if (row["fans"] && !row.has("length")) o.set("length", spec["length"] ? spec["length"] : V(267)); for (auto& p : row.pairs()) if (o.has(p.first) && p.first != "maker") o.set(p.first, p.second); o.set("sure", row.has("ids") ? "model" : "maker"); break; }
        if (reported && reported.whole() > o["fans"].whole()) { o.set("fans", std::min<qint64>(3, reported.whole())); if (o["style"].is("blower")) o.set("style", "gaming").set("name", "").set("sure", "general"); } return o;
    }
    static constexpr const char* SCRIPT = "$o=@{};$o.chassis=@((Get-CimInstance Win32_SystemEnclosure -EA SilentlyContinue).ChassisTypes);$o.ram=@(Get-CimInstance Win32_PhysicalMemory -EA SilentlyContinue | Select-Object Capacity,ConfiguredClockSpeed,Speed,DeviceLocator,BankLabel,FormFactor,SMBIOSMemoryType,Manufacturer,PartNumber);$o.slots=@((Get-CimInstance Win32_PhysicalMemoryArray -EA SilentlyContinue).MemoryDevices);$o.cycles=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryCycleCount -EA SilentlyContinue).CycleCount);"
        "$o.sys=@(Get-CimInstance Win32_ComputerSystem -EA SilentlyContinue | Select-Object Manufacturer,Model,SystemFamily,SystemSKUNumber,PCSystemType);$o.prod=@(Get-CimInstance Win32_ComputerSystemProduct -EA SilentlyContinue | Select-Object Name,Version);$o.board=@(Get-CimInstance Win32_BaseBoard -EA SilentlyContinue | Select-Object Manufacturer,Product);$o.acpifans=@(Get-CimInstance Win32_PnPEntity -EA SilentlyContinue | Where-Object { $_.PNPDeviceID -like 'ACPI\\PNP0C0B*' }).Count;$o | ConvertTo-Json -Compress -Depth 4";
    static V bios(const char* n) { return Reg::get(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\BIOS", n); }
    static V inventory() {
        QString why; bool ok; V d = V::parse(powershell(SCRIPT, 25, false, &ok, &why).toUtf8()); if (!ok) Log::note("your pc", "Windows' inventory did not answer (" + why + ")"); if (!d.isMap()) d = V::map(); d.set("ok", bool(d)); d.set("native", native());
        if (!d["sys"]) { V m = bios("SystemManufacturer"), p = bios("SystemProductName"), f = bios("SystemFamily"), a = bios("BaseBoardManufacturer"), b = bios("BaseBoardProduct"); if (m || p || f || a || b) { d.set("sys", V::list({V::map({{"Manufacturer", m}, {"Model", p}, {"SystemFamily", f}})})); if (!d.has("board")) d.set("board", V::list({V::map({{"Manufacturer", a}, {"Product", b}})})); } } return d;
    }
    static QString cpuRegistry() { return Reg::get(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", "ProcessorNameString").s().trimmed().remove("(R)").remove("(TM)"); }
    static bool junk(const QString& x) { static const QStringList j{"", "to be filled by o.e.m.", "default string", "system product name", "system manufacturer", "system version", "not applicable", "none"}; return j.contains(x.toLower()); }
    static QString named(const V& v) { QString x = v ? py::toStr(v).trimmed() : QString(); return junk(x) ? QString() : x; }
    static QString label(QString maker, QString model, QString version, QString fam, QString board) {
        static const QStringList j{"", "to be filled by o.e.m.", "default string", "system product name", "not applicable", "none", "x"}; auto low = [](const QString& s) { return s.toLower(); }; for (auto* s : {&maker, &model, &version, &fam, &board}) *s = s->trimmed(); QStringList parts; if (!j.contains(low(maker))) parts << maker;
        for (auto& x : {model, version}) { if (rxHas(x, "^(?:(rev\\.?\\s*|v)?[\\d.]+)$") || j.contains(low(x))) continue; bool in = false; for (auto& p : parts) in = in || low(p).contains(low(x)); if (!in) parts << x; } if (parts.size() < 2 && !j.contains(low(fam)) && !low(parts.join(' ')).contains(low(fam))) parts << fam;
        QString t = parts.join(QString::fromUtf8(" · ")); if (!board.isEmpty() && !j.contains(low(board)) && !low(t).contains(low(board))) t += " (board " + board + ")"; return t;
    }
    // info: {disks, letter_disk, gpu_adapters, gpu_drivers, battery_wmi, cpu_registry}; pc: {cpu, sensor_gpu, gpu_ok, gpu_fans, battery, mem, asus, psus, cores, threads, ram_gb}
    static V build(const V& inv, const V& info, const V& pc) {
        V c0 = many(inv["cpu"])[0]; QString cname = (pc["cpu"] ? pc["cpu"].s() : c0["Name"] ? c0["Name"].s() : info["cpu_registry"] ? info["cpu_registry"].s() : cpuRegistry()).trimmed(); V cores = c0["NumberOfCores"] ? c0["NumberOfCores"] : pc["cores"], threads = c0["NumberOfLogicalProcessors"] ? c0["NumberOfLogicalProcessors"] : pc["threads"]; auto [brand, model] = cpuBrand(cname); V sp = split(cname, cores, threads);
        QString sname = pc["sensor_gpu"].s(); V::List ads = info["gpu_adapters"].items(); if (ads.empty()) for (auto& g : info["gpu_drivers"].items()) ads.push_back(V::map({{"name", g[0]}, {"pnp", ""}})); for (auto& a : ads) a.set("dedicated_mb", pc["mem"][a["name"].s().trimmed()]); V pick = Ident::pick(V::list(ads)); if (pick[0].none() && !sname.isEmpty()) pick = Ident::pick(V::list({V::map({{"name", sname}, {"pnp", ""}})}));
        const V &mainA = pick[0], &others = pick[1]; QString gname = mainA ? mainA["name"].s() : sname; V rest = V::list(); auto other = [&](const V& a) { if (a["name"] && a["name"].s().toLower() != gname.toLower()) rest.push(a["name"]); }; if (mainA) other(mainA); for (auto& a : others.items()) other(a);
        bool discrete = bool(pc["gpu_ok"]) || (mainA && mainA["cls"].is("discrete")); V fans = pc["gpu_ok"] && pc["gpu_fans"] ? pc["gpu_fans"] : V(); bool bat = bool(pc["battery"]); V sys = many(inv["sys"])[0]; QString kind = kindOf(inv, bat, gname);
        static const std::pair<int, const char*> MT[] = {{20, "DDR"}, {21, "DDR2"}, {24, "DDR3"}, {26, "DDR4"}, {34, "DDR5"}, {35, "LPDDR5"}, {30, "LPDDR4"}, {29, "LPDDR3"}, {28, "LPDDR2"}}; V sticks = V::list(); int i = 0;
        for (auto& m : many(inv["ram"]).items()) { ++i; V cap = m["Capacity"] ? py::toInt(m["Capacity"]) : V(0); qint64 gb = cap.none() ? 0 : (qint64)py::round(cap.whole() / 1073741824.0); QString mt; for (auto& p : MT) if (m["SMBIOSMemoryType"] == V(p.first)) mt = p.second; const V& ff = m["FormFactor"]; QString form = ff == V(8) ? "DIMM" : ff == V(12) ? "SO-DIMM" : ff == V(16) ? "CAMM" : mt.startsWith("LPDDR") ? "soldered" : "";
            sticks.push(V::map({{"slot", (m["DeviceLocator"] ? py::toStr(m["DeviceLocator"]) : m["BankLabel"] ? py::toStr(m["BankLabel"]) : fmt("Slot %d", i)).trimmed()}, {"gb", gb ? V(gb) : V()}, {"speed", m["ConfiguredClockSpeed"] ? m["ConfiguredClockSpeed"] : m["Speed"] ? m["Speed"] : V()}, {"form", form}, {"type", mt}, {"maker", m["Manufacturer"] ? py::toStr(m["Manufacturer"]).trimmed() : QString()}})); }
        qint64 slots = 0; for (auto& x : many(inv["slots"]).items()) slots += py::toInt(x).whole(); slots = std::max<qint64>(slots, sticks.size());
        V letters = V::map(); for (auto& p : info["letter_disk"].pairs()) letters.at(py::toStr(p.second)).push(p.first + ":"); V::List drives;
        for (auto& d : info["disks"].items()) { QString k = Ident::drive(d["bus"], d["media"], d["name"].s(), d["pnp"].s(), d["spindle"], d["form"].s()); if (k == "usb" || k == "virtual") continue; QString id = py::toStr(d["id"]), md = d["media"] ? py::toStr(d["media"]) : QString(); V::List L = letters[id].items(); std::sort(L.begin(), L.end(), [](const V& a, const V& b) { return a.str < b.str; });
            drives.push_back(V::map({{"id", id}, {"model", d["name"].s()}, {"kind", k}, {"form", d["form"].s()}, {"media", md == "SSD" || md == "HDD" ? md : ""}, {"size_gb", d["size"] ? V((qint64)py::round(d["size"].num() / 1e9)) : V()}, {"letters", V::list(L)}})); }
        std::stable_sort(drives.begin(), drives.end(), [](const V& a, const V& b) { QString x = a["letters"] ? a["letters"][0].s() : "Z:", y = b["letters"] ? b["letters"][0].s() : "Z:"; return x != y ? x < y : a["id"].s() < b["id"].s(); });
        V cyc, batt; for (auto& c : many(inv["cycles"]).items()) if (cyc.none() && c.isNum() && c.num() > 0) cyc = c.whole(); const V& bw = info["battery_wmi"]; if (bat) batt = V::map({{"design_wh", bw && bw[0] ? V(py::round(bw[0].num() / 1000, 1)) : V()}, {"full_wh", bw && bw[1] ? V(py::round(bw[1].num() / 1000, 1)) : V()}, {"health", bw && bw[0] ? V(std::min<qint64>(100, (qint64)py::round(bw[1].num() / bw[0].num() * 100))) : V()}, {"cycles", cyc}});
        V spec = discrete && kind == "desktop" ? gpuSpec(gname) : V(), look = spec.none() ? V() : gpuLook(gname, mainA["pnp"].s(), spec, fans);
        V L = V::map({{"ready", true}, {"kind", kind}, {"cpu", V::map({{"name", cname}, {"brand", brand}, {"model", model}, {"cores", cores}, {"threads", threads}, {"p_cores", sp[0]}, {"e_cores", sp[1]}})}, {"gpu", V::map({{"name", gname}, {"discrete", discrete}, {"fans", fans}, {"spec", spec}, {"look", look}, {"vendor", mainA ? mainA["vendor"] : V(Ident::vendor(gname))}, {"vram_mb", mainA["dedicated_mb"]}, {"integrated", rest}})}, {"ram", V::map({{"slots", slots}, {"sticks", sticks}, {"total_gb", pc["ram_gb"]}})}, {"drives", V::list(drives)}, {"battery", batt}});
        V brow = many(inv["board"])[0], prow = many(inv["prod"])[0]; const V& asus = pc["asus"]; V n = asus.none() ? V() : V(asus.size()); L.set("fans", Ident::fanCensus(asus, discrete ? fans : V(), V(), (int)py::toInt(inv["acpifans"] ? inv["acpifans"] : V(0)).whole())); auto text = [](const V& v) { return v ? py::toStr(v) : QString(); };
        QString mdl = text(sys["Model"]).trimmed(), fam = text(sys["SystemFamily"]).trimmed(), ver = text(prow["Version"]).trimmed(), sku = text(sys["SystemSKUNumber"]).trimmed(); QString ident = QStringList{text(sys["Manufacturer"]), fam, mdl, ver, text(prow["Name"]), sku, text(brow["Manufacturer"]), text(brow["Product"])}.join(' ').toLower(); V ch = chassis(kind, ident, n); QString size = boardSize(text(brow["Product"])), m2 = named(mdl);
        L.set("system", V::map({{"maker", named(sys["Manufacturer"])}, {"model", m2.isEmpty() ? named(brow["Product"]) : m2}, {"family", named(fam)}, {"version", ver}, {"sku", sku}, {"board", named(brow["Product"])}, {"fans_reported", n}, {"label", label(text(sys["Manufacturer"]), mdl, ver, fam, text(brow["Product"]))}}));
        L.set("chassis", kind == "laptop" && ch[1] ? V::map({{"key", ch[0]}, {"laptop", ch[1]}, {"level", ch[2]}, {"family", ch[3]}, {"fans_reported", n}}) : kind == "desktop" ? V::map({{"key", size}, {"desktop", chassisFile()["desktop"][size]}}) : V()); L.set("psu", kind == "desktop" && pc["psus"] ? pc["psus"][0] : V()); L.set("summary", summary(L)); return L;
    }
    static QString summary(const V& L) {
        QStringList p{L["kind"].is("laptop") ? "Laptop" : L["kind"].is("desktop") ? "Desktop PC" : "Computer"}; const V &c = L["cpu"], &g = L["gpu"]; if (c["brand"] && c["model"]) p << (c["brand"].is("RYZEN") ? "Ryzen " : "Core ") + c["model"].s(); else if (c["name"]) p << c["name"].s();
        if (g["discrete"] && g["name"]) p << rxSub(g["name"].s(), "^(nvidia|amd|intel)\\s+(geforce\\s+)?", "").replace(" GPU", ""); else if (!g["discrete"]) p << "Built-in graphics"; const V& st = L["ram"]["sticks"]; bool same = st.size() > 0 && st[0]["gb"]; for (auto& s : st.items()) same = same && s["gb"] == st[0]["gb"];
        if (same) p << QString::fromUtf8("%1 × %2 GB").arg(st.size()).arg(st[0]["gb"].whole()); else if (L["ram"]["total_gb"]) p << QString("%1 GB").arg(L["ram"]["total_gb"].whole()); if (L["drives"].size() > 1) p << QString("%1 drives").arg(L["drives"].size()); return p.join(QString::fromUtf8(" · "));
    }
};
