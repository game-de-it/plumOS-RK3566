# RGB20SX CPU undervolting — 2026-12-12

One RGB20SX, 4.19.172 BSP, Performance, YabaSanshiro Pirry, Burning Rangers (JP).
Reloaded the same slot 0 without further input for each 60 s run, in table order.
No changes to thermal trips, the shared RGB30 DTB, DSP or frame skip.
The first series changed the CPU OPP profile in the same running process.
Each level was restored to stock before proceeding.

| Mode | Peak regulator mV | CPU mean/min MHz | GPU mean MHz | First second / last 10 s mean / peak °C | Display changes/s mean / worst second | XRUN samples |
|---|---:|---:|---:|---:|---:|---:|
| OFF | 1150 | 1619 / 408 | 518 | 79.5 / 83.7 / 85.0 | 56.08 / 53 | 0 |
| L1 | 1050 | 1811 / 600 | 486 | 76.8 / 83.1 / 83.9 | 59.12 / 56 | 0 |
| L2 | 1030 | 1848 / 1104 | 531 | 75.9 / 82.8 / 83.9 | 59.52 / 58 | 0 |
| L3 | 980 | 1989 / 1800 | 799 | 74.0 / 83.3 / 84.4 | 59.93 / 58 | 0 |

Sampled DRM CRTC framebuffer ID changes approximately every 5 ms and
temperature, frequencies, regulator voltage and ALSA PCM state every tenth sample.
Display changes are not unique game frames. No PCM trigger time changes observed.
Polling can miss short dropouts. This is not a listening test.
Starting temperatures differed. L3 sustained higher clocks but did not achieve
the lowest peak temperature. These short runs do not establish long-term stability
or stability on another unit. Leave OFF as default.

## Packaged path

Docker SYSTEM SHA-256 `d3a05b975c4977ee5b61fe50c80a96c41c4872ce22789aad2f2efe35d8ca8e50`.
Booted through the SYSTEM trial mechanism on the existing SD. Verified OFF/OFF
and matched the packaged module SHA-256 to the test build. Selected L3 under
START → System Settings → CPU Undervolt, saved with A and launched from Saturn
in the frontend. The session reported level 3, performance and 980 mV.

Repeated the same 60 s slot 0 test after the reboot. First second 68.0°C,
last 10 s mean 80.7°C, peak 81.7°C. All CPU samples were 1992 MHz, GPU mean
800 MHz, 60.02 display changes/s (minimum 59), zero observed XRUN or PCM
trigger changes. The slot checksum was unchanged.

Normal Exit via FN unloaded the module and restored Ondemand and all eight
stock voltage targets including 1150 mV at 1992 MHz. Status was OFF L3.
Reset the selection to OFF, verified OFF OFF and kept the healthy SYSTEM.
The Docker helper test rejected both simulated RGB30 identity mismatches
and a mismatched kernel configuration. RGB30 hardware was not retested.

## Superseding system-wide implementation

Docker SYSTEM SHA-256 `f6b874b6fbeb9a07240a864bf637133209146dcbf00013974918d20240927189`.
The earlier Performance-only lifecycle above is historical. The saved profile
now applies once after SX identification before FE launch, until reboot.
Neither RGB30 DTB nor the kernel thermal policy was edited.

- Installed via ADB on the existing SD. Selected L1 before reboot. FE showed
  Active L1 / Next boot L1. Ondemand sampled at 800 mV, 59.4°C.
- Started Burning Rangers from the Saturn list. Performance sampled at
  1050 mV, 65.0°C. Exited normally via FN. Ondemand returned at 61.1°C.
  These are spot checks, not a repeat of the 60-second benchmark.
  All three OPP snapshots matched L1 (800/800/800/800/850/900/950/1050
  mV in ascending frequency order).
- Saved OFF in System Settings. FE showed Active L1 / Next boot OFF.
  Kept the healthy SYSTEM. After reboot, confirmed FE ready, OFF/OFF,
  module absent, Ondemand and all eight stock CPU voltage targets.
- Docker tests passed for RGB30/SX board signatures, boot isolation,
  profile persistence across FE restart, recovery marker, kernel config
  mismatch and RGB20 Pro thermal policy. RGB30 r1/r2 were simulated.
  L2/L3 were measured with the earlier session loader only.
