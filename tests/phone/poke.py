"""Sets one of the core's named events: python poke.py LmonitorPhoneX"""
import ctypes
import sys
k = ctypes.WinDLL("kernel32")
k.OpenEventW.restype = ctypes.c_void_p
h = k.OpenEventW(2, False, "Local\\" + sys.argv[1])
if h:
    k.SetEvent(ctypes.c_void_p(h))
sys.exit(0 if h else 1)
