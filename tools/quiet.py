"""python tools/quiet.py [-N] <program> [...]: runs it (and all it starts) on two threads of the processor (or N, a third at most) with the lowest priority, so that tests never slow down the person at this PC."""
import ctypes
import subprocess
import sys

k = ctypes.WinDLL("kernel32")
k.GetCurrentProcess.restype = ctypes.c_void_p
me, mask, every = ctypes.c_void_p(k.GetCurrentProcess()), ctypes.c_size_t(), ctypes.c_size_t()
k.GetProcessAffinityMask(me, ctypes.byref(mask), ctypes.byref(every))
args = sys.argv[1:]
n = int(args.pop(0)[1:]) if args and args[0][:1] == "-" else 2
free = [1 << i for i in range(64) if every.value >> i & 1]
two = free[-max(2, min(n, len(free) // 3)):]
if not (k.SetProcessAffinityMask(me, ctypes.c_size_t(sum(two))) and k.SetPriorityClass(me, 0x40)):
    sys.exit("quiet: Windows refused")
sys.exit(subprocess.call(args))
