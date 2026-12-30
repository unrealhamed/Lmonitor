"""python mapout.py laptop|desktop: the phone's map of a sample PC, as JSON on stdout (tests/test_phase130.py, tools/verify/phone.py)."""
import json
import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]


def sample(name):
    from types import SimpleNamespace as NS
    from lmonitor.hardware import hardware_layout as H
    lap = name == "laptop"
    maker, model = ("ASUSTeK COMPUTER INC.", "ASUS TUF Gaming F15 FX507ZI4_FX507ZI4") if lap else ("Gigabyte Technology Co., Ltd.", "B550 AORUS ELITE")
    inv = {"chassis": [10 if lap else 3], "ram": [{"Capacity": 8 << 30, "SMBIOSMemoryType": 26, "FormFactor": 12 if lap else 8}] * 2,
           "sys": [{"Manufacturer": maker, "Model": model, "SystemFamily": ""}], "prod": [{"Name": model, "Version": model}], "board": [{"Manufacturer": maker, "Product": model}]}
    disk = {"id": "0", "name": "Samsung SSD 980 1TB", "bus": "NVMe", "media": "SSD", "size": 1e12, "spindle": None, "pnp": ""}
    info = NS(disks=[disk], letter_disk={"C": "0"}, battery_wmi=(70000, 65000) if lap else None, cpu_registry="Intel(R) Core(TM) i7-11800H" if lap else "AMD Ryzen 7 5800X",
              gpu_adapters=[{"name": "NVIDIA GeForce RTX 3060" + (" Laptop GPU" if lap else ""), "pnp": "PCI\\VEN_10DE"}])
    return H.build(inv, info, battery=lap)


if __name__ == "__main__":
    from lmonitor.qt import phonemap
    hw = sample(sys.argv[1])
    out = phonemap.draw(hw, phonemap.sample(hw, ["CPU Fan", "Chassis Fan #1", "Chassis Fan #2", "GPU"] if sys.argv[1] == "desktop" else []))
    sys.stdout.write(json.dumps(dict(out, app="test", fan_full=6000), ensure_ascii=False))
