# Build the common SD image

[日本語](build.ja.md) · [Developer guide](README.md)

Run commands from the repository root. The host needs Bash, Git, Python 3, `shasum`, Docker with `linux/arm64` containers, and space for the build trees and both image files. The image build and verifier use a privileged container with loop devices. They take image files as inputs.

## Inputs

| Variable | Input |
| --- | --- |
| `BUBBLE_GIT` | Local Git repository containing plumOS-Bubble commit `ec81d42c0c2c39e7a32973bfe4df9b3027512a5d` |
| `V90S_GIT` | Local Git repository containing the V90S toolchain commit `bc49dafe782173f35ab557035fa96ba81564038d` |
| `JELOS_IMG` | Verified, unpacked JELOS 20240206 rebuild. The image builder checks for raw SHA-256 `281bf1c1faf7f4c9d044f59677075fbb9af99d2a8d01f873c23c13587668c73f`. |
| `JELOS_SYSTEM` | Kernel-support SYSTEM extracted from the matching input. The SYSTEM builder checks for SHA-256 `b0028dc48926ad49ab2d0156fec2c64f16f406e2f463ded4cc84eb8dcaac4a83`. This supplies matching hardware files. |
| `STATIC_ADBD` | Executable static ARM64 `adbd` binary |
| `JELOS_UBOOT` | Local JELOS U-Boot Git repository containing commit `97c658238f7ccd436fbdede451bfd7488514a5c8` |
| `BL31` | `rk3568_bl31_v1.42.elf` from the matching Rockchip rkbin input |
| `BOOT_SPLASH_DIR` | Directory with `boot-splash.xrgb`, `provision-start.xrgb`, and `provision-error.xrgb`. Use the prepared assets or the macOS ARM64 splash helper. |
| `GKD_MINI_PLUS_BOOT` | Directory of mini PLUS boot inputs. `mini-release-prefix.bin`, `mini-boot-live.tar`, `mini-runtime.tar`, `initrd-wifi-adb.gz` |
| `GKD_BOOT_PREFIX` | First 16 MiB of the verified GKD Bubble SD image. The builder verifies and copies the vendor FIT at 1 MiB. |
| `GKD_BOOT_BUNDLE` | Tar archive of the verified GKD Bubble boot files containing `Image`, `dtbs/`, and `initramfs-rk3566-gkd-transport-v2.cpio.gz`. |
| `RGB20PRO_BOOT_DIRECTORY` | Directory containing the captured RN boot files for RGB20 Pro. It needs `KERNEL`, `rk3566-powkiddy-rgb20-pro.dtb`, and `modules-6.11.4/` with its `SHA256SUMS` and the matching `mali_kbase.ko`. |
| `RGB20PRO_RN_BOOT_PREFIX` | First 16 MiB of the RN SD image that booted on RGB20 Pro. The builders verify it and extract the DDR program and RN U-Boot FIT. |
| `UBOOT_2024_10_TARBALL` | Upstream U-Boot v2024.10 source tarball. Use the [Git tag archive](https://github.com/u-boot/u-boot/archive/refs/tags/v2024.10.tar.gz). |
| `ROCKNIX_UBOOT_PATCHES` | Directory containing the six patches pinned by the SPL builder. Use the [ROCKNIX 20241120 RK3566 U-Boot patches](https://github.com/ROCKNIX/distribution/tree/20241120/projects/Rockchip/devices/RK3566/packages/u-boot-Generic/patches). |
| `RELEASE_VERSION` | Version chosen for the candidate, passed through `PLUMOS_RUNTIME_VERSION` |

Use absolute paths for the inputs. The pinned source and reference-image comparisons are recorded separately. The splash helper takes a work directory with the pinned assets under `refs/mini-PLUS` and `refs/Bubble`, and the host Zig binary under `tools/`; it writes the frames under `compiled/boot-splash/`. [JELOS provenance](../jelos-20240206-source.md) · [ADB input provenance](../../prototype/README.md#ビルド入力) · [Splash helper](../../prototype/build-boot-splash.sh)

For RGB20 Pro, obtain `mali_kbase.ko` from the [plumOS-RN 20241121 release](https://github.com/game-de-it/plumOS-RN/releases/tag/20241121). Verify the release tarball against its SHA-256, then extract `target/SYSTEM` from the tarball. The module is at `usr/lib/kernel-overlays/base/lib/modules/6.11.4/mali-bifrost/mali_kbase.ko` in that SquashFS. Put it in `modules-6.11.4/` alongside the captured modules. The image builder checks the module hash and kernel version.

## Build

With the input variables above set, use a fresh work directory. The full emulator build uses the default catalog filter. Leave `PLUMOS_BUBBLE_CATALOG_FILTER` unset for a release candidate.

```sh
set -eu
work="$PWD/output/release-work"
mkdir -p "$work"

./prototype/build-emulators.sh "$BUBBLE_GIT" "$V90S_GIT" \
  "$JELOS_SYSTEM" "$work/emulators"

PLUMOS_RUNTIME_VERSION="$RELEASE_VERSION" \
  ./prototype/build-bubble-system.sh "$JELOS_SYSTEM" "$BUBBLE_GIT" \
  "$STATIC_ADBD" "$work/system" "$work/emulators/runtime"

./prototype/build-rk3566-uboot.sh "$JELOS_UBOOT" "$BL31" "$work/u-boot.itb"

./prototype/build-rk3566-rn-spl.sh "$UBOOT_2024_10_TARBALL" \
  "$ROCKNIX_UBOOT_PATCHES" "$RGB20PRO_RN_BOOT_PREFIX" "$work/idbloader.bin"

PLUMOS_GKD_MINI_PLUS_BOOT="$GKD_MINI_PLUS_BOOT" \
PLUMOS_GKD_BOOT_BUNDLE="$GKD_BOOT_BUNDLE" \
PLUMOS_GKD_BOOT_PREFIX="$GKD_BOOT_PREFIX" \
PLUMOS_RGB20PRO_BOOT_DIRECTORY="$RGB20PRO_BOOT_DIRECTORY" \
PLUMOS_RGB20PRO_RN_BOOT_PREFIX="$RGB20PRO_RN_BOOT_PREFIX" \
PLUMOS_RK3566_SD_SPL="$work/idbloader.bin" \
  ./prototype/build-bubble-sd.sh "$JELOS_IMG" "$work/system/SYSTEM" \
  "$BOOT_SPLASH_DIR" "$work/plumOS-RK3566.img" "$work/u-boot.itb"
```

The SYSTEM step produces `SYSTEM`, `rk3566-userland.squashfs`, `SHA256SUMS`, and `build-runtime-update.py`. Devices that boot directly from the common card share the RN DDR program and an SPL based on U-Boot 2024.10. The SPL uses the RN ADC board table to identify RGB20 Pro and load the hardware-verified RN FIT at 4 MiB. Other boards and failed readings select the JELOS FIT at 6 MiB. Pass that FIT as the fifth argument to the image builder. The JELOS FIT builder aligns its header length so the new SPL reads the existing payloads at their original sector offsets.

The common SD uses LBAs 12288–24575 for GPT partition p1 (`uboot`). It holds the JELOS FIT at 6 MiB and the GKD mini PLUS vendor FIT at 8 MiB. Writing a single FIT over all of p1 would break this layout. First boot checks the partition geometry. System Update leaves the GPT and boot area of existing cards unchanged.

On p3, RN bootflow uses `/boot/extlinux/extlinux.conf` and JELOS U-Boot uses `/plumos-jelos/extlinux/extlinux.conf`. GKD Bubble's firmware loads its vendor FIT at 1 MiB and uses the root `boot.scr` to load its vendor kernel, DMC-enabled DTB, and initramfs for the shared GPT layout. The built-in RN initramfs also hands off to plumOS init. All paths use the same SYSTEM and first-boot setup for p5. The image step produces `.img`, `.img.gz`, and `.img.sha256`.

For the experimental E5 Plus common boot path, use a SYSTEM with the E5 Plus display fixes. Set `PLUMOS_E5PLUS_BOOT` for both `build-rk3566-release-system.sh` and `build-bubble-sd.sh` to the directory containing `KERNEL`, `rk3566-evb2-lp4x-v10-linux.dtb`, and `8733bs.ko`. Keep the GKD and RN inputs above and rebuild the JELOS FIT. The current selector only targets the tested eMMC model (manufacturer 0x70, TB2816). An unmatched or unavailable eMMC on the same ADC branch leaves the RG503 path selected. See the [test record](../validation/2026-12-12-e5plus-common.md).

When building for E5 Plus, the SYSTEM repack rebuilds File Manager and Game Gear FE. To reuse those two apps, set `PLUMOS_APPS_BUILD` to the output directory of `stage-bubble-apps.sh` with the current panel fixes.

Both fresh builds and SYSTEM repacks build Music Player from [prototype/music](../../prototype/music). To build just the component, run `bash prototype/music/build.sh NEW_DIRECTORY "$BUBBLE_GIT"` at the repository root. The build tests panel rotation and scaling, private library resolution and checksums. The new player has different dependencies, so the build installs the launcher, executable, libraries, licenses and manifest together. User settings live in `state/apps/music-player/music-v2`.

## Muse

Fresh builds and SYSTEM repacks include [Muse](../../prototype/muse). The preparation script fetches the SDK commit in `SDK_REVISION`. To reuse a checkout at that commit, set `MUSE_SDK_CHECKOUT` to its absolute path. No account or token is needed. The build registers Muse in Apps with `stage.py` and runs `verify.sh` against the packaged Python, shared libraries, translations and checksums. Distribute the desktop Muse Setup archives separately.

## Verify and package

```sh
./prototype/verify-bubble-sd.sh "$work/plumOS-RK3566.img"
(cd "$work/system" && shasum -a 256 -c SHA256SUMS)
(cd "$work" && shasum -a 256 -c plumOS-RK3566.img.sha256)
```

The SYSTEM builder checks that the frontend catalog, launchers, app dependencies, and component checksums agree. The raw-image verifier checks the image layout, first-boot provisioning, retention of existing user data, and trial SYSTEM recovery in a container. Keep the image hash with the physical-device results. [Release verification](release.md)

For a raw-image release, package the verified `.img.gz` and its matching checksum file. Retain the source commit, tool and input versions, and hashes of both the compressed and raw artifacts for support.

## Test images from a validated SYSTEM

To build from the RGB10 Max 3 Wi-Fi test SYSTEM or another validated build, run `prototype/build-rk3566-release-system.sh BASE_SYSTEM "$BUBBLE_GIT" "$RELEASE_VERSION" NEW_OUTPUT_DIRECTORY`. This rebuilds the frontend and repacks the validated drivers and emulators. To include a rebuilt RetroArch with the updated diagnostics, pass its executable as the fifth argument. Pass the same JELOS input, boot assets, JELOS FIT, and shared SPL to the image builder above.

A SYSTEM repack builds PPSSPP 2.0 in Docker and keeps the included PPSSPP 1.20.4. To reuse a verified PPSSPP 2.0 build, set `PLUMOS_PPSSPP20_BUILD` to the complete `runtime/` directory produced by `prototype/emulators/build-ppsspp-2.0.sh`.

When repacking a v0.2.1 or earlier SYSTEM for v0.2.2, set `PLUMOS_PPSSPP_BUILD` to the path of `PPSSPPSDL` built from the current sources. The full build applies the PPSSPP changes when it builds the emulator from source.

Set `PLUMOS_ENABLE_FLYCAST_MALISX2=1` for the full emulator build to include the experimental Flycast Vulkan profile. When repacking a SYSTEM, build its two binaries with `bash prototype/emulators/build-flycast-malisx2.sh PREPARED_BUBBLE_SOURCE NEW_OUTPUT_DIRECTORY` and set `PLUMOS_FLYCAST_MALISX2_BUILD` to that output directory. The prepared source comes from `prototype/emulators/prepare-bubble-source.sh`. Choose `RA: flycast_malisx2` in the Dreamcast game's core menu to use this route.

For the ParaLLEl N64 and ares N64 profiles, build with `prototype/emulators/build-parallel-n64-vulkan.sh` and `prototype/emulators/build-ares-n64.sh`. Pass the output directories to a SYSTEM repack as `PLUMOS_PARALLEL_N64_VULKAN_BUILD` and `PLUMOS_ARES_N64_BUILD`. Both Vulkan profiles use the same RetroArch Vulkan runtime as the other MaliSX2 cores.

The full emulator build includes `RA: MUPEN64-MALISX2`. For a SYSTEM repack, run `bash prototype/emulators/build-n64-malisx2.sh NEW_OUTPUT_DIRECTORY` and set `PLUMOS_N64_MALISX2_BUILD` to that output directory. If the base SYSTEM needs Vulkan RetroArch, pass `--retroarch-only` to the RetroArch build above and set `PLUMOS_RETROARCH_VULKAN_BUILD` to the resulting `retroarch-vulkan` executable.

The full emulator build includes `SA: MUPEN64PLUS-GLIDEN64`. When repacking a SYSTEM that lacks this profile, run `bash prototype/emulators/build-mupen64plus-gliden64.sh NEW_OUTPUT_DIRECTORY` and pass that directory in `PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD`. The profile uses the vendor OpenGL ES driver and HLE RSP. It accepts uncompressed `.z64`, `.n64`, and `.v64` ROMs. The common N64 default is `RA: parallel_n64`. [Launch and save locations](../user/supported-systems.md#n64)

The full emulator build includes `RA: SWANSTATION-MALISX2` alongside the default `RA: pcsx_rearmed`. When repacking a SYSTEM that lacks the core, run `bash prototype/emulators/build-swanstation-malisx2.sh NEW_OUTPUT_DIRECTORY` and pass that directory in `PLUMOS_SWANSTATION_MALISX2_BUILD`. It uses the shared RetroArch Vulkan runtime, native resolution, MMap fastmem, and synchronous ALSA with a 96 ms buffer by default. [Launch and save locations](../user/supported-systems.md#playstation)

Set `PLUMOS_ENABLE_ARMSX2=1` in the full emulator build to include the experimental `SA: ARMSX2-MALISX2` PS2 route. For a SYSTEM repack, run `bash prototype/emulators/build-armsx2.sh NEW_OUTPUT_DIRECTORY` and set `PLUMOS_ARMSX2_BUILD` to the output directory. Docker verifies the SHA-256 hashes of the pinned source and Android PGO profile, then builds the Linux ARM64 SDL executable and stages its matching resources and runtime library. The memory clock floor during play is 1056 MHz on devices that support it. Put PS2 games in `Roms/ps2/` and the BIOS dumped from your own console in `BIOS/ps2/`. Press FN or SELECT + START to open the emulator menu. [Save locations](../user/storage.md)

The full emulator build includes `SA: YABASANSHIRO-PIRRY`, the default Saturn launcher. `build-rk3566-release-system.sh` rebuilds Pirry with the current patches when repacking a SYSTEM. To reuse a build from `bash prototype/emulators/build-yabasanshiro-pirry.sh NEW_OUTPUT_DIRECTORY`, set `PLUMOS_YABASANSHIRO_PIRRY_BUILD` to its output directory. Use a build with the same revision and patches. The standalone GLES build raises the memory clock floor to 1056 MHz on supported devices while the emulator runs and restores the previous value on exit.

Run `prototype/verify-rk3566-update.sh IMG BUILD_RUNTIME_UPDATE_PY SIGNING_KEY` for a v0.2.0 test image. It drives the shipped System Update menu in Docker, verifies the signature with the embedded public key, and tests application, rollback before confirmation, and successful confirmation.

## Runtime update packages

New builds embed `prototype/update/rk3566-update-public.pem`. Before signing a release, derive the public key from the RK3566 signing key and confirm that it matches the embedded key. Keep the private key in protected storage outside Git and the build artifacts. [User update guide and v0.1.x migration](../user/updates.md)

The generated `build-runtime-update.py` packages the unpacked frontend runtime. Use `--base-dir` and `--base-version` for a version-specific delta and `--signing-key` with the key matching the public key included in the installed runtime. Starting with v0.2.0, the package uses the filename `plumos-rk3566-runtime-<version>.tar.gz`, device ID `rk3566`, and vendor runtime `rk3566-plumos-r1`. Check the current options with `build-runtime-update.py --help`. Test the signature, version checks, apply and rollback on a spare card before shipping an update. Runtime packages update frontend files; new boot assets or operating-system files require a new image or SYSTEM as appropriate. [Runtime update design](../rk3566-runtime.md)
