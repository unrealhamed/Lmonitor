# Lmonitor v1.40.2

Laptops drawn from their own inside, and fixes for older Windows. Settings and game history are kept on upgrade.

## New
- **26 laptop families with their own drawing.** Each one was drawn from photos of its real inside (public teardowns): the fans, fins and heat pipes, the memory and drive slots, the 2.5-inch bay and the battery where they really are.
  - ASUS: X540 / R540 / A540 / D540, Vivobook 15 X515 / F515, ROG Strix G15 G513, TUF Gaming F15 / A15
  - Lenovo: IdeaPad 3 15 (2020, 2022), IdeaPad Gaming 3 15 (2021, 2022), Legion 5 15 (2020, 2021, 2022), ThinkPad E15
  - HP: 15 (15-dw), 15s (15s-eq3 / fq5), Pavilion 15 (15-eg), Victus 15 (15-fb0)
  - Dell: Inspiron 15 3580-3595, Inspiron 15 3501 / 3505, Vostro / Inspiron 15 3510 / 3511 / 3520, G15 5510 / 5511, G15 5520 / 5525
  - Acer: Aspire E1-572 / E1-532 / E1-570, Aspire 5 A515-54, Nitro 5 AN515-55 / 44, Nitro 5 AN515-57, Predator Helios 300 PH315-52
- **No made-up coolers.** A laptop whose model is not in the list shows its parts only (processor, graphics, memory, drive, battery), with no invented fans or pipes. Before, it got a generic layout that could look like another laptop.
- A hard disk or SATA SSD is drawn as a 2.5-inch drive; a family with an empty 2.5-inch bay shows the bay.
- The labels beside the drawing take the place of their part's height, so their lines never cross.

## Fixed
- **Update check on older Windows:** it failed with `CERTIFICATE_VERIFY_FAILED` although the PC's time was right and the browser worked. Windows fetches a missing root certificate only for its own programs, and Lmonitor only used the ones Windows already had. Lmonitor now also carries Mozilla's list of root certificates (certifi). The installer is still checked by its signed size and SHA-256 before it runs.
- The error said "Could not check: Could not check: ..." twice; a failed download is now called a failed download.
- The panel beside the drawing showed "X" as the computer's name on laptops whose firmware calls the family just "X"; the model is shown instead.

## Note for older Windows
A PC on 1.40.1 whose update check fails with the certificate error cannot reach 1.40.2 by itself: install 1.40.2 once by hand from the release page. Later updates work on their own.
