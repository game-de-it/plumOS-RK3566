# Updates

[日本語](updates.ja.md) · [Guide index](README.md)

## Update the runtime from v0.2.1 to v0.2.2

In `START` → `System Settings` → `Information`, check that the current runtime version is `0.2.1`. The updater uses the public key included with the installed system. [v0.2.2 release](https://github.com/game-de-it/plumOS-RK3566/releases/tag/v0.2.2)

1. Download `plumos-rk3566-runtime-0.2.2.tar.gz` and verify it against the attached SHA-256.
2. On Windows or macOS, copy the archive as downloaded to `updates/` on the TF1 **PLUMOS** volume. Create the folder if needed, then eject the card safely.

   ```text
   PLUMOS/
   └── updates/
       └── plumos-rk3566-runtime-0.2.2.tar.gz
   ```

3. On the handheld, select `START` → `System Settings` → `System Update`. Wait for installation and the automatic reboot. In `Information`, confirm the runtime version is `0.2.2`.

This update applies to the frontend and emulators and keeps the installed base OS version. RG ARC boot support, boot screen changes, and changes to networking at startup require the v0.2.2 common SD image. [Installation](install.md)

## Other starting versions

- **v0.2.0** must first apply the published v0.2.1 update. Then follow the steps above for v0.2.2. [v0.2.1 release](https://github.com/game-de-it/plumOS-RK3566/releases/tag/v0.2.1)
- **v0.1.x** users can back up saves and settings and write the v0.2.2 common SD image. [Save and settings locations](storage.md) · [Installation](install.md)
- **v0.2.2** already includes this update.
