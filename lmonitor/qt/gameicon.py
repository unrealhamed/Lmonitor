"""The picture of a game's own program file (1.42.0: Sessions), read by Windows and shown by components/GameArt.qml.

image://gameicon/<exe>: drawn on Qt's image thread, never on the window's; a program that is not found gives an empty 1 x 1 picture
and the tile keeps its letter. Nothing is saved or downloaded."""
import ctypes
from ctypes import wintypes
from urllib.parse import unquote

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider


def read_icon(path, size=64):
    """The program's icon as a QImage, or None."""
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.PrivateExtractIconsW.argtypes = (wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.POINTER(wintypes.HICON),
                                       ctypes.POINTER(wintypes.UINT), wintypes.UINT, wintypes.UINT)
    u.PrivateExtractIconsW.restype = wintypes.UINT
    u.DestroyIcon.argtypes = (wintypes.HICON,)
    h, ident = wintypes.HICON(), wintypes.UINT()
    n = u.PrivateExtractIconsW(path, 0, size, size, ctypes.byref(h), ctypes.byref(ident), 1, 0)
    if n in (0, 0xFFFFFFFF) or not h.value:
        return None
    try:
        img = QImage.fromHICON(h.value)
        return None if img.isNull() else img.copy()
    finally:
        u.DestroyIcon(h)


class GameIcons(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._known = {}

    def requestImage(self, ident, size, _requested):
        exe = unquote(ident).lower()
        img = self._known.get(exe)
        if img is None:
            try:
                from lmonitor.engine.sessions import known_program_path
                path = known_program_path(exe)
                img = read_icon(path) if path else None
            except Exception:
                from lmonitor.engine import Logger
                Logger.error("game icon")
            if img is None:
                img = QImage(1, 1, QImage.Format.Format_ARGB32)
                img.fill(Qt.GlobalColor.transparent)
            self._known[exe] = img
        size.setWidth(img.width())
        size.setHeight(img.height())
        return img
