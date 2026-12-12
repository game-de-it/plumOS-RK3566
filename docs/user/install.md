# Create a bootable SD card

[日本語](install.ja.md) · [Guide index](README.md)

Check [device support](devices.md) first. The same image selects the device at boot. If v0.2.3 already boots on your handheld and you only want the frontend and emulator changes, use [System Update](updates.md).

## 1. Prepare the card and downloads

- Use a spare microSD card (16 GB or larger recommended), a card reader and an image writer such as balenaEtcher.
- **Writing the image erases the entire target card.** Keep your working card intact. Before reusing a card, [back up saves and settings](storage.md#saves-and-backups). Copying only the games volume you see on a PC leaves out your saves.
- Once v0.2.4 is published, open **Assets** under v0.2.4 on [GitHub Releases](https://github.com/game-de-it/plumOS-RK3566/releases). Download both files below to the same folder. Skip `Source code` and the `.tar.gz` update package.

| File | Purpose |
| --- | --- |
| `plumOS-RK3566-v0.2.4.img.gz` | Common SD image |
| `plumOS-RK3566-v0.2.4.img.gz.sha256` | Checksum for verifying the download on your computer |

## 2. Verify the download

Open PowerShell or a terminal in the download folder. Run the command for your OS **before extracting the image**.

| OS | Command |
| --- | --- |
| Windows (PowerShell) | `Get-FileHash .\plumOS-RK3566-v0.2.4.img.gz -Algorithm SHA256` |
| macOS | `shasum -a 256 -c plumOS-RK3566-v0.2.4.img.gz.sha256` |
| Linux | `sha256sum -c plumOS-RK3566-v0.2.4.img.gz.sha256` |

On Windows, open the `.sha256` file in Notepad and compare the first 64 characters with the `Hash` field. Ignore letter case. On macOS and Linux, look for `OK`. If verification fails, stop and download both files again from the same release.

## 3. Write the card and start the device

1. Select the `.img.gz` file in your image writer. If the writer cannot read compressed images, extract it and select the `.img` file. Check the drive name and size, then write the entire card. Copying the file onto the card will not make it bootable.
2. Wait for writing and verification to finish. Eject the card safely. **Cancel** any prompt to format a partition.
3. With the handheld off, insert the card into **TF1 / SD1 / OS**. Leave the optional games card (SD2) out for now to make it easier to identify where files go.
4. Power on and wait for the game selection screen (the frontend, or FE). The first boot creates **PLUMOS** in the remaining space. Keep the card inserted and power on through any automatic restart. An empty library is normal before you add games.
5. Open **START → System Settings → INFORMATION**. A fresh install shows `0.2.4` for both **plumOS** and **Base OS**.

## 4. Add games

Choose **START → Shutdown** and wait for power-off before removing the card. Open **PLUMOS** on your computer and [add your first game](storage.md). You can also [transfer files over Wi-Fi](network.md) with the card in the device.

To use the same card on another supported model, shut down first, then move the card. Your saves and settings travel with it.
