"""A pretended required update, to look at its download screen. Only from source, never in the built app:

    set LMONITOR_UPDATE_SIM=slow      40 KB/s, never fails
    set LMONITOR_UPDATE_SIM=stall     fast, 25 s without a byte, then fast again (slow and back to normal), at the end a bad file
    set LMONITOR_UPDATE_SIM=lost      the connection breaks at 18 %
    set LMONITOR_UPDATE_SIM=offline   no connection at all
    set LMONITOR_UPDATE_SIM=bad       everything arrives, but it is not the signed file
    python tools/dev.py run           then press "Update now"

The app's own downloader does the work; only the network is pretended. The checksum never fits, so nothing is ever installed."""
import tempfile
import time

SIZE = 36 * 1024 * 1024


class Body:
    def __init__(self, mode):
        self.mode, self.done, self.rested = mode, 0, False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n):
        if self.done >= SIZE:
            return b""
        if self.mode == "lost" and self.done >= SIZE * 0.18:
            raise ConnectionResetError("simulated: the connection was lost")
        if self.mode == "stall" and self.done >= SIZE * 0.4 and not self.rested:
            self.rested = True
            time.sleep(25)
        time.sleep(n / (40 * 1024 if self.mode == "slow" else 3 * 1024 * 1024))
        n = min(n, SIZE - self.done)
        self.done += n
        return bytes(n)


def start(bridge, mode):
    def opener(req, timeout=None):
        if mode == "offline":
            raise ConnectionError("simulated: no connection")
        return Body(mode)
    bridge._sim = {"opener": opener, "folder": tempfile.mkdtemp(prefix="lmonitor_sim_")}
    bridge._info = {"version": "9.9.9", "name": "Lmonitor_Setup_9.9.9.exe", "size": SIZE, "sha256": "0" * 64, "mandatory": True, "signed": True,
                    "url": "https://github.com/simulated", "page": "", "reason_en": "", "reason_fa": ""}
    bridge._upd = bridge._mandatory_state("available")
