"""The cooling test's graphics card load (1.41.0): Lmonitor's own small window, in its own process.

Started by engine.GpuLoad as `Lmonitor.exe --gpu-load <seconds> <Lmonitor's pid>` (from source:
`python -m lmonitor.qt.gpuload --gpu-load ...`). It draws qml/GpuLoad.qml on the graphics card with the
most own memory (on a laptop with two GPUs: the game's card, not the one the screen is wired to), and
ends itself after <seconds> or as soon as Lmonitor is gone. It only draws - no setting of the card or
of Windows is touched.

The shader: qml/gpuload.frag, compiled with
  <PySide6>/qsb.exe --glsl "100 es,120,150" --hlsl 50 --msl 12 -o gpuload.frag.qsb gpuload.frag
"""
import os
import sys


def pick_adapter():
    """Index (DXGI order) of the real graphics card with the most own video memory, or None."""
    from lmonitor.qt import gpu_pick
    mem = gpu_pick.adapter_memory()
    best, most = None, -1
    for i, name, vendor, _screen, software in gpu_pick.adapters():
        if software or vendor == 0x1414:            # Microsoft's software adapter
            continue
        m = mem.get(name.strip(), 0)
        if m > most:
            best, most, best_name = i, m, name.strip()
    return (best, best_name) if best is not None else (None, "")


def _parent_alive(pid):
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)      # SYNCHRONIZE
    if not h:
        return False
    try:
        return k32.WaitForSingleObject(h, 0) == 0x102  # WAIT_TIMEOUT: still running
    finally:
        k32.CloseHandle(h)


def run(argv):
    import time
    i = argv.index("--gpu-load")
    limit = float(argv[i + 1]) if len(argv) > i + 1 else 300
    parent = int(argv[i + 2]) if len(argv) > i + 2 else 0
    end = time.monotonic() + max(5.0, min(limit, 86400.0))
    try:
        idx, name = pick_adapter()
    except Exception:
        idx, name = None, ""
    if idx is not None:
        os.environ["QT_D3D_ADAPTER_INDEX"] = str(idx)
    os.environ.pop("QT_QUICK_BACKEND", None)
    from PySide6.QtCore import Qt, QTimer, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuick import QQuickView, QQuickWindow, QSGRendererInterface
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Direct3D11)
    # Four pictures wait in line: with Qt's own two the card stood still for a moment between them, and its power went up
    # and down (measured in the app: 73-86 W, now an even 95 W). A change here needs a new CoolingSmart.GPU_LOAD.
    os.environ["QT_D3D_MAX_FRAME_LATENCY"] = "4"
    os.environ.pop("QSG_RENDER_LOOP", None)             # the load draws as often as it can (Lmonitor itself: qt/pace.py)
    app = QGuiApplication([sys.argv[0]])
    fa = False
    try:
        import json                                      # read only, without loading the engine
        with open(os.path.join(os.environ.get("APPDATA", ""), "Lmonitor", "settings.json"), encoding="utf-8") as f:
            fa = json.load(f).get("language") == "fa"
    except Exception:
        pass
    view = QQuickView()
    view.setTitle("Lmonitor - cooling test")
    view.rootContext().setContextProperty("gpuName", name or "graphics card")
    view.rootContext().setContextProperty("fa", fa)
    view.setFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                  | Qt.WindowType.WindowDoesNotAcceptFocus)
    view.setSource(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "GpuLoad.qml")))
    if view.status() == QQuickView.Status.Error:
        return 2
    geo = app.primaryScreen().availableGeometry()
    view.setPosition(geo.right() - view.width() - 24, geo.bottom() - view.height() - 24)
    view.show()

    def check():
        if time.monotonic() >= end or (parent and not _parent_alive(parent)):
            app.quit()
    t = QTimer()
    t.timeout.connect(check)
    t.start(1000)
    return app.exec()


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    raise SystemExit(run(sys.argv))
