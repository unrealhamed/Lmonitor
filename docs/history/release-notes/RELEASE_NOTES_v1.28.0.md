# Lmonitor 1.28.0 - 2D only, a clearer desktop map, real cooling layouts, network details

## Removed: the 3D view
- The 3D hardware maps (laptop and desktop), the 3D view switch, the 3D start animation and
  everything only they used (Qt Quick 3D, its meshes, textures, shaders and Python code) are gone.
  The program folder is about 20 MB smaller (122 -> 102 MB) and the installer 6.5 MB
  (44.9 -> 38.4 MB). Old settings files lose their 3D switch on load.

## Desktop PC
- **New map, built around the motherboard**: the processor, memory slots, M.2 drives and the
  graphics card in its slot sit on it; front fans on the left, the back's I/O on the right, the
  power supply and the drive cage in the bottom chamber. Each part shows its own values on it
  (no label column, no long leader lines); a click opens everything about it. The motherboard is a
  part of its own (model, size, slots used).
- **Case fans as reported**: as many as the motherboard reports, drawn in the usual places (and
  the drawing says so), otherwise empty mounts marked "not reported" - never an invented count.
- **The power supply is a real part**: its model and wattage come from the PC's firmware (SMBIOS
  type 39) or from a power supply that reports itself over USB (Corsair HXi / RMi / AXi, MSI MEG Ai,
  through LibreHardwareMonitor), else "Model not detectable" with the reason. The processor's and
  graphics card's power is no longer shown in its place (it stays on their own panels).
- **The start animation is 2D**: the tower lands, powers on, the glass door swings open, the inside
  powers on, the parts come apart and back together, and it lands on Home - plain 2D shapes.

## Laptop
- **The drawing follows the model's cooling layout**: one, two or three fans, fin stacks and side
  vents, heat pipes for laptops with and without a graphics chip, single-fan layouts on either side.
  Recognised families use their usual layout (public teardowns); a fan count the laptop itself
  reports always wins; otherwise the drawing is a marked guess. Under the drawing it says which.
- Better model detection: the product version (Lenovo puts the readable name there) and the SKU.

## Home and network
- Disk and Network use a teal (in / read) and an amber (out / write) that fit the app's colours.
- Clicking Network opens the Network usage page, which now starts with a live part: both speeds
  with the last minute, the adapter and its type, link speed and IPv4 address, and what was used
  since start-up and today - then the history per day, hour and program as before.

## Lighter
- Home's moving parts step 30 times a second instead of 50 (20 on weak PCs); the charts step 30
  times a second on weak PCs. The pointer tilt of the drawing was removed.
- Measured on the author's laptop (Home, 15 s, off-screen window): laptop 22 -> 18 % of one CPU
  core, desktop drawing 28 -> 17 %, desktop RAM 351 -> 318 MB. "Reduced motion" uses 6 %.

## Not verified
- Not tested on a real desktop PC, a power supply that reports itself, or a laptop other than the
  author's ASUS TUF F15 (other layouts were checked with simulated hardware).
