#include "test.h"
#include "facts.h"
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        if (w == "drive") return Ident::drive(a[0], a[1], a[2].s(), a[3].s(), a[4], a[5].s());
        if (w == "gpu") { QString n = Ident::cleanGpu(a[0].s()), ven = Ident::vendor(n, a[1].s(), a[2]); return V::list({n, ven, Ident::gpuClass(n, ven, a[3]), Intro::gpuShort(a[0].s()), Layout::gpuSpec(a[0].s()), Layout::gpuLook(a[0].s(), a[1].s(), Layout::gpuSpec(a[0].s()), a[4])}); }
        if (w == "psus") return Ident::psus(QByteArray::fromHex(a.s().toLatin1())); if (w == "channels") { V memo = V::map(), r = V::list(); for (auto& x : a.items()) r.push(Ident::channels(x, memo)); return r; }
        if (w == "build") return Layout::build(a[0], a[1], a[2]); if (w == "shape") return Layout::chassis("laptop", a[0].s(), a[1]); if (w == "size") return Layout::boardSize(a.s()); if (w == "brand") { QString b = Intro::brand(a[0]); return V::list({b, Intro::family(a[1], a[2], b), Intro::cpuShort(a[3].s())}); }
        if (w == "partitions") return Partitions::live(Partitions::parse(a)["0"], false); if (w == "battery") return Ask::batteryWords("B", (unsigned)a[0].whole(), (unsigned)a[1].whole(), (unsigned)a[2].whole(), (unsigned)a[3].whole(), (unsigned)a[4].whole(), (int)a[5].whole());
        if (w == "now") { V d = Ask::disks(), m = V::map(); for (auto& p : Ask::gpuMemory().pairs()) m.set(p.first, p.second); V b = V::list(); for (auto& x : Ask::battery().items()) b.push(V::list({x[0], x[1], x[2], x[3]})); return V::list({d, m, b, Layout::native(), Pc::cores(), Pc::threads(), Pc::volumes().size(), isAdmin(), Layout::cpuRegistry()}); }
        if (w == "facts") { Facts f; f.d.set("disks", a[0]); f.apply(a[1]); V rows = Facts::rowsOf(a[2], f.pnp), k = V::list(); f.d.set("disks", Facts::withHealth(f.d["disks"], rows)); for (auto& x : f.d["disks"].items()) k.push(Facts::diskKind(x)); return V::list({f.d["disks"], f.d["gpu_drivers"], f.d["gpu_adapters"], f.d["battery_wmi"], k}); }
        if (w == "windows") return V::list({Facts::windows(), WhatsNew::pending("1.40.0", "1.46.0"), WhatsNew::pending("1.46.0", "1.46.0"), WhatsNew::latest("1.44.0"), WhatsNew::tour()});
        return "?";
    });
}
