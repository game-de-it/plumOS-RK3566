# Update without rewriting the SD card

[日本語](updates.ja.md) · [Guide index](README.md)

## Choose the right method

Open **START → System Settings → INFORMATION**. **plumOS** shows the version of the frontend and emulator runtime. **Base OS** shows the boot system installed from the SD image. Use the **plumOS** value to select an update.

| Current version or goal | What to do |
| --- | --- |
| Online Update is available and the device has internet access | Check the next version with **Online Update**. |
| No Wi-Fi or no Online Update menu | Use **System Update** with a file on SD1. |
| Move saves to the new common image | Update the old SD1 on a supported device first. [Back up to SD2](storage.md#saves-and-backups), boot the new SD1 and restore from the same SD2. |
| Start a device that cannot boot the old card, or get new hardware detection and boot support | [Write the common image](install.md) to a spare card. Runtime updates leave the boot area, kernel and hardware definitions in place. |
| Running `0.2.0` through `0.2.2` | Start with the next version in `0.2.0 → 0.2.1 → 0.2.2 → 0.2.3 → 0.2.4`. Check each version after reboot before continuing. |
| Running `0.1.x` | [Back up your data](storage.md#saves-and-backups) and install the common image. |

## Update over the internet (Online Update)

Public releases through v0.2.7 do not include this menu. To get started, use **System Update** one release at a time or boot a common image that includes Online Update. Both methods reject reinstalls of the same version and downgrades.

1. Save and exit the game. Back up important data, connect power and check Wi-Fi and the system clock.
2. Choose **START → System Settings → Online Update**. The device checks stable GitHub releases and shows the installed version, next version and download size. **Up to date** means no update is needed.
3. **Back** is selected first. Press B to leave without downloading. To proceed, choose **Download and restart** and press A.
4. The device checks the SHA-256 digest, signature and source version before restarting automatically. Keep power on and leave the cards inserted until the frontend returns. Check **plumOS** in **INFORMATION**. Repeat for each subsequent version.

For connection errors, check the network and clock. For space errors, free space on SD1. Failed verification prevents installation. Check the [release instructions](https://github.com/game-de-it/plumOS-RK3566/releases) before retrying. Online downloads use a separate `updates/.online/` folder on SD1. Place manual updates directly in `updates/` as before.

## Update from SD1 (System Update)

This example updates v0.2.3 to v0.2.4. For other versions use the filename specified in the target release.

1. Save in-game and quit the emulator. To safeguard important files before updating, [copy them to a computer manually](storage.md#saves-and-backups). The SD2 backup menu becomes available after updating to v0.2.4.
2. Open **v0.2.4 → Assets** on [GitHub Releases](https://github.com/game-de-it/plumOS-RK3566/releases). Save `plumos-rk3566-runtime-0.2.4.tar.gz` and its matching `.sha256` file together. **Keep the archive compressed and its filename unchanged.**
3. Run the command below in your download folder. On Windows, compare the 64 characters in `Hash` with the first 64 in the checksum file, ignoring case. On macOS or Linux, look for `OK`. Download both files again if they differ.

| OS | Command |
| --- | --- |
| Windows (PowerShell) | `Get-FileHash .\plumos-rk3566-runtime-0.2.4.tar.gz -Algorithm SHA256` |
| macOS | `shasum -a 256 -c plumos-rk3566-runtime-0.2.4.tar.gz.sha256` |
| Linux | `sha256sum -c plumos-rk3566-runtime-0.2.4.tar.gz.sha256` |

4. Select **START → Shutdown**. Once the device powers off, open SD1 on your computer. On the **PLUMOS** volume, create or open `updates` alongside `Roms`. Copy **only the `.tar.gz`** into it. Move older packages back to your computer.

```text
PLUMOS/
├── Roms/
├── BIOS/
└── updates/
    └── plumos-rk3566-runtime-0.2.4.tar.gz
```

Alternatively, [use SFTP](network.md) to upload the archive to `/storage/user/updates/`. Wait for the transfer to finish before starting the update.

5. If you used a card reader, eject the card safely, put it back in SD1 and boot. Choose **START → System Settings → System Update**. The built-in updater verifies the signature. No manual key installation is required.
6. Keep the device powered on through the automatic restart. When the frontend returns, open **INFORMATION** again.

> When updating from v0.2.3, the screen may go dark during the initial checks after the automatic restart. Wait for **PLUMOS SYSTEM UPDATE**. The stages are VERIFYING, UNPACKING, PREPARING, INSTALLING and FINISHING. Percentages count files separately for each stage. The dots keep moving even if a large file holds the counter at 0%. Leave power on and both cards inserted until the frontend returns.

**Expected result** — If you started with the v0.2.3 image, **plumOS shows 0.2.4 and Base OS shows 0.2.3**. If you updated from an older image in steps, Base OS still shows the version of that image.

If the package is missing or the previous version returns after restart, see [Troubleshooting](troubleshooting.md).
