"""Lmonitor engine - What's new, the app's version and links, value formatting, system info (drives, drivers, battery).

Part of lmonitor.engine (split from engine.py in 1.40.4, nothing changed in behaviour).
No window code lives here."""
import json
import threading
import time
try:
    import pynvml
except Exception:
    pynvml = None
from lmonitor.engine.base import Logger, powershell


class WhatsNew:
    """What a version added, shown once after installing it: a box in the middle of the
    window with a short animation per item (lmonitor/qt/qml/components/WhatsNew.qml).

    For a new feature release add an entry at the top: version, the version it is compared
    with, and one slide per change. "art" picks the animation (netusage, hours, meter,
    frametime, smooth - or "generic"); "kind" is "new" or "fix". A version without an entry
    shows nothing. Texts are English; Persian ones are in fa.js."""
    ENTRIES = (
        {"version": "1.42.0", "since": "1.41.0", "slides": (       # (1.41.1 was never public: its slides are here)
            {"art": "frametime", "kind": "new", "title": "What your PC could do without the cap",
             "text": "When an FPS cap holds a game, Sessions shows what your PC could reach without it, from your own sessions, and what the cap saves in heat and power."},
            {"art": "parts", "kind": "new", "title": "Your PC, part by part",
             "text": "PC check now grades each part A, B or C from what Lmonitor already measured, says why, and offers the one thing to do."},
            {"art": "smooth", "kind": "new", "title": "See how your overlay looks",
             "text": "Each overlay choice shows its real design with sample numbers, on a new background in your own colours."},
            {"art": "frametime", "kind": "new", "title": "Generated frames and latency",
             "text": "Game reports now show rendered and generated frames apart, and the PC latency when the game reports it."},
            {"art": "pipes", "kind": "new", "title": "A smarter cooling test",
             "text": "It ends by itself when the temperature stands still, tells heat from the power limit, and compares only tests made under the same conditions."},
        )},
        {"version": "1.41.0", "since": "1.40.4", "slides": (
            {"art": "smooth", "kind": "new", "title": "Your overlay in one click",
             "text": "Pick Minimal, Full, Dashboard, Graph or your own Custom bar on the Overlay page and see it live before you play."},
            {"art": "frametime", "kind": "new", "title": "Share a game as a picture",
             "text": "Sessions > Share makes a clean card with your real FPS, lows and temperatures - nothing is uploaded."},
            {"art": "pipes", "kind": "new", "title": "A 5-minute cooling test",
             "text": "Tools > Cooling test puts the processor, the graphics card or both under full load for five minutes, so you can compare before and after cleaning."},
            {"art": "frametime", "kind": "new", "title": "What held your game back",
             "text": "Sessions now find by themselves what limited each game - an FPS cap, the graphics card, the processor, power or heat - and the likely cause of every drop."},
            {"art": "yourpc", "kind": "new", "title": "Every \"--\" explains itself",
             "text": "Click the small i next to a missing reading to see why, and fix it in one click when Lmonitor can."},
        )},
        {"version": "1.40.4", "since": "1.40.3", "slides": (
            {"art": "pipes", "kind": "new", "title": "Is your cooling still as good?",
             "text": "Hardware now compares your recent games with your PC's first month at the same power and load, and Home tells you when it is time to clean the fans."},
            {"art": "yourpc", "kind": "new", "title": "Your laptop, by its exact name",
             "text": "If your laptop is not in the list yet, its exact model is shown under the drawing, and one click asks us for its drawing."},
            {"art": "yourpc", "kind": "fix", "title": "Drives on every PC",
             "text": "SSDs and hard disks now show on every PC, with smooth read and write bars."},
            {"art": "smooth", "kind": "new", "title": "Lighter on the processor",
             "text": "Home now uses about half the processor on a fast screen, and Settings > Animations > Power saver saves even more."},
        )},
        {"version": "1.40.3", "since": "1.40.2", "slides": (
            {"art": "pipes", "kind": "fix", "title": "More laptops find their own drawing",
             "text": "Some laptops in the list, like the HP Victus 15, were not recognised because only one year of the model was known, and they showed the plain drawing. Every year that shares the same inside is now recognised."},
        )},
        {"version": "1.40.2", "since": "1.40.1", "slides": (
            {"art": "pipes", "kind": "new", "title": "Each laptop drawn from its own inside",
             "text": "26 laptop families now have their own drawing, made from photos of their real inside: fans, fins, heat pipes, memory, drives and battery where they really are. Asus, Lenovo, HP, Dell and Acer, from older best-sellers to gaming laptops. A model that is not in the list shows its parts only, with no made-up cooler."},
            {"art": "yourpc", "kind": "fix", "title": "The update check works on older Windows",
             "text": "On some older Windows PCs the update check failed with a certificate error. Lmonitor now carries its own list of trusted roots, so the check and the download work there too. A hard disk is now drawn as a disk."},
        )},
        {"version": "1.40.1", "since": "1.40.0", "slides": (
            {"art": "yourpc", "kind": "fix", "title": "Older laptops are drawn as laptops",
             "text": "On slow or busy PCs Windows sometimes answered too late, and older laptops were drawn as a desktop PC. Lmonitor now asks Windows and the firmware directly: the case, the lid and the battery. A battery that showed 255 % now shows --."},
            {"art": "yourpc", "kind": "new", "title": "Home opens at once",
             "text": "Lmonitor keeps the last reading of your parts, so the drawing is there as soon as the window opens. Changed or added a part? Settings > Read my PC again."},
        )},
        {"version": "1.40.0", "since": "1.31.5", "slides": (
            {"art": "glass", "kind": "new", "title": "A new look for the whole window",
             "text": "Lmonitor was drawn again: soft glass panels, a calmer sidebar with grouped pages, a Back button and Ctrl+K to find any page. Light, Dark or Like Windows, six accent colors, and Reduce transparency if you prefer solid panels."},
            {"art": "lines", "kind": "new", "title": "Build your own chart",
             "text": "On Graphs, add the lines you want - temperatures, usage, power, FPS, network or fan speed - hide one for a moment or take it away. Lines with the same unit share a scale; different units get their own band. Lmonitor remembers your chart."},
            {"art": "pipes", "kind": "new", "title": "Hardware and your PC, closer to the real thing",
             "text": "Hardware now lists every part with its live readings - click one to see it on the drawing. Laptops whose model Lmonitor knows are drawn from their real layout; others are marked as estimated. Personalize is now called Settings."},),
         },
        {"version": "1.31.5", "since": "1.31.4", "slides": (
            {"art": "frametime", "kind": "fix", "title": "A smooth, true frame-time line",
             "text": "The Card's frame-time line now shows the last two seconds of real frames on a fixed time scale. It glides along smoothly instead of jumping several times a second, and its height scale stays steady. The rings move smoothly to each new reading."},),
         },
        {"version": "1.31.4", "since": "1.31.3", "slides": (
            {"art": "card", "kind": "new", "title": "The Card, redrawn",
             "text": "The Card overlay was drawn again as a small, quiet widget: the FPS number and its frame-time line on top, CPU, GPU and RAM side by side with small rings below, and the temperatures next to their names. It is smaller and quieter, and its size and background are still yours to set."},
            {"art": "meter", "kind": "fix", "title": "The update window fits",
             "text": "In Persian the title of the required-update window ran out of its box. It fits now."},),
         },
        {"version": "1.31.3", "since": "1.31.2", "slides": (
            {"art": "card", "kind": "new", "title": "A smaller Card, your size",
             "text": "The Card overlay is much smaller and simpler now. Overlay > Card look sets its size and how see-through its background is - down to no background at all."},),
         },
        {"version": "1.31.2", "since": "1.31.1", "slides": (
            {"art": "card", "kind": "new", "title": "The Card, as it was meant to look",
             "text": "The Card overlay is now one fixed vertical card: FPS with its frame time and frame-time line, CPU and GPU temperature and load, and the RAM in use - each with a small ring. It has no options of its own for now."},
            {"art": "meter", "kind": "fix", "title": "A clearer update",
             "text": "The update bar now shows the real download: percent, megabytes, speed and the time left. The required-update window says plainly what happens and that your settings and game history are kept."},),
         },
        {"version": "1.31.1", "since": "1.31.0", "slides": (
            {"art": "card", "kind": "fix", "title": "The card, redesigned",
             "text": "The Card overlay now has one calm look: one typeface, white numbers, the same small name in every tile, blue rings for load and mint rings for temperature - amber or red only when a part is really warm or hot. The overlay is always in English, so no letters break over your game."},),
         },
        {"version": "1.31.0", "since": "1.30.1", "slides": (
            {"art": "card", "kind": "new", "title": "A new overlay design: Card",
             "text": "Overlay > Design > Card: a tile per group - a big FPS number with its frame time and frame-time line, rings for CPU and GPU load and temperature, RAM with its ring. It shows the same live numbers and warning colors as the bar; the bar stays the default."},
            {"art": "frametime", "kind": "fix", "title": "Steadier, more honest numbers",
             "text": "While you play, the CPU temperature, power and clock in the overlay are read every second instead of every two. Network speeds no longer freeze when Windows sets the clock back, and they show -- instead of old speeds when the network can't be read. \"Later\" on the update bar works again, and opening a game in Sessions picks its newest session without an error."},),
         },
        {"version": "1.30.1", "since": "1.30.0", "slides": (
            {"art": "frametime", "kind": "fix", "title": "Every number keeps up",
             "text": "Avg and 1% low now follow the game: both are measured over the last 10 seconds and updated with every reading - Avg used to include every frame since the game started, menus and loading screens too. While you play, the bar reads the graphics card and the network every half second."},),
         },
        {"version": "1.30.0", "since": "1.29.0", "slides": (
            {"art": "frametime", "kind": "fix", "title": "FPS in real time",
             "text": "The overlay's FPS and frame time now follow the game within about 0.2 s. Windows used to hand the frames over once a second; Lmonitor now asks for them every tenth of a second while an overlay shows them. A program that draws to two windows no longer shows double the FPS."},
            {"art": "meter", "kind": "new", "title": "GPU hot spot",
             "text": "Next to the GPU temperature you now see the hot spot - the hottest point of the graphics chip - in the overlay, the graph overlay, the Graphs page, Your PC and the dashboard, when the card reports it."},
            {"art": "design", "kind": "new", "title": "A cleaner overlay",
             "text": "The overlay bar is redrawn: the numbers are big and bold, units and labels are small and quiet, and thin lines replace the separators. FPS stands out, and it reads at a glance."},
            {"art": "simple", "kind": "fix", "title": "Sensible temperature colors",
             "text": "Temperatures are colored by what each part can really take: white is normal, yellow warm, red hot and dark red at the part's limit. A processor, a graphics card, its hot spot and a drive each have their own limits - 60 °C is no longer red."},),
         },
        {"version": "1.29.0", "since": "1.28.2", "slides": (
            {"art": "simple", "kind": "new", "title": "Why is my PC slow?",
             "text": "PC check can now tell you what slows your PC down right now: the programs that keep the processor, memory or drives busy, Windows' own background work, heat limits and the power state - each in plain words with what you can do. It is also in the tray menu."},
            {"art": "smooth", "kind": "fix", "title": "Lighter and quicker to start",
             "text": "The window opens about half a second sooner, and Lmonitor uses 40 - 50 % less processor time in the background: an NVIDIA graphics card is no longer read twice."},
            {"art": "simple", "kind": "fix", "title": "Clearer pages",
             "text": "PC check counts only what needs your attention and lists the rest as good to know. The Hardware page shows your real network card instead of every virtual layer, and every fan Lmonitor can read. The tray menu speaks your language."},),
         },
        {"version": "1.28.2", "since": "1.28.1", "slides": (
            {"art": "frametime", "kind": "fix", "title": "FPS that keeps up",
             "text": "The FPS number now follows the newest frames, so a sudden drop shows up about as fast as Windows hands the frames over - not seconds later. A game that freezes shows it at once instead of keeping its last number."},
            {"art": "meter", "kind": "new", "title": "Fan speeds in both overlays",
             "text": "The overlay bar and the graph overlay can show every fan your PC reports, each with its name and speed. A fan whose sensor gives nothing shows \"--\", never a guess."},
            {"art": "smooth", "kind": "fix", "title": "Smoother, lighter charts",
             "text": "Charts no longer break up when they open or step in place: every value goes in once, at the time it was read, and CPU usage is really read four times a second in real time. Charts redraw only as often as their line moves, which halves the work of the 1-minute view."},),
         },
        {"version": "1.28.1", "since": "1.28.0", "slides": (
            {"art": "simple", "kind": "new", "title": "A new look",
             "text": "Lmonitor has a new logo: a chip with a live pulse running through it. You see it on the taskbar, the desktop shortcut, the installer and the start animation."},
            {"art": "yourpc", "kind": "fix", "title": "Your real fans",
             "text": "On desktop PCs the map draws the fans your motherboard actually reports turning - not a fixed number. A header that never turned is shown with a question mark, and the same fan read through two chips counts once. Every part, fans included, is now clicked exactly where it is drawn."},
            {"art": "netusage", "kind": "fix", "title": "Network history that shows up",
             "text": "The network usage page reads Windows' records even when Windows is writing to them at that moment. If they still cannot be read, it shows what Lmonitor measured itself instead of an empty page."},
            {"art": "simple", "kind": "new", "title": "Signed updates",
             "text": "Every update is now checked against a digital signature before it runs. When an update is important enough to be required, Lmonitor tells you why and installs it in one click."},),
         },
        {"version": "1.28.0", "since": "1.27.0", "slides": (
            {"art": "yourpc", "kind": "new", "title": "A clearer desktop map",
             "text": "The desktop PC on Home is built around the motherboard now: the processor, memory, M.2 drives and graphics card sit on it, the fans at the front, the power supply and drives in the bottom. Each part shows its own numbers; click one for everything about it."},
            {"art": "yourpc", "kind": "new", "title": "Your laptop's own cooling",
             "text": "The laptop drawing follows your model: one fan or two or three, where the fins and vents are, how the heat pipes run. Under the drawing it says how sure that is - your model's family, the fans your laptop reports, or a guess."},
            {"art": "netusage", "kind": "new", "title": "Network details from Home",
             "text": "Click Network on Home: both speeds live with the last minute, your connection (adapter, link speed, address), what was used today and since start-up, and the usage history per day, hour and program."},
            {"art": "simple", "kind": "fix", "title": "The power supply, told straight",
             "text": "The power supply is a part of its own now. Lmonitor shows its model only when the power supply or the PC's firmware really reports it, and otherwise says that it cannot be read - never the processor's and graphics card's power in its place."},
            {"art": "intro", "kind": "fix", "title": "2D only: lighter and smoother",
             "text": "The 3D view is gone, and with it about 20 MB of the program. The start animation of desktop PCs is 2D now, Home moves at 30 steps a second instead of 50, and on weak PCs the charts step 30 times a second: less work for old processors."},),
         },
        {"version": "1.27.0", "since": "1.26.0", "slides": ()},   # its 3D slides were removed with the 3D view
        {"version": "1.26.0", "since": "1.25.0", "slides": (
            {"art": "meter", "kind": "fix", "title": "SSD temperature without admin",
             "text": "Your SSD's temperature now comes from Windows itself, so it shows even without administrator rights."},),
         },
        {"version": "1.25.0", "since": "1.24.0", "slides": (
            {"art": "intro", "kind": "new", "title": "A launch intro for your PC",
             "text": "When Lmonitor opens, your laptop or PC flies in, opens up and powers on, then lands right on the Home drawing. It is short after the first time; pick Full, Short or Off under Launch animation in Personalize. Any click or key skips it."},),
         },
        {"version": "1.24.0", "since": "1.23.2", "slides": (
            {"art": "yourpc", "kind": "new", "title": "Shaped like your model",
             "text": "Lmonitor reads your laptop's model (or your motherboard's size) and draws the inside the way that family is usually built: where the fans, vents and battery are."},
            {"art": "dashboard", "kind": "new", "title": "Cleaner live cards",
             "text": "CPU and GPU now show their load, temperature, clock and power with one clear line of the last minute. Storage took the place of video memory, and inside the laptop picture you can jump between CPU and GPU."},),
         },
        {"version": "1.23.2", "since": "1.23.1", "slides": (
            {"art": "dashboard", "kind": "new", "title": "Live cards in your brand's colors",
             "text": "CPU and GPU now show their load with a live chart of the last minute, in NVIDIA, AMD Radeon, Intel or Ryzen colors. The chart of an opened part moves live too."},
            {"art": "exploded", "kind": "new", "title": "Heatsink temperature",
             "text": "Open the CPU or the graphics card to see about how warm the heatsink is - estimated from the chips' temperature and power, and always marked as an estimate."},
            {"art": "yourpc", "kind": "fix", "title": "A bigger, more real picture",
             "text": "The drawing is larger in a normal-size window, the fans have real swept blades, and a click anywhere goes back from an opened part."},),
         },
        {"version": "1.23.1", "since": "1.23.0", "slides": (
            {"art": "dashboard", "kind": "new", "title": "Live usage next to your PC",
             "text": "Beside the drawing: CPU and GPU load, memory, video memory, network with a live 60-second chart and today's total, the system drive, and your last game session. The Overlay, Graph overlay and Start with Windows switches are back on Home."},
            {"art": "yourpc", "kind": "new", "title": "Real fan speeds on ASUS laptops",
             "text": "Lmonitor now reads the fans the way Armoury Crate does: the drawing turns them at their real speed, and they stand still when the laptop is cool enough to stop them."},
            {"art": "report", "kind": "new", "title": "Ask an AI about your game",
             "text": "Export for AI analysis saves one file with everything about a session - your hardware, the numbers, what Lmonitor noticed and every reading - plus a ready question. Give it to any AI chat for a full analysis. No user or PC name is in it."},),
         },
        {"version": "1.23.0", "since": "1.22.2", "slides": (
            {"art": "yourpc", "kind": "new", "title": "Meet your PC",
             "text": "Home now shows a live drawing of this computer, made from the parts Windows reports. Fans turn with their real speed, air and heat move, and every part shows its own reading."},
            {"art": "exploded", "kind": "new", "title": "Look inside any part",
             "text": "Click a part and the view flies in: the graphics card opens layer by layer, the processor shows every core, and memory, drives and the battery open up too. Back or Esc returns."},
            {"art": "simple", "kind": "new", "title": "Your choice",
             "text": "Prefer the cards? Personalize > Home page switches back to Classic. Motion follows Windows' animation setting, or pick Full or Reduced."},
            {"art": "smooth", "kind": "fix", "title": "Lighter on your PC",
             "text": "Moving pictures and charts are now drawn at most 50-60 times a second, also on 144 Hz screens: the same smooth look for about half the work."},
            {"art": "report", "kind": "fix", "title": "Save as picture works again",
             "text": "Saving a session report as a picture failed in the installed program. It works now, and it says where the picture went."},),
         },
        {"version": "1.22.0", "since": "1.21.4", "slides": (
            {"art": "dashboard", "kind": "new", "title": "A smarter Home",
             "text": "Home now opens with the state of your PC in four lines and Smart insights: the few things that matter, each with its reason. Start with Windows sits next to the overlay switches."},
            {"art": "report", "kind": "new", "title": "One row per game",
             "text": "Sessions groups every game into one row with how many times you played it. Open it with the arrow, and use Select to delete several at once. Alt-tabbing no longer splits a game into two sessions."},
            {"art": "frametime", "kind": "new", "title": "What would likely help",
             "text": "Each report tells you what a change would probably do - lower settings, more RAM, a faster processor - from what your game measured. Directions, never made-up numbers."},
            {"art": "simple", "kind": "fix", "title": "A tidier overlay",
             "text": "The overlay's background now always fits its numbers, and left / right placement sits right against the edge of the screen."},),
         },
        {"version": "1.21.0", "since": "1.20.2", "slides": (
            {"art": "simple", "kind": "fix", "title": "Starts with Windows - reliably",
             "text": "If the Windows task for \"Start with Windows\" got lost, Lmonitor makes it again. And when the taskbar is not ready at sign-in, Lmonitor waits for it instead of running without an icon."},
            {"art": "report", "kind": "new", "title": "Benchmark in one click",
             "text": "Press Run a benchmark in Sessions and go back to your game: one minute is recorded the same way every time, so two runs are easy to compare."},
            {"art": "frametime", "kind": "new", "title": "What limited your FPS",
             "text": "Each report now says whether the graphics card, its power settings or something else set the frame rate - only as sure as the measurements allow."},
            {"art": "design", "kind": "new", "title": "Your PC, your data",
             "text": "The PC check report now lists your hardware, drivers and which sensors work. In About you can delete your history with one click."},),
         },
        {"version": "1.20.0", "since": "1.19.1", "slides": (
            {"art": "report", "kind": "new", "title": "A report after every game",
             "text": "Sessions now shows the main numbers first - FPS, 1% and 0.1% lows, temperatures, power - and what slowed the game down, in plain words. Compare two sessions to see if a change helped."},
            {"art": "alerts", "kind": "new", "title": "Warnings that matter",
             "text": "Lmonitor tells you when your PC gets too hot, slows down because of heat, runs out of memory or the frame rate drops a lot - once, not again and again. Turn it off on the Hardware page."},
            {"art": "profiles", "kind": "new", "title": "Settings for each game",
             "text": "Change the overlays while a game runs and that game keeps them. Next time it starts, they come back by themselves."},
            {"art": "simple", "kind": "new", "title": "Honest numbers",
             "text": "A sensor that stops answering shows as not available - never an old value. About now explains what Lmonitor keeps on your PC, and an update shows what it changes before you install it."},),
         },
        {"version": "1.19.0", "since": "1.18.6", "slides": (
            {"art": "design", "kind": "new", "title": "A new look",
             "text": "A calmer, cleaner design: flat cards, icons in the menu and clear colors, made for Windows."},
            {"art": "lightdark", "kind": "new", "title": "Light and dark",
             "text": "Pick Light or Dark in Personalize, with one of six accent colors. Both modes are designed with the same care."},
            {"art": "dashboard", "kind": "new", "title": "A new Home",
             "text": "Four clear cards with the temperature in the middle of each gauge, the network, and This PC: up time, battery and power plan."},
            {"art": "simple", "kind": "new", "title": "Fewer, better settings",
             "text": "Personalize and the overlay's look were simplified: no more themes, fonts, corner styles, glass or color pickers."},),
         },
        {"version": "1.18.5", "since": "1.18.0", "slides": (
            {"art": "netusage", "kind": "new", "title": "Network usage",
             "text": "Click the Network card on Home: how much you downloaded and uploaded in the "
                     "last 1, 15 or 30 days - every day, every hour and every program."},
            {"art": "hours", "kind": "new", "title": "Hour by hour, easy to read",
             "text": "Pick a day and every hour gets one line: the time, the amount and a bar. "
                     "Click an hour to see which programs used it."},
            {"art": "meter", "kind": "new", "title": "Today, without waiting",
             "text": "Windows writes its records late. Lmonitor now counts the newest hours itself, "
                     "so today's usage shows right away."},
            {"art": "frametime", "kind": "fix", "title": "Steady frame time",
             "text": "The graph overlay no longer jumps to -- or shows holes in Frame time while "
                     "the game runs at a steady frame rate."},
            {"art": "smooth", "kind": "fix", "title": "Charts in one piece",
             "text": "Real-time charts stay one line when you switch between pages."}),
         },
    )

    @staticmethod
    def parse(v):
        try:
            return tuple(int(x) for x in str(v).split("."))
        except ValueError:
            return ()

    @classmethod
    def pending(cls, seen, current):
        """What to show: {version, since, slides} for every entry newer than `seen` up to
        `current` (newest first, slides joined), or None."""
        s, c = cls.parse(seen or "0"), cls.parse(current)
        got = [e for e in cls.ENTRIES if s < cls.parse(e["version"]) <= c]
        if not got:
            return None
        slides = [dict(x) for e in got for x in e["slides"] if not x.get("gone")]   # "gone": a feature removed later
        return {"version": got[0]["version"], "since": got[-1]["since"], "slides": slides} if slides else None


# =============================================================== App info
class AppInfo:
    """Name / version shown in the Hardware > System tab."""
    NAME = "Lmonitor"
    VERSION = "1.42.0"
    PUBLISHER = ""      # put your name or company here (empty = "Not set")
    URL = "https://github.com/unrealhamed/Lmonitor"


# =============================================================== formatting
def fmt_value(v, spec=".0f", unit="", na="n/a"):
    """A number as text, or "n/a" when the sensor gave nothing."""
    return na if v is None else format(v, spec) + unit


def fmt_size(n):
    """Bytes -> '476.9 GB'."""
    for unit, div in (("TB", 1024 ** 4), ("GB", 1024 ** 3), ("MB", 1024 ** 2)):
        if n >= div:
            return f"{n / div:.1f} {unit}"
    return f"{n / 1024:.0f} KB"


def fmt_rate(bps):
    """Bytes per second -> '1.2 MB/s'."""
    if bps is None:
        return "n/a"
    for unit, div in (("MB/s", 1024 ** 2), ("KB/s", 1024)):
        if bps >= div:
            return f"{bps / div:.1f} {unit}"
    return f"{bps:.0f} B/s"


def fmt_net(bps, unit="bytes"):
    """Short speed for the overlay: '1.2MB/s' or '9.6Mbps' ('--' = no data)."""
    if bps is None:
        return "--"
    if unit == "bits":
        bits = bps * 8
        if bits >= 1e6:
            return f"{bits / 1e6:.1f}Mbps"
        return f"{bits / 1e3:.0f}Kbps"
    if bps >= 1024 ** 2:
        return f"{bps / 1024 ** 2:.1f}MB/s"
    return f"{bps / 1024:.0f}KB/s"


# =============================================================== SystemInfo
class SystemInfo:
    """Facts that do not change while the app runs.

    Collected once in a background thread (PowerShell can take a second or
    two), so the window never waits for it.
    """

    def __init__(self, host, gpu):
        self.host, self.gpu = host, gpu
        self.ready = False
        self.windows = ""           # "Windows 11 Pro 23H2 (build 22631.3007)"
        self.cpu_registry = ""      # CPU name from the registry
        self.gpu_drivers = []       # [(name, driver version)]
        self.gpu_adapters = []      # [{name, pnp}] every display adapter (hw_ident.pick_gpu)
        self.battery_wmi = None     # (design mWh, full-charge mWh)
        self.nvidia_driver = ""
        self.disks = []             # physical drives (Windows storage API)
        self.letter_disk = {}       # "C" -> disk number
        self.started = False

    def start(self):
        """Begin collecting (once, in the background)."""
        if not self.started:
            self.started = True
            threading.Thread(target=self._collect, daemon=True).start()

    @staticmethod
    def _powershell(script, timeout=12):
        return powershell(script, timeout)

    @classmethod
    def _json_t(cls, script, timeout):
        out = cls._powershell(script, timeout)
        if not out:
            return []
        data = json.loads(out)
        return data if isinstance(data, list) else [data]

    @classmethod
    def _json(cls, script):
        out = cls._powershell(script)
        if not out:
            return []
        data = json.loads(out)
        return data if isinstance(data, list) else [data]

    @staticmethod
    def disk_kind(d):
        """'NVMe SSD' / 'SSD' / 'HDD' / 'eMMC' / 'USB' / '' (empty = Windows does not say)."""
        from lmonitor.hw_ident import drive_kind
        k = drive_kind(d.get("bus"), d.get("media"), d.get("name", ""), d.get("pnp", ""), d.get("spindle"), d.get("form") or "")
        return {"nvme": "NVMe SSD", "sata_ssd": "SSD", "sata_m2": "SSD", "hdd": "HDD", "emmc": "eMMC", "usb": "USB"}.get(k, "SSD" if d.get("media") == "SSD" else "")

    def disk_for(self, mount):
        """The physical drive behind a mount point such as 'C:\\' (or None)."""
        num = self.letter_disk.get(mount[:1].upper())
        for d in self.disks:
            if num is not None and d["id"] == num:
                return d
        return None

    def _collect(self):
        try:
            self._windows()
        except Exception:
            Logger.error("system info: windows")
        try:
            if pynvml is not None and self.gpu.available:
                v = pynvml.nvmlSystemGetDriverVersion()
                self.nvidia_driver = v.decode() if isinstance(v, bytes) else str(v)
        except Exception:
            pass
        # 1.40.4: the drives straight from the storage drivers (milliseconds, no WMI / PowerShell).
        # Before, Get-PhysicalDisk alone gave them: on slower PCs it did not answer within its 12 s
        # and no drive was shown anywhere. Get-PhysicalDisk now only adds the health afterwards.
        try:
            from lmonitor import disks_native
            self.disks, self.letter_disk = disks_native.read()
        except Exception:
            Logger.error("system info: drives (native)")
        # 1.40.4: one PowerShell for the rest (graphics drivers, drive paths, battery capacity)
        # instead of six one after another - each one starts PowerShell again (seconds on older PCs)
        try:
            out = self._powershell(
                "$o=@{};"
                "$o.video=@(Get-CimInstance Win32_VideoController -EA SilentlyContinue | Select-Object Name,DriverVersion,PNPDeviceID);"
                "$o.dd=@(Get-CimInstance Win32_DiskDrive -EA SilentlyContinue | Select-Object Index,PNPDeviceID);"
                "$o.bdes=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryStaticData -EA SilentlyContinue).DesignedCapacity);"
                "$o.bful=@((Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity -EA SilentlyContinue).FullChargedCapacity);"
                # 1.41.1: many laptops answer the first question with "Generic failure" - Windows' own battery
                # report knows the design capacity there (needs no admin; the file is removed again)
                "if($o.bful[0] -and -not $o.bdes[0]){$f=Join-Path $env:TEMP 'lmonitor_battery.xml';"
                "powercfg /batteryreport /xml /output $f /duration 1 | Out-Null;"
                "if(Test-Path $f){[xml]$x=Get-Content $f;"
                "$b=@($x.BatteryReport.Batteries.Battery)[0];"
                "if($b){$o.bdes=@([double]$b.DesignCapacity);$o.bful=@([double]$b.FullChargeCapacity)};"
                "Remove-Item $f -Force -EA SilentlyContinue}};"
                "$o | ConvertTo-Json -Compress -Depth 3", 40)
            self._apply_wmi(json.loads(out) if out else {})
        except Exception:
            Logger.error("system info: windows inventory")
        self.ready = True
        # the health Windows reports (and the drives themselves when the drivers did not answer):
        # after the window has what it needs, with time for the storage service to start
        try:
            time.sleep(0 if not self.disks else 8)
            self._physical_disks()
        except Exception:
            Logger.error("system info: physical disks")

    def _apply_wmi(self, o):
        def lst(x):
            return x if isinstance(x, list) else ([] if x is None else [x])
        for d in lst(o.get("video")):
            if isinstance(d, dict) and d.get("Name"):
                self.gpu_drivers.append((str(d["Name"]), str(d.get("DriverVersion") or "")))
                self.gpu_adapters.append({"name": str(d["Name"]), "pnp": str(d.get("PNPDeviceID") or "")})
        # the device path tells NVMe drives that sit behind Intel RST / VMD or an old vendor
        # driver (their bus then reads "RAID" / "SCSI"): ...\DISK&VEN_NVME&...
        pnp = {str(x.get("Index")): str(x.get("PNPDeviceID") or "") for x in lst(o.get("dd")) if isinstance(x, dict)}
        self._pnp = pnp
        for d in self.disks:
            d["pnp"] = pnp.get(d["id"], d.get("pnp", ""))
        des, ful = [x for x in lst(o.get("bdes")) if x], [x for x in lst(o.get("bful")) if x]
        if des and ful:
            self.battery_wmi = (float(des[0]), float(ful[0]))

    def _physical_disks(self):
        """Get-PhysicalDisk: health and state for the drives the drivers gave; when they gave none,
        the drives themselves (and their letters), as before 1.40.4."""
        rows = []
        for d in self._json_t(
                "Get-PhysicalDisk | Select-Object DeviceId,FriendlyName,"
                "@{n='Media';e={\"$($_.MediaType)\"}},"
                "@{n='Bus';e={\"$($_.BusType)\"}},"
                "@{n='Health';e={\"$($_.HealthStatus)\"}},"
                "@{n='State';e={\"$($_.OperationalStatus)\"}},"
                # 1.41.1: % worn as Windows reads it from the drive (needs admin; nothing when it says no)
                "@{n='Wear';e={try{($_ | Get-StorageReliabilityCounter -EA Stop).Wear}catch{$null}}},"
                "Size,SpindleSpeed,Model | "
                "ConvertTo-Json -Compress", 60):
            rows.append({
                "id": str(d.get("DeviceId")), "name": str(d.get("FriendlyName") or d.get("Model") or ""),
                "media": str(d.get("Media") or ""), "bus": str(d.get("Bus") or ""),
                "health": str(d.get("Health") or ""), "state": str(d.get("State") or ""),
                "size": d.get("Size"), "spindle": d.get("SpindleSpeed"), "wear": d.get("Wear"),
                "pnp": getattr(self, "_pnp", {}).get(str(d.get("DeviceId")), "")})
        if not self.disks:
            self.disks = rows
            if not self.letter_disk:
                for p in self._json_t("Get-Partition | Where-Object DriveLetter | "
                                      "Select-Object DriveLetter,DiskNumber | ConvertTo-Json -Compress", 30):
                    self.letter_disk[str(p["DriveLetter"]).upper()] = str(p["DiskNumber"])
            return
        by_id = {r["id"]: r for r in rows}
        for d in self.disks:
            r = by_id.get(d["id"])
            if r:
                d["health"], d["state"], d["wear"] = r["health"], r["state"], r.get("wear")
                if not d.get("media") and r["media"] not in ("", "Unspecified", "0"):
                    d["media"] = r["media"]
                if d.get("spindle") is None:          # the drive's own answer (disks_native) stays
                    d["spindle"] = r["spindle"]

    def _windows(self):
        import platform
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion")

            def get(name):
                try:
                    return str(winreg.QueryValueEx(key, name)[0])
                except OSError:
                    return ""
            name = get("ProductName")
            build, ubr = get("CurrentBuildNumber"), get("UBR")
            if build.isdigit() and int(build) >= 22000:  # 11 starts at 22000
                name = name.replace("Windows 10", "Windows 11")
            ver = get("DisplayVersion") or get("ReleaseId")
            self.windows = (f"{name} {ver} (build {build}"
                            f"{'.' + ubr if ubr else ''})").replace("  ", " ")
            try:
                cpu = winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                self.cpu_registry = str(
                    winreg.QueryValueEx(cpu, "ProcessorNameString")[0]).strip()
            except OSError:
                pass
        except ImportError:
            self.windows = platform.platform()


# =============================================================== Storage
