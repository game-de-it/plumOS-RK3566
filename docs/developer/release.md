# Release verification

[日本語](release.ja.md) · [Guide index](README.md)

## Hardware checks

Record the source commit, version, artifact hashes and exact test hardware. Write the candidate to a fresh card and validate first-boot provisioning, cold boot, reboot, shutdown, SD2, representative emulators and app menus, audio, and sleep/resume. Check Wi-Fi and USB ADB where available, screen layout on each panel geometry, and rollback for any update package included with the release. Distinguish a successful launch from compatibility throughout an entire game.

Verify a release update using the exact artifact and procedure users will receive. Check that the version in `plumos-rk3566-runtime-<version>.tar.gz` matches the version in the checksum entry, signed manifest, packaged `VERSION`, and frontend after updating. Start from the shipped installation and record the result of the documented update through the standard menu.

Use the same IMG on a freshly written card to verify emulators and apps through the normal frontend controls. Record runs that used separately copied binaries, temporary mounts, or test environment variables as diagnostic work. Record the hashes of the tested compressed IMG, raw IMG, and update archive, then download and compare the release attachments. Recheck artifacts on hardware when a rebuild or a new signature changes their bytes.

When adding a device, launch RetroArch, PicoArch, DraStic, and standalone emulators with menus through the regular frontend. Check that you can open and navigate the menu during play, resume the game, and exit to the frontend. On devices without FN, check SELECT + B and SELECT + START on the routes that use them. On devices with multiple FN buttons, verify which physical button opens the menu and record its location in the guide. For standalone Mupen64Plus, check that the exit shortcut returns to the frontend. [Menu shortcuts by device](../user/operation.md#emulator-menus-by-device)

## Release files

Keep the final artifact inventory and the source and license notices for shipped components. Inspect the staged artifacts for personal ROMs, BIOS files, saves, test scripts, Wi-Fi profiles, host keys and signing material. The runtime verifier checks route and component coverage; review redistribution terms and validate the final image separately. [Image validation commands](build.md#verify-and-package)

Review the [third-party license inventory](../../THIRD_PARTY_NOTICES.md) against the final image. Include the required notices and provide corresponding source for the binaries that require it.

### Updating from v0.2.3

Build the signed runtime package with the generated builder and its adjacent `wrap-023.py` and `handoff.py`. For 0.2.3 → 0.2.4 it signs the delta, then signs a compatibility package containing the delta and a temporary display launcher. Publish only the outer archive and its checksum. The shipped updater must authenticate and install the launcher before progress can appear. The launcher restores the original frontend before starting the signed delta transaction, so recovery still targets v0.2.3. Check the outer SHA-256 against the file in `updates`. The final transaction records the **inner** digest. Confirm `runtime_healthy`, the installed files and the absence of temporary launcher files after boot.
