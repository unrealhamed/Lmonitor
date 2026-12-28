# How to publish a new version

Short version: change the version number, run the tests, build the installer, tag it, upload the installer to **Releases**.

## 1. Prepare
1. Edit `lmonitor/engine/appinfo.py`, class `AppInfo`: `VERSION = "1.44.0"` -> your new number (for example `1.44.1`). This one number is used by the program, the exe's version info, the installer and the *About* page.
2. Add a `## X.Y.Z` part at the top of `CHANGELOG.md` and write the release text by [RELEASE_TEMPLATE.md](RELEASE_TEMPLATE.md).
3. Add a block for the version to `lmonitor/data/whatsnew.json` (3 to 6 short items, English and Persian; test 103 asks for it).
4. Put the number in the examples of `.github/ISSUE_TEMPLATE/bug_report.yml` and `docs/BUILD.md` (Status).
5. Build the website's pages again, they show the version (test 114 compares them): `python tools/site/build_site.py`. Its texts are in that file; never edit `docs/index.html` or `docs/fa/index.html` by hand.
6. Run the tests of the parts you changed: `python tools/dev.py test 83 85` (without numbers: all of them). Every line should say `ok`.

## 2. Build
1. Run `scripts/build_installer.bat` (see `docs/BUILD.md`). It also writes the signed `_output\lmonitor-update.json` of exactly this installer (mandatory, unless `LMONITOR_OPTIONAL=1` is set). Attach both files; never mix files of two builds.
2. Install the result `_output\Lmonitor_Setup_<version>.exe` on your own PC and check: the program starts, the tray icon appears, the overlay works, Uninstall works. **Do this before publishing.**

## 3. Publish on GitHub
1. Commit and push your changed files, `docs/` with the website too (in Persian, step by step: [DEVELOPING.fa.md](DEVELOPING.fa.md), part 7).
2. On GitHub: *Releases > Draft a new release*.
3. *Choose a tag*: type the bare version, for example `1.44.1` (no `v`, like the earlier tags), and choose *Create new tag on publish*. Target: `main`.
4. Release title and description: follow [RELEASE_TEMPLATE.md](RELEASE_TEMPLATE.md) (the title says the main benefit).
5. Drag **both** `Lmonitor_Setup_X.Y.Z.exe` and `lmonitor-update.json` (from the same build) into the *Attach binaries* box and wait until the uploads finish.
6. Leave *Set as a pre-release* **off** and *Set as the latest release* **on**, then press **Publish release**. The download buttons of the website open the *latest release*, and a pre-release is never that one: the button would keep offering the old version.
   - Lmonitor is still in beta: say "beta" in the title and in the text.

## 4. After publishing
- Open the Releases page in a private/incognito window and download the file to check that it works for others.
- Optionally add the SHA-256 of the installer to the release text: in a command prompt run `certutil -hashfile Lmonitor_Setup_X.Y.Z.exe SHA256`.
- Never upload the installer into the repository itself, only to Releases.

## 5. Signed updates and mandatory updates (from 1.28.1)
Every release should carry a signed manifest, `lmonitor-update.json`. With it, the app knows the installer's exact size and SHA-256 and refuses to run anything else. It also decides whether an update is **mandatory**. Without a valid manifest, an update is always optional: a missing, unsigned or changed manifest can never block anyone.

**Once only: the release key**
1. Run `python tools/sign_release.py --new-key`. It writes the secret key to `%USERPROFILE%\.lmonitor\release_ed25519.key` and prints the public key.
2. Put the public key in `lmonitor/updater.py` as `PUBLIC_KEY`. This is already done; the current key starts with `fec67974`.
3. **Back up the secret key file** somewhere safe and offline, such as a USB stick or a password manager.
   - Never commit it.
   - Never attach it to a release.
   - If it is lost, versions that trust this key can no longer receive mandatory updates. Optional updates still work.

**What the app trusts**

| The release has | What the app checks before it runs the installer | Who vouches for the file |
|---|---|---|
| a valid `lmonitor-update.json` | Ed25519 signature, version, size and SHA-256 | the release key, which is not on GitHub |
| no manifest, or one that is not valid | the size and SHA-256 that GitHub states for the file | the GitHub account only |
| neither | nothing: the app refuses and offers the release page | - |

In the second case somebody who took over the GitHub account could offer another installer (never as a mandatory update). So never publish a release without the manifest.

**Rules the updater relies on (checked in 1.29.0: breaking them broke the update)**
- The tag is the same version as `AppInfo.VERSION`. Releases use the bare number (`1.41.0`); Lmonitor 1.29.0 and newer read it with or without a `v`. 1.28.1 / 1.28.2 need the `v`: with a tag like `1.29.0`, they look for the download at `/download/v1.29.0/`, which does not exist.
- The installer attached is **`Lmonitor_Setup_X.Y.Z.exe` of exactly that version**.
  - A release `v1.29.0` that carries `Lmonitor_Setup_1.28.2.exe` makes 1.28.2 install itself again and again.
  - 1.29.0 and newer ignore such a release (no update offered).
- `lmonitor-update.json` (signed, see below) is attached to the same release. Without it an update can never be mandatory.
- Lmonitor installs an update like this:
  1. It closes.
  2. A small script waits until it has really exited (up to 60 s).
  3. The script runs the installer with `/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /LOG`.
  4. It writes the installer's exit code to `updates\install_result.txt` in Lmonitor's own folder (1.40.0; before: `%LOCALAPPDATA%\Lmonitor\updates`).
  5. It starts Lmonitor again.

  At the next start, Lmonitor reads that file. If the install failed, the update screen says so (with the installer's code) and offers *Try again*. After three failed tries it also offers the release page. The installer's own log is `install_log.txt` in the same folder.

**Each release**
1. Build the installer as usual (section 2). `scripts/build_installer.bat` already signs it as a mandatory update.
2. Only to sign it differently, by hand. For an optional update:
   ```
   python tools/sign_release.py _output\Lmonitor_Setup_X.Y.Z.exe
   ```
   For a **mandatory** update, with the reason shown to the user in both languages:
   ```
   python tools/sign_release.py _output\Lmonitor_Setup_X.Y.Z.exe --mandatory --reason-en "it fixes a crash on startup" --reason-fa "مشکل بسته‌شدن برنامه در شروع را درست می‌کند"
   ```
   To make the update mandatory only for versions older than a given one (others get it as optional), use `--min-version 1.28.0` instead of `--mandatory`.
3. In the GitHub release (section 3, step 5), attach **both** files: `Lmonitor_Setup_X.Y.Z.exe` **and** `lmonitor-update.json`.
   - The manifest must sit in the same release as the installer.
   - The manifest's version must equal the tag.
4. After publishing, start an older installed version to check. It should show the "Required update" window. "Update now" downloads, verifies, installs and restarts Lmonitor. "Close Lmonitor" closes it completely.

**How the app behaves**
- **Detection:** the newest release (pre-releases too) is newer, its manifest's Ed25519 signature checks out, and it says `mandatory` (or the running version is below `min_version`).
- **While a mandatory update is pending:** the window covers everything and the overlays stay off. Closing the window or pressing "Close Lmonitor" quits the app, the tray and every overlay with it.
- **Download checks:** the download is checked for size and SHA-256 while it arrives, and again right before it runs. An interrupted or wrong download is deleted, and the user sees "Try again".
- **Offline:** a mandatory update that was verified once is remembered (the signed manifest itself). It still applies offline. A network failure alone never creates a block and never lifts one.
- **Withdrawing a mandatory update:** to withdraw it, publish a newer release whose manifest is not mandatory. Deleting a release also works: once the app sees nothing newer, the block is lifted.
- **No update loop:** an update is only mandatory while the installed version is older than the manifest's version.
