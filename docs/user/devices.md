# Devices

[日本語](devices.ja.md) · [Guide index](README.md)

The same SD image selects the board at boot. RGB30 r1 and r2 use the same image. [How to open emulator menus by device](operation.md#emulator-menus-by-device)

## Five handhelds added in v0.2.4

- GKD Bubble
- GKD mini PLUS
- Powkiddy RGB20 Pro
- Powkiddy RGB20SX
- GameMT E5 Plus

**To boot these five handhelds, write the v0.2.4 common SD image to SD1.** System Update leaves the boot area and kernel of an older card unchanged.

[Write the image](install.md) · [Migrate an existing installation](updates.md)

## Supported handhelds and test coverage

The [shared card boot test](../validation/2026-12-12-gkd-mini-plus-common-probe.md) reached the frontend on 12 units across 11 models. RG353M, RG353V and E5 Plus booted with Android still installed. The table also includes earlier tests and user reports.

| Device | What was checked |
| --- | --- |
| GKD mini PLUS | Frontend, USB ADB and access to the games volume created on another handheld. Use the right FN button. |
| Powkiddy RGB20 Pro | Frontend on the common card, both sticks and volume buttons. Uses button combinations in place of FN. |
| Powkiddy RGB20SX | Frontend on the common card, Wi-Fi, both sticks, FN and volume controls. Can share a card with RGB30. |
| GameMT E5 Plus | Frontend, screen orientation, audio, USB DAC and wake from sleep. USB ADB tested on the OTG port. |
| Anbernic RG353M | Boot, frontend, SD2, Wi-Fi, USB ADB, and representative emulator, audio and sleep tests |
| GKD Bubble | Shared-image boot, frontend, USB ADB, first-boot user storage, and Performance clock limits and restoration. [Shared-image validation](../validation/2026-12-11-gkd-bubble-common-boot.md) |
| Anbernic RG353V | Boot, SD2, USB ADB, power-on with USB connected, and representative emulator, app, audio and sleep tests |
| Anbernic RG353PS | A user reported that plumOS works on this model. |
| Anbernic RG ARC-S | Boot from the common image, internal display orientation, six face buttons, SD2, 2.4 GHz Wi-Fi, SSH, and representative emulator, app and sleep tests. |
| Anbernic RG ARC-D | Users have reported successful operation. Booting with Android still installed has not been verified. |
| Anbernic RG503 | Boot, 960×544 display, SD2, USB ADB with an alternate data cable, and representative emulator, app, audio and sleep tests |
| Powkiddy RGB30 r1 / r2 | Boot, automatic board revision selection, frontend, and ADB on both revisions. The broader SD2, emulator and audio tests used r2. |
| Powkiddy RK2023 | Boot, 640×480 display, SD2, USB ADB, representative emulator and app tests, sleep and USB DAC switching back to the speaker. Wi-Fi hardware was absent from the test unit's device inventory. |
| Powkiddy RGB10 Max 3 | A user reported that plumOS works on this model. Earlier builds had hardware confirmation of the display orientation, audio output, and shutdown fixes. A user also verified built-in Wi-Fi connectivity on the device. |

RGB10 Max 3, RG ARC-D and RG353PS are supported based on user reports. These three models were not part of our hardware tests for the v0.2.4 common image.

The RG353P and RG353VS still await hardware boot tests. The image includes a dedicated RG353P device tree. [Device evidence](../boot-and-device-support.md)
