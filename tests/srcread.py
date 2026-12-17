"""Shared by the tests: the engine's source as one text (1.40.3: engine.py became the package
lmonitor/engine/, one file per subject; tests that look for a line in the engine search all parts)."""
import glob
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def engine_source():
    parts = sorted(glob.glob(os.path.join(ROOT, "lmonitor", "engine", "*.py")))
    return "\n".join(open(p, encoding="utf-8").read() for p in parts)
