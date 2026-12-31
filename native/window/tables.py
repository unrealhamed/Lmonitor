"""The fixed tables of the Python program (defaults, colours, names, texts) -> tables.json, built into LmonitorWindow.exe. Run it after one of them changed; a test compares.
    python native/window/tables.py [OUT.json]"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from lmonitor.engine import base as B, sessions as S  # noqa: E402
from lmonitor.engine.hotkey import Hotkey as K  # noqa: E402


def tables():
    T, M, H, G, A = B.Theme, B.Metrics, B.Hud, B.Settings, S.Alerts
    return {
        "settings": {"defaults": G.DEFAULTS, "pos": G.POS, "designs": G.DESIGNS, "refresh": G.REFRESH, "extra": G.EXTRA_KEYS, "profile": G.profile_keys(), "stay": G.OVERLAY_STAY,
                     "max_profiles": G.MAX_PROFILES},
        "theme": {"brands": T.BRANDS, "brands2": T.BRANDS_2, "groups": T.OVERLAY_GROUPS, "surfaces": T.UI_SURFACES, "solid": T.UI_SOLID, "accents": T.UI_ACCENTS, "scales": T.UI_SCALES,
                  "modes": T.UI_MODES, "old_light": T.OLD_LIGHT_THEMES, "old_accents": T.OLD_ACCENTS},
        "metrics": {"groups": M.GROUPS, "keys": M.KEYS},
        "hud": {"items": H.ITEMS, "order": H.ORDER, "pos": H.POS, "sizes": H.SIZES, "windows": H.WINDOWS, "motions": H.MOTIONS, "themes": H.THEMES},
        "limits": {"temps": B.Thresholds.TEMPS, "use": B.Thresholds.USE, "mem": B.Thresholds.MEM, "vram": B.Thresholds.VRAM},
        "keys": {"vk": K.VK, "taken": K.TAKEN, "app": sorted(K.APP), "known": K.KNOWN, "play": sorted(K.PLAY), "calm": sorted(K.CALM)},
        "alerts": {"rules": A.RULES, "fa": A.FA, "groups": A.GROUPS},
    }


def text():
    return json.dumps(tables(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    with open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "tables.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text())
