"""Collects the license texts of the Python libraries inside the program, next to docs/licenses/NOTICES.txt.

usage: python tools/collect_licenses.py <folder>"""
import importlib.metadata as md
import os
import shutil
import sys

LIBS = ("psutil", "pythonnet", "clr_loader", "nvidia-ml-py", "PySide6_Essentials", "shiboken6", "cffi", "pycparser", "pyinstaller", "certifi")


def main(folder):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(root, "docs", "licenses", "NOTICES.txt"), folder)
    shutil.copy(os.path.join(root, "LICENSE"), os.path.join(folder, "Lmonitor-LICENSE.txt"))
    for f in sorted(os.listdir(os.path.join(root, "docs", "licenses"))):        # the GPL 3 the LGPL of Qt / PySide6 builds on
        shutil.copy(os.path.join(root, "docs", "licenses", f), folder)
    py = os.path.join(sys.base_prefix, "LICENSE.txt")
    if os.path.isfile(py):
        shutil.copy(py, os.path.join(folder, "Python-LICENSE.txt"))
    for lib in LIBS:
        try:
            dist = md.distribution(lib)
        except md.PackageNotFoundError:
            continue
        for f in dist.files or []:
            n = f.name.lower()
            if n.startswith(("license", "copying", "notice", "lgpl", "gpl")) and not n.endswith((".py", ".pyc")) and "commercial" not in n:
                src = str(dist.locate_file(f))
                if os.path.isfile(src):
                    shutil.copy(src, os.path.join(folder, "%s-%s%s" % (lib, dist.version, "-" + f.name)))
    print("licenses: %d files" % len(os.listdir(folder)))


if __name__ == "__main__":
    main(sys.argv[1])
