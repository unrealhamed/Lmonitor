# Lmonitor 1.27.0 - "Your PC" Home, 2D and 3D, launch intros

Everything since 1.22.0 (1.22.1 - 1.26.0 were never published on their own).

## Home: "Your PC"
- Home now draws **your own laptop or desktop PC** with its live numbers next to each part (CPU,
  graphics card, fans, RAM, drives, battery or power supply). The layout follows your model family
  or your motherboard size.
- **Click a part** to look inside it: its details, a live chart and a plain tip in the side panel.
  A drive also lists its **partitions** (letter, file system, used / free).
- **Live usage** panel on the right: GPU and CPU cards with a live 60 s chart, RAM, storage, disk
  read / write, network with today's total, the last game session.
- **Battery** details: charge, rate (charging / discharging), now / full / design capacity, health
  and cycles (what the battery reports; "Not reported" instead of a made-up 0).
- **Fans**: ASUS laptop fans are read without administrator rights; the fan chart is continuous.
- The classic Home is still there (Personalize > Home page).

## 3D view (Personalize > 3D view, off by default)
- A real-time 3D model of your laptop or desktop PC (Qt Quick 3D, drawn by the graphics card).
  Turning it on plays the **3D intro**: the PC lands, powers on, opens up (the laptop's keys lift
  away, the desktop's glass door swings open), the parts come apart and it lands on Home.
- On Home the model is live: chips glow with their temperature, fans turn at their real speed.
  **Drag** to turn it, **wheel** to zoom, **double-click** to reset.
- **Click a part** (on the model or its label): it comes out and stays lit, the rest dims, the
  camera closes in, and its facts are in the side panel. Each part has its own opening (the
  laptop's cooler hinges off, RAM tilts out, the M.2 drive springs up, the battery shows its
  cells; the desktop's card turns its fans to you, the cooler and the RAM slide out).
- Every start is 2D; the 3D view is only used when you turn it on, and not with the software
  renderer (no graphics card). Turning it off plays the 2D intro and frees the 3D scene.
- Desktop PCs: the case, glass door, motherboard, RAM, tower cooler, graphics card, case fans,
  cables, RGB, airflow and the exploded view are a port of the design prototype.

## Launch intro
- A short intro at start: the Lmonitor mark, your PC's brand and what was detected
  ("Detected: Laptop / Desktop · model · CPU · GPU"), then the PC lands on Home.
  Personalize > Start animation switches it off. A click or a key skips it.

## Performance
- One clock per window: the 3D scene, labels and charts move together at 30 steps a second on
  Home. Measured on the author's laptop: 3D Home about 35 - 39 % of one CPU core (62 fps), 2D Home
  about 21 %, other pages 2 - 6 %. On a PC without a real graphics card the window uses the
  software renderer (2D only).

## Fixes
- Save as picture works in the installed app; an overlay crash after a game ended was fixed.
- SSD temperature is read without administrator rights.
- A binding loop of the live panel in small windows was fixed.

## Not verified
- The desktop 3D view was tested with simulated desktop hardware on the author's laptop, not on
  a real desktop PC.
