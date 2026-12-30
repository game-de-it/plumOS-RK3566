# Controls and audio

[日本語](operation.ja.md) · [Guide index](README.md)

| Where | Control |
| --- | --- |
| Frontend | Use the D-pad to move, `A` to confirm or launch, `B` to go back, and `START` to open the main menu. |
| Game selected in the frontend | Press `SELECT` to choose an available emulator or core. |
| Ports and Pyxel | Use the controls and exit menu supplied by each game or app. |
| Power | Short-press the power button to bring up the power menu. Choose `Sleep` and short-press power again to wake, or use `Shutdown` before removing a card. |
| Game hints | Short-press Power → [Ask Muse](muse.md#ask-about-the-current-game-screen). Review the screenshot and question before sending. X toggles spoken hints. Press B to resume. |
| Volume | Use the hardware volume buttons during gameplay or the frontend's `Volume` setting. |

## Hide 2048, Mr.Boom and empty Pyxel on TOP

Go to **START → UI Settings → Built-ins On TOP** and press `A` to toggle it. The default is ON.

With this option OFF, TOP hides 2048 and Mr.Boom and shows Pyxel only when it has games. This takes priority over `Show Empty Systems`. After adding or removing a Pyxel game (`.pyxapp` or `.py`) in `Roms/pyxel/` or `Roms/PYXEL/`, run **START → UI Settings → Refresh TOP**.

`Favorites On TOP` and `Recent On TOP` have separate switches. If TOP says “No systems to show”, press `START` to reopen UI Settings and turn entries back on.

## Change the core for one game or a whole system

Where you press `SELECT` determines what will change.

| Goal | Action |
| --- | --- |
| Change a system’s default | Highlight the system on TOP and press `SELECT`. |
| Change one game | Highlight the game in its list and press `SELECT`. |
| One game ignores the TOP setting | In that game’s `SELECT → Default` row, choose `Inherit TOP` to clear its override. |
| Restore the original system choice | On TOP, choose `SELECT → Default → plumOS default`. |

Use left or right on `Cores` to change the selection, then `B` to go back. Press `A` on the `Default` row to reset it. Long names scroll after a short pause. For example, if one PSP game has rendering issues, choose `PPSSPP 2.0 OpenGL ES` for that game to compare without changing other games. Save in-game before changing cores. [In-game saves and save states](storage.md#saves-and-backups)

## Emulator menus by device

These are the default controls for opening an emulator's menu during gameplay. For a two-button shortcut, hold one button while pressing the other. RetroArch accepts either button order for `SELECT + B`.

| Device | RetroArch Quick Menu | PicoArch and supported standalone emulators such as PPSSPP | DraStic |
| --- | --- | --- | --- |
| Anbernic RG353M / RG353V / RG503 | `SELECT + B` or `FN` | `FN` | `FN` |
| Powkiddy RGB20SX / GameMT E5 Plus | `SELECT + B` or `FN` | `FN` | `FN` |
| Anbernic RG353PS¹ | `SELECT + B` or `FN` | `FN` | `FN` |
| Anbernic RG ARC-S / RG ARC-D¹ | `SELECT + B` or `FN` | `FN` | `FN` |
| Powkiddy RGB30 r1 / r2 | `SELECT + B` | `SELECT + START` | `SELECT + START` |
| Powkiddy RK2023 | `SELECT + B` | `SELECT + START` | `SELECT + START` |
| Powkiddy RGB10 Max 3¹ | `SELECT + B` or `FN` | `FN` | `FN` |
| GKD Bubble | `SELECT + B` or `FN` to the right of the screen | `FN` to the right of the screen | `FN` to the right of the screen |
| GKD mini PLUS | `SELECT + B` or right-hand `FN` | Right-hand `FN` | Right-hand `FN` |
| Powkiddy RGB20 Pro | `SELECT + B` | `SELECT + START` | `SELECT + START` |

¹ The table shows the configured bindings for RG353PS, RG ARC-D, and RGB10 Max 3. Hardware test coverage varies by device. [Devices and hardware tests](devices.md)

- **PPSSPP** uses the same shortcuts in 2.0 and 1.20.4, with both MaliSX2 and OpenGL ES. To open PPSSPP before loading a game, choose a version under `START → Apps` in the frontend.
- **YabaSanshiro-Pirry** on RGB30, RK2023 and RGB20 Pro opens the menu when you press `SELECT + START` and release both buttons, in either order. If the game itself pauses, press `START` after closing the menu to resume.
  - The FPS counter is on by default to help you check whether the game runs at normal speed. In the current version of Pirry, changes to FPS visibility and frame skipping made in the menu last only until you exit the game.
  - Automatic frame skipping defaults to on for RGB20 Pro and off for other models. It can skip drawing some frames to keep the game running at normal speed. The FPS counter can read 60 even when fewer than 60 frames reach the screen each second.
  - To change the startup setting, exit Pirry and edit the game's JSON file in `/storage/plumos-rk3566/frontend/config/standalone/yabasanshiro-pirry/home/.yabasanshiro/` on SD1 (for example, `Game.config` for `Game.cue`). Set `"frame skip": true` for automatic skipping or `"frame skip": false` to disable it. Leave the value unquoted. Remove the entry to restore the device default. Pirry ignores this key in `default.config`.
  - On RGB20 Pro, sound DSP defaults to off to prioritize game speed and audio continuity. Choose `Sound Settings → DSP On` to restore reverb. Manual DSP settings carry over to other devices using the same card.
- **ARMSX2 (PS2)** opens the pause menu with `SELECT + START`. Handhelds with an FN button can also use `FN`.
- **Standalone Mupen64Plus (`SA: MUPEN64PLUS-GLIDEN64`)** exits to the frontend with `SELECT + START`. It has no in-game emulator menu.

With the default RetroArch bindings, press `SELECT + START` twice to exit to the frontend, `SELECT + R` saves a state, and `SELECT + L` loads one. Use the emulator's menu if your controls have been remapped.

On RG ARC-S and RG ARC-D, the D-pad also drives the left analog stick in RetroArch's N64 cores (Mupen64Plus-Next, ParaLLEl N64 and ares N64) and the Dreamcast Flycast cores. Existing remaps and explicit stick-button bindings take precedence.

On RG ARC-S and RG ARC-D, `SA: MUPEN64PLUS-GLIDEN64` maps the D-pad to both the N64 Control Stick and D-pad. The handheld's `A` and `B` map to the N64 `A` and `B`. `X`, `Z`, `Y`, and `C` map to C-Up, C-Down, C-Left, and C-Right respectively. Press `SELECT + START` to return to the frontend.

## Change and save the DraStic screen layout

> The public v0.2.6 release can stay in single-screen mode even after you change the setting. These steps apply to builds with the layout fix.

1. While playing a Nintendo DS game, open the menu using the DraStic shortcut in the [device table](#emulator-menus-by-device).
2. Go to **Change Options → Screen orientation** and press left or right on the D-pad to choose a layout.

   | Setting | Layout |
   | --- | --- |
   | `vertical` | Stack the two screens vertically. |
   | `horizontal` | Place the screens side by side, with the upper DS screen on the left by default. |
   | `single` | Enlarge one screen to fill the display. |

3. Scroll to the bottom of **Change Options** and choose how to save your settings.
   - **Current game only** — `Exit: save for this game`
   - **Default for all games** — `Exit: save for all games`
   - **Try without saving** — `Exit without saving`
4. Select **Return to game**. During play, press `R2` to swap the two screens or switch to the other screen in single-screen mode.

**Game-specific settings take priority over the defaults.** If a game ignores your new defaults, launch it, select **Change Options → Delete game-specific config**, then restart the game. This removes all custom settings for that game, including settings unrelated to the screen layout.

### Change the DraStic background

On builds with custom background support, the margins in dual-screen layouts are black by default. The public v0.2.6 release does not include this feature.

1. Prepare a **640 × 480 pixel PNG (up to 4 MiB)**. Use the same landscape orientation on every device. The system handles display rotation.
2. Exit the game. On the **PLUMOS** drive on SD1, create a folder named `DraStic` inside `Images`. Use SD1 even if your games are on SD2. For [SFTP](network.md), use `/storage/user/Images/DraStic/`.
3. Save your image as `background.png` and launch the game. For different backgrounds in each layout, put the optional files below in the same folder.

| File | Layout | Visible area |
| --- | --- | --- |
| `vertical.png` | Stacked screens | 160 pixels on each side |
| `horizontal.png` | Side-by-side screens | 120 pixels each at the top and bottom |
| `background.png` | Shared fallback for either layout | Margins of the selected layout |

The game screens cover the center of the image. Single-screen mode covers the entire background. If the layout-specific file cannot be loaded, DraStic tries the shared image, then falls back to black. To restore black margins, move these files out of the folder and relaunch the game.

## Analog controls for PSP and PS2 on RG ARC

The RG ARC-S and RG ARC-D have no physical analog sticks. In PPSSPP and ARMSX2, the D-pad sends digital directions by default. A game's menus and face buttons can work even when analog-only movement or steering does not respond.

- **PSP (PPSSPP)** — Open `Game Settings → Controls → Control mapping` and assign a spare button to `Axis swap (toggle)`. Press it during a game to use the D-pad as the analog stick. Press it again to restore digital directions. This setting is available in both the MaliSX2 and OpenGL ES launch options.
- **PS2 (ARMSX2)** — Open `Settings → Controller Settings → Controller Port 1`. Assign the corresponding physical D-pad directions to `Left Stick Up`, `Left Stick Down`, `Left Stick Left`, and `Left Stick Right`. The same screen shows the existing digital D-pad bindings.

These instructions describe the emulator settings. Analog-only gameplay on RG ARC has yet to be verified.

## Display and audio

On RG353M, hold `START` and press left or right on the D-pad to adjust brightness. Volume steps are finer near mute.

### Audio output

Open `START` → `System Settings` → `Audio Output`. Headphones here means wired headphones on the 3.5 mm jack.

| Setting | Output |
|---|---|
| Auto (default) | Prefers a USB DAC on the OTG port. When the DAC is unplugged or unavailable, audio goes to wired headphones if detected, otherwise to the built-in speaker. |
| Headphone | Uses wired headphones only and ignores USB DACs. Game audio is muted when headphones are not detected. A brief tail of queued audio may be audible immediately after unplugging. |
| Speaker + Headphone | Plays the same sound through the speaker and wired headphones together. USB DACs are ignored. Turn the volume down first, as the speaker stays audible with headphones connected. |

| Device | Available choices |
|---|---|
| RG353M, RG353P series, RG353V series, RG503, RG ARC series | Auto, Headphone, Speaker + Headphone |
| RGB30, RGB10 Max 3, GKD Bubble, GKD mini PLUS | Auto, Headphone |
| RK2023, RGB20 Pro and other models | Auto |

At boot, the system checks jack detection and mixer support and hides any unavailable choices in the table. The former `Speaker` and `USB DAC` settings are treated as `Auto`. Moving the SD card to a model that lacks the selected mode also falls back to `Auto`, so sound may come from the speaker.

To switch the frontend language, open `START` → `System Settings` → `Language`.

### RetroArch shaders

1. Launch a RetroArch game from the frontend and open the Quick Menu with FN or `SELECT + B`.
2. Open `Shaders → Load Preset → Libretro`. If `Video Shaders` is off, switch it on first.
3. Try `crt → crt-pi` and return to the game. To reuse a preset, open `Manage Presets` and choose `Save Game Preset` or `Save Core Preset`.

The default browser opens GLSL (`.glslp`) on OpenGL ES and Slang (`.slangp`) on MaliSX2 Vulkan. No download or text file is required. Some presets demand more processing power or GPU features than the device provides. A custom shader directory takes precedence.

#### Optional startup selection

On the SD1 user partition, create `Shaders` next to `Roms`. Create the applicable file below, save the preset path on a single line, and launch a game for that system from the frontend using RetroArch.

| File | Contents |
| --- | --- |
| `Shaders/gba.txt` | `gba-native-lcd/gba-reflective-v2.slangp` |
| `Shaders/gb.txt` | `mgb-native-lcd/mgb-grain-fade.slangp` |
| `Shaders/sfc.txt` | `crt/crt-pi.slangp` |

`.slangp` selects MaliSX2 Vulkan and `.glslp` selects OpenGL ES. Change the extension to switch between the two versions of the bundled GBA and GB presets. The GBA preset uses fixed lighting. When you copy a CRT preset, preserve the directory layout of its shaders and textures. Remove the text file to restore the system's default display settings on the next launch.

## Game speed and heat

Highlight a system on TOP or a game in its list and press `SELECT`. Use left or right on the `CPU governor` row.

| Setting | When to use it |
| --- | --- |
| Ondemand (default) | Start here. Clock speeds adjust to the workload. |
| Performance | Try it for a demanding scene. During play it requests the device’s upper limits for the CPU, GPU and memory where control is available. Exiting restores the previous settings. Heat and battery use can increase. |

Temperature protection can reduce clock speeds even in Performance. At stock voltage on RGB20 Pro, the OS starts reducing limits in steps at 65°C. The voltage settings below apply to the whole device. Leave them off if your handheld already runs well.

## CPU undervolting on RGB20 Pro

1. Open `START → System Settings → CPU Undervolt`.
2. Use Left/Right to choose `OFF` (stock, the default), `L1`, `L2` or `L3`. Press A to save. Start with L1, the smallest reduction.
3. Reboot. `Active` shows the current setting and `Next boot` shows the saved setting. To restore stock voltage, save OFF and reboot.

Undervolting applies system-wide. When booted with L1–L3, Performance requests maximum CPU and GPU clocks and leaves thermal throttling to the kernel. CPU cooling still starts at 70°C. OFF and Ondemand retain the existing staged limits.

**Some units may freeze or fail to boot.** If this happens, power off and open the SD card's boot partition on a computer. Copy `plumos-rgb20pro/extlinux.conf` over `boot/extlinux/extlinux.conf` to boot at stock voltage. Keep the original file in place.

## CPU undervolting on RGB20SX

Open `START → System Settings → CPU Undervolt`. Press Left or Right to choose `OFF` (default), `L1`, `L2` or `L3`, press A to save and reboot. `Active` shows the current setting and `Next boot` shows the saved choice.

After identifying the RGB20SX, the OS applies the CPU voltage profile before the frontend starts. It stays active in the frontend, in Ondemand and Performance, and after games exit. RGB30 r1 and r2 ignore this setting.

**Some units may freeze or fail to boot.** Start with L1. To recover, power off and use a computer to create an empty file named `RGB20SX-UV-OFF.TXT` next to `KERNEL` on the boot SD. The device boots at stock voltage while the file exists. Save OFF in the frontend and shut down before removing the file.
