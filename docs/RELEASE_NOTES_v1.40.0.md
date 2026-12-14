# Lmonitor v1.40.0

The whole window was redrawn. Every feature of 1.31.5 is still there; settings and game history are kept on upgrade.

## New
- **Window:** glass panels over a soft background, a sidebar with page groups (Home, Hardware, Graphs, Overlay, Sessions, Tools) and Settings at its foot, a toolbar with Back (also Alt+Left and the mouse back button) and tabs for the pages of a group, page search with Ctrl+K (or Ctrl+F), and the game in front with its FPS at the foot of the sidebar.
- **Settings** (was Personalize): language, which Home opens first, Start with Windows, the start animation, Light / Dark / Like Windows, six accent colors, *Reduce transparency* (solid panels), interface size and animations.
- **Graphs:** one chart you build yourself. Add CPU / GPU temperature, GPU hot spot, CPU / GPU / RAM usage, CPU / GPU power, FPS, download / upload and every fan that reports its speed; hide a line for a moment or remove it. Lines with the same unit share one scale, each other unit gets its own band (temperatures 20-100 °C, usage 0-100 %, power / FPS / network / RPM scaled to the data). Presets: Temperatures, Usage, Power, Gaming, Network, Fan speed. Real time (10 s) or the last minute, both from 4 real readings a second; the lines glide with the screen instead of moving in steps. The same goes for the small charts on Your PC, Classic and Network usage, the graph overlay and the frame-time line of the bar and the card.
- **Hardware:** a list of the parts Windows reports (CPU, GPU, integrated graphics, board, memory, every drive, fans, battery) with live readings; a click opens the part on the Your PC drawing. *This computer* shows the maker and model and how the drawing was made (from the model family, from what the laptop reports, or estimated). Each warning can be switched off on its own (processor or graphics card very hot, memory almost full, frame rate drops), and the two "very hot" temperatures can be set (80-100 °C and 75-95 °C). All earlier detail tabs are below.
- **Your PC:** the ASUS TUF Gaming F15 / F17 / A15 / A17 layout has its heat pipes routed like a real teardown (four pipes bundled between the back fin stacks, a hook beside the processor, one from the left side fins), with fin stacks over the pipes and sealed pipe ends.

- **Your PC:** next to the drawing: this computer, GPU and CPU tiles with their last minute, every part with its reading (a click opens it), and RAM, the latest warning, disk, network and the last game. The laptop cooler is drawn with its exhausts, fin stacks and copper plates. The heatsink temperature is shown as an estimate, and says so.
- **Start animation:** it plays on the app's own background, light in light mode (the stage was black and jumped to white at the end), and turns into Home without a fade.
- **Every page** follows the same design: line icons, the page's controls on the title's line, lists with a switch or a value at the end of each row.
  - *Classic*: a greeting, three tiles, latest warning / network / battery / last game, the drives, suggestions you can click.
  - *Hardware*: one line per part; a click opens its facts and shows it on the drawing. New warnings: a drive almost full, battery wear.
  - *Overlay* and *Graph overlay*: nine places on the screen, or drag the overlay in the preview.
  - *Sessions*: the report with an FPS / temperature chart.
  - *Optimizer*: Gaming, Quiet and Battery saver presets (with the power plans this PC has); Windows game settings can be switched both ways, with three new ones (GPU scheduling, full-screen optimizations, pointer precision). Everything can be undone in History.
  - *Network usage*, *Storage*, *PC check*, *About* redrawn.
- **Your PC:** the heatsink (pipes and fin stacks) opens like every other part; every part of the laptop drawing is easier to see in light mode; temperature, power and clock of the GPU and CPU tiles keep their place; the Disk and RAM rows of the side panel open their part; fans, air and heat move on every frame of the window.
- **Sessions:** one row per game that opens and closes the list of its sessions, as in 1.31.5.
- **Hardware:** larger texts. Every number of the window changes once a second, as in 1.31.5; the lines of the charts still follow every reading.
- **Network usage:** the last 7, 15 or 30 days as a list. A day shows its total, its four parts (late night, morning, afternoon, evening; click one for its hours, and an hour for its programs; 12-hour clock), its busiest hour and its programs.
- **Overlay and Graph overlay:** the preview stays while the overlay is off; *What the bar shows* is grouped by part.
- **Charts:** stronger shading, also under the temperatures of a session.
- **Sessions:** a moment in which the game drew no new frame is a dashed line in the chart (it was a hole).
- **CPU and GPU panels:** the speed of their own fan, where the PC says which fan is whose.
- **Accent colors:** cobalt, lavender, blush, terracotta, mint and petrol.
- **Settings:** interface size from 90 to 130 % in steps of 5; Notifications and Keyboard groups.

## Fixed
- **FPS closer to real time:** the bar follows a game's frames 10 times a second (was 5) and every real change of FPS, Avg, 1% low or frame time is shown with the next reading; each number then stands for about half a second, so it can be read. The bar and the graph overlays show the same FPS and frame time, and the bar no longer steps sideways when a number gets another digit; and FPS charts 8 times (was 4); frames are fetched from Windows more often; the frame-time line and the FPS charts are drawn about 0.3 s less behind.
- **1% low** is now the FPS that 99 % of the newest 3 seconds of frames reach; with fewer than 30 frames it shows `--`. One hitch no longer holds it at a very low number for 10 seconds, and the loading time before a game's first frame no longer counts. (The session reports still use the average of the slowest 1 %.)
- **Avg, 1% low and the frame time keep up:** Avg covers the newest 3 seconds (was 10); both start again when a game comes back to the front, and minutes in which it was minimized no longer count as one frame. The frame time follows every change (it could stand still at low FPS).
- **The frame-time line stays whole:** at very low FPS it broke off and jumped, over and over; switching between a game and another window wiped it. A program that is hardly ever drawn (a chat, an editor) no longer takes the overlay from the game.
- **FPS when PresentMon gives none:** Windows can stop sending the events PresentMon needs (every FPS number was N/A then). Lmonitor notices it within about two seconds (later at once) and reads the frames directly from Windows' present queue. While it does, PresentMon is not started again and again: the numbers stood still for a moment each time.
- Other FPS tools built on PresentMon can no longer end Lmonitor's frame readings by accident: it has a trace session of its own.
- A damaged settings file (a power cut while it was written) no longer resets everything: the last good copy is used. Damaged session or network files are set aside and started anew.
- Switching off the *drive almost full* and *battery worn* warnings is remembered after a restart.
- Updates work when the Windows user name or folder has Persian, Cyrillic or other letters. An installer without a checksum is never run, and downloads are kept where only administrators can write.
- After a graphics driver update the NVIDIA readings come back by themselves (they stayed N/A until a restart).
- Readings that stop are shown as `--` instead of the last number. "Temperature is normal" and "running without limits" are only said when that was really read.
- Drive, board and device names with special letters are read correctly; on some Windows languages nothing was detected.
- PresentMon's trace session ends with Lmonitor, also after a crash.
- Laptops whose maker left the case type open are no longer drawn as a tower. A laptop Lmonitor does not know shows `?` places instead of fans until a fan speed is read; the inside view has as many fans as the model. The desktop drawing says that places are not measured. Memory modules of different sizes are listed as they are, soldered memory is called soldered.
- Windows' battery saver: the drawings move 30 times a second.
- Persian: mixed Persian / English lines under the drawing and on Hardware keep their order.

- The license texts of all libraries inside (LGPL, GPL, MPL, Apache, BSD, MIT) are installed in the `licenses` folder; Setup removes library files that only older versions used.

## Not changed
- The sensors, storage cleanup, the PC check, the updater and the installer work as in 1.31.5.

## Requirements
- Windows 10 (version 1809) or 11, 64-bit, with administrator rights (Lmonitor reads sensors).
- The PawnIO driver (offered by Setup) for CPU temperature and power.
- Tested on one laptop (Windows 11, Core i7-12700H, RTX 4070 Laptop, ASUS TUF F15). AMD and Intel graphics, desktop PCs and other laptops were only checked with simulated hardware.

## Known limits
- The installer is not signed with a code-signing certificate, so Windows SmartScreen may warn.
- Which parts are drawn comes from your PC; where they sit is typical for the model family, not measured.
- A laptop's own fans are only reported on ASUS models (and where the sensor library finds them).
