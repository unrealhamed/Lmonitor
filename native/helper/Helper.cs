// LmonitorSensors: reads what the core cannot read by itself (AMD and Intel graphics, AMD processors, the fans of a mainboard), with the same
// library and by the same rules as the app (LibreHardwareHost in lmonitor/engine/winapi.py, fan_list / fan_channels). The core starts it only on
// a PC that needs it and only for those parts; it ends with the core. Read only.
//   LmonitorSensors.exe FOLDER_OF_THE_LIBRARY cpu gpu fans       -> one line for each reading on its output; "p 0.5" on its input: every half second
//   ... gpu all        (for the window, while a page shows them): every reading of the board, the drives, the battery and a power supply that reports itself,
//                      every 2 s: "s|kind|device|type|name|value" lines, then "end"; once "board NAME" and "limit 100" (°C, the processor's own heat limit)
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Threading;
using LibreHardwareMonitor.Hardware;

static class Program
{
    static volatile int period = 1000;
    static readonly AutoResetEvent wake = new AutoResetEvent(false);
    static volatile bool stop;

    static int Main(string[] a)
    {
        if (a.Length < 2) return 2;
        string dir = a[0];
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
        {
            string p = Path.Combine(dir, new AssemblyName(e.Name).Name + ".dll");        // whatever version is asked for: the one that lies there
            return File.Exists(p) ? Assembly.LoadFrom(p) : null;
        };
        var reader = new Thread(() =>
        {
            string ln;
            while ((ln = Console.In.ReadLine()) != null)
            {
                double v;
                if (ln.StartsWith("p ") && double.TryParse(ln.Substring(2), NumberStyles.Float, CultureInfo.InvariantCulture, out v)) { period = Math.Max(200, (int)(v * 1000)); wake.Set(); }
            }
            stop = true;                                    // the core is gone
            wake.Set();
        });
        reader.IsBackground = true;
        reader.Start();
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        try { new Sensors(a).Run(); }
        catch (Exception e) { Say("error " + e.GetType().Name + " " + e.Message.Replace('\n', ' ').Replace('\r', ' ')); return 1; }
        return 0;
    }
    public static bool Stop { get { return stop; } }
    public static void Rest(int spent) { wake.WaitOne(Math.Max(20, period - spent)); }
    public static void Say(string s) { Console.Out.Write(s + "\n"); Console.Out.Flush(); }

    sealed class Sensors
    {
        readonly bool cpu, gpu, fans, all;
        readonly Computer pc = new Computer();
        IHardware cpuHw, gpuHw;
        ISensor cTemp, cPow, gUse, gTemp, gHot, gPow, gClk, gUsed, gTotal, gFree;
        readonly List<ISensor> clocks = new List<ISensor>();
        readonly Dictionary<string, float> top = new Dictionary<string, float>();          // the fastest each fan has been: a header that never turned is no fan
        readonly Dictionary<string, int> agree = new Dictionary<string, int>();
        readonly HashSet<string> twin = new HashSet<string>();

        public Sensors(string[] a) { cpu = Array.IndexOf(a, "cpu") > 0; gpu = Array.IndexOf(a, "gpu") > 0; fans = Array.IndexOf(a, "fans") > 0; all = Array.IndexOf(a, "all") > 0; }

        static ISensor Find(IHardware hw, SensorType kind, string[] prefer, string[] avoid)
        {
            ISensor good = null, any = null;
            foreach (ISensor x in hw.Sensors)
            {
                if (x.SensorType != kind) continue;
                if (any == null) any = x;
                if (Array.Exists(avoid, w => x.Name.Contains(w))) continue;
                if (Array.Exists(prefer, w => x.Name.Contains(w))) return x;
                if (good == null) good = x;
            }
            return good ?? any;
        }
        static ISensor Named(IHardware hw, params string[] names)
        {
            foreach (string n in names) foreach (ISensor x in hw.Sensors) if (x.Name == n) return x;
            return null;
        }
        static string V(ISensor s, bool positive = false) { float? v = s == null ? null : s.Value; return v == null || (positive && v <= 0) ? "nan" : v.Value.ToString("0.###", CultureInfo.InvariantCulture); }

        void MapCpu(IHardware hw)
        {
            cpuHw = hw; hw.Update();
            ISensor pkg = null, other = null; var any = new List<ISensor>();
            foreach (ISensor x in hw.Sensors)
            {
                if (x.SensorType == SensorType.Temperature) { if (x.Name.Contains("Package") || x.Name.Contains("Tctl")) pkg = pkg ?? x; else other = other ?? x; }
                else if (x.SensorType == SensorType.Power && x.Name.Contains("Package")) cPow = cPow ?? x;
                else if (x.SensorType == SensorType.Clock && x.Name.Contains("Core")) { any.Add(x); if (!x.Name.Contains("Effective") && !x.Name.Contains("Average") && !x.Name.Contains("Max")) clocks.Add(x); }
            }
            cTemp = pkg ?? other; if (clocks.Count == 0) clocks.AddRange(any);
            Say("name cpu " + hw.Name);
        }
        void MapGpu(IHardware hw)
        {
            gpuHw = hw; hw.Update();
            gUse = Find(hw, SensorType.Load, new[] { "GPU Core", "Core" }, new[] { "Memory", "Video", "Bus" });
            gTemp = Find(hw, SensorType.Temperature, new[] { "GPU Core", "Core" }, new[] { "Hot Spot", "Memory", "VR", "Junction" });
            gHot = Named(hw, "GPU Hot Spot", "Hot Spot", "GPU Hotspot");
            gPow = Find(hw, SensorType.Power, new[] { "Package", "Core" }, new string[0]);
            gClk = Find(hw, SensorType.Clock, new[] { "Core" }, new[] { "Memory" });
            gUsed = Named(hw, "GPU Memory Used", "D3D Dedicated Memory Used"); gTotal = Named(hw, "GPU Memory Total", "D3D Dedicated Memory Total"); gFree = Named(hw, "GPU Memory Free");
            Say("name gpu " + hw.Name); Say("type gpu " + hw.HardwareType);
        }
        static bool IsGpu(IHardware h) { return h.HardwareType.ToString().StartsWith("Gpu"); }

        void Fan(IHardware hw, List<string[]> outp)
        {
            foreach (ISensor x in hw.Sensors)
            {
                if (x.SensorType != SensorType.Fan) continue;
                string key = hw.Name + "/" + x.Name; float v = x.Value ?? -1, t; top.TryGetValue(key, out t);
                if (v > t) top[key] = t = v;
                outp.Add(new[] { key, hw.Name, x.Name, x.Value == null ? "nan" : Math.Round(v).ToString(CultureInfo.InvariantCulture), t > 0 ? "1" : "0" });
            }
            foreach (IHardware s in hw.SubHardware) { s.Update(); Fan(s, outp); }
        }
        void ReadFans()
        {
            var all = new List<string[]>(); var card = new List<string>();
            foreach (IHardware hw in pc.Hardware)
            {
                if (IsGpu(hw))
                {
                    if (hw != gpuHw) hw.Update();
                    foreach (ISensor x in hw.Sensors) if (x.SensorType == SensorType.Fan) { string k = "gpu/" + x.Name; if ((x.Value ?? 0) > 0) top[k] = 1; if (top.ContainsKey(k)) card.Add(x.Value == null ? "nan" : Math.Round(x.Value.Value).ToString(CultureInfo.InvariantCulture)); }
                }
                else if (hw.HardwareType != HardwareType.Cpu && hw.HardwareType != HardwareType.Psu) { hw.Update(); Fan(hw, all); }
            }
            // one fan that two chips report: the same speed again and again (fan_channels)
            for (int i = 0; i < all.Count; i++) for (int j = i + 1; j < all.Count; j++)
                {
                    if (all[i][1] == all[j][1]) continue; double p, q; string k = all[i][0] + "|" + all[j][0]; int n; agree.TryGetValue(k, out n);
                    if (double.TryParse(all[i][3], NumberStyles.Float, CultureInfo.InvariantCulture, out p) && double.TryParse(all[j][3], NumberStyles.Float, CultureInfo.InvariantCulture, out q) && p > 300 && q > 300) agree[k] = n = Math.Abs(p - q) <= Math.Max(15, 0.01 * Math.Max(p, q)) ? n + 1 : 0;
                    if (n >= SAME) twin.Add(all[j][0]);
                }
            var line = new System.Text.StringBuilder("fans");
            foreach (string[] f in all) if (f[4] == "1" && !twin.Contains(f[0])) line.Append("|" + f[2].Replace('|', ' ') + "=" + f[3]);
            for (int i = 0; i < card.Count; i++) line.Append("|GPU fan" + (card.Count > 1 ? " " + (i + 1) : "") + "=" + card[i]);
            Say(line.ToString());
        }
        // (a part whose own library is not there is left out: the drives' temperatures come from Windows then)
        static void Try(Action a) { try { a(); } catch (Exception) { } }
        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        void Storage() { pc.IsStorageEnabled = true; }
        static string Clean(object s) { return s.ToString().Replace('|', ' ').Replace('\n', ' ').Replace('\r', ' '); }
        void Rows(IHardware hw)
        {
            hw.Update();
            foreach (ISensor x in hw.Sensors) if (x.Value != null) Console.Out.Write("s|" + hw.HardwareType + "|" + Clean(hw.Name) + "|" + x.SensorType + "|" + Clean(x.Name) + "|" + x.Value.Value.ToString("R", CultureInfo.InvariantCulture) + "\n");
            foreach (IHardware s in hw.SubHardware) Rows(s);
        }
        void ReadAll()
        {
            foreach (IHardware hw in pc.Hardware)
                if (hw.HardwareType != HardwareType.Cpu && (!IsGpu(hw) || hw == gpuHw)) try { Rows(hw); } catch (Exception) { }      // one part that does not answer does not keep the others
            Say("end");
        }
        // a core's temperature and how far it is from the processor's own limit (Intel tells it): together they are that limit
        void Limit()
        {
            const string ROOM = " Distance to TjMax";
            foreach (IHardware hw in pc.Hardware)
            {
                if (hw.HardwareType != HardwareType.Cpu) continue;
                hw.Update();
                foreach (ISensor x in hw.Sensors)
                {
                    if (x.SensorType != SensorType.Temperature || !x.Name.EndsWith(ROOM) || x.Value == null) continue;
                    ISensor t = Named(hw, x.Name.Substring(0, x.Name.Length - ROOM.Length));
                    if (t == null || t.Value == null) continue;
                    double v = x.Value.Value + t.Value.Value;
                    if (v >= 60 && v <= 125) Say("limit " + Math.Round(v).ToString(CultureInfo.InvariantCulture));
                    return;
                }
            }
        }
        const int SAME = 5;                                 // hw_ident.SAME_FAN_SAMPLES

        public void Run()
        {
            // as the app opens it: the graphics card first, then the processor; only Intel graphics: once more, now with the processor on
            pc.IsGpuEnabled = gpu || fans; pc.Open(); pc.IsCpuEnabled = cpu || gpu;
            bool some = false; foreach (IHardware h in pc.Hardware) some |= IsGpu(h);
            if (gpu && !some) { pc.IsGpuEnabled = false; pc.IsGpuEnabled = true; }
            if (fans || all) { pc.IsMotherboardEnabled = true; pc.IsControllerEnabled = true; }
            if (all)
            {
                Try(Storage); Try(() => pc.IsBatteryEnabled = true); Try(() => pc.IsPsuEnabled = true);
                foreach (IHardware h in pc.Hardware) if (h.HardwareType == HardwareType.Motherboard) { Say("board " + Clean(h.Name)); break; }
                if (!pc.IsCpuEnabled) { pc.IsCpuEnabled = true; Limit(); pc.IsCpuEnabled = false; } else Limit();
            }
            foreach (IHardware h in pc.Hardware)
            {
                if (cpu && h.HardwareType == HardwareType.Cpu && cpuHw == null) MapCpu(h);
                else if (gpu && IsGpu(h) && (gpuHw == null || (gpuHw.HardwareType == HardwareType.GpuIntel && h.HardwareType != HardwareType.GpuIntel))) MapGpuLater = h;
                if (MapGpuLater != null) { gpuHw = MapGpuLater; }
            }
            if (gpuHw != null) MapGpu(gpuHw);
            Say("ready");
            int next = Environment.TickCount;
            while (!Stop)
            {
                int t = Environment.TickCount;
                if (all && t - next >= 0) { ReadAll(); next = t + 2000; }
                if (cpuHw != null)
                {
                    cpuHw.Update(); double sum = 0; int n = 0; foreach (ISensor x in clocks) if ((x.Value ?? 0) > 0) { sum += x.Value.Value; n++; }
                    Say("cpu " + V(cTemp, true) + " " + V(cPow, true) + " " + (n > 0 ? (sum / n).ToString("0.#", CultureInfo.InvariantCulture) : "nan"));
                }
                if (gpuHw != null)
                {
                    gpuHw.Update(); float? used = gUsed == null ? null : gUsed.Value, total = gTotal == null ? null : gTotal.Value; if (total == null && used != null && gFree != null && gFree.Value != null) total = used + gFree.Value;
                    string mem = used == null || !(total > 0) ? "nan nan" : (used.Value / 1024).ToString("0.###", CultureInfo.InvariantCulture) + " " + (total.Value / 1024).ToString("0.###", CultureInfo.InvariantCulture);      // the library gives MB
                    Say("gpu " + V(gUse) + " " + V(gTemp, true) + " " + V(gPow, true) + " " + V(gClk, true) + " " + mem + " " + V(gHot, true));
                }
                if (fans) ReadFans();
                Rest(Environment.TickCount - t);
            }
            pc.Close();
        }
        IHardware MapGpuLater;
    }
}
