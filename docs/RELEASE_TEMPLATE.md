# Release template

How to write a GitHub Release and the in-app *What's new* for a new version of Lmonitor.

## The GitHub Release

- **Tag:** the bare version, e.g. `1.40.5` (no `v`). Target `main`.
- **Title:** `Lmonitor 1.40.5 - <the main benefit in a few words>`, e.g. *Lmonitor 1.40.4 - know when your cooling needs a service*.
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
- Every claim must exist in the released code; every number must be measured (see `docs/history/QA_REPORT_1.41.0.md`). If unsure, leave it out.
- Attach **both** `Lmonitor_Setup_X.Y.Z.exe` and `lmonitor-update.json` of the same build. Never tick *Pre-release*: the update check only reads the latest release.
- Add a short `## X.Y.Z` part at the top of `CHANGELOG.md` (`tools/dev.py release` checks for it).

## The in-app *What's new* (`WhatsNew.ENTRIES` in `lmonitor/engine/appinfo.py`)

- **3 - 5 slides at most**, only what the user can see or feel: a new feature, a visible improvement, an important fix they would have noticed.
- Each slide: a short **title** and **one sentence** of text, in English and in Persian (`lmonitor/qt/qml/Lmonitor/fa.js`), plus an animation (`anim`) where it helps.
- Never mention internals, refactors, tests, timers, file names or version numbering.
- An update with nothing the user can see gets **no** What's new entry - it just updates quietly.
- It is shown once after the update, can be skipped, and stays reachable from *Settings > About > What's new*.
- Tests 76 / 78 check the order of the entries (newest first).
