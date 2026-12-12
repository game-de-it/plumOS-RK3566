# Troubleshooting

[日本語](troubleshooting.ja.md) · [Guide index](README.md)

## Boot problems and format prompts

- **The computer cannot read some partitions** — Cancel format prompts. After first boot, open **PLUMOS** to add games. If you see `KERNEL` or `SYSTEM`, you opened the boot partition.
- **The LED lights but no logo appears** — Power off, remove SD2 and check that the boot card is in TF1. Check [device support](devices.md) and [verify the image](install.md). If you moved an old installation to a newly supported model, keep that card and try the v0.2.4 image on a spare. Do not erase internal Android.
- **The first boot restarts** — An automatic restart can be part of setup. Wait for the frontend. If the same screen keeps returning, note the exact message.
- **Boot stopped after changing the voltage** — Follow the stock voltage recovery instructions for [RGB20 Pro](operation.md#cpu-undervolting-on-rgb20-pro) or [RGB20SX](operation.md#cpu-undervolting-on-rgb20sx). They differ by model.

## Games are missing or will not start

| Symptom | What to check |
| --- | --- |
| A new game is missing | Check the [folder and extension](supported-systems.md), for example `Roms/nes/Sample.nes`, then run **START → UI Settings → Refresh TOP**. |
| SD1 games disappeared after adding SD2 | Check [folder priority](storage.md). Power off, remove SD2 and boot to see the SD1 library again. |
| SD2 is detected but reads or writes fail | Copy readable files to your computer first. For filesystem errors, use **START → Apps → Repair SD2**. |
| Launching a game returns to the list | Check the game’s `SELECT → Cores` choice, [required BIOS files](bios.md) and all files referenced by `.cue` or `.m3u`. |
| A saved game is missing after switching cores | Use `SELECT` on the game to restore the previous core and version. [PPSSPP](storage.md#ppsspp) keeps separate states for each version. |
| Games run slowly or audio skips | If a shader is active, turn off `Quick Menu → Shaders → Video Shaders` and compare the same scene. Then try a different core for that game. |

## No sound or no menu

- **Silent speakers** — Lower the volume, unplug the USB DAC and headphones, choose **System Settings → Audio Output → Auto**, then slowly increase the volume. `Headphone` mutes audio when headphones are absent.
- **No FN button** — Use `SELECT + B` for RetroArch. In some other emulators `SELECT + START` quits the game. Check the [device controls table](operation.md#emulator-menus-by-device).

## Cannot connect from a computer

- **No Wi-Fi networks** — Check that the device has Wi-Fi hardware. If available, try the 2.4 GHz network.
- **File transfer fails** — Check that both devices are on the same network. Confirm the current IP address, service status and [protocol and port](network.md). FTP and SFTP are separate services.
- **USB only charges** — Check ADB in `NW Service` and run `adb devices -l` on your computer. If the device is missing, run `adb kill-server`, `adb start-server` and `adb devices -l` in order. Next, turn ADB off and back on in the handheld menu. If it is still missing, check the USB data port, cable and hub.

## Update problems

**No package in System Update** — Check the required source version under `plumOS`, the filename and `PLUMOS/updates/` on SD1. The folder name ends in an **s**. Keep the `.tar.gz` intact and remove any duplicate download suffix such as `(1)`.

**The old version returned** — An incomplete update may have rolled back automatically. Check the [update instructions](updates.md) and note the error before trying again. An unchanged `Base OS` alone is normal.

When reporting an issue, include the model, both version fields, which cards you use, steps to reproduce and the exact message. For game issues include the title and core. Hide passwords and personal details in photos.
