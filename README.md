# CrossPoint Reader — inaltoasinistra’s fork

[Original CrossPoint README](README.upstream.md) ·
[Install over USB](https://inaltoasinistra.github.io/crosspoint-installer/) ·
[Fork releases](https://github.com/inaltoasinistra/crosspoint-reader/releases) ·
[User guide](USER_GUIDE.md)

This fork adds optional features to [CrossPoint Reader](https://github.com/crosspoint-reader/crosspoint-reader).
Each release names **every feature it adds to the upstream version**, so you can choose a build by reading its tag.

## Choosing a release

For example, **`v2.0.0-cl-dg-gc.1`** is based on CrossPoint `2.0.0` and includes all three features below:

- **`cl` — [Controls Lock](USER_GUIDE.md#363-controls).** On the X3 and X4, set **Settings → Controls →
  Front buttons → Menu long press** to **Controls lock**. Hold **Menu** for one second on Home or while reading
  to lock or unlock.
  The reader wakes locked while this setting is active. Bluetooth page turners still work.
  The X4 Pro has a touchscreen and does not offer this action.
- **`dg` — [Dayglyph](https://github.com/inaltoasinistra/dayglyph).** Two symbols before the clock show the local
  date in the header and reader status bar. For example, `◑▶14:13` means December 14, 2026 at 14:13 in the current
  date cycle. See [Clock and date](USER_GUIDE.md#36-settings).
- **`gc` — [Generated Covers](USER_GUIDE.md#31-home-screen).** When a cover is missing or unreadable, Home draws
  one of 3,444 designs across ten patterns. The filename, including its extension, determines the design.
  Moving a book keeps its cover; renaming it may change it. The reader saves no generated image or assignment.

**Development only:** `st` identifies builds with serial testing controls. Production releases exclude these controls.

### How to read the tags

Feature codes use two or three lowercase letters in alphabetical order. Each code keeps its meaning permanently.
The final number counts revisions of the same upstream version and feature set.

- `v2.0.0-cl-dg-gc.2` updates the example build and keeps all three features.
- `v2.0.0-dg-gc.1` omits Controls Lock, so the revision starts again at `.1`.
- `v2.1.0-cl-dg-gc.1` moves the same three features to a new upstream version.

Every release description lists the full feature set, device limitations and changes since the previous revision.
If upstream adopts a feature, builds based on that upstream version drop its code and explain why in the release notes.

## Installing and updating

For an unlocked Xteink X3, X4 or X4 Pro, open the
[web installer](https://inaltoasinistra.github.io/crosspoint-installer/) in Chrome or Edge on a computer.
Choose your reader and release, connect a USB data cable and follow the prompts.
**Do not use it on a USB-locked reader.**
Read the [USB lock warning](README.upstream.md#usb-locked-devices-xteink-unlocker) before installing.

If you already run CrossPoint, you can install a build of this fork from the SD card:

1. Open [this fork’s releases](https://github.com/inaltoasinistra/crosspoint-reader/releases) and choose a feature set.
2. Download the file ending in **`-x3-x4.bin`** for an Xteink X3 or X4, or **`-x4pro.bin`** for an X4 Pro.
3. Copy the file to the SD card. In **Settings → System → SD Card Firmware Update**, select the file and confirm.

**Check for Updates** over Wi-Fi queries the official CrossPoint releases. Installing an official update replaces
this fork and can remove its features. To stay on this fork, use the SD card procedure above for each update.

For manual installation, follow the [custom firmware instructions](README.upstream.md#web-installer-specific-version).
Choose the `.bin` from this fork. To return to official CrossPoint, use the
[official installer](https://crosspointreader.com/install).
