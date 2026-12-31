<p align="right"><b>English</b> · <a href="README.fa.md">فارسی</a></p>

<p align="center">
  <img src="docs/brand/lmonitor-logo-128.png" width="96" alt="Lmonitor logo">
</p>

<h1 align="center">Lmonitor</h1>

<p align="center"><b>See what is really happening inside your laptop or PC - drawn part by part, live, and over your games.</b></p>

<p align="center"><a href="https://unrealhamed.github.io/Lmonitor/"><b>Website: unrealhamed.github.io/Lmonitor</b></a></p>

<p align="center">
  <a href="https://github.com/unrealhamed/Lmonitor/releases"><img src="https://img.shields.io/github/v/release/unrealhamed/Lmonitor?include_prereleases&label=download&color=2f6fed" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/status-beta-f0a030" alt="Beta">
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6" alt="Windows 10 and 11">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/unrealhamed/Lmonitor" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/language-English%20%7C%20Persian-555" alt="English and Persian">
</p>

<p align="center">
  <img src="docs/screenshots/hero-intro.gif" width="900" alt="Lmonitor starting: the logo, the laptop's brand, the laptop opens and its cooling is drawn with live numbers on the Home page">
</p>

> **Beta:** Lmonitor is in beta: updates may come often and without much notice.

## Why Lmonitor

- **Your own PC, drawn.** Home draws your laptop's real cooling layout - fans, heat pipes, CPU, GPU, memory, drive, battery - with the live number on each part. Click the processor, graphics card, RAM, a drive, the battery or a fan and it opens in layers. On a desktop PC many graphics cards are drawn like the real one.
- **An overlay in one click.** Pick Simple, Custom, Dashboard or Graph and see it before you play: FPS, 1% low, frame time, temperatures, power, clocks and fans over your game. F9, or any key you like, shows and hides it; the same key with Ctrl changes its look.
- **Your PC on your phone.** FPS, temperatures, charts and the live map beside you while you play, over your own Wi-Fi: a small app for Android, a page in the browser for iPhone. One QR code, no account, no internet. "I just had lag" marks the moment with one tap, and the report after the game says what happened there.
- **Share a game as a picture.** A clean card with your real FPS, lows, frame-time line and temperatures - story or wide, dark or light, English or Persian. Nothing is uploaded.
- **A cooling test that knows when it is done.** It ends by itself when the temperature stands still. Run it before and after cleaning your laptop and compare: temperature, clock held or lost, and a plain verdict. It only reads - it never touches fans or clocks.
- **Know when it slowed down from heat.** The graphics driver's own "slowed down by heat" is recorded in every game and said in plain words, with what to do.
- **"Why is my PC slow?"** A few seconds of watching, then plain words: which program, heat limit or Windows background job is slowing the PC right now.
- **A report for every game.** Average FPS, 1% and 0.1% lows, temperatures and what limited the frame rate: an FPS lock, the graphics card, the processor, power or heat. When an FPS lock holds the game, it says what your PC could reach without it, from your own sessions. Compare up to five sessions side by side.
- **Watch any program.** Not a game? Pick an open program and see how much of the processor and memory it really uses.
- **A grade for every part.** PC check gives the processor, graphics card, memory, storage, fans and battery an A, B or C from what Lmonitor already measured, says why, and offers one thing to do.
- **Light, free and open source.** What stays on while you play is a small program written in C++: about **36 MB** of memory beside a 15-minute game (1.44.0: about 300 MB). The window is only in memory while it is open. English and Persian, light and dark.

## Screenshots

<p align="center"><img src="docs/screenshots/look-inside.gif" width="900" alt="The graphics card, the RAM and the drive open in layers out of the laptop's drawing"><br><sub><b>Look inside</b> - click a part and it opens in layers</sub></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/home-en.png" alt="Home: the laptop drawn with live numbers"><br><sub><b>Home</b> - your laptop drawn with live numbers on every part</sub></td>
    <td width="50%"><img src="docs/screenshots/part-gpu-en.png" alt="A part opened"><br><sub><b>Graphics card, opened</b> - its layers with live numbers and a plain tip</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/overlay-settings-en.png" alt="The Overlay page with its four looks"><br><sub><b>Four overlays</b> - Simple, Custom, Dashboard and Graph (sample numbers)</sub></td>
    <td><img src="docs/screenshots/sessions-en.png" alt="A game session report"><br><sub><b>Sessions</b> - a real game report with what limited the frame rate</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/phone-en.png" alt="Lmonitor on a phone: Home, the map, the session and the second screen"><br><sub><b>On your phone</b> - Home, map, session and second screen (sample numbers)</sub></td>
    <td><img src="docs/screenshots/phone-page-en.png" alt="The Phone page with its two QR codes"><br><sub><b>Settings > Phone</b> - scan and connected (sample codes)</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/hardware-en.png" alt="Hardware page"><br><sub><b>Hardware</b> - every part with its numbers, and warnings</sub></td>
    <td><img src="docs/screenshots/graphs-en.png" alt="Graphs"><br><sub><b>Graphs</b> - add the lines you want, each unit on its own scale</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/pc-check-en.png" alt="PC check"><br><sub><b>PC check</b> - every part graded, with the reason</sub></td>
    <td><img src="docs/screenshots/home-light-en.png" alt="Home in light mode"><br><sub><b>Light mode</b> - or dark, or like Windows</sub></td>
  </tr>
</table>

<details>
<summary>More screenshots</summary>

| | |
|---|---|
| ![Overlay card](docs/screenshots/overlay-card-game.png) <br><sub>Overlay <b>Dashboard</b></sub> | ![Graph overlay](docs/screenshots/overlay-hud-game.png) <br><sub><b>Graph overlay</b> - live charts over the game</sub> |
| ![Network usage](docs/screenshots/network-usage-en.png) <br><sub><b>Network usage</b> per day, part of the day and program</sub> | ![Settings](docs/screenshots/settings-en.png) <br><sub><b>Settings</b> - language, look, animations (Full / Power saver), Lite mode for older PCs</sub> |
| ![Custom overlay](docs/screenshots/overlay-custom-game.png) <br><sub>Overlay <b>Custom</b> - one line with the numbers you pick</sub> | ![PC cooling](docs/screenshots/pc-cooling-en.png) <br><sub><b>PC cooling</b> - the cooling test, and does the PC still cool as in its first week</sub> |
| ![RAM opened](docs/screenshots/part-ram-en.png) <br><sub><b>RAM, opened</b> - which programs fill it</sub> | ![Desktop PC](docs/screenshots/home-desktop-en.png) <br><sub><b>Desktop PC</b> (sample parts)</sub> |
| ![Compare](docs/screenshots/compare-en.png) <br><sub><b>Compare</b> sessions of a game side by side</sub> | ![Guided tour](docs/screenshots/tour-en.png) <br><sub>A short <b>guided tour</b> for the first start</sub> |

Screenshots from Lmonitor 1.47.0 (the graphs: 1.45.0, the overlays on the whole screen: 1.43.0) on the author's laptop (ASUS TUF Gaming F15, RTX 4070 Laptop, Core i7-12700H), with administrator rights and real readings, plugged in. Some program names are covered. The Overlay page and the phone show sample numbers, and the desktop PC is a sample. The three pictures with the overlay on the whole screen show a full-screen test scene instead of a game; its FPS is the scene's own.
</details>

## Download and install

<p><a href="https://github.com/unrealhamed/Lmonitor/releases"><b>⬇ Download the latest Lmonitor</b></a> - <code>Lmonitor_Setup_x.y.z.exe</code></p>

1. Run the installer. Keep **Install the PawnIO driver** ticked (it is only offered when PawnIO is not installed yet).
2. Choose **Yes** when Windows asks for administrator rights. After that Lmonitor opens without asking each time; you can turn this off in *Settings > Open without asking*.
3. Updates: Lmonitor tells you when a new version is out. Your settings and game history are kept.

### On your phone

1. In Lmonitor on the PC open **Settings > Phone** and turn it on. PC and phone must be on the same network.
2. **Android:** scan the **small** code with the phone's camera to get the app from your own PC, then scan the **big** code inside the app. Android asks once whether you allow the installation, because the app does not come from a store.
3. **iPhone:** choose *iPhone* there and scan the code with the camera; the page opens in the browser and can go to the Home Screen.

<p align="center"><img src="docs/screenshots/phone-app-en.gif" width="270" alt="The phone app: Home, the map and the charts move with the PC (sample numbers)"></p>

A VPN on the phone is fine as long as it leaves your home network alone; if it does not, the app says so.

**Requirements:** Windows 10 (1809 or newer) or 11, 64-bit. The phone app: Android 8 or newer.

**Why administrator rights?** Windows only lets programs with administrator rights read the hardware sensors (CPU temperature and power) and the frame timings that FPS is measured from.

## FAQ

<details>
<summary><b>My antivirus or SmartScreen warns about the installer</b></summary>

The installer is not code-signed (a certificate costs money every year) and it installs a hardware driver - two things that make some antivirus programs suspicious. Download Lmonitor only from this repository's [Releases](https://github.com/unrealhamed/Lmonitor/releases) page; then choose *More info > Run anyway*. If your antivirus blocks it, please report it as a false positive to the antivirus maker. Updates downloaded by Lmonitor itself are checked against a digital signature and the installer's SHA-256 before they run.
</details>

<details>
<summary><b>What is PawnIO?</b></summary>

A small signed driver that lets [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) read the CPU's temperature and power on many processors. The installer offers it. Without it Lmonitor still works, but CPU temperature and power may be missing.
</details>

<details>
<summary><b>Does it slow my games down?</b></summary>

Measured on the author's laptop:
- window closed, a game running and a phone connected: about **0.04 %** of the processor (0.8 % of one core; 1.45.0, 30 seconds);
- beside a 15-minute game: about **36 MB** of memory (1.45.0);
- Home open on the screen: about 2.1 % (moving fans and charts; measured before 1.45.0); *Settings > Animations > Power saver* or *Lite mode* brings Home to about 1 %.

Lmonitor draws its window on the GPU that drives the screen, not on the game's GPU, and tells RivaTuner not to hook it. The effect on FPS inside real games has not been measured yet - please tell us what you see.
</details>

<details>
<summary><b>Is it safe with anti-cheat games?</b></summary>

Lmonitor injects nothing and reads no game memory. The CPU sensors use a kernel driver; **Anti-cheat safe mode** (on by default) stops using it while a known protected game runs. Use at your own risk.
</details>

<details>
<summary><b>What does Lmonitor send over the internet?</b></summary>

Only the **update check**: at start and every 3 hours it asks GitHub for the latest release, and when you update it downloads the installer and its signed update file from GitHub. Nothing else is sent - no account, no usage tracking. The phone talks straight to your PC inside your own network: what they say is encrypted, only phones you let in get an answer, and it closes itself on public networks. The page itself comes over plain HTTP, so use it on a Wi-Fi you trust. The GitHub page, *Ask for this drawing* and an error report open in your browser only when you click them; you see the whole text first and send it yourself (or not). Shared pictures are saved on your PC; you decide where they go. Everything Lmonitor keeps stays in `%APPDATA%\Lmonitor`.
</details>

## Laptops with a detailed drawing

These families have their real cooling layout (typical for the family, from public teardowns):

- **ASUS:** TUF Gaming F15 / F17 / A15 / A17 · ROG Strix G15 G513 · Vivobook 15 X515 / F515 · X540 / R540 / A540 / D540
- **Lenovo:** Legion 5 15 (2020, 2021, 2022) · IdeaPad Gaming 3 15 (2021, 2022) · IdeaPad 3 15 (2020, 2021, 2022) · ThinkPad E15 Gen 1
- **HP:** Victus 15 (15-fa / 15-fb) · Pavilion 15 (15-eg / 15-eh) · HP 15 (15-dw) · HP 15s (15s-eq / 15s-fq)
- **Dell:** G15 5510 / 5511 / 5515 · G15 5520 / 5525 / 5530 / 5535 · Inspiron 15 3500 / 3501 / 3505 · Inspiron 15 3580 / 3583 / 3593 · Vostro / Inspiron 15 3510 / 3511 / 3520
- **Acer:** Nitro 5 AN515-44 / 45 / 55 / 57 · Predator Helios 300 PH315-52 · Aspire 5 A515-43 / 54 / 55 · Aspire E1-532 / 570 / 572

Any other laptop or desktop PC gets a neutral drawing with its real parts. Not in the list? Under the drawing, **Ask for this drawing** opens a ready-made request with your exact model - add a photo of the inside if you can. Or add your laptop yourself: [the guide](docs/CONTRIBUTING_LAPTOP_MAPS.md) explains the file, and `python tools/validate_chassis.py` checks it.

<!-- story -->
## Why I made Lmonitor

When I first went looking for a good overlay, everyone told me MSI Afterburner was the best thing you could get. They were right, it really is a great program. I spent ages dressing up its overlay with the help of YouTube videos, but it never quite clicked with me. I have a laptop, so I keep an eye on its temperature all the time, not only in games, and this wasn't something I wanted to look at all day.

Then I found the NVIDIA overlay. Simple, neat, tidy. I used it for a few months, until I noticed my games ran heavier with it. After a while it got boring too, and lately it was full of bugs.

That's when it hit me: why don't I make my own overlay? I started coding, and trust me, you don't want to know how ugly the first Lmonitor was 😂 A tiny window with three sliders: one for the size of the overlay, one to move it, one to fade it. Thank God we're past that! I also realised I needed help with this, so I went to Claude Code.

Time went by. So many updates, so many ideas, so many designs, so much back and forth with Claude. Some nights I didn't sleep at all, just to work on a new idea or a new look. And that's how something that began as my own little problem became, in three months, the app you see now.

It's still a beta, and you may still run into a bug. But I'll do my best to make it a little better every day.

Thanks to you, to myself, and to Claude.

**Hamed**
<!-- /story -->

## Contributing

Bug reports and ideas are welcome: [open an issue](https://github.com/unrealhamed/Lmonitor/issues/new/choose). When Lmonitor runs into an error it offers a ready report (no user names or folders in it) - you read it first and send it yourself. Laptop drawings: [docs/CONTRIBUTING_LAPTOP_MAPS.md](docs/CONTRIBUTING_LAPTOP_MAPS.md). Developers: [CONTRIBUTING.md](CONTRIBUTING.md), [docs/BUILD.md](docs/BUILD.md) and [CHANGELOG.md](CHANGELOG.md).

## License and credits

Lmonitor is free and open source under the [MIT license](LICENSE).

Built with [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (sensors, MPL-2.0), [PresentMon](https://github.com/GameTechDev/PresentMon) (FPS, MIT), [PawnIO](https://pawnio.eu) (driver, GPL-2.0 with an exception), [Qt](https://www.qt.io) (window, LGPL-3.0). Details: [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).

Made by [Hamed](https://github.com/unrealhamed), a new developer.
