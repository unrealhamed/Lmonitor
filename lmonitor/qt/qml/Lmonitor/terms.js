.pragma library
// The words the app keeps as they are (1.42.0), each with one plain line. InfoDot.qml shows them; Settings > About lists them all.
// The Persian lines are in fa.js. docs/GLOSSARY.md has the same lines (tests/test_phase98.py checks that they match).
var terms = {
    fps: ["FPS", "How many frames (still pictures, one after another) the game shows in one second. More of them, smoother movement."],
    frame: ["Frame", "One still picture of the game. Many of them, one after another, make the movement you see."],
    low1: ["1% Low", "The FPS in the slowest moments. The closer it is to the average FPS, the smoother the game."],
    low01: ["0.1% Low", "The FPS in the very slowest moments. A very low number means short pauses."],
    ft: ["Frame time", "How long one frame takes, in thousandths of a second (ms). Low and steady means smooth."],
    stutter: ["Stutter", "Moments when the picture stops for an instant. Fewer is better."],
    hottest: ["Hottest", "The highest temperature during the game. Up to about 85° is normal for a gaming PC."],
    cpu: ["CPU", "The processor: the brain of the PC. It does the thinking for games and programs."],
    gpu: ["GPU", "The graphics card: it makes the pictures you see in games."],
    ram: ["RAM", "The PC's short-term memory. Open programs live here. When it is full, the PC gets slow."],
    vram: ["VRAM", "The graphics card's own memory. When it is full, the game may pause for a moment."],
    rpm: ["rpm", "How many times a fan turns in one minute. A higher number means more air and more noise."],
    w: ["W", "Watt: how much electricity a part uses right now. More power means more heat."],
    mhz: ["MHz", "The working speed of a part. It goes up and down by itself all the time."],
    hotspot: ["Hot spot", "The hottest point inside the graphics card. It is always a little hotter than the rest."],
    avgtemp: ["Average temperature", "The usual temperature of the processor, the graphics card and its hot spot during the game, put together in one number."],
    cap: ["FPS lock", "A number the FPS does not go above. The game or you set it. It keeps the PC cooler and quieter."],
    vsync: ["V-Sync", "A game setting: the game waits for the screen, so the picture does not tear. It also locks the FPS."],
    driver: ["Driver", "The program that lets Windows use a part, like the graphics card."],
    overlay: ["Overlay", "The small bar with numbers that Lmonitor shows on top of your game."],
    session: ["Session", "One time you played a game, from opening to closing it."]
}
var order = ["fps", "frame", "low1", "low01", "ft", "stutter", "hottest", "cpu", "gpu", "ram", "vram", "rpm", "w", "mhz", "hotspot", "avgtemp", "cap", "vsync", "driver", "overlay", "session"]
// a label of a page -> its term ("" = the label is plain enough)
var labels = {"FPS": "fps", "Frame rate": "fps", "Average": "fps", "1% Low": "low1", "0.1% Low": "low01", "Frame time": "ft", "Frametime": "ft", "Average Frame time": "ft",
              "Frame count": "frame", "Stutter": "stutter", "Hottest": "hottest",
              "VRAM": "vram", "VRAM in use": "vram", "Memory (RAM)": "ram", "Clock": "mhz", "Processor clock": "mhz", "Graphics card clock": "mhz",
              "Power": "w", "Processor power use": "w", "Graphics card power use": "w", "Hot spot": "hotspot", "Driver": "driver", "Graphics driver": "driver",
              "Lmonitor overlay": "overlay", "Fan speeds": "rpm"}
function of(label) { return labels[label] || "" }
