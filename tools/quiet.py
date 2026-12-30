"""python tools/quiet.py <program> [...]: runs it (and all it starts) on two threads of the processor with the lowest priority, so that tests never slow down the person at this PC."""
import ctypes
import subprocess
import sys

k = ctypes.WinDLL("kernel32")
k.GetCurrentProcess.restype = ctypes.c_void_p
me, mask, every = ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_size_t(), ctypes.c_size_t()
k.GetProcessAffinityMask(me, ctypes.byref(mask), ctypes.byref(every))
two = [1 << i for i in range(64) if every.value >> i & 1][-2:]
if not (k.SetProcessAffinityMask(me, ctypes.c_size_t(sum(two))) and k.SetPriorityClass(me, 0x40)):
    sys.exit("quiet: Windows refused")
sys.exit(subprocess.call(sys.argv[1:]))
