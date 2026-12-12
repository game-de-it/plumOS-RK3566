# System layout

[日本語](architecture.ja.md) · [Guide index](README.md)

In v0.2.4 each boot path selects its kernel and device tree (DTB) before handing off to plumOS init in the shared `/flash/SYSTEM`. Linux block numbers differ across boards. Identify SD1 from the `/flash` entry in `/proc/mounts`.

| Offset | Boot data |
| --- | --- |
| 1 MiB | GKD Bubble vendor FIT. The boot script uses a DTB with DMC enabled. |
| 4 MiB | RGB20 Pro RN FIT. The SD SPL selects it using the ADC reading. |
| 6 MiB | Start of GPT partition `uboot`. The JELOS-derived FIT handles boards such as RG353M and selects a dedicated kernel and DTB for E5 Plus. |
| 8 MiB | GKD mini PLUS vendor FIT. The boot script identifies the board from the vendor U-Boot model. |

Two FITs share p1. Do not overwrite the entire partition with a single FIT. [Shared card tests](../validation/2026-12-12-gkd-mini-plus-common-probe.md) · [JELOS sources](../jelos-20240206-source.md)

| Area | Role |
| --- | --- |
| TF1 p1 and p2 | U-Boot FIT and board-selection resources |
| TF1 p3, `/flash` | Boot files and the factory `SYSTEM` |
| TF1 p4, `/storage` | ext4 for the writable runtime, settings, saves, logs and trial SYSTEMs |
| TF1 p5, `/storage/user` | FAT32 `PLUMOS` volume created during first boot |
| TF2, `/run/media/sd2` | Optional ROM and BIOS media. The current DTB's `mmc2` alias identifies the controller. |
| `/usr/lib/plumos-353m/frontend` | Factory runtime in SYSTEM, used as the read-only lower layer |
| `/storage/plumos-rk3566/frontend` | Runtime view with a persistent writable upper layer |

`plumos-353m` in internal paths is retained for compatibility. Use `/proc/device-tree/model` to identify the active board. The initramfs entry `/usr/lib/systemd/systemd` is a symlink to plumOS init. Verify `/dev/plumos-native-init` or `/proc/1/exe` when checking which init is running. [Runtime and storage notes](../rk3566-runtime.md)
