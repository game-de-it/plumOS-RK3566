# RG ARC-S emulator checks (2026-12-09)

The retail 0.2.2 image accepted a signed 0.2.3 runtime update through the
standard System Update menu and returned to the frontend. All device access was
over Wi-Fi SSH. The final launcher and MAME core were installed over SSH for
the follow-up checks. The Pirry executable, MAME core, RetroArch launcher and
factory N64 remap on the device matched the files in the final Docker-built
SYSTEM by SHA-256. The final build verified 210 frontend profiles and nine
packaged components.

## YabaSanshiro-Pirry

The CD-DA track and buffer fixes and the SH-2 input-capture fix were ported from
plumOS-RGDS commit `89e9207d6b453f8a55a966cb8b3636004beb9c7d`. Virtual On ran
from its mixed-mode cue sheet on SD2 through the frontend's Saturn route.
The emulator advanced through the intro, machine selection and first mission
briefing. Internal-speaker PCM was running and its hardware pointer advanced.

## MAME 2010

The AArch64 libretro core was built from
`16a9093cf0fded4895c035e7fb01e88f38eaf08d`. The frontend offers it in the
Arcade and MAME 2003+ lists for sets matching MAME 0.139. The existing default
remains MAME 2003+ because each core expects its own ROM set revision.
Double Dragon from SD2 ran through the frontend with MAME 2010. RetroArch
logged the correct high-score filename and ALSA reported active PCM playback.

## RG ARC D-pad

For RG ARC-S and RG ARC-D, the Mupen64Plus-Next (MaliSX2) route maps the
D-pad to the N64 Control Stick by default. The launcher defers to existing
RetroArch core, folder and game remaps. This default is stored separately from
remaps for other models and other N64 cores.

The RG ARC-S loaded the expected core remap from the model-specific directory
when launching Mario Kart 64 from the frontend. D-pad Right moved the mode
selection from 1P Game to 2P Game, and D-pad Left moved it back. This check
covered menu navigation. RG ARC-D was not available for hardware testing.
Audio was checked through ALSA playback status.

## Dreamcast default

The frontend catalog and runtime coverage now select `retroarch:flycast_malisx2`
by default. Docker validation checked all 210 launch profiles. On RG ARC-S,
the frontend launched Crazy Taxi from its game list with no core override.
The title screen rendered, the log identified MaliSX2 and Vulkan on Mali-G52,
and the internal PCM hardware pointer advanced.
