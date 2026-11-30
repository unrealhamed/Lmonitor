"""The partitions of each physical drive (Windows' storage API), for the drive's details panel.

Read with one PowerShell call (about 2 s) on a background thread and kept; read again when a drive's
panel is opened and the list is older than STALE seconds, so added / removed / resized partitions
show up. The free space of partitions with a drive letter comes from psutil at the moment it is
asked (cheap, always current). A partition is tied to its drive by Windows' disk number - the same
number the drive list uses - so another drive's partitions never mix in.
Unknown values are None (shown as a dash), never 0: an EFI or reserved partition often has no
readable volume, which is "not reported", not "empty"."""
import json
import os
import subprocess
import threading
import time

import psutil

SCRIPT = (
    "Get-Partition -ErrorAction SilentlyContinue | ForEach-Object {"
    " $v = $_ | Get-Volume -ErrorAction SilentlyContinue;"
    " [pscustomobject]@{d=$_.DiskNumber; n=$_.PartitionNumber; l=\"$($_.DriveLetter)\"; s=$_.Size;"
    " t=\"$($_.Type)\"; sys=$_.IsSystem; boot=$_.IsBoot; lab=$v.FileSystemLabel; fs=$v.FileSystem;"
    " free=$v.SizeRemaining; vs=$v.Size} } | ConvertTo-Json -Compress")
STALE = 15.0
KINDS = {"System": "efi", "Reserved": "msr", "Recovery": "recovery", "Basic": "data", "IFS": "data",
         "FAT32": "data", "Unknown": "other"}


def parse(rows):
    """PowerShell rows -> {disk id: [partition, ...]} (sorted by partition number)."""
    out = {}
    for r in rows or []:
        try:
            disk = str(int(r.get("d")))
        except (TypeError, ValueError):
            continue
        letter = (r.get("l") or "").strip().rstrip(":")
        letter = letter if len(letter) == 1 and letter.isalpha() else ""
        size = r.get("vs") or r.get("s")
        free = r.get("free")
        kind = KINDS.get(str(r.get("t") or ""), "other")
        if letter:
            kind = "data"
        out.setdefault(disk, []).append({
            "n": r.get("n"), "letter": letter + ":" if letter else "", "label": (r.get("lab") or "").strip(),
            "fs": (r.get("fs") or "").strip(), "kind": kind,
            "size": int(size) if isinstance(size, (int, float)) and size > 0 else None,
            "free": int(free) if isinstance(free, (int, float)) and free >= 0 and (r.get("fs") or "") else None,
            "system": bool(r.get("sys")), "boot": bool(r.get("boot"))})
    for v in out.values():
        v.sort(key=lambda p: (p["n"] if isinstance(p["n"], int) else 99))
    return out


def read(timeout=20):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                           capture_output=True, stdin=subprocess.DEVNULL, text=True, timeout=timeout,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        data = json.loads(r.stdout.strip() or "[]")
        return parse(data if isinstance(data, list) else [data])
    except Exception:
        return None


def live_free(parts):
    """The partitions with a drive letter: free / used now (psutil), others as read."""
    out = []
    for p in parts:
        q = dict(p)
        if p["letter"]:
            try:
                u = psutil.disk_usage(p["letter"] + "\\")
                q["size"], q["free"] = int(u.total), int(u.free)
            except Exception:
                pass
        q["used"] = q["size"] - q["free"] if q["size"] is not None and q["free"] is not None else None
        q["pct"] = round(q["used"] / q["size"] * 100) if q["used"] is not None and q["size"] else None
        out.append(q)
    return out


class Partitions:
    """The cache: get(disk) never waits; refresh() reads again on a thread when stale."""

    def __init__(self, on_change=None):
        self._data, self._at, self._busy = None, 0.0, False
        self.on_change = on_change
        self._lock = threading.Lock()

    def refresh(self, force=False):
        with self._lock:
            if self._busy or (not force and self._data is not None and time.time() - self._at < STALE):
                return
            self._busy = True

        def work():
            got = read()
            with self._lock:
                changed = got is not None and got != self._data
                if got is not None:
                    self._data, self._at = got, time.time()
                self._busy = False
            if changed and self.on_change:
                self.on_change()
        threading.Thread(target=work, name="partitions", daemon=True).start()

    def all(self):
        """{disk id: [partition with live free / used / pct]} or None while the first read runs."""
        d = self._data
        if d is None:
            return None
        return {k: live_free(v) for k, v in d.items()}
