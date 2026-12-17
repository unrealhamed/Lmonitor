# Lmonitor 1.40.3

Download `Lmonitor_Setup_1.40.3.exe` below. Windows 10 (1809 or newer) / 11, 64-bit, administrator rights.
This is a required update: 1.40.x installs it by itself.

## New
- **Cooling over time** (Hardware): is the cooling still as good as in the PC's first month? Not one
  game decides: every game of 10 minutes or longer is compared with the first month's sessions at about
  the same power (within 12 %) and the same load (within 15 points), from any game - the same watts at a
  higher temperature means the heat leaves worse. The middle of at least 4 such comparisons from the
  last month decides "as before", "a little warmer" or "runs hotter"; at 6° or more Home suggests
  cleaning the fans and new thermal paste. The points are kept in cooling.json (the session list keeps
  only the newest 200).
- **Ask for this drawing**: next to the model of a laptop that is not in the list, one click opens a
  ready-made GitHub issue with its model, processor and graphics card (you see it and send it yourself).
- When the inside of your laptop is not in Lmonitor's list yet, its exact model (maker, model and
  board, as the firmware names them) is written under the drawing, with a Copy button.

## Fixed
- Drive details (NVMe, SATA SSD, hard disk): the read / write bars slide instead of jumping at each
  reading, and read / write are blue / amber like on Home.
- No SSD or hard disk was shown on some slower PCs, neither on Home nor on Hardware: Windows'
  storage list (Get-PhysicalDisk) took longer than Lmonitor waited. The drives are now read from
  the storage drivers themselves, in a few milliseconds: NVMe, SATA SSD and hard disks, their size
  and their drive letters. Windows' health of each drive is added a moment later.
- The first reading of your PC is much faster: one PowerShell instead of seven one after another,
  and no slow processor query (the CPU's name comes from the registry).
- Laptops in the list that showed the plain drawing are now recognised. Only one year of some
  models was known: for example the HP Victus 15 was known as 15-fb0 only, so a 15-fa0, 15-fa1 or
  15-fb1 showed the plain drawing. Every year that shares the same inside is now recognised:
  - HP Victus 15 (15-fa, 15-fb), HP Pavilion 15 (15-eg, 15-eh), HP 15s (15s-eq, 15s-fq)
  - Lenovo IdeaPad 3 15 (2021: 15ITL6, 15ALC6; 2022: 15IAU7, 15ABA7, 15AMN7)
  - Dell Inspiron 15 3500, Dell G15 5515, Dell G15 5530 / 5535
  - Acer Nitro 5 AN515-45, Acer Aspire 5 A515-43 / A515-55
- A model that is not in the list still shows its parts only, with no made-up cooler.

## Lighter
- Moving things (fans, air, live lines) step about 60 times a second instead of on every frame of the screen:
  on a 144 Hz screen Home used ~3.7 % of the processor, now ~1.6-1.9 %; Graphs ~1.9 % -> ~0.5-0.95 %.
- While a game is recorded, the Sessions page no longer rebuilds its whole list every second.
- The tool pages (Sessions, Optimizer, Storage, PC check) stop looking for changes while the window is hidden,
  minimized or behind a game.
- The overlay bar's timer runs once a second instead of 25 times when F9 is not used.
- Fixed a binding loop in the start animation.

## Under the hood
- The engine (one 8,500-line file) is now a package with one file per subject (sensors, FPS, network,
  sessions, optimizer, reports ...). Nothing changes for you; fixes and new features can be made faster
  and with less risk.
