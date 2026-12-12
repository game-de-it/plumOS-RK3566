# Transfer games from a computer

[日本語](network.ja.md) · [Guide index](README.md)

## Connect to Wi-Fi

1. Connect the computer and handheld to the same network. On the handheld, open **START → Network Settings → Connect Wi-Fi**, select the network name (SSID) and enter the password.
2. Find the handheld’s IPv4 address in **Network Settings → INFORMATION**. Replace `<IP>` below, including the brackets, with those numbers. Check it again if you lose access after a reboot.
3. In **Network Settings → NW Service**, enable the service you need and check for `START`. If it stays at `STOP`, see [Troubleshooting](troubleshooting.md).

If your device lacks Wi-Fi, use a [card reader](storage.md) or USB ADB below.

## Connect from the computer

| Method | Where to connect | Default username / password |
| --- | --- | --- |
| SFTP for files or SSH for a shell | Host `<IP>`, port `22` | `root` / `plumos` |
| Samba on Windows | Enter `\\<IP>\SDCARD` in the File Explorer address bar | `plumos` / `plumos` |
| Samba on Mac | Finder → Go → Connect to Server → `smb://<IP>/SDCARD` | `plumos` / `plumos` |
| FTP | Host `<IP>`, port `21` | Anonymous access |

SFTP uses SSH. Turning off SSH also stops SFTP. The default passwords are shared across installations and FTP allows anonymous access. Enable only the services you need on a trusted network.

### Example transfer for NES

- **SFTP** — Choose SFTP in a client such as FileZilla. Enter `/storage/user/Roms/nes/` in the remote path field.
- **Samba or FTP** — Open `Roms/nes/` in the share.

Create missing folders, then copy `Sample.nes`. If the handheld is using the `Roms` folder from SD2, this writes to SD2. See [how the two cards work](storage.md). Once the transfer finishes, run **START → UI Settings → Refresh TOP** and open the NES list.

## Back up RetroArch saves over USB without Wi-Fi

Save in-game and exit the emulator. Install `adb` from Android SDK Platform-Tools on the computer. Enable **NW Service → ADB** on the handheld. Use a data-capable USB port and cable.

Open a terminal in a new, empty backup folder on the computer. Run the first line and check that only the intended handheld is listed as `device`. Then run the remaining two lines.

```sh
adb devices
adb pull /storage/plumos-rk3566/frontend/saves ./saves
adb pull /storage/plumos-rk3566/frontend/states ./states
```

`saves` holds in-game saves and `states` holds save states. Use the [other save paths](storage.md#saves-and-backups) for PPSSPP, DraStic and other emulators. USB ADB provides root access. Turn it off when finished.
