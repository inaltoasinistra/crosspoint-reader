# CrossPoint Reader — inaltoasinistra’s fork

[Original CrossPoint README](README.upstream.md) ·
[Install over USB](https://inaltoasinistra.github.io/crosspoint-installer/) ·
[Fork releases](https://github.com/inaltoasinistra/crosspoint-reader/releases) ·
[User guide](USER_GUIDE.md)

Each release includes all the features this fork adds to
[CrossPoint Reader](https://github.com/crosspoint-reader/crosspoint-reader).
Choose the firmware file for your reader model.

## Included features

- **[Controls Lock](USER_GUIDE.md#363-controls).** On the X3 and X4, set **Settings → Controls →
  Front buttons → Menu long press** to **Controls lock**. Hold **Menu** for one second on Home or while reading
  to lock or unlock.
  The reader wakes locked while this setting is active. Bluetooth page turners still work.
  The X4 Pro has a touchscreen and does not offer this action.
- **[Dayglyph](https://github.com/inaltoasinistra/dayglyph).** Two symbols before the clock show the local
  date in the header and reader status bar. For example, `+v14:13` means December 14, 2026 at 14:13 in the current
  date cycle. See [Clock and date](USER_GUIDE.md#36-settings).
- **[Generated Covers](USER_GUIDE.md#31-home-screen).** When a cover is missing or unreadable, Home draws
  one of 3,444 designs across ten patterns. The filename, including its extension, determines the design.
  Moving a book keeps its cover; renaming it may change it. The reader saves no generated image or assignment.

Serial testing controls are available only in development builds.

## Installing and updating

The release tag shows the upstream version and fork revision. For example, `2.1.0-2` is revision 2 of this fork
based on CrossPoint `2.1.0`. After installation, **Settings → System → About** shows `2.1.0/2`.

For an unlocked Xteink X3, X4 or X4 Pro, open the
[web installer](https://inaltoasinistra.github.io/crosspoint-installer/) in Chrome or Edge on a computer.
Select your reader, keep the latest release selected, connect a USB data cable and follow the prompts.
**Do not use it on a USB-locked reader.**
Read the [USB lock warning](README.upstream.md#usb-locked-devices-xteink-unlocker) before installing.

If you already run CrossPoint, you can install a build of this fork from the SD card:

1. Open the [latest release](https://github.com/inaltoasinistra/crosspoint-reader/releases/latest).
2. Download the file ending in **`-x3-x4.bin`** for an Xteink X3 or X4, or **`-x4pro.bin`** for an X4 Pro.
3. Copy the file to the SD card. In **Settings → System → SD Card Firmware Update**, select the file and confirm.

**Check for Updates** over Wi-Fi queries the official CrossPoint releases. Installing an official update replaces
this fork and can remove its features. To stay on this fork, use the SD card procedure above for each update.

For manual installation, follow the [custom firmware instructions](README.upstream.md#web-installer-specific-version).
Choose the `.bin` from this fork. To return to official CrossPoint, use the
[official installer](https://crosspointreader.com/install).
