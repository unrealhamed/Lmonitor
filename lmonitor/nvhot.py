"""GPU hot spot temperature of NVIDIA cards, straight from the driver (NVAPI) - one cheap call.

NVML (what Lmonitor uses for NVIDIA) does not give the hot spot. NVAPI does, through
NvAPI_GPU_ThermalGetSensors (an interface the driver exports but does not document; the same one
LibreHardwareMonitor and other monitoring tools read). Reading the whole card through the sensor
library cost ~50 ms every 2 s, so only this one call is made here.

hot_spot() -> °C or None (no NVIDIA driver, the card does not report it, any error)."""
import ctypes

_ID_QUERY = None
_INIT = 0x0150E828
_ENUM = 0xE5AC921F
_THERMAL = 0x65FE3AAD
_state = {"ok": None, "gpu": None, "fn": None, "mask": None}


class _Sensors(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("mask", ctypes.c_uint32), ("reserved", ctypes.c_int32 * 8),
                ("temperatures", ctypes.c_int32 * 32)]


def _q(lib, fid, restype, *argtypes):
    p = lib.nvapi_QueryInterface(ctypes.c_uint32(fid))
    if not p:
        return None
    return ctypes.CFUNCTYPE(restype, *argtypes)(p)


def _open():
    try:
        lib = ctypes.CDLL("nvapi64.dll")
        lib.nvapi_QueryInterface.restype = ctypes.c_void_p
        lib.nvapi_QueryInterface.argtypes = [ctypes.c_uint32]
        init = _q(lib, _INIT, ctypes.c_int)
        enum = _q(lib, _ENUM, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p * 64), ctypes.POINTER(ctypes.c_uint32))
        fn = _q(lib, _THERMAL, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(_Sensors))
        if not (init and enum and fn) or init() != 0:
            return False
        gpus, n = (ctypes.c_void_p * 64)(), ctypes.c_uint32(0)
        if enum(ctypes.byref(gpus), ctypes.byref(n)) != 0 or n.value < 1:
            return False
        _state.update(gpu=gpus[0], fn=fn)
        # the widest sensor mask the card accepts (LibreHardwareMonitor does the same)
        mask = 0
        for bit in range(32):
            s = _Sensors()
            s.version = ctypes.sizeof(_Sensors) | (2 << 16)
            s.mask = mask | (1 << bit)
            if fn(_state["gpu"], ctypes.byref(s)) != 0:
                break
            mask |= 1 << bit
        _state["mask"] = mask
        return mask & 0b10 != 0                    # index 1 = the hot spot
    except Exception:
        return False


def reset():
    """The graphics driver was restarted: look the card up again at the next reading."""
    _state["ok"] = None


def hot_spot():
    if _state["ok"] is None:
        _state["ok"] = _open()
    if not _state["ok"]:
        return None
    try:
        s = _Sensors()
        s.version = ctypes.sizeof(_Sensors) | (2 << 16)
        s.mask = _state["mask"]
        if _state["fn"](_state["gpu"], ctypes.byref(s)) != 0:
            return None
        v = s.temperatures[1] / 256.0
        return v if 0 < v < 150 else None
    except Exception:
        return None
