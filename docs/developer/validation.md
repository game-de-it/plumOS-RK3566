# Device validation

[日本語](validation.ja.md) · [Guide index](README.md)

These records cover multiple development builds. A hardware result applies to the image or SYSTEM recorded in that test. Use the listed results as regression coverage when checking the exact release candidate.

| Device | Evidence |
| --- | --- |
| RG353M | [Emulator matrix](../validation/2026-11-22-rg353m-emulator-matrix.md) · [Wi-Fi startup](../validation/rg353m-wifi-boot.md) · [Sleep and resume](../validation/2026-11-23-rg353m-sleep-matrix.md) |
| RG353V | [Runtime, menus, apps and power](../validation/2026-11-25-rg353v-runtime.md) · [USB-powered cold boot](../validation/2026-11-25-rg353v-usb-cold-boot.md) |
| RG503 | [Runtime and USB ADB retest](../validation/2026-11-25-rg503-runtime.md) · [SD2](../validation/2026-11-25-rg503-sd2.md) |
| RGB30 r1 / r2 | [Common image on both revisions](../validation/2026-11-25-rgb30-unified-image.md) · [Runtime on r2](../validation/2026-11-24-rgb30-emulators.md) |
| RK2023 | [First boot and USB enumeration](../validation/2026-11-25-rk2023-boot.md) · [Runtime, audio and menus](../validation/2026-11-25-rk2023-runtime.md) |
| GKD Bubble | [Hardware checks](../validation/2026-12-11-gkd-bubble-common-boot.md) |
| GKD mini PLUS | [Hardware checks](../validation/2026-12-11-gkd-mini-plus-emulators.md) |
| RGB20 Pro | [Hardware checks](../validation/2026-12-12-rgb20pro-emulators.md) |
| RGB20SX | [Hardware checks](../validation/2026-12-12-rgb20sx-emulators.md) |
| GameMT E5 Plus | [Hardware checks](../validation/2026-12-12-e5plus-common-runtime.md) |

Hardware boot tests and Docker checks of the generated files have separate records. [r7](../validation/2026-12-12-gkd-mini-plus-common-probe.md) · [v0.2.4](../validation/2026-12-13-rk3566-v0.2.4-build.md)
