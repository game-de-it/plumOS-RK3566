# BIOS filenames and locations

[日本語](bios.ja.md) · [Guide index](README.md)

Paths below are relative to the root of the SD1 **PLUMOS** volume or SD2. If SD2 has a `BIOS/` folder, that folder takes priority over SD1's. When using both cards, put the BIOS files you need in the active folder. Match the capitalization in the tables and use firmware for the relevant game region or machine. [SD card layout](storage.md)

## Check whether you need a BIOS

1. Press `SELECT` on a game and check the `Cores` row. Cores for the same console can have different requirements.
2. Find the console and core below. For example, ARMSX2 requires a PS2 BIOS. PPSSPP can launch ordinary PSP games without one.
3. The `BIOS/` folder sits alongside `Roms/`. For example, `BIOS/ps2/scph39000.bin` is `/storage/user/BIOS/ps2/scph39000.bin` over SFTP. Renaming a BIOS from another console will not make it compatible. Relaunch the game after copying the file.

## Sega Saturn

**Standalone YabaSanshiro-Pirry and legacy standalone YabaSanshiro** use the first file they find in this order. You can use `BIOS/sega_101.bin` for a Japanese BIOS or `BIOS/mpr-17933.bin` for a North American or European BIOS.

1. `BIOS/saturn_bios.bin`
2. `BIOS/sega_101.bin`
3. `BIOS/mpr-17933.bin`
4. `BIOS/saturn/mpr-17933.bin`

**If a restored state shows only the background**, exit the game and check which BIOS the list above selects. Use the same BIOS you used when saving. In our Grandia test, the slots and previews appeared without an external BIOS, but resuming a battle required restoring `BIOS/saturn_bios.bin` and relaunching from the frontend. Keep the original states until you confirm they work.

`saturn_bios.bin` has priority. To select a different dump, move any earlier file outside `BIOS/`.

- **RetroArch Yabanjin** requires a real BIOS. By default it checks `BIOS/sega_101.bin` for Japan or `BIOS/mpr-17933.bin` for North America and Europe, then `BIOS/saturn_bios.bin`, then the other region’s BIOS.
- **RetroArch YabaSanshiro** searches entries 1–3 in the same order and requires a BIOS.
- **RetroArch Beetle Saturn** uses `BIOS/sega_101.bin` for Japanese games and `BIOS/mpr-17933.bin` for North American or European games. The King of Fighters '95 and Ultraman: Hikari no Kyojin Densetsu also require `BIOS/mpr-18811-mx.ic1` and `BIOS/mpr-19367-mx.ic1`, respectively. [Beetle Saturn BIOS](https://docs.libretro.com/library/beetle_saturn/#bios)

## Consoles, handhelds and arcade

| System and emulator | Filenames and locations | When used |
| --- | --- | --- |
| PlayStation · PCSX-ReARMed, SwanStation | `BIOS/scph5500.bin` (Japan), `BIOS/scph5501.bin` (North America), `BIOS/scph5502.bin` (Europe), `BIOS/psxonpsp660.bin` | To use a hardware BIOS. SwanStation also recognizes `BIOS/ps1_rom.bin`. |
| PlayStation 2 · ARMSX2 | A BIOS dumped from a PS2 under `BIOS/ps2/`, for example `BIOS/ps2/scph39000.bin`. | Required. ARMSX2 identifies the BIOS by its contents. |
| Famicom Disk System · FCEUmm, Nestopia | `BIOS/disksys.rom` | Required for Disk System games. |
| Game Boy and Game Boy Color | `BIOS/gb_bios.bin` and `BIOS/gbc_bios.bin` for Gambatte, mGBA and similar cores. `BIOS/dmg_boot.bin` and `BIOS/cgb_boot.bin` for Gearboy. | To use the hardware boot ROM. |
| Game Boy Advance · gpSP, mGBA and other cores | `BIOS/gba_bios.bin` | Recognized name for a hardware BIOS. Requirements vary by core. |
| Mega-CD / Sega CD · Genesis Plus GX, PicoDrive | `BIOS/bios_CD_J.bin` (Japan), `BIOS/bios_CD_U.bin` (North America), `BIOS/bios_CD_E.bin` (Europe) | Match the CD game's region. |
| PC Engine CD · Beetle PCE FAST | `BIOS/syscard3.pce`. Older cards use `BIOS/syscard2.pce` or `BIOS/syscard1.pce`. Game Express uses `BIOS/gexpress.pce`. | Required for CD games. System Card 3 is the usual choice. |
| PC-FX · Beetle PC-FX | `BIOS/pcfx.rom` | Required. |
| Dreamcast · Flycast variants | `BIOS/dc/dc_boot.bin` | To use a Dreamcast hardware BIOS. Put NAOMI and Atomiswave BIOS sets such as `naomi.zip`, `naomi2.zip` and `awbios.zip` in the same folder. [Flycast BIOS](https://docs.libretro.com/library/flycast/#bios) |
| Neo Geo (cartridge, FBNeo) | `BIOS/fbneo/neogeo.zip` | Keep the ZIP intact and match the ROM set. |
| Neo Geo CD · NeoCD | `neocd_f.rom`, `neocd_t.rom`, `neocd_z.rom` and other supported dumps under `BIOS/neocd/` | Use a BIOS for the relevant console model. [NeoCD BIOS](https://github.com/libretro/neocd_libretro#bios-files) |
| 3DO · Opera | `BIOS/panafz1.bin`, `BIOS/panafz10.bin`, `BIOS/panafz1j.bin`, `BIOS/goldstar.bin` or another supported BIOS | Provide one supported BIOS. [Opera BIOS](https://docs.libretro.com/library/opera/#bios) |
| Atari Lynx · Beetle Lynx, Handy | `BIOS/lynxboot.img` | Required by Beetle Lynx. |
| Atari 5200 · Atari800, A5200 | `BIOS/5200.rom` | Atari 5200 BIOS. |
| Odyssey² / Videopac · O2EM | `BIOS/o2rom.bin`, `BIOS/c52.bin`, `BIOS/g7400.bin`, `BIOS/jopac.bin` | Use the file for the selected machine. |
| Intellivision · FreeIntv | `BIOS/exec.bin` and `BIOS/grom.bin` | Both required. |
| Channel F · FreeChaF | `BIOS/sl31253.bin`, `BIOS/sl31254.bin`, `BIOS/sl90025.bin` | Console BIOS. |

The default Nintendo DS emulator, DraStic, ships with the files it uses to boot. PPSSPP needs no user-supplied PSP BIOS.

## Computers and other systems

| System and core | Filenames and locations |
| --- | --- |
| MSX · fMSX | Match the selected generation with `BIOS/MSX.ROM`, `BIOS/MSX2.ROM` and `BIOS/MSX2EXT.ROM`, or `BIOS/MSX2P.ROM` and `BIOS/MSX2PEXT.ROM`. |
| MSX and ColecoVision · blueMSX | The release includes default machine data. To provide different machine data, use `BIOS/Databases/` and `BIOS/Machines/` with their original structure. |
| PC-88 · QUASI88 | Under `BIOS/quasi88/`, use `n88.rom` and `n88_0.rom` through `n88_3.rom`. Disk support uses `disk.rom`. PC-8000 uses `n88n.rom`. [QUASI88 BIOS](https://docs.libretro.com/library/quasi88/#bios) |
| PC-98 · Neko Project II Kai | Under `BIOS/np2kai/`, use `bios.rom`, `itf.rom`, `sound.rom`, and a font file named `font.bmp` or `FONT.ROM`. [NP2kai BIOS](https://docs.libretro.com/library/neko_project_ii_kai/#bios) |
| PC-98 · Neko Project II (nekop2) | Uses the same `BIOS/np2kai/` folder for `bios.rom` and a font file named `font.bmp` or `FONT.ROM`. |
| X68000 · PX68k | `BIOS/keropi/iplrom.dat` and `BIOS/keropi/cgrom.dat`. The X68030 IPL filename is `iplrom30.dat`. |
| Amiga · PUAE variants, UAE4ARM | Place a Kickstart for the selected machine under `BIOS/`, such as `kick34005.A500` or `kick40068.A1200`. CD32 uses `kick40060.CD32` and `kick40060.CD32.ext`. [PUAE BIOS](https://docs.libretro.com/library/puae/#bios) |
| Atari ST · Hatari | `BIOS/tos.img`. |
| Atari 8-bit · Atari800 | Match the selected model with files such as `BIOS/ATARIOSA.ROM`, `BIOS/ATARIOSB.ROM` or `BIOS/ATARIXL.ROM`. BASIC uses `BIOS/ATARIBAS.ROM`. |
| Sharp X1 · X Millennium | `BIOS/xmil/IPLROM.X1` (X1) or `BIOS/xmil/IPLROM.X1T` (X1 turbo). |
| Elektronika BK · bk | Place ROMs for the selected model in `BIOS/bk/`, such as `B11M_BOS.ROM`, `B11M_EXT.ROM`, or `MONIT10.ROM`. |
| Pokémon Mini · PokeMini | The hardware BIOS filename is `BIOS/bios.min`. |
| Palm OS · Mu | Match the device with files such as `BIOS/palmos40-en-m500.rom`, `BIOS/palmos41-en-m515.rom`, `BIOS/palmos52-en-t3.rom`, or `BIOS/palmos60-en-t3.rom`. |

The locations above are based on the v0.2.2 launchers and core metadata. Check the selected core's documentation for game-specific support files and additional firmware. [Libretro BIOS information](https://docs.libretro.com/library/bios/)
