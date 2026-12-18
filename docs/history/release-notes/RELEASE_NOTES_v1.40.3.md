# Lmonitor 1.40.3

Download `Lmonitor_Setup_1.40.3.exe` below. Windows 10 (1809 or newer) / 11, 64-bit, administrator rights.
This is a required update: 1.40.x installs it by itself.

## Fixed
- Laptops in the list that showed the plain drawing are now recognised. Only one year of some
  models was known: for example the HP Victus 15 was known as 15-fb0 only, so a 15-fa0, 15-fa1 or
  15-fb1 showed the plain drawing. Every year that shares the same inside is now recognised:
  - HP Victus 15 (15-fa, 15-fb), HP Pavilion 15 (15-eg, 15-eh), HP 15s (15s-eq, 15s-fq)
  - Lenovo IdeaPad 3 15 (2021: 15ITL6, 15ALC6; 2022: 15IAU7, 15ABA7, 15AMN7)
  - Dell Inspiron 15 3500, Dell G15 5515, Dell G15 5530 / 5535
  - Acer Nitro 5 AN515-45, Acer Aspire 5 A515-43 / A515-55
- A model that is not in the list still shows its parts only, with no made-up cooler.
