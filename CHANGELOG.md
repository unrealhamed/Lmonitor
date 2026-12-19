# Changelog

What changed in each version of Lmonitor, newest first, in short.
The full notes of older versions are in [docs/history/release-notes](docs/history/release-notes/).

## 1.41.0
- Overlay page: one switch and five presets (Minimal, Full, Dashboard, Graph, Custom) with a live preview; the rest under Advanced
- The Card overlay is now called Dashboard; "What the bar shows" is only in Custom (first under Advanced settings), and Custom keeps your picks when you try another overlay
- F9 turns the overlay on and off (every overlay, also the graph one; F10 and "show for a few seconds" are gone); overlays slide in from the nearest screen edge and out again
- Advanced settings is a big button; the graph overlay's Graph 1 / Graph 2 pick moved into Look; the graph overlay has one clean look (the gaming look was removed)
- Home: the overlay and Start with Windows in one box; a click on "Overlay" opens a menu with the bar, dashboard and graph overlay switches
- Settings: Animations are Full or Power saver; Reduce transparency became Lite mode for older PCs (solid panels, nothing moves on its own, half the redraws)
- Share a game as a picture: story or wide, dark or light, English or Persian; copy, save as PNG, the PC model can be hidden
- Tools > Cooling test: five minutes of full load on the processor, the graphics card or both, a score for each,
  named results compared before / after cleaning and each result against the last test of its kind. The processor
  load uses AVX2 multiply-adds (full power; the first build's CRC load drew only 30-40 W); the graphics card load is a
  small Lmonitor window drawing a heavy shader on the game's card (measured on an RTX 4070 laptop: 88-100 %, ~90-100 W).
  While it runs: a time ring, three phases, both parts live and the temperatures over the five minutes
- Game reports say when the graphics card slowed itself down from heat (the NVIDIA driver's own reason)
- Every "--" has a small i: the real reason, and a fix button when there is one
- First start: three short screens (your sensors, pick your overlay, your hotkey)
- A new error can be reported in one click: you read the whole text first and send it yourself
- Laptop drawings: a guide, issue and pull request templates and a validator for new families
- Home is one page (Your PC, or Classic from Settings)
- Overlay page: Style and Density come from the presets; the graph overlay's settings are under Advanced (no tab of its own)
- Dragging the overlay in the preview no longer scrolls the page and leaves it half way (every overlay kind)
- Sessions: the report starts with its name, Compare / Share / more and one coloured line saying how the game went;
  six main numbers (with the hottest the processor and graphics card got); the FPS chart marks every sharp drop and
  the 1% low, and both charts mark where the graphics driver said "slowed by heat"; what was noticed and what would
  likely help are apart; the list sorts sessions by day, colours each one against the game's usual and draws its FPS small
- Switching the overlay type quickly no longer writes an error to error.log (the preview was gone before a late check ran)
- Cooling over time: your first week against your last week (was a month; about 8 days to wait instead of 6 weeks); also on Home > System
- Cooling test: saved tests can be selected and deleted; the Persian hint in the name field is no longer mirrored
- A VPN (Surfshark) and other apps that keep redrawing are no longer recorded as games
- A laptop that reports fewer fans than its family keeps its own drawing (ASUS TUF F15 FX507ZC4)
- Removed: two unused components, the hidden 3D slides and their texts; about 1 MB less Qt files in the build

## 1.40.4
- Cooling over time (Hardware): tells you when the cooling runs hotter than in your PC's first month
- Ask for this drawing: one click opens a ready-made request with your laptop's exact model
- A laptop that is not in the list shows its exact model under the drawing, with a Copy button
- Drives are shown on every PC (read from the storage drivers, no longer missing on slower PCs)
- Drive details: smooth read / write bars in blue and amber
- Lighter: moving parts step about 60 times a second; new Power saver animation setting

## 1.40.3
- Laptops in the list that showed the plain drawing are now recognised
- A model that is not in the list still shows its parts only, with no made-up cooler

## 1.40.2
- 26 laptop families with their own drawing
- No made-up coolers
- A hard disk or SATA SSD is drawn as a 2.5-inch drive
- Labels beside the drawing never cross
- Update check works on older Windows

## 1.40.1
- Home opens at once
- Settings > Read my PC again
- Older laptops were drawn as a desktop PC on Home
- When nothing tells laptop from desktop, Home shows no drawing and says so (it showed a tower)
- A slow start fills in later
- The start animation uses the same rule, so it shows the same kind of computer as Home

## 1.40.0
- A new look: glass panels, a grouped sidebar, a Back button and Ctrl+K page search, Light / Dark / Like Windows
- Graphs: add or hide your own lines, each unit on its own scale
- Hardware: every part with its live readings; a click shows it on the drawing
- Network usage: days, parts of the day, hours and programs
- Your PC: the laptop's cooler drawn with its fin stacks and heat pipes

## 1.31.0
- New overlay design: the Card (FPS with frame time, CPU / GPU load and temperature, RAM)
- The same items, order and warning colors as the bar; the bar stays the default
- A sensor without a reading shows -- instead of an old or guessed value
- Every game can keep its own overlay design

## 1.30.0
- GPU hot spot next to the GPU temperature, when the card reports it
- A program that draws to two windows no longer shows double the FPS
- The overlay's FPS follows the game within about 0.2 s (it was up to a second late)

## 1.29.0
- Why is my PC slow? (PC check and the tray menu): what slows the PC down right now, in plain words
- It names busy programs, a full memory, busy drives, Windows' background work, heat limits and battery saver

## 1.28.2
- FPS keeps up with the game
- Fan speeds in both overlays
- Charts without holes or steps
- Lighter animations
- Desktop map
- The laptop view is unchanged

## 1.28.1
- New logo
- Desktop PCs drawn around the motherboard
- Network usage history
- Signed and mandatory updates

## 1.28.0
- The 3D hardware maps (laptop and desktop), the 3D view switch, the 3D start animation and everything only they used (...
- New map, built around the motherboard
- Case fans as reported
- The power supply is a real part
- The start animation is 2D: the tower lands, powers on, the glass door swings open, the inside powers on, the parts co...
- The drawing follows the model's cooling layout

## 1.27.0
- Home now draws your own laptop or desktop PC with its live numbers next to each part (CPU, graphics card, fans, RAM, ...
- Click a part to look inside it
- Live usage panel on the right
- Battery details
- Fans
- The classic Home is still there (Personalize > Home page)

## 1.22.0
- Redesigned layout (same colors and identity)
- Start with Windows sits next to the Overlay / Graph overlay switches (same setting as in Personalize)
- Smart insights - built only from what Lmonitor measured
- One row per game (never two games in one row) with the number of sessions, total time and whether it runs as usual (i...
- One launch = one session
- Reports

## 1.21.0
- Start with Windows (reported by users)
- error.log stopped for good at 200 KB; now it starts again (the old one is kept once), and lines carry the date
- Run a benchmark (Sessions)
- What limited the frame rate in every report
- The same game over time
- Windows updates appear under "what changed" when comparing sessions

## 1.20.1
- Sessions looked empty when recording was off
- A small internal warning on the Sessions page ("Unable to assign [undefined] to bool")

## 1.20.0
- A report after every game (Sessions)
- Compare two sessions of a game
- Warnings (Hardware page switch, on by default)
- Settings for each game (Overlay page, on by default)
- Honest sensors
- Update notes

## 1.19.1
- Less RAM while Lmonitor sits in the tray
- Graphs fixes
- New README screenshots

## 1.19.0
- New design ("Slate") for every page
- Light and Dark - one design made for both
- New Home
- Simpler Personalize
- *What's new* shows these changes once after the update
- 10 app themes, 17 accents + own hue, 3 corner styles, 6 fonts, 90 % size - too many choices that mostly gave a worse ...

## 1.18.6
- What's new box
- Network usage, easier to read
- Real-time charts showed a hole of about 2 seconds after going from the *Graph overlay* page to another page and back ...

## 1.18.3
- The numbers are Windows' own records (the same ones as Settings > Network > Data usage), written by Windows about onc...
- Lmonitor reads them only while this page is open (a copy takes a few seconds)
- Only real adapters (Wi-Fi, Ethernet, USB tethering) are counted, so traffic through a VPN is not counted twice
- Graph overlay over a game
- Graphs page

## 1.18.0
- Freeze under full load
- MSI Afterburner / RivaTuner
- The Hardware page could freeze the window for up to ~0.5 s under load
- An error at exit (*'MethodObject' object is not callable* in error.log)
- *Start with Windows* no longer freezes the window while Windows' Task Scheduler answers
- Overlays that are switched off no longer check the keyboard 25 times a second

## 1.17.7
- Every chart has two time spans only
- Home fixes
- New screenshots

## 1.17.6
- The window is drawn on the GPU that drives the screen (on most laptops the integrated one), not on the game GPU
- A full-screen game in front stops the window completely (no animation, no updates)
- When Lmonitor is not the window in use it runs at lower priority in Windows' efficiency mode
- The overlay bar no longer resizes itself each time a number gets longer
- Live line charts over the game
- Two overlays (Graph 1 and Graph 2), each with its own charts, place and look

## 1.15.2
- New interface (PySide6 + QML) with a dark, panel-based design
- Home dashboard with CPU / GPU / RAM / Storage cards, status words, a real-time chart and a live overlay preview
- Personalize page
- Sessions, Diagnostics, Optimizer, Storage and Reports pages ported from the classic interface
- Tray icon
- Installer script for the Qt build (build_installer_qt.bat)
