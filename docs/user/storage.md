# Games and saves

[日本語](storage.ja.md) · [Guide index](README.md)

## Add your first game

1. After first boot, choose **START → Shutdown** and wait for power-off. Connect SD1 to your computer. **PLUMOS** is the volume name. Do not create another folder named PLUMOS inside it.
2. For NES, copy your ROM to `Roms/nes/Sample.nes`. Keep your actual filename in place of `Sample`. For other consoles, check the [folder and extension table](supported-systems.md).
3. Eject the card safely, put it back in the handheld and boot. Select **NES → Sample** on TOP and press `A`. If it is missing, run **START → UI Settings → Refresh TOP**.

```text
PLUMOS/
├── Roms/
│   ├── nes/
│   │   └── Sample.nes
│   └── PSP/
│       └── MyGame/
│           └── EBOOT.PBP
├── BIOS/
└── Images/
```

For PSP homebrew, copy the entire folder including supporting files. The example appears as `MyGame`.

## Add a second card

Starting with v0.2.5, dual-slot handhelds accept **FAT32 or exFAT** on SD2. Choose exFAT for individual files of 4 GiB or more. Use FAT32 on SD2 for v0.2.4 and earlier. The user partition on SD1 stays FAT32.

1. Use the first partition of SD2. Back up any existing files before formatting, which erases the card.
2. Create only the folders you need from the table below at the root of SD2. Copy your files and safely eject the card from your computer.
3. Power off the handheld, insert SD2 and boot. Power off again before removing the card.

| At the root of SD2 | Games read from | BIOS read from |
| --- | --- | --- |
| No SD2 | SD1 | SD1 |
| Only `Roms` | SD2 | SD1 |
| Only `BIOS` | SD1 | SD2 |
| Both `Roms` and `BIOS` | SD2 | SD2 |

**The folders are not merged.** Even an empty `Roms` on SD2 can hide games on SD1. The files remain on SD1. Power off, remove SD2 and boot again to check. The saves listed below, settings and downloaded artwork stay on SD1 even when you play from SD2.

## Games and BIOS

If a game requires a BIOS, check [BIOS filenames and locations](bios.md). For disc games, copy all files referenced by the `.cue` or `.m3u` file and preserve the folder structure.

| Example folder | Example content |
| --- | --- |
| `Roms/nes/` | NES `.nes` |
| `Roms/sfc/` | Super NES `.sfc`, `.smc` |
| `Roms/gb/`, `Roms/gba/` | Game Boy `.gb` and Game Boy Advance `.gba` |
| `Roms/nds/`, `Roms/psp/` | Nintendo DS `.nds` and PSP `.iso`, `.cso` |
| `Roms/psx/` | PlayStation `.cue`, `.chd`, `.pbp`, `.m3u` |
| `Roms/openbor/`, `Roms/pyxel/` | OpenBOR `.pak` and Pyxel `.pyxapp` |

See [Supported systems](supported-systems.md) for all recognized folders, extensions, and launch options.

## Library and artwork

After adding games, use `START` → `UI Settings` → `Refresh TOP`. To fetch artwork, connect to Wi-Fi and open `START` → `Apps` → `Scraping`. Matching depends on the ROM and available artwork. Images are kept under `Images/` on SD1.

## Saves and backups

These paths apply to games launched from the frontend. They are relative to `/storage/plumos-rk3566/frontend/` on SD1. The locations in the table remain on SD1 when games are launched from SD2.

An **in-game save** is created by the game. A **save state** is a snapshot taken by the emulator and may fail to load in another core or version. Save in-game before migrating.

### Move to another SD1 using SD2 (v0.2.4)

1. Save in-game and quit the emulator. The backup menu is unavailable in v0.2.3. [Update your current SD1](updates.md) and confirm **INFORMATION → plumOS** shows **0.2.4**.
2. Power off, insert a FAT32 SD2 with sufficient space and boot. Open **START → System Settings → Backup & Restore**. Games on SD2 stay in place.

   Press A to open **Backup**. Press A on an optional item to switch between **`[ ]`** (excluded) and **`[X]`** (included). Press B to return to the two choices.

3. The default includes in-game saves, memory cards, save states, favorites, recent games, frontend preferences and per-game core choices. The **Include** switches add RA remaps and core options, artwork, BIOS files or ROMs from SD1, including folders hidden by SD2.

   **If you use BIOS files on SD1, turn on Include SD1 BIOS before backing up.** It is off by default. **Verified** covers only the selected data. A backup cannot include BIOS files missing from the source SD1. If you already made a backup, you can copy [the original BIOS files](bios.md) to the new card manually.

4. Select **Backup to SD2** and press A twice within six seconds. Keep power on until **VERIFIED** and a timestamp appear. If this fails, keep the source card intact and check free space and both cards.
5. Shut down. Boot with a different SD1 flashed with the v0.2.4 common image and the same SD2. Finish setup, open **Backup & Restore → Restore** and press left or right on **Backup** to choose a timestamp.
6. Select **Restore from SD2** and press A. Check the timestamp and press A again within six seconds. This restores every group in the selected backup. Reboot after **RESTORED. REBOOT NOW.** appears. Check the save in the same game and core before reusing your old SD1.

**Missing games or BIOS files after restoring?** Restore writes to SD1. A top-level `Roms` or `BIOS` folder on SD2 takes priority over its SD1 counterpart even when empty. Power off, remove SD2 and boot to check SD1.

Keep the entire `plumOS-Backup/YYYYMMDD-HHMMSS/` folder on SD2. Leave split files as they are. Press A twice on **Restore → Delete Backup** to remove the selected snapshot. Replaced files stay under `.before-TIMESTAMP-ID/old/` in the frontend root or the PLUMOS volume on SD1. Allow free space for staging during restore.

SHA-256 checks detect corruption. Only restore backups you created. The OS, Wi-Fi credentials, device settings, global RA configuration and game-specific Pyxel and Ports paths are excluded. Copy extra data manually as needed.

### Copy files manually with a computer

1. Exit the game and connect using [SFTP or ADB](network.md). A copy of the **PLUMOS** volume alone leaves out the saves below.
2. For RetroArch, copy `/storage/plumos-rk3566/frontend/saves/` and `/storage/plumos-rk3566/frontend/states/` to your computer with all subfolders. For other emulators, append the table entry to `/storage/plumos-rk3566/frontend/`.
3. On a new card, launch the game once and exit. Back up any existing saves at the destination before restoring files to the same paths. Test an in-game save with the same game and core first.

| Emulator | In-game saves | Save states |
| --- | --- | --- |
| RetroArch (RA) | Under `saves/` | Under `states/` |
| PicoArch (PICO) | `.sav` files in `saves/<system-id>/` | `.st0`, `.st1`, and other slots in `state/picoarch/<system-id>/.picoarch-<core-name>-<system-id>/` |
| DraStic (SA, Nintendo DS) | `.dsv` files in `config/standalone/drastic/work/backup/` | `.dss` files in `config/standalone/drastic/work/savestates/` |
| PCSX-ReARMed (SA, PlayStation) | Memory cards in `config/standalone/pcsx_rearmed/home/.pcsx/memcards/` (defaults are `card1.mcd` and `card2.mcd`) | `config/standalone/pcsx_rearmed/home/.pcsx/sstates/` |
| SwanStation MaliSX2 (RA, PlayStation) | Memory cards under `saves/SwanStation-MaliSX2/` | Under `states/SwanStation-MaliSX2/` |
| YabaSanshiro (SA, Sega Saturn) | `config/standalone/yabasanshiro/home/.yabasanshiro/backup.bin` | `.yss` files in the same `.yabasanshiro/` folder |
| YabaSanshiro-Pirry (SA, Sega Saturn) | `config/standalone/yabasanshiro-pirry/home/.yabasanshiro/backup.bin` | `.yss` files in the same `.yabasanshiro/` folder |
| OpenBOR (SA) | `config/standalone/openbor/data/Saves/` | Unavailable |
| Mupen64Plus + GLideN64 (SA, N64) | `state/standalone/mupen64plus-gliden64/save/` | The same `save/` directory |
| PPSSPP (SA, PSP) | [PPSSPP save locations](#ppsspp) | [PPSSPP save locations](#ppsspp) |
| ARMSX2 (SA, PS2, experimental) | `.ps2` memory cards in `state/standalone/armsx2/ARMSX2/memcards/` | `.p2s` files in `state/standalone/armsx2/ARMSX2/sstates/` |

For RetroArch, also check subfolders named for the core or the ROM's parent folder. Save and state support and file formats depend on the core. Games using writable disk images can also store changes in the disk image itself.

The optional N64 core `RA: MUPEN64-MALISX2` uses `saves/N64/Mupen64Plus-Next (MaliSX2)/` and `states/N64/Mupen64Plus-Next (MaliSX2)/`. Switching cores leaves both sets of saves available.

`RA: PARALLEL-N64 GLES` and `RA: PARALLEL-N64 VK` share `saves/N64/ParaLLEl N64 (GLideN64)/` and `states/N64/ParaLLEl N64 (GLideN64)/`. `RA: ARES N64` uses `saves/N64/ares N64/Nintendo 64/` and `states/N64/ares N64/`.

Pyxel and Ports save locations depend on the game. For Pyxel games that write to their home directory, check `state/pyxel-home/`. For ports launched through PortMaster, also check `state/portmaster/home/` and `state/portmaster/data/upstream/`. Include the game's own folder in backups, even on SD2, because a game can save there. Pyxel has no shared save-state feature. Save states for ports depend on the individual port.

Exit the emulator before backing up. Back up the whole card or copy the relevant folders over SFTP or ADB. Include the folders starting with a dot for PicoArch, PCSX-ReARMed, and YabaSanshiro. Use the same emulator and core when restoring save states.

### Saturn

On first launch, the default `SA: YABASANSHIRO-PIRRY` copies the original YabaSanshiro's in-game saves if Pirry has no `backup.bin` of its own. Each emulator writes subsequent saves to its own folder. To resume a save state made in the original YabaSanshiro, highlight the game, press `SELECT`, and choose `SA: YABASANSHIRO`.

### PPSSPP

PSP games default to PPSSPP 2.0 with MaliSX2. Choose another version or renderer under the game's `SELECT → CORES` menu. The Apps list opens the main menus of `PPSSPP 2.0` and `PPSSPP 1.20.4` separately with MaliSX2. The paths below are on SD1 even when the game is on SD2.

| Data | Path |
| --- | --- |
| Saves made in the game, shared by both versions | `/storage/plumos-rk3566/frontend/config/standalone/ppsspp/ppsspp/PSP/SAVEDATA/` |
| PPSSPP 2.0 save states and settings | `/storage/plumos-rk3566/frontend/state/standalone/ppsspp-2.0/config/ppsspp/PSP/` |
| PPSSPP 1.20.4 save states and settings | `/storage/plumos-rk3566/frontend/config/standalone/ppsspp/ppsspp/PSP/` |

Each version stores its save states in `PPSSPP_STATE/` and settings and button mappings in `SYSTEM/`. Select 1.20.4 to resume an existing 1.20.4 state. Exit PPSSPP before transferring saves and copy each game's full directory from `SAVEDATA/`. [Connecting over SFTP or USB ADB](network.md)
