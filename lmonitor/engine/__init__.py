"""Lmonitor engine: everything that reads the PC and keeps state.

No window code lives here. The Qt window (lmonitor/qt) uses these classes.
Dependency rule: the engine never imports a UI module.

1.40.4: engine.py (8500 lines) was split into parts by subject; every name is still here,
"from lmonitor.engine import X" / "E.X" work as before. Where each part lives:
  base.py    Paths, theme, logging, settings, PowerShell and file helpers: what every other part uses.
  winapi.py  Windows API calls (ctypes) and the sensor library host (LibreHardwareMonitor).
  readers.py CPU / GPU / memory readers, RivaTuner, autostart, processes, safe mode, child jobs.
  fps.py     Frames: Windows' present queue and the FPS monitor (PresentMon).
  appinfo.py What's new, the app's version and links, value formatting, system info (drives, drivers, battery).
  network.py Drive activity, network adapters and Windows' network usage database (ESE).
  sensors.py Drive temperatures, ASUS fans, the battery and the sensor reader.
  gameoptions.py The graphics settings of an offline game, read from its own settings file (1.42.0).
  coresessions.py  Sessions the C++ core recorded: worked out when the window sees them (1.45.0).
  qr.py      The QR code of "Lmonitor on your phone" (1.45.0).
  sessions.py Game sessions: store, analyzer, recorder, view, alerts, baseline, insights, report.
  diag.py    Diagnostics: scans, collector, analyzer, runner.
  optimizer.py Registry, startup, power plans, game settings, cleaning, the optimizer and storage.
  reports.py Report building and the saved reports.
  telemetry.py Telemetry (the sampler), CPU load, card status, calm numbers and the overlay model.
  coolingtest.py The cooling test (1.41.0): a bounded load on the processor / graphics card and its result.
  overlaywatch.py What is off right now, for the overlays' one orange alarm (1.43.0).
  overlaysample.py The fixed sample numbers and lines of the Overlay page's previews (1.41.1).
  coolingsmart.py What a cooling test means (1.41.1): the check before it, plateau, heat or power limit, score, like with like.
  coolingmarks.py Marks on the chart of a cooling test, by hand and by itself, and what each did (1.44.0).
  coolingview.py The numbers and the one sentence around the cooling test's chart (1.43.0).
"""
import atexit
import ctypes
import functools
import json
import os
import re
import sqlite3
import struct
import subprocess
import sys
import textwrap
import heapq
import threading
import time
import traceback
import zlib
from collections import deque
from collections import namedtuple
from copy import deepcopy
from ctypes import wintypes
import psutil
try:
    import pynvml
except Exception:
    pynvml = None
from lmonitor.engine.base import (proposals, 
    Hud, Logger, Metrics, OEM, OverlayPresets, PS_UTF8, Paths,
    Settings, Theme, Thresholds, db_open, powershell,
    sys32, write_file)
from lmonitor.engine.winapi import (
    HW_LOCK, LibreHardwareHost, WinApi, hw_locked)
from lmonitor.engine.readers import (
    Autostart, BackgroundReader, ChildJob, CpuReader, GpuReader, MemoryReader,
    RivaTuner, SafeMode, _ProcEntry, process_names, process_usage)
from lmonitor.engine.fps import (
    FpsMonitor, PresentQueue)
from lmonitor.engine.appinfo import (
    AppInfo, SystemInfo, WhatsNew, fmt_net, fmt_rate, fmt_size,
    fmt_value)
from lmonitor.engine.network import (
    EseReader, IF_KIND, IfInfo, NetMeter, NetUsage, NetworkReader,
    StorageReader, _ColumnDef, _IfRow2, interface_table)
from lmonitor.engine.sensors import (
    AsusFans, BatteryReader, DriveTemps, SensorReader, battery_pct)
from lmonitor.engine.gameoptions import GameOptions
from lmonitor.engine.sessions import (
    CoolingTrend, Alerts, Baseline, Insights, SessionAnalyzer, SessionRecorder, SessionReport, SessionSmart, screen_hz,
    SessionStore, SessionView, never_game, windows_build)
from lmonitor.engine.coresessions import CoreRecorder, CoreSessions
from lmonitor.engine.watch import ProgramReport, ProgramWatch
from lmonitor.engine.diag import (
    DiagAnalyzer, DiagCollector, DiagRunner, Missing, ScanStore)
from lmonitor.engine.optimizer import (
    ChangeLog, GameSettings, Optimizer, PowerManager, Reg, SlowdownCheck,
    StartupManager, Storage, StorageCleaner, StorageGuard, TempCleaner)
from lmonitor.engine.reports import (
    ErrorReport, PartGrades, PartsHistory, ReportBuilder, Reports)
from lmonitor.engine.telemetry import (
    CalmNumbers, CpuLoad, OverlayModel, Telemetry, pretty_name)
from lmonitor.engine.overlaysample import OverlaySample
from lmonitor.engine.overlaywatch import OverlayWatch
from lmonitor.engine.coolingsmart import CoolingSmart, Precheck, power_mode
from lmonitor.engine.coolingview import CoolingView, CoolingWhy
from lmonitor.engine.coolingmarks import CoolingMarks
from lmonitor.engine.coolingtest import (
    CoolingTest, CpuLoad5, FmaKernel, GpuLoad, on_battery)
from lmonitor.engine import (base, winapi, readers, fps, appinfo, network, sensors, gameoptions, sessions, coresessions, watch, diag, optimizer, reports, telemetry,
                             overlaysample, overlaywatch, coolingsmart, coolingmarks, coolingview, coolingtest)

_PARTS = (base, winapi, readers, fps, appinfo, network, sensors, gameoptions, sessions, coresessions, watch, diag, optimizer, reports, telemetry, overlaysample, overlaywatch, coolingsmart, coolingmarks, coolingview, coolingtest,)


def _patch(name, value):
    """Tests: put a stand-in (a clock, NVML, a reader class) in every part that uses the name, and
    here. Since 1.40.4 the engine is several modules: "E.time = fake" alone reaches none of them."""
    globals()[name] = value
    for m in _PARTS:
        if name in vars(m):
            setattr(m, name, value)
