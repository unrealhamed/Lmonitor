# Release template

How to write a GitHub Release and the in-app *What's new* for a new version of Lmonitor.

## The GitHub Release

- **Tag:** the bare version, e.g. `1.45.1` (no `v`). Target `main`.
- **Title:** `Lmonitor X.Y.Z beta - <the main benefit in a few words>`, e.g. *Lmonitor 1.40.4 beta - know when your cooling needs a service*.
- **Body** (English first, then the same in Persian inside `<div dir="rtl">`):

```markdown
**<One sentence: what this update gives the user.>**

⬇ Download `Lmonitor_Setup_X.Y.Z.exe` below · Windows 10 / 11, 64-bit · installs over the old version, your settings stay.

### New
- **<Feature>** - <one line: what the user can now do or see>.

### Better
- **<Area>** - <one line: what feels better, with a measured number if there is one>.

### Fixed
- <What the user saw that was wrong> - <now it does X>.

<details><summary>For developers</summary>

- <internal changes, file names, refactors, tests - only here>
</details>
```

Rules:
- 3 - 6 bullets per section, **one line each**, plain words. Leave out an empty section.
- Write about what the user can **see or feel**. Internals (refactors, timers, binding loops, file names, packages, tests) go only in *For developers* or in `CHANGELOG.md`; mention them in the main text only by their effect ("the window opens faster").
- Every claim must exist in the released code; every number must be measured. If unsure, leave it out.
- Attach **both** `Lmonitor_Setup_X.Y.Z.exe` and `lmonitor-update.json` of the same build. Publish it as the *latest release*, not as a pre-release (the website's download button opens the latest one), with "beta" in the title while Lmonitor is in beta (see [RELEASING.md](RELEASING.md), section 3).
- Add a short `## X.Y.Z` part at the top of `CHANGELOG.md` (`tools/dev.py release` checks for it).

## The in-app *What's new* (`lmonitor/data/whatsnew.json`)

- Add **one block at the top of `versions`**; no code changes. `{"version": "X.Y.Z", "items": [ ... ]}`
- **3 - 6 items**, only what the user can see or feel: a new feature, a visible improvement, an important fix they would have noticed.
- Each item: `icon` (a name of `icons.js`), `title` and one plain sentence `text` (both `[English, Persian]`), `page` (its label in `Main.qml`) and
  `spot` (the part the tour points at; several names = the first one on screen).
- A part without a name yet: put `Spot { name: "my.part" }` inside it in its QML file.
- Never mention internals, refactors, tests, timers, file names or version numbering.
- An update with nothing the user can see still needs a block (test 103 asks for one for the current version): name real improvements of this version only, the ones a user is most likely to notice. Fewer than 3? Then wait with the release.
- It is shown once after the update, can be skipped, and stays reachable from *About*.
- Test 103 checks the pages, parts, icons, both languages and the order (newest first).
