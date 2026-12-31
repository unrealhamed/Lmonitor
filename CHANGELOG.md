# Changelog

What changed in each version of Lmonitor, newest first, in short.

## 1.47.0
- The window is a C++ program now, like the part that is always on. Python is gone from the program. Same pages, same look; it opens sooner (0.7 s instead of 1.2 s on the author's laptop), takes about 55 MB less RAM, and the setup file is 20 MB instead of 35
- New: Lmonitor opens without Windows asking for administrator rights each time (Settings, "Open without asking"). You say Yes when you install a new version. For this, the setup makes Lmonitor's folder writable for administrators only, and before every start a small program in Program Files checks that nothing in it was changed by others
- New: "Show programs" (Settings > Phone, off until you turn it on). Tap the processor, RAM or the graphics card on the phone's map to see the five programs that use it the most; for the graphics card also by VRAM. It is read only while you look at it, and never next to a game with strict anti-cheat
- Phone: it also works when the PC is on the phone's own hotspot. The Android app only knew Wi-Fi networks the phone had joined. A PC it knows from home is found there by itself
- Phone: "Remove access" works the first time. While a QR code was on the screen, the question "Are you sure?" was gone after a second
- Phone: on a public network, the Phone page shows in three short steps how to make your own network private in Windows
- Home moves while its window is in front, also when a game runs behind it, and rests as soon as you go back to the game. Before, it stood still and looked frozen, and said "No game is open"
- Sessions: rest the pointer on a pause, a sudden drop or a time the game was closed, and the chart says when it was by the clock, from - to. Anywhere else on the line it says the time of that moment
- Home: a drive opened while another window is in front no longer leaves a coloured dot in the corner of the map
- Phone: when the phone's VPN blocks the way to the PC, the app says in plain words what to change in the VPN app
- Overlay: when you go from the graphs to another overlay and back, the lines go on instead of coming back in pieces
- Cooling test: "Temperature now" shows the number at once. Before, it only said "Checking..." for the first six seconds or more
- About: "Why I made it" opens Hamed's story on the website

## 1.46.0
- The map on Home: the lines from the parts to their readings never cross, no reading lies on another one in a small window, and no part is drawn outside the case any more (six laptop layouts corrected)
- The warm air on the map is new: thin wavy lines show the way it takes out of each vent, and bright streaks run out along them. The fans' real speed sets how far and how fast, the real temperature sets the colour: teal, amber, orange. It no longer changes its colour many times a minute with temperatures that hardly moved
- Home has a line for your phone under the alerts: connected or not. A click opens the Phone page
- The Overlay page opens faster (about 60 to 75 ms without a new picture instead of 105 to 130 on the author's laptop)
- A part has the same temperature in the panel and on the map (the panel was up to a second behind)
- Phone: a part you tap on the map now rises and its layers part a little, while the rest steps back. What it says stands right under the map, with its temperature of the last minute, and the next part is one tap away. Before, a sheet lay over the list
- Phone: on a desktop's map there are no lines to nowhere any more
- Phone: a small sign beside the title says how it goes, instead of a wide strip; "I just had lag" is on Home, too
- Phone: turned on its side, every page has its own layout now: the tabs at the side, the cards in two columns. Before, the tabs lay over the content, and the map had no way back
- Phone: the second screen (phone on its side) shows FPS and temperatures side by side again. The clock had pushed the temperatures to the lower edge
- Phone: saving a summary to the gallery no longer waits about ten seconds
- Android app: after a look at the list of PCs it went on asking every PC every three seconds. Now it stops, which saves battery
- Phone: the Session page lists your last six sessions with their average FPS and 1% Low
- Phone: RAM, VRAM, fans and battery stand on Home in one line. They take the place of the small second map, so the phone draws less
- Phone: all alerts are in one place, in the settings. The ones about a battery only appear when the PC has one
- Phone: when a VPN on the PC closes the home network, the Phone page on the PC and the phone both say so, and what to do. The phone's search for a new address ends with an answer instead of going on for ever
- Phone: scanning the code of a PC the app already knows keeps its name and emoji, and the PC no longer lists that phone twice
- Phone: the page no longer waits for ever with "One moment..." when Lmonitor's background part does not answer; it says what is wrong and offers to try again
- The overlay comes and goes with a motion you can see again: it starts when its picture is really on the screen, fades a little and moves in finer steps. Another look (Custom, Dashboard) now waits until the old one has left
- Over the menu beside the clock the mouse shows its normal arrow, no longer the four arrows for moving
- Optimizer and Storage show their content at once. The Optimizer came up to 0.6 s after its page, and Storage waited for the biggest folder before it showed any
- Cooling test: it says that it is about cooling, not about how powerful a part is, and during the processor's part why the load is not 100%
- Cooling test: when the graphics card's power went up and down, the result says it is less exact, instead of calling it a power limit
- Network usage: a copy of about 60 MB stayed in Windows' Temp folder when Lmonitor was closed in the middle of reading. Old ones are removed
- Texts and code that nothing used any more are gone

## 1.45.0
- New logo, everywhere. Beside the clock it is a clear one-colour mark, white on a dark taskbar and dark on a light one, sharp at every display scale
- New: Lmonitor on your phone (Settings > Phone, off until you turn it on). Scan the QR code and see FPS, temperatures, charts and the moving map of your own PC on your phone, over the same Wi-Fi: no account, no internet. Android has a small app of its own (about 1 MB), iPhone a page in the browser that can go to the Home Screen
- On the phone: "I just had lag" puts a mark on the session without Alt+Tab, and the summary after the game says what happened at that moment. Also: pause or end the recording, switch the overlay and its look, warnings with vibration (not on iPhone), a second screen on its side, and the summary as a picture
- The phone page keeps the last five minutes: switching tabs, locking the phone or losing the connection no longer breaks the charts. While the game runs, each "I just had lag" mark gets its time, FPS, processor temperature and likely cause, from the same analysis as "Why was it like this?" in Sessions
- The Android app comes from your own PC, not from a store: scan the small code on the Phone page. It scans the big code itself, knows several PCs, and tells you about heat, lag, a full battery or the end of a game while it is closed, as long as something is going on that you want to hear about. It always has the version of Lmonitor on the PC and gets a new one from there; Android asks you once each time. It also connects while a VPN is on, if the VPN leaves the home network alone; if not, it says so.
- Small things on the phone, each with its own switch: night mode, theme and accent of the PC, a clock on the second screen, a celebration for a new best 1% Low, the last minute of any number (hold it), a game timer, "download finished", "the PC has cooled down", battery at 80 %, a break reminder (off at first)
- The phone page is encrypted and only for phones you let in: a code works once and for five minutes, access can be taken away, "Allow control" can be switched off, and it closes itself on public networks. The page itself comes over plain HTTP, so use it on a Wi-Fi you trust
- The menu of the icon beside the clock has the app's own look: light or dark, your colour, Persian from the right
- The part that is always on (the icon beside the clock, the overlay, FPS, the recording of your games, the warnings) is now a small program of its own, written in C++: about 36 MB of memory instead of about 300 beside a 15-minute game on the author's laptop
- The window is only in memory while it is open. Closed, it ends completely; the icon beside the clock opens it again
- A game started while Lmonitor was minimized no longer runs with a slow graphics card. The unseen window still held the card, and NVIDIA's driver left the game at a third of its clock (780 instead of 2355 MHz in God of War). Made small, the window now ends after 3 seconds; its button stays in the taskbar and opens the same page again, scrolled the same. A click on it shows the window's frame at once, its content follows when it is loaded
- The overlay's numbers no longer stand still, or show a far too low FPS for a moment, when a game keeps the processor cores busy
- The window comes up faster and with less work: its frame and sidebar first, the page right after, and what is rarely needed only when it is needed
- Opening the window takes less from the processor than in 1.44.0: it takes the processor's readings from the part that is always on, and no longer opens the sensor library or asks Windows for the same facts at every start. Together with the part that is always on it needs about as much memory as 1.44.0 while it is open
- Home stands still while a game runs behind it (its numbers go on), so it takes less from the game
- PC check and "Why is my PC slow?" say when Windows' Energy saver is on. It can stay on with the charger in, and then holds the processor back in games
- A closed window ends at once instead of waiting for its sensors, so it can be opened again right away
- Behind a full-screen game an open window now stands still: it read every sensor a second time
- What limited a game is worked out when you open Lmonitor, not while you play
- Every overlay over a game, also the dashboard and the graphs: all of it changes together, once a second, and nothing is drawn in between, also while the game loads. Windows' own work for showing the game stays about as low as without an overlay (the bar measured beside God of War, all looks beside a stand-in game). On a G-SYNC / FreeSync display an overlay's new picture now goes out at the moment the display begins a frame, so it no longer takes the place of a frame of the game (measured beside a stand-in game). Outside a game lines and rings still slide
- On a PC without an NVIDIA card Lmonitor no longer offers to report an error: a missing NVIDIA driver is normal there
- Another look of the overlay comes at once
- The overlay no longer flashes in strong blue and green while it appears
- A session goes on when Lmonitor itself was closed for less than five minutes
- AMD and Intel graphics, AMD processors and the fans of a mainboard are read by a small helper that only runs on PCs that need it (not tried on such a PC yet)
- If the new part does not start on a PC, or crashes twice in a day, Lmonitor runs as one program, as before

## 1.44.0
- Home: the warm air on your PC's map now really comes out of the vents, as a soft haze with rising wisps: further, more and faster with the fans' real speed, and from blue over amber to red with the real temperature. The opened fan shows the same air instead of arrows and dots
- Home moves more smoothly: the fans turn evenly, twice the real speed is twice as fast on the map, and new numbers no longer hold the picture up
- Home: the fans are drawn as finely as the other parts, with lit blades and a round motor cap, on the map and opened
- Update: when GitHub is busy during a download, that is said, not "the new version was not found"
- Home, desktop: a graphics card whose fans stand still is drawn standing still, and a water pump turns with its real speed
- Cooling test of both parts: "Before the test" shows the processor and the graphics card
- PC check and Optimizer: a startup entry another program wrote in its own way no longer empties the whole list of startup programs, with an error each time
- PC check: the power plan is asked directly, without starting PowerShell first (that took too long on older laptops)
- The offer to report an error comes once for the same error, and not when Windows was only slow to answer
- Home: the board's name no longer hides under a drive on some laptops
- Cooling test: if the temperatures cannot be read during a test, or something goes wrong right at its start, the load always stops
- Sessions: a PC that slept during a game counts that time as a pause, and the length, the small line and the shared picture leave pauses out everywhere
- Delete my history also removes the file about the last game
- Update: a check that answers late no longer hides a running download; a full drive is said in plain words; Tab reaches the buttons of a required update
- Home: a part of the map stays sharp and keeps its colours under the mouse (it became blurred and pale)
- Home: the warm air follows the fans also while another program is in front (it stood still there)
- Overlay, Simple and Custom: no dark shadow around the bar any more
- Overlay: a look picked while a game runs belongs to that game and no longer stays after it
- RAM on the map turns yellow at 75 % and red at 90 %, as on the overlay
- Home: the processor and graphics card tiles have the makers' colours of every other page (Ryzen was orange there)
- Home, Classic: "very hot" is said from the overlay's dark red limits (processor 90 °C, graphics card 80 °C)
- Home: the vents of the Dell G15 5510 and the Legion 5 (2022) are the same on both sides and stay inside the case
- Cooling test: the smallest texts are a little larger
- Home: the numbers of the processor and graphics card tiles are in the text colour (Intel's blue was hard to read on dark); the chart keeps the maker's colour
- Update: a newer version found while an update downloads no longer spoils that download
- Sessions: the time a PC slept no longer makes a rough game look smooth, nor a short one long enough to compare
- Overlay: Simple, Custom and Dashboard each keep their own place (the graph always did). Drag one to a corner, pick another look and come back: it is still there
- Overlay: picking another look on the Overlay page is smooth: the card answers at once, the old settings fade out and the new ones rise in
- Much lighter Dashboard overlay, just as smooth: everything on it moves together, in even steps, instead of each part drawing its own picture
- Lighter beside the clock and behind other programs: 1.5 seconds after another program came in front, fans and lines rest, the sensors are read once a second instead of four times and a real-time chart shows its 1-minute view. A click, a key or the pointer brings all back
- A required update that downloads slowly or fails now says so in plain words and offers the website; the download itself goes on
- Overlay, Custom and Dashboard: temperatures change colour a little earlier (processor 70 / 85 / 90 °C, graphics card 65 / 75 / 80 °C), also on the app's pages. Load: processor from 55 % yellow and 80 % red, graphics card from 60 % and 85 %. RAM from 75 % and 90 %, VRAM from 90 % and 95 %: games fill it on purpose. The dark red of a very hot part is lighter and easier to read
- Less RAM while the window is open: Windows' own fonts for other languages no longer stay in memory (about 385 MB of 840 on our test laptop)
- Beside an NVIDIA / AMD card the sensor library no longer loads the Intel graphics sensors nobody reads (28 MB, and it starts sooner)
- RAM no longer creeps up while the window stays open (it grew by about 15 MB a minute)
- When Windows switches the screen off, Lmonitor rests: no overlay, no drawing, no sensor readings (a game or a cooling test goes on being measured). It comes back a moment after the screen does
- Overlay page: leaving it quickly no longer writes errors and opens the error report
- Overlay page: the small pictures show the right place again when another look was dragged somewhere before
- Sessions, Heat and power: a part cooler than 40° no longer runs below the edge of the chart
- F11 back to a maximized window no longer jumps to a small one first; a minimized full-size window comes back full-size from the tray
- Cooling test: the page is tidier. The time left and the three phases at the top, only live numbers on the two parts, and the numbers of each tab with one plain
  sentence around the chart. The chart fits its readings, marks 90° and says the phase under the pointer. How far a part is from its heat limit is only shown when the hardware tells the limit.
  A test that was stopped early is no longer compared with the last one
- Cooling test: the graphics card now works evenly, without short pauses. It works harder and gets warmer than before (about 10 °C on our test laptop), so older graphics card tests are not compared with new ones
- Cooling test: the pointer on the chart shows everything of that moment (temperature, hotspot, clock, power, fans), on each tab
- Cooling test: a right click on the chart (or the mark key, Ctrl + Shift + M) marks the moment you change something, like switching on a cooling pad. The test goes on long enough to measure what it did and says it.
  When the PC clearly cools better by itself from a moment on, Lmonitor marks it too; when it is not sure, it says nothing. A test changed on the way is not compared with the others
- Cooling test: two tests side by side now say under each chart, and for each moment under the pointer, what is different and why; when the readings do not show a reason, that is said
- Cooling test: up to four tests of the same kind can be compared at once, each with its own colour and against the oldest one
- Cooling test: the result no longer says "21% better" beside "about as cool". That number added up different things; now both lines say the same, and with the power at the same temperature
- Cooling test: fans that were already fast before the test are said in words, not with a "—"
- Sessions: the right mouse button also works while sessions are compared or picked, on a day's name, and at once when a menu is already open
- Sessions: right-click a game, on top or in the list of games, for its own menu: show its sessions, change its name, select several, delete all its sessions
- PC check: a processor or graphics card that gets hot in the cooling test is no longer an "A" only because games are fine; the card says so
- PC check: after a cooling test tagged "After cleaning", "After service" or "New thermal paste", only what came later counts for the heat
- PC check: each card says from which day its last game and its last cooling test are; a click opens them. Older than two months is marked as old
- The first opening of a page is quicker: it is read ahead while the pointer rests on its name
- With the start animation off, the app no longer reads what only that animation shows
- Lighter Overlay page: only the picked look's settings are built, the previews share one background picture, and a change (a slider, a switch) takes about a third of the work.
- Fixed: on the Overlay page the card about games with anti-cheat could disappear and leave a hole after a few changes of the look.
- Lighter Sessions page: a saved session is read again only when it changed, and only the rows in sight are built. With 200 sessions the page opens in about a third of the time and another session in about half
- Fixed: in a small window the played time of a session could be cut off in Persian
- Sessions: while you compare, the list keeps its full height, and a tick no longer reads the whole report again
- Fixed: on the Overlay page "Settings for each game" was only there for Simple and Custom, though every look is kept per game; now it is there for all four
- Cooling test: each mark shows the temperature at that moment and what it became ("87° → 80°"), with a dashed line at that height; orange means hotter, green cooler
- Live graphs: one way to take a line off (the x); hiding a line by its name is gone, a hidden line leaves the chart. Without a game the FPS chart is one short row
- Network usage: a part of today that is still to come shows "—" instead of "0 MB"; the list renews itself once an hour; the second pair of color names is gone
- Settings: everything that moves (Lite mode, animations, the start animation) is in one group; the warnings are under General; the size of texts stands there once
- About: What's new and the tour are here, and only here
- Optimizer: "Changes so far" is on the left, under the power mode; the lists stay as they are while Windows is read again
- Fixed: in Persian, the Optimizer named its list of changes in two different ways
- Fixed: a cooling test that ended while you were on another page now shows its result when you come back
- Fixed: during a cooling test, a click on a saved test put its chart in the place of the running one. The saved tests are away until the test ends
- Fixed: a cooling test that is saved in the same moment you tag or delete another one can no longer lose that change
- PC check: saving a report no longer says "Checking..."
- Cooling test: two values of a result no longer touch in a small window
- Fixed: when Windows' internet list could not be read again, Lmonitor tried again without a pause while the Network usage page was open. Now it waits an hour
- Fixed: the one-minute chart of the fans started empty when the page was opened from a page without live charts
- Live graphs: "Now" shows "—" a few seconds after a game was closed; its last FPS stood there for up to a minute
- Network usage: lighter with a long history. A click on a day took about 60 ms of the window's time on a big list, now about 5
- Network usage: "Today" stays today after midnight, and "Delete my history" also forgets today's total at once
- Smoother menus and page changes on fast screens: 72 steps a second for a moment after a click, a key or the wheel (144 Hz), and new readings no longer land in the middle of a movement
- Cooling test page: lighter. It no longer builds the saved tests and the open result again every second (a click in that moment could be lost), and a running test draws its chart with about a third less work
- PC check: the cards are built once for a check, not with every step of it
- Fixed: after a visit to PC check, a changed part (like new RAM) was not noticed until Lmonitor was started again
- Hardware: a drive's size is the same in its name and in its details
- Fixed: comparing three or more sessions wrote "NaN°" when one of them had no hot spot reading; now it is a dash. "About the same as usual" could be yellow like a warning
- Fixed: "CPU hottest" and "GPU hottest" stayed English in the Persian report
- Fewer pictures for the same movement: a new reading no longer asks for up to three pictures in a row, they are drawn as one.
- Fixed: on a PC with only built-in graphics, the graphics tile of the Classic home opened a part that is not on the drawing
- Fixed: while an opened part closed, the text beside it changed to other words for a moment
- Fixed: the greeting on the Classic home stayed the same all day; drives there now turn yellow and red at the same point as on Storage
- A processor clock that Windows only estimates has a "~" on every page, not only on the Classic home
- Fixed: with a watched program in the list, the open Sessions page worked its list out again more than once a second, for as long as it was open
- Fixed: "Save a file for an AI to read" did not work for a watched program that has an FPS
- Fixed: the small line of a game that was closed and went on in the same session stopped at the first part
- Sessions: lines you opened, a half-written name or note no longer wait for you at the next visit; a full hour is "1 h" everywhere, not "1 h 0 min"
- Fixed: Alt+F9 (NVIDIA's recording key) also switched the overlay; keys of other programs no longer do
- Fixed: on a screen with 125, 150 or 175 % scaling a dragged overlay moved up to one pixel each time it was let go
- Fixed: the overlay slid in and out in Lite mode, Power saver and with Windows' animations off; it now simply appears
- Fixed: the Simple bar could show a warning from before it was switched off for a moment
- Graph overlay with "1 min": ten pictures a second instead of about fifty, for a line that moves 1.5 px a second
- Fixed: Storage. A large file that does not fit in the drive's Recycle Bin was deleted for good, without a warning. Now it stays where it is and the page says why
- Fixed: Storage. A folder that is only a link to another place is no longer counted as a big folder, empty folders are not listed, and the right button says "Working…"
- Optimizer: a switch answers about three times sooner after a click
- Settings: the arrow keys change the text and button size; pressing "Start with Windows" on and off quickly ends as the last press; the start animation does not play in Lite mode or Power saver
- About: "Delete my history" says so when a part of it could not be deleted
- PC check: with only a few games, their columns stand side by side, the newest at the right, and the places of the games to come are shown

## 1.43.0
- Overlays: one design for all of them, dark glass with small bold labels. When a part gets very hot (processor from 85 °C, graphics card
  from 80 °C) or is completely busy or full (95 %, RAM 90 %), the small bar opens with it in orange. The words on the overlays are English in both languages
- Overlay, Simple: a small bar with FPS and 1% Low that opens when a part is off, with its load and temperature, and closes when all is normal again ("Always open" keeps it open)
- Overlay, Custom: the same bar with your own numbers; vertical shows one row for each part
- Overlay, Dashboard: rings for GPU, CPU and RAM with their load and temperature, and the frame time with a line at 16.7 ms. The graph is there only while a game is open; without one
  the card is smaller
- Overlay, Graph: a capsule for each part of the PC with its charts in it, one under the other, with the last 6 seconds or the last minute; each fan has its own line and number. The Layout setting is gone
- Overlay: the lines move in even steps with the rest of the drawing (a timer of their own made them uneven); Lite, Power saver and
  "animations off" in Windows stop them
- Overlay: another look shows its own numbers at once and in full, and comes in after the one before has left; the app no longer stands still for a second now and then
- Guided tour: a last step says that Lmonitor is in beta
- Overlay: Ctrl with the overlay's key (Ctrl + F9) shows the next look, also in a game. It follows when you choose another key; a key that has Ctrl already gets Shift
- Keys: Ctrl + mouse wheel, Ctrl + "+" / "-" and Ctrl + 0 for the size of the text, F11 for full screen, Page Up / Page Down to scroll. They are listed in Settings > Keyboard
- Overlay, Simple: the temperature stands beside the load also when it was not read before; memory that was freed is not orange any more
- Overlay: comes to the front at once when a full-screen program puts itself above it
- Overlay: the background goes down to 0 %; the numbers get a soft shadow then
- Warnings: "too hot" now starts at 90 °C for the processor and 85 °C for the graphics card (it was 96 and 88); a limit you chose yourself stays
- The window and the overlays draw at most 60 pictures a second, 30 with Power saver or Lite, also on a 144 or 240 Hz screen
- Panels, menus and dialogs: glass with a soft light in the chosen colour; Lite mode keeps one solid colour
- Changing light / dark or the colour: everything changes together, with a short fade
- Sessions: a game that closes and opens again within 5 minutes goes on in the same session, with a mark on its chart; the same after a crash
- Overlay, Custom and Dashboard: numbers are white, yellow or red again, by temperature and load; only temperatures get dark red. RAM and VRAM turn
  yellow at 85 % and red at 93 %, because half full is normal. The Dashboard's dots have the makers' colours (RAM grey)
- Overlays cannot be dragged off the screen any more; with two or more screens they still go from one to another
- Sessions: everything a session can do (compare, share as a picture, note, name, pick several, delete) is in its right-click menu; "Compare", the picture button and "..." over the
  report are gone. The guided tour shows it
- Sessions: the bar under "Why was it like this?" says what it shows, and is there only when more than one thing decided the FPS
- Guided tour and What's new: much shorter, one line each
- Graphs: every line has a colour of its own again; the usage lines carry the makers' colours
- Settings > Keyboard: a small + stands between the keys; "Num +" is shown as one key
- Overlay: colours for the names that could no longer be changed since 1.42.0 are gone; the makers' colours are used
- Cooling test: works on laptops that go to 95 °C in seconds. The processor's load grows bit by bit; when the cooling cannot carry all of it, it is
  held at about 90 °C and the result says how many watts the cooling carries there. A stop in the first seconds gives no score any more
- Cooling test: the fans of the processor and the graphics card are two lines in two colours
- Cooling test: comparing two saved tests draws their charts over each other: temperature, clock, power and fan, each with its part's name; the pointer reads both tests
- Cooling test: a test that started warmer is no longer called "worse", and the result says which first test it is compared with
- Cooling test: comparing a test of one part with a test of both says that the result may not be right
- The MHz number is called "Clock" everywhere (it was "Speed")
- Home's drawing: only the warm air going out is shown, and none while the fans stand still
- Home, on laptops Lmonitor has a drawing of: click a fan to see it taken apart - the air intake, the blades with their speed, the motor and the frame, with one or two
  ways out for the air as on that laptop's drawing. The bottom and the frame of the ASUS TUF FX507 / FA507 are drawn after the real ones
- Power saver and Lite: nothing moves by itself any more and charts take a step with every new number, so they really save work
- Live graphs: each line's name and numbers stand in one list over the chart, once; the network row is gone (it has its own page)
- RAM is grey everywhere, as on the overlays
- Cooling test: the line now ends where the time ends
- Fan charts everywhere end at a usual full speed (more when your fans were faster), not just above the line: a slow fan no longer looks like full speed
- Cooling test: compare, select and delete saved tests by right-click, as on Sessions
- Overlay, Custom and Dashboard: the load of the processor and the graphics card turns yellow at 50 % and red at 85 %
- Cooling test: the temperature before the test is known at once when the page opens
- Cooling test: with an overlay on, the charger, the power mode and busy programs were shown as unknown
- Graph overlay: a little lighter, it no longer reads the network it does not show
- Sessions: small icons under the graph show sudden drops, slow-downs by heat, a game that was closed and your own marks; the mouse shows the time, the FPS and what happened.
  A dashed line shows what is usual for the game
- Sessions: pauses, loading and menus are hatched on the graph and left out of every number
- Sessions: Ctrl + Shift + M in a game marks a moment on the graph (another key: Settings > Keyboard)
- Sessions: under FPS, 1% Low and play time stands how they compare with this game's usual, and under "Why was it like this?" what changed since the session before
- Sessions: says when a game runs hotter than some weeks ago with the same settings
- Sessions: the list, the comparison and the picture show the same FPS as the report (they still counted menus and loading screens)
- A processor and a graphics card are drawn in the colours of their makers
- Lmonitor says that it is in beta, and its update check also finds releases marked as pre-release
- Home: the fans on a laptop's map look like the opened fan, and on the ASUS TUF F15 they sit where a photo of its inside shows them
- Home: a click on the heatsink lifts the cooler off the board; a click on the processor or the graphics card goes on into its layers: heatsink, thermal paste,
  the chip with its cores at work, the board. It is the map itself that opens, on laptops and desktops; a model without its own drawing shows a general shape
- Home on a desktop PC: a new drawing of the case in the style of the laptop's, with the readings beside it; a water cooler when a pump reports itself
- Home: RAM, drives, the battery and a desktop's power supply lift out of the drawing too. The RAM shows how much the game and the biggest other program hold
- Home on a desktop PC: the graphics card is drawn like the real one when its id tells which it is (for example the RX 580 cards); if not, a general shape, and it says so
- Home: the length of a graphics card is not shown any more; it was the size of the chip maker's own card, not of yours
- Home: the small charts of the processor and the graphics card are one line again; every time the window was covered left a hole in them
- Home is lighter: what stands still is drawn once, and the moving heat and air have no program for each dash any more
- Home: the number beside an opened part no longer counts up from zero (for a moment it was not the real one)
- Home map: no stray white dash beside a bent heat pipe any more; on laptops with two corner fans the right fan is the mirror image of the left one. On the ASUS TUF map and the general two-fan map the whole cooling is even: pipes, fins, exhausts, and the chips in the middle

## 1.42.0
- Lighter: on a fast screen (over 90 Hz) the pages with moving charts were drawn with every frame of the screen, twice as often as they moved.
  Home, Graphs and Network usage now need about half the processor, and the Dashboard overlay about a sixth (measured on a 144 Hz laptop)
- Lighter: an overlay that is switched off gives its graphics memory back, the bar beside a graph is read at its own pace, and nothing is read
  or worked out for a window that nobody sees.
- The overlays go back to their place when a display is added, removed or gets another resolution
- "Animations off" in Windows now also stops the fans and the air on Home
- A known mandatory update no longer gets stuck when its signed file cannot be read for a moment
- Fixed on the way: a damaged undo list or scan list no longer stops anything (it is kept aside), a game that was closed after a few seconds does
  not stay "running" in the list, "could not look" is no longer shown as "nothing found" in the PC check, long drive names no longer cover the
  free space, a report hides user names with a space in them, the PC going to sleep ends a cooling test,
  and the Classic page no longer says "Processor changed" when only its name was written in another way
- PC check: each part shows one big number, what it means and a picture of it (a column for each game, or bars for drives, battery and fans).
  The page fills the window instead of leaving it half empty, and fits a small window almost without scrolling
- PC check: a game's column stands out in every card and says which game it is; a click opens that session. The fan bars are drawn against a
  usual full speed (6000 rpm on laptops, 3000 on desktops; more if yours turned faster), not against the fastest speed seen so far
- PC check: one button checks everything: what slows the PC down right now, then every part. The two boxes on top became one narrow panel
  beside the parts, with how busy the PC is this moment
- Sessions: the moments when FPS fell stand under the chart (beside it in a wide window); a click shows one on it. The sentence on top also says how long the game was slow
  altogether, "All numbers" is two columns of small cards, and a yellow dot in the list marks a game
  that was not smooth
- Sessions: "Watch a program" in the "..." menu. Pick any open program, also one that is not a game; Lmonitor watches it until you stop it or
  close it, and shows how much of the processor and RAM it used. Such a session never counts for the usual FPS of your games
- Sessions: the suggestion stands before the reasons, the headings under the report are bolder, and the list is not longer than the report beside it
- Sessions: a shorter "..." menu. "Save as picture" is gone ("Share as a picture" does it), and so is "Measure FPS": every game is recorded anyway
- Sessions: a slow moment is listed only when its reason is known; the chart still marks every one
- Overlay: the picture of the Custom look shows its numbers under each other, so they can be read. A script's window was taken for a game called
  "Python" and got overlay settings of its own; that no longer happens, and the entry is gone
- Sessions: Compare could say that a session no longer exists although it was in the list
- PC cooling is a page of its own under Hardware: the cooling test, and beside the saved tests a small card that says if the PC still cools as in
  its first week. PC check no longer repeats it
- Overlays can be dragged with the mouse only while Lmonitor's own window is in front, never by accident in a game (no top edge, no Ctrl, no button)
- Optimizer: Battery saver works on laptops that have only their maker's power modes; it also lets Windows save energy as soon as the charger is
  out. Not shown on a desktop PC
- A guided tour for a new install: ten short steps, about a minute. After an update a card lists what is new and can show it to you. Both can be
  seen again in Settings; they never open in the tray or while a game runs
- Sessions: the small picture of a game's FPS in the list is shown only when the window is maximized or full screen; the arrow and its colour always
- Sidebar: Home, Sessions, Overlay, Hardware, Graphs, Tools and Settings, with their pages under them; no tabs on top of the pages any more,
  the page's title shows where it is. The bar, the dashboard and the graph overlay each have their own switch there; in a small window the
  lists open beside the icons
- Overlay: one page instead of a page and "Advanced settings". Four looks: Simple, Custom, Dashboard, Graph; under them only the settings of the
  chosen one. "Full" became Custom with the same numbers. F9 always works
- Overlay: F9 can be any key you like (also with Ctrl, Alt, Shift, or a side button of the mouse). It says when Windows, the game or another
  program uses that key, and "Back to F9" is one click
- Sessions: how long each game was played and a small picture of its FPS stand in the list; the game's own icon; the highest CPU, GPU and hot
  spot temperature and the average of all of them; up to five sessions side by side. Games are always recorded, the switch for it is gone
- Cooling test: three numbered steps, a short "ready?" list and one big start button; while it runs, Stop is on top
- Live graphs: ready-made graphs in three groups (while you play, one part, compare the parts); the network left the chart, its speed is at the
  bottom of the page
- Network usage: 7 / 15 / 30 days stand in the list they change. Storage: "Check again" stands beside the files it checks
- Home: the line beside the small cards ends where the cards end
- Graph overlay: one overlay with up to all ten charts (it was six, and a second overlay); charts of a second graph overlay moved into it
- Sessions: a quieter page: one sentence, the main numbers, the chart and one suggestion; the reasons, heat and power, the game's settings and all numbers open on a click
- Menus, lists that open and dialogs look and move the same everywhere; no movement in Lite mode, Power saver or with animations off in Windows
- Panels look more like glass, in every colour, light and dark; the line around a button shows only while the keyboard is used
- Updates: when a download stands still for 20 seconds or fails, a link to the newest version on GitHub is shown
- Fixed: the light that passes over the logo at the start was a square
- Visual review of every page, box and menu (Persian and English, 1920 x 1080 and 1280 x 800, dark and light): about 140 fixes.
  Among them: a warning that is still going on says so and goes away when it is over; free space is counted as Windows counts it;
  the map and the tiles beside it show the same number; a VPN or another tool is never shown as a game in the sidebar; a report of a
  game that paused often is not green any more; "All details" in Persian no longer flashes mirrored; a failed update says so and
  offers "Try again"; an empty name from the PC's maker ("System Product Name") is not shown; the window keeps moving while a game
  covers another screen; "1 change" and "3 changes" instead of "change(s)"; the desktop drawing keeps its labels apart
  and in order in Persian; the small words beside the parts are easier to read in a small window
- Sessions: when games cannot be recorded because FPS is not counted, a card on top says why and has a button for it, also with older
  sessions in the list; the button on top no longer says "Records your games" then
- Sessions: "Compare" starts with the closest session played the same way (the same FPS lock, frame generation, power, graphics card);
  a click on another one changes it
- Sessions: a short note of your own for each session, shown in the list and in the comparison
- Sessions: the report goes from what happened to why to what you can do; slow moments with the same reason are one row
- Sessions: "than usual" only counts sessions played the same way, and is said on top when the game ran at an FPS lock
- Sessions: Tab, Up / Down and Enter pick a game and a session
- Sessions: green and yellow only mean faster / better and slower / worse; the reasons and the parts have colours of their own, an arrow
  says faster / slower without colour, no tiny text, darker green and yellow words in the light theme
- Sessions: for offline games Lmonitor reads the game's own settings file (resolution, quality, DLSS / FSR / XeSS, frame generation, FPS lock)
  and shows them in the report, says what changed between two sessions, and gives advice that fits the game and the graphics card.
  A game it does not understand looks as before; games with an anti-cheat are left alone; nothing is ever written
- Back returns to the same place of a page (its scroll, the Hardware tab, the chosen session) and closes an opened part of the
  drawing first
- Fixed: Alt + Left did nothing
- Keyboard: Tab reaches the sidebar, tabs, buttons, switches, choices, sliders and the overlay designs, with a visible line around the chosen one
- Home: the line under the laptop drawing (is this your model's usual layout or a guess) is bigger and easier to read
- Sessions, before and after: it says when the two cannot be compared fairly (another FPS lock, frame generation on in only one,
  charger or battery), and then calls no number better or worse
- Optimizer: a preset that only partly worked names the steps Windows did not accept
- PC check: "Not enough data yet" says how many more games it needs, or that the temperature could not be read
- Cooling test: it stops, says why and gives no result when the temperature of the part it loads cannot be read for 10 seconds
- Cooling test: the start button is there from the first look, right under the warning (no "I understand" step)
- Settings > Animations > Power saver: the moving air dots and the lines on the heat pipes are taken off the Home map, so it has less to draw
- Storage: the temporary files that take the most space come first; rows with almost nothing to clean are hidden and never cleaned unseen
- Settings > About: two columns when the window is wide enough
- Share card: one sentence says whether the game was smooth
- Network usage: the "right now" chart shows its top speed, its time and which colour is download and which is upload
- Plain language: every text of the app (English and Persian) rewritten for people who know nothing about computers, with one
  glossary (docs/GLOSSARY.md); each technical word that stays (FPS, 1% Low, Frame time, Stutter, CPU, GPU, RAM, VRAM, rpm, W, MHz...)
  has a small "i" with a one-line meaning, and Settings > About lists them all. What's New of older versions is history and stays
- Sessions: a one-line intro that can be closed; the verdict first says whether the game was smooth, then why, then what that means for you
  (the measured numbers are in its "i"); FPS, 1% Low, Stutter and Hottest are explained; "All numbers" has plain titles and checks, also for older sessions
- One name for the FPS cap everywhere: "FPS lock". "Measure FPS (1 minute)" says what it does. The cards of "All numbers" fill their
  rows; frames are called Frame; the two frame-time cards that repeated 1% Low / 0.1% Low are gone
- PC check: "Good to know" shows only what needs a look; the rest stays in the saved report
- Menus and hints stay inside the window: the Home overlay menu wraps its text and shifts to fit, every hint uses one box that
  flips and shifts, the Graphs "add a line" menu ends at the page's end. The overlay dashboard has a dashboard icon
- Home on battery: the time left is no longer cut off in Persian (it says only how long the battery lasts)
- Persian: the wallpaper's coloured glow no longer sits behind the top bar
- Cooling test: a saved file that cannot be read is never written over (it is put aside), and deleting tests keeps a copy first
- PC check, part by part: processor, graphics card, memory, storage, fans and battery (laptops) each get a grade
  A / B / C (or "not enough data") made only from what Lmonitor already keeps, worst first, with why and one action;
  one sentence on top follows the worst grade; cooling over time with its chart or, while it learns, its progress
- The full scan is a button in the grade banner on top and also runs by itself once a day and after an update (never during a game); its
  findings go into the matching part or "Good to know". The 0-100 health score is gone (it contradicted the grades)
- Overlay page: every preset tile (all of one size) shows its overlay's real design with fixed sample numbers, drawn only
  when a setting changes, so the page costs almost no processor time; the place and F9 are in one small card under them; a
  new background drawn by the app in your own colours
- Two graph overlays keep a margin from the screen's edges and stand in line, one under the other, never on top of each other
- One source for every page: the fans are written the same way everywhere ("2500 / 2800 rpm"), "today" on Home and on Network
  usage is the same number (Windows' records, read once by themselves as administrator, plus Lmonitor's own count since
  then), and the first-run check and the Overlay page agree on what can be read
- PC check says how the last cooling test stands to your baseline ("same as baseline") instead of a number out of 100
- Classic Home: a Windows or driver change and each game that runs differently since then are short items of their own
- First-run screens are as high as their content; the "Your PC, part by part" slide has its own picture
- Sessions work out by themselves what limited each moment of a game: an FPS cap or V-Sync, the graphics card, the
  processor (its busiest core), power (driver limit or battery) or heat; loading screens, menus and alt-tab are left
  out of every number. A drop is a fall under the cap or under the game's normal learned from earlier sessions, each
  with its likely cause and how sure (a background app by name, heat, power, memory, disk, processor, graphics card,
  or "not visible in the sensors"), plus hitches per minute, a colour-coded timeline, tips and one sentence per game
- A session held at its FPS cap is never "slower than usual": only sessions without a cap are compared, with this game's
  other ones without a cap; a capped one says what the game usually reaches without that cap instead
- Network usage: the live chart is one line without holes
- Sessions with frame generation (DLSS / FSR / XeSS FG, AFMF; PresentMon's FrameType) show both numbers ("120 FPS, 60
  rendered") and are analysed on the rendered frames; a Reflex / VRR cap just under the screen's rate (138 at 144 Hz)
  counts as a cap, not a drop; the PC latency is shown where the game reports it (Reflex)
- The Sessions page is laid out around the analysis: the verdict and four key numbers, the timeline, what limited the
  game with its drops and tips, then the charts and details (closed until asked for)
- The sidebar order is now Home, Hardware, Sessions, Overlay, Graphs, Tools
- Layout pass: pages grow with the window (up to 1560 px) and use more columns when wide (Sessions report, Settings,
  Storage, PC check); Graphs fills the page; the start animation's laptop boots Lmonitor (no picture of one laptop)
- Sessions show the game's real name ("God of War Ragnarök", read from the game's file), start-end and length in the
  list, one short sentence per game, the chart above the timeline, only the states that happened; the share card
  uses clean names ("Core i7-12700H", "RTX 4070 Laptop", "ASUS TUF Gaming F15")
- Overlay: big preset tiles with each overlay close to its real size; PC check cards as tall as what they say,
  "Good to know" in one line each with More
- Cooling test: the processor load only takes time nobody else wants, so internet, VPN and other programs keep working
  (they stopped before); with "Both" the graphics card is really loaded (it stayed idle); a heavier processor loop; a
  processor held back by the PC's own power limit while cool no longer loses points; no score for an idle card
- Cooling test: "No time limit" (runs until you stop it), the graphics card's hot spot live, in the result, in the
  score and as a stop at 105 °C; the time ring, phases and chart move smoothly
- PresentMon is asked for frame types and PC latency (they were never delivered before); the Windows lock screen is
  not a game; quitting a game is not a drop; sessions held at your own FPS cap are not marked slow
- PC check reads the battery's wear from Windows' battery report and the drive's temperature on every PC
- Smart cooling test: ends by itself when the temperature stands still (2.5 to 10 minutes), then measures two minutes of
  cooling down; a check before the start (mains power, power mode, busy programs, idle temperature); live temperature,
  speed, power and fans; says whether heat or the power limit held a part back, when and how much; a score against this
  PC's first test in the same mode, with the reasons; compares only tests under the same conditions; tags, two tests side
  by side, a share card and an optional reminder every three months (off by default). It still only measures
- Sessions: a game picker on top of the list, a legend for its colours, a Frame time chart, what limited the game as a
  band behind the chart, "All measurements" as cards; every fact is said once
- Home fits a 1280 x 800 window: what the drawing shows is not listed again, the last cooling test is one row under
  "Cooling over time"; Start with Windows is only in Settings;
  Classic has live temperature and network charts; PC check cards have equal heights
- Background programs are mentioned only when they really pressed the PC; Windows' own shell programs (LockApp, explorer
  and others) are never games, and their old sessions are hidden
- Persian: no English left in session details and pictures, dates in the window's language, one kind of digits, numbers
  with their unit and % in the right order; the Storage buttons no longer cover the card titles
- Graphs: round, different steps on every scale with the unit that fits (B/s, KB/s, MB/s), a chart as tall as its lines
  need, and a small table with now / lowest / average / highest; Network usage shows 24-hour times in both languages
- An error report that was copied or closed is not offered again at the next start; errors from before the installation are
  not offered
- The page search (Ctrl+K) has a solid background: the page's text no longer shows under its list
- Your PC: a reading beside the laptop opens its part like the drawing does (click, or Tab and Enter);
  each line ends in a dot of the part's own color
- The overlay shows a dash instead of "N/A" while there is no game or no reading, the same as its previews
- Overlay previews show the last real values (the FPS of your last game) or a dash; displays have friendly names
- Share card: the frame time is drawn from 0 with the typical frame marked, up to its 99.5 % second; higher spikes are
  cut there and marked
- Cooling test: each test says in plain words how it stands to your baseline ("3% better", "same", "5% worse");
  comparing two tests says the result in one sentence, and up to 2 °C / under 3 % counts as about the same (the rule of the Sessions comparison); "Watching..." shows its progress and ends
- Hardware: drives as "WD SN560 · 1 TB · C and D", the display's resolution and Hz, "All details" inside the parts card
- PC check: free space of every drive and the battery's Wh (now / when new) as bars
- Home: in a tall window the live temperatures and the last cooling test under the list; wider drive bars in Classic, whose
  temperature chart has a scale of at least 20 degrees
- First start and What's New run from the right in Persian, "Checking..." ends with an honest answer; the start
  animation's laptop screen stays dark with the glowing logo while the lid opens
- Every drive is shown as what it really is: NVMe, M.2 SATA, 2.5" SATA SSD or hard disk, from the bus, the media type and
  the drive's own form factor. The laptop map, its label, the zoom and the close-up follow it (before, a SATA drive opened
  the NVMe picture); a drive Windows says nothing about is a plain "Drive". The drive's panel lists the PC's other drives
- Sessions, smarter analysis: whose cap it is (the game's, the driver's, RTSS, V-Sync), how it stands to the screen's rate,
  what this PC could do without it (from your other sessions of the game, else a rough estimate from the load, else it says it
  is not known), the limiter by name with its evidence, what the cap gains in degrees and watts, and ranked tips
- Today's network total is kept over a restart, so Home and Network usage agree from the first second; live speeds on Home use
  the unit that fits (B/s, KB/s, MB/s) and move every second
- Overlay: the place grid always marks where the overlay is, also after a drag, and works from the keyboard
- Sessions: the game picker and "All measurements" look like the controls they are. Tools: each page's action sits with what it
  acts on; Optimizer and Network usage read by themselves when they open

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
