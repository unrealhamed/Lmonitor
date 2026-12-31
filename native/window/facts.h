// What does not change while the window is open: Windows, the drives, the graphics drivers, the battery's capacity (SystemInfo in lmonitor/engine/appinfo.py), and What's new.
#pragma once
#include "parts.h"

struct Facts {
    std::mutex cs; V d = V::map({{"windows", ""}, {"cpu_registry", ""}, {"gpu_drivers", V::list()}, {"gpu_adapters", V::list()}, {"battery_wmi", V()}, {"disks", V::list()}, {"letter_disk", V::map()}}); QString nvidia; std::atomic<bool> ready{false}; bool started = false; V pnp = V::map(); std::function<void()> changed;
    V now() { std::lock_guard g(cs); return d; } V get(const char* k) { std::lock_guard g(cs); return d[k]; } void put(const char* k, const V& v) { std::lock_guard g(cs); d.set(k, v); }
    static QString file() { return Paths::in("windows_facts.json"); } static constexpr double DAY = 86400, HOUR = 3600;
    V mark() { V l = V::list(); for (auto& x : get("disks").items()) l.push(V::list({py::toStr(x["id"]), py::toStr(x["name"]), x["size"]})); return V::list({(qint64)py::round((wall() - GetTickCount64() / 1000.0) / 300), nvidia, get("windows"), l}); }
    V kept(const char* what, double secs) { V k = V::parse(readFile(file()))[what]; double age = wall() - k["t"].num(0); return k && k["mark"] == mark() && age >= 0 && age < secs ? k["facts"] : V(); }
    void keep(const char* what, const V& facts) { V k = V::parse(readFile(file())); if (!k.isMap()) k = V::map(); k.set(what, V::map({{"t", wall()}, {"mark", mark()}, {"facts", facts}})); writeFile(file(), k.json()); }
    static QString windows() {
        const QString k = "SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion"; auto g = [&](const char* n) { V v = Reg::get(HKEY_LOCAL_MACHINE, k, n); return v.none() ? QString() : py::toStr(v); }; QString name = g("ProductName"), build = g("CurrentBuildNumber"), ubr = g("UBR"), ver = g("DisplayVersion"); if (build.toInt() >= 22000) name.replace("Windows 10", "Windows 11"); if (ver.isEmpty()) ver = g("ReleaseId");
        return (name + " " + ver + " (build " + build + (ubr.isEmpty() ? "" : "." + ubr) + ")").replace("  ", " ");
    }
    static QString diskKind(const V& x) { QString k = Ident::drive(x["bus"], x["media"], x["name"].s(), x["pnp"].s(), x["spindle"], x["form"].s()); return k == "nvme" ? "NVMe SSD" : k == "sata_ssd" || k == "sata_m2" ? "SSD" : k == "hdd" ? "HDD" : k == "emmc" ? "eMMC" : k == "usb" ? "USB" : x["media"].is("SSD") ? "SSD" : ""; }
    static V diskFor(const V& all, const QString& mount) { const V& n = all["letter_disk"][mount.left(1).toUpper()]; if (!n.none()) for (auto& x : all["disks"].items()) if (x["id"] == n) return x; return {}; }
    void apply(const V& o) {
        V dr = V::list(), ad = V::list(), p = V::map(); auto text = [](const V& v) { return v ? py::toStr(v) : QString(); }; for (auto& x : Layout::many(o["video"]).items()) if (x["Name"]) { dr.push(V::list({py::toStr(x["Name"]), text(x["DriverVersion"])})); ad.push(V::map({{"name", py::toStr(x["Name"])}, {"pnp", text(x["PNPDeviceID"])}})); } for (auto& x : Layout::many(o["dd"]).items()) if (x.isMap()) p.set(py::toStr(x["Index"]), text(x["PNPDeviceID"]));
        auto one = [](const V& l) { for (auto& x : Layout::many(l).items()) if (x) return V(x.num()); return V(); }; V a = one(o["bdes"]), b = one(o["bful"]); std::lock_guard g(cs); pnp = p; V ds = V::list(); for (V x : d["disks"].items()) { if (p.has(x["id"].s())) x.set("pnp", p[x["id"].s()]); ds.push(x); } d.set("gpu_drivers", dr).set("gpu_adapters", ad).set("disks", ds); if (a && b) d.set("battery_wmi", V::list({a, b}));
    }
    static V rowsOf(const V& got, const V& pnp) { V rows = V::list(); auto text = [](const V& v) { return v ? py::toStr(v) : QString(); }; for (auto& x : got.items()) rows.push(V::map({{"id", py::toStr(x["DeviceId"])}, {"name", text(x["FriendlyName"] ? x["FriendlyName"] : x["Model"])}, {"media", text(x["Media"])}, {"bus", text(x["Bus"])}, {"health", text(x["Health"])}, {"state", text(x["State"])}, {"size", x["Size"]}, {"spindle", x["SpindleSpeed"]}, {"wear", x["Wear"]}, {"pnp", pnp[py::toStr(x["DeviceId"])].s()}})); return rows; }
    static V withHealth(const V& disks, const V& rows) { V out = V::list(); for (V x : disks.items()) { for (auto& r : rows.items()) if (r["id"] == x["id"]) { x.set("health", r["health"]).set("state", r["state"]).set("wear", r["wear"]); if (!x["media"] && !r["media"].in({"", "Unspecified", "0"})) x.set("media", r["media"]); if (x["spindle"].none()) x.set("spindle", r["spindle"]); break; } out.push(x); } return out; }
    static V many(const char* script, int seconds) { bool ok; QString why, t = powershell(script, seconds, true, &ok, &why); if (!ok) Log::error("system info", why); V v = V::parse(t.toUtf8()); return v.isList() ? v : v.none() ? V::list() : V::list({v}); }
    void physical() {
        bool had = bool(get("disks")); V k = had ? kept("health", HOUR) : V(); V rows = rowsOf(k ? k : many("Get-PhysicalDisk | Select-Object DeviceId,FriendlyName,@{n='Media';e={\"$($_.MediaType)\"}},@{n='Bus';e={\"$($_.BusType)\"}},@{n='Health';e={\"$($_.HealthStatus)\"}},@{n='State';e={\"$($_.OperationalStatus)\"}},@{n='Wear';e={try{($_ | Get-StorageReliabilityCounter -EA Stop).Wear}catch{$null}}},Size,SpindleSpeed,Model | ConvertTo-Json -Compress", 60), pnp);
        if (rows && !k) { V f = V::list(); for (auto& r : rows.items()) f.push(V::map({{"DeviceId", r["id"]}, {"FriendlyName", r["name"]}, {"Media", r["media"]}, {"Bus", r["bus"]}, {"Health", r["health"]}, {"State", r["state"]}, {"Size", r["size"]}, {"SpindleSpeed", r["spindle"]}, {"Wear", r["wear"]}})); keep("health", f); }
        if (had) { std::lock_guard g(cs); d.set("disks", withHealth(d["disks"], rows)); return; } put("disks", rows); if (get("letter_disk")) return; V l = V::map(); for (auto& p : many("Get-Partition | Where-Object DriveLetter | Select-Object DriveLetter,DiskNumber | ConvertTo-Json -Compress", 30).items()) l.set(py::toStr(p["DriveLetter"]).toUpper(), py::toStr(p["DiskNumber"])); put("letter_disk", l);
    }
    // once, on a thread of its own; driver: NVIDIA's driver version ("" without one); quit: the window ends
    std::atomic<bool> quit{false};
    void start(std::function<QString()> driver) {
        if (started) return; started = true;
        std::thread([this, driver] {
            put("windows", windows()); put("cpu_registry", Layout::cpuRegistry()); nvidia = driver(); V x = Ask::disks(); { std::lock_guard g(cs); d.set("disks", x[0]).set("letter_disk", x[1]); }
            V o = kept("inventory", DAY); if (!o) { bool ok; QString why, t = powershell("$o=@{};$o.video=@(Get-CimInstance Win32_VideoController -EA SilentlyContinue | Select-Object Name,DriverVersion,PNPDeviceID);$o.dd=@(Get-CimInstance Win32_DiskDrive -EA SilentlyContinue | Select-Object Index,PNPDeviceID);$o.bdes=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryStaticData -EA SilentlyContinue).DesignedCapacity);$o.bful=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity -EA SilentlyContinue).FullChargedCapacity);"
                "if($o.bful[0] -and -not $o.bdes[0]){$f=Join-Path $env:TEMP 'lmonitor_battery.xml';powercfg /batteryreport /xml /output $f /duration 1 | Out-Null;if(Test-Path $f){[xml]$x=Get-Content $f;$b=@($x.BatteryReport.Batteries.Battery)[0];if($b){$o.bdes=@([double]$b.DesignCapacity);$o.bful=@([double]$b.FullChargeCapacity)};Remove-Item $f -Force -EA SilentlyContinue}};$o | ConvertTo-Json -Compress -Depth 3", 40, false, &ok, &why);
                if (!ok) Log::error("system info: windows inventory", why); o = V::parse(t.toUtf8()); if (o) keep("inventory", o); }
            apply(o); ready = true; if (changed) changed(); if (get("disks") && !kept("health", HOUR)) for (int i = 0; i < 80 && !quit; ++i) Sleep(100); if (quit) return; physical(); if (changed) changed();
        }).detach();
    }
};

struct WhatsNew {
    static std::vector<qint64> num(const QString& v) { std::vector<qint64> r; for (auto& x : v.split('.')) { bool ok; r.push_back(x.trimmed().toLongLong(&ok)); if (!ok) return {}; } return r; }
    static const V& versions() { static const V v = resource("whatsnew.json")["versions"]; return v; } static const V& tour() { static const V v = resource("tour.json")["steps"]; return v; }
    // everything newer than `seen` up to `now`: {version, items}, or nothing
    static V pending(const QString& seen, const QString& now) { auto s = num(seen.isEmpty() ? "0" : seen), c = num(now); V its = V::list(), ver; for (auto& e : versions().items()) { auto n = num(e["version"].s()); if (!(s < n && n <= c)) continue; if (ver.none()) ver = e["version"]; for (auto& x : e["items"].items()) its.push(x); } return its ? V::map({{"version", ver}, {"items", its}}) : V(); }
    static V latest(const QString& now) { for (auto& e : versions().items()) if (num(e["version"].s()) <= num(now)) return V::map({{"version", e["version"]}, {"items", e["items"]}}); return V::map(); }
};
