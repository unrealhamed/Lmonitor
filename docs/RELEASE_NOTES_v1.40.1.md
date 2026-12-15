# Lmonitor v1.40.1

A fix for older and slower laptops, and a Home that opens at once. Settings and game history are kept on upgrade.

## New
- **Home opens at once:** the last full reading of the parts is kept (`%APPDATA%\Lmonitor\hardware_layout.json`), so the drawing is there as soon as the window opens; Windows is not asked again at every start. It is read again by itself after an update of Lmonitor, when the memory size changed, or when the reading is a week old.
- **Settings > Read my PC again:** after you change or add a part. The drawing stays while it reads, then shows the parts as they are now and says whether anything changed. If Windows does not answer, the drawing stays as it was.

## Fixed
- **Older laptops were drawn as a desktop PC on Home.** On a slow or busy PC, Windows' hardware list (WMI) can take longer than Lmonitor waited, and "not known" was then taken as "desktop". Lmonitor now asks Windows and the firmware directly, in about a millisecond: the case type, whether Windows calls the PC mobile, whether it has a lid and whether its battery is a UPS. A desktop on a UPS stays a desktop. Never from the age or the model of the processor or graphics card.
- **When nothing tells laptop from desktop,** Home shows no drawing and says so (it showed a tower); every reading stays in the panel.
- **A slow start fills in later:** the drawing comes with what is known at once; Lmonitor asks Windows once more, with more time, and then adds the memory, the board and the rest. The maker and model come from the registry in the meantime, so the right laptop family is found. A hardware list that does not answer is written to the log.
- The start animation uses the same rule, so it shows the same kind of computer as Home.
- **Battery 255 %:** some old laptops do not report their charge; it showed as 255 %. It is `--` now.
