# L2 MeshCat

*For those curious about all 3 supported mesh firmwares.*

L2 MeshCat puts Meshtastic, MeshCore and Ratspeak (Reticulum) side by side on a
Seeed Studio Wio Tracker L2 or L2 Pro. You pick one at power-on with a tap on
the boot screen. All three sit in the 16 MB flash together, so nothing is
reflashed when you switch.

![Simulated boot screen with three app cards](docs/boot-screen.png)

*Simulated picture, drawn on a computer from the launcher's own screen code
(`tools/draw_boot_screen.py`). It is not a photo of the device.*

This repo is a recipe: a partition layout, a build script and notes. The
launcher itself is the official L2 build of
[bmorcelli/Launcher](https://github.com/bmorcelli/Launcher), unchanged.

> **Status:** tested on a single L2 Pro. Everything under
> [What was checked](#what-was-checked) was done on that board. No second
> board has run it yet.

> **Set the radio region before you transmit.** On a freshly flashed board
> Meshtastic has no region, MeshCore starts on its EU default (869.618 MHz)
> and Ratspeak on 914.875 MHz, which is in the US band. See
> [Radio settings](#radio-settings).

## What is inside

| Part | Version | Source | Licence |
|---|---|---|---|
| Launcher | 3.1.0, build `seeedstudio-wio-tracker-l2` | [bmorcelli/Launcher](https://github.com/bmorcelli/Launcher/tree/3.1.0) | MIT |
| Meshtastic | 2.8.3.65961e2 (a pre-release), build `seeed_wio_tracker_L2-tft` | [meshtastic/firmware](https://github.com/meshtastic/firmware/tree/v2.8.3.65961e2) | GPL-3.0 |
| MeshCore | wadamesh-tak beta_113.3 | [jade-on-mesh/wadamesh-tak](https://github.com/jade-on-mesh/wadamesh-tak/tree/tak-beta_113.3) | GPL-3.0 |
| Ratspeak | rsDeck L2 port, build `wio_tracker_l2_launcher`, commit `4a197c7` | [skickar/Ratspeak_WIO_TRACKER_L2_PRO](https://github.com/skickar/Ratspeak_WIO_TRACKER_L2_PRO/tree/4a197c7) | AGPL-3.0 |

The first three are the projects' own release files. Ratspeak has no official
L2 release; this is a port, built in a variant that behaves as a guest of the
launcher.

## Install

Writing the image erases everything on the board, including the identities and
settings of whatever ran before. To keep a way back, read the flash out first:

```bash
esptool --chip esp32s3 --port <port> --baud 460800 read-flash 0 0x1000000 l2-backup.bin
```

Then write `L2_MeshCat-v0.1.factory.bin` from the
[release page](https://github.com/RetiaLLC/L2_MeshCat/releases), or
`out/L2_MeshCat.factory.bin` from your own build, at address 0:

```bash
esptool --chip esp32s3 --port <port> --baud 921600 --after watchdog-reset write-flash 0x0 L2_MeshCat-v0.1.factory.bin
```

These are esptool 5 commands. If a transfer drops part way, repeat it; reading
in smaller pieces also helps.

The SD card is optional for running the apps, since all three are already in
flash. It is how you update them later: unpack the SD-card zip from the release
page to a FAT32 card so the files sit in `/firmware`.

## Using it

1. Switch the L2 on, or press **RST**. The boot screen shows for about five
   seconds.
2. Tap the card of the app you want. It starts at once.
3. If you touch nothing, the app you used last starts.
4. Tap the middle of the screen, or press **USER**, for the launcher's full
   menu (SD card, Wi-Fi, USB drive mode, settings).

A restart from inside an app, for example after changing a setting, goes back
into that app. **RST** brings up the boot screen again.

## Updating an app

Use the launcher: menu, **SD**, `firmware`, tap the file, **Update <app>**. That
replaces the app and keeps its data.

Take these files from the projects' release pages:

- Meshtastic: `firmware-seeed_wio_tracker_L2-tft-<version>.bin`, not the
  `.factory.bin`
- MeshCore: `wadamesh-wio-tracker-l2.bin`, not the `-merged.bin`
- Ratspeak: only the `wio_tracker_l2_launcher` build

The launcher offers **Update** when the file name matches the installed app
with the version numbers taken out, so keep the start of the name:
`Meshtastic-2.8.4.bin`, `MeshCore-wadamesh-113.6.bin`. That rule is read from
the launcher's source. The update that was tested used the same file name.

To put files on the card without taking it out: menu, **USB** turns the card
into a USB drive on your computer. Copy, eject, then press **RST**. Launcher
3.1.0 does not bring the USB console back by itself after drive mode; its
source has a fix that is not in a release yet.

**Do not use an app's own updater, or an update from its phone app.** Each app
assumes it owns the whole flash. Meshtastic treats the next slot, here
MeshCore, as its update loader. MeshCore's updater writes into the slot after
its own, here Ratspeak.

## Radio settings

Each app keeps its own radio settings. A freshly flashed board starts like
this:

| App | Default on a fresh board | To set it for the US |
|---|---|---|
| Meshtastic | no region set | `meshtastic --port <port> --set lora.region US` |
| MeshCore | 869.618 MHz, 62.5 kHz, SF8 (EU) | `meshcli -s <port> -b 115200 set radio 910.525,62.5,7,5` |
| Ratspeak | 914.875 MHz, 125 kHz, SF7, CR 4/8, 17 dBm | already in the US band |

Run each command while that app is running.

- With a card in, MeshCore keeps its settings in `/meshcomod` on the SD card,
  so they follow the card and a different card starts on the EU default again.
- Ratspeak's 914.875 MHz is this port's default. Upstream rsDeck uses
  915.000 MHz for the Americas. Change it under Settings.

## Flash layout

`partitions-l2-mesh.csv`:

| Partition | Offset | Size | Holds |
|---|---|---|---|
| `nvs` | 0x009000 | 20 KB | settings shared by the launcher and all apps |
| `otadata` | 0x00E000 | 8 KB | which app starts next |
| `app0` | 0x010000 | 1.5 MB | the launcher |
| `coredump` | 0x190000 | 64 KB | |
| `Meshtastic` | 0x1A0000 | 4.1 MB | app, 3.8 MB used |
| `MeshCore` | 0x5C0000 | 4.6 MB | app, 4.3 MB used |
| `Ratspeak` | 0xA50000 | 2.1 MB | app, 1.9 MB used |
| `mcfs` | 0xC70000 | 640 KB | MeshCore's data when there is no SD card |
| `spiffs` | 0xD10000 | 1.5 MB | Meshtastic's data |
| `littlefs` | 0xE90000 | 1.4 MB | Ratspeak's data |

Each app has its own data partition, so they do not overwrite each other. How
each one finds its partition decides the order:

- MeshCore mounts the first SPIFFS-type partition it finds, whatever its name,
  and formats it if it cannot read it. So `mcfs` has to stay the first of the
  three. The image writes it as an empty, formatted SPIFFS: left blank, this
  MeshCore build retried the mount about thirty times a second.
- Meshtastic looks for the name `spiffs`.
- The Ratspeak guest build looks for the name `littlefs`.

`nvs` is shared. A factory reset inside one app may clear it for all of them,
the launcher's app records included.

## Adding another firmware

The launcher starts any ESP32-S3 app that sits in an app partition. Whether a
firmware behaves once it has neighbours is the part to check.

### 1. Check that it can be a guest

- **It is the app alone.** You need the plain app file, not a merged or
  "factory" image. `esptool image-info new.bin` should describe one app image.
- **It leaves the boot selection alone.** A firmware that marks itself, or the
  first slot, as the app to start next takes over the board. The standard
  rsDeck build does this at every start, which is why Ratspeak needed a guest
  build.
- **It finds its data by name.** Find out which partition name it mounts.
  `spiffs` is Meshtastic's and `littlefs` is Ratspeak's. A firmware that takes
  "the first SPIFFS partition" gets `mcfs`, which is MeshCore's.
- **It does not update itself.** A self-update writes into "the next slot",
  which here is somebody else's app.

When one of these fails, the fix belongs in that firmware. For Ratspeak it was
one build flag:
[the commit](https://github.com/skickar/Ratspeak_WIO_TRACKER_L2_PRO/commit/4a197c7).

### 2. Give it a slot

The flash is fully assigned, so room has to come from somewhere. `build.py`
prints how much spare room each app slot has.

**To replace one of the three,** change that app's entry in `APPS` at the top
of `build.py` and rename its row in `partitions-l2-mesh.csv` to match. The
launcher shows the first five letters of the row's name on the card.

**To add a fourth,** edit `partitions-l2-mesh.csv`:

1. Add an app row with the next free subtype, `ota_3`. App offsets must be
   multiples of 0x10000, and the size at least the size of the file.
2. If the firmware keeps data in flash, add a data row with the name it looks
   for. Keep `mcfs` the first `spiffs`-type row.
3. Shrink other rows until everything fits in 0x1000000. The script stops if
   rows overlap or an app does not fit its slot.

Then add the app to `APPS` in `build.py`:

```python
{
    "label": "NewApp",                  # the row's name in the csv
    "sd_name": "NewApp-1.0.bin",        # its file name on the SD card
    "file": "newapp-1.0-wio-l2.bin",    # its name in dl/
    "url": "https://example.org/newapp-1.0-wio-l2.bin",
    "sha256": "<sha256 of the file>",
},
```

This layout has a fourth 1.9 MB slot, made by trimming spare room. It is the
one used for the test below:

```
nvs,        data, nvs,      0x9000,   0x5000
otadata,    data, ota,      0xE000,   0x2000
app0,       app,  test,     0x10000,  0x180000
coredump,   data, coredump, 0x190000, 0x10000
Meshtastic, app,  ota_0,    0x1A0000, 0x3D0000
MeshCore,   app,  ota_1,    0x570000, 0x460000
Ratspeak,   app,  ota_2,    0x9D0000, 0x1F0000
Demo4,      app,  ota_3,    0xBC0000, 0x1F0000
mcfs,       data, spiffs,   0xDB0000, 0xA0000
spiffs,     data, spiffs,   0xE50000, 0xC0000
littlefs,   data, spiffs,   0xF10000, 0xF0000
```

It leaves the three apps almost no room to grow, so treat it as an example of
the format, not as a layout to keep.

### 3. Build, flash, check

```bash
python3 build.py
```

Write `out/L2_MeshCat.factory.bin` as under [Install](#install). A changed
layout moves the data partitions, so every app starts fresh. Then check:

- the new app has a card on the boot screen and starts from it
- **RST** brings the boot screen back while it runs
- after it has run, each of the other apps still starts and still has its
  settings
- it can be updated from the SD card

`tools/l2nav.py` does the first three over USB and prints the log.

Checked on one L2 Pro on 18 December 2026 with that layout and a second copy of
Ratspeak as the fourth app: the launcher listed four apps, the fourth started
from the menu, and the other three still started afterwards. The two Ratspeak
copies shared the `littlefs` data, as the name rule says they would. The four
cards on the screen were not looked at, and no other fourth firmware has been
tried.

## Building the image yourself

```bash
python3 build.py
```

It needs Python 3.8 or newer and nothing else. It downloads the four pinned
files into `dl/`, checks each SHA-256, and writes `out/`:

- `L2_MeshCat.factory.bin`, the whole flash
- `sd/firmware/`, the three apps for the SD card
- `SHA256SUMS.txt`

The result has the same SHA-256 as the image on the release page.

The Ratspeak file is downloaded from this repo's release page. To build it from
source instead, run `pio run -e wio_tracker_l2_launcher` in the Ratspeak port
and put `firmware.bin` at `dl/Ratspeak-rsDeck.bin`.

To move to a newer app version, change its entry at the top of `build.py`: the
address, the SHA-256 and the name on the SD card.

## What was checked

On one L2 Pro, over USB serial and by hand, on 17 and 18 December 2026:

- The release image, written to the board as one file: the launcher lists the
  three apps and reads the SD card, and each app starts from the menu.
  Meshtastic comes up with no region, MeshCore with its storage on the SD card,
  Ratspeak with a new identity on 914.875 MHz.
- The boot screen shows the three cards and they respond to a tap.
- With no touch, the last app used starts after the boot screen.
- Each app keeps its own data and settings while you switch between them.
- **Update Ratspeak** from the SD card took 33 seconds for 2 MB. The flash
  matched the card file byte for byte afterwards, the layout was unchanged, and
  the other two apps still started with their data.
- Meshtastic's radio works under the launcher. MeshCore and Ratspeak bring
  their radios up without errors.
- The launcher, MeshCore and Ratspeak read the SD card.
- A layout with a fourth app, as described under
  [Adding another firmware](#adding-another-firmware).

Not checked:

- a second board
- radio traffic in MeshCore and Ratspeak
- updating with a newer app version
- running without an SD card

## Tools

| File | What it does |
|---|---|
| `build.py` | builds the image and the SD-card files |
| `tools/inspect_image.py` | prints the partition table of an image and what each app slot holds |
| `tools/l2nav.py` | resets the board, presses launcher keys over USB and prints the log |
| `tools/l2port.py` | prints the L2's serial port |
| `tools/draw_boot_screen.py` | draws the simulated boot-screen picture |

## Credits and licences

The scripts and notes in this repo are under the MIT licence (`LICENSE`).

The image and the SD-card files contain the unmodified programs listed under
[What is inside](#what-is-inside). Each stays under its own licence, and its
source is at the link in that table.

L2 MeshCat is an independent project by Retia. It is not affiliated with or
endorsed by Seeed Studio, Meshtastic, MeshCore, Ratspeak or the Launcher
project. Meshtastic® is a registered trademark of Meshtastic LLC.
