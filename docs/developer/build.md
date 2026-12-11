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
| `GKD_BOOT_PREFIX` | First 16 MiB of the verified GKD Bubble SD image. The builder verifies and copies the vendor FIT at 1 MiB. |
| `GKD_BOOT_BUNDLE` | Tar archive of the verified GKD Bubble boot files containing `Image`, `dtbs/`, and `initramfs-rk3566-gkd-transport-v2.cpio.gz`. |
| `RGB20PRO_BOOT_DIRECTORY` | Directory containing the captured RN boot files for RGB20 Pro. It needs `KERNEL`, `rk3566-powkiddy-rgb20-pro.dtb`, and `modules-6.11.4/` with its `SHA256SUMS`. |
| `RELEASE_VERSION` | Version chosen for the candidate, passed through `PLUMOS_RUNTIME_VERSION` |

Use absolute paths for the inputs. The pinned source and reference-image comparisons are recorded separately. The splash helper takes a work directory with the pinned assets under `refs/mini-PLUS` and `refs/Bubble`, and the host Zig binary under `tools/`; it writes the frames under `compiled/boot-splash/`. [JELOS provenance](../jelos-20240206-source.md) · [ADB input provenance](../../prototype/README.md#ビルド入力) · [Splash helper](../../prototype/build-boot-splash.sh)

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

PLUMOS_GKD_BOOT_BUNDLE="$GKD_BOOT_BUNDLE" \
PLUMOS_GKD_BOOT_PREFIX="$GKD_BOOT_PREFIX" \
PLUMOS_RGB20PRO_BOOT_DIRECTORY="$RGB20PRO_BOOT_DIRECTORY" \
  ./prototype/build-bubble-sd.sh "$JELOS_IMG" "$work/system/SYSTEM" \
  "$BOOT_SPLASH_DIR" "$work/plumOS-RK3566.img" "$work/u-boot.itb"
```

The SYSTEM step produces `SYSTEM`, `rk3566-userland.squashfs`, `SHA256SUMS`, and `build-runtime-update.py`. The fifth argument to the image builder is the generated JELOS U-Boot FIT, which goes in the `uboot` partition at 8 MiB. The GKD Bubble firmware can load its own FIT at 1 MiB. Its board-gated `boot.scr` loads the vendor kernel, GKD DTB with DMC enabled, and the initramfs for the shared GPT layout. JELOS U-Boot finds its existing extlinux configuration under `/boot/extlinux/` when GKD support is included.

On RGB20 Pro, the common U-Boot reads the board ID and uses `/plumos-rgb20pro/extlinux.conf` to select the RN kernel and DTB. Image generation adds the matching 6.11.4 modules to SYSTEM. The built-in RN initramfs hands off to plumOS init, and each boot path uses the same SYSTEM and first-boot setup for p5. The image step produces the raw `.img`, `.img.gz`, and `.img.sha256` files.

## Verify and package

```sh
./prototype/verify-bubble-sd.sh "$work/plumOS-RK3566.img"
(cd "$work/system" && shasum -a 256 -c SHA256SUMS)
(cd "$work" && shasum -a 256 -c plumOS-RK3566.img.sha256)
```

The SYSTEM builder checks that the frontend catalog, launchers, app dependencies, and component checksums agree. The raw-image verifier checks the image layout, first-boot provisioning, retention of existing user data, and trial SYSTEM recovery in a container. Keep the image hash with the physical-device results. [Release verification](release.md)

For a raw-image release, package the verified `.img.gz` and its matching checksum file. Retain the source commit, tool and input versions, and hashes of both the compressed and raw artifacts for support.

## Test images from a validated SYSTEM

To build from the RGB10 Max 3 Wi-Fi test SYSTEM or another validated build, run `prototype/build-rk3566-release-system.sh BASE_SYSTEM "$BUBBLE_GIT" "$RELEASE_VERSION" NEW_OUTPUT_DIRECTORY`. This rebuilds the frontend and repacks the validated drivers and emulators. To include a rebuilt RetroArch with the updated diagnostics, pass its executable as the fifth argument. Pass the existing JELOS input, boot assets, and common U-Boot FIT to the image builder above.

A SYSTEM repack builds PPSSPP 2.0 in Docker and keeps the included PPSSPP 1.20.4. To reuse a verified PPSSPP 2.0 build, set `PLUMOS_PPSSPP20_BUILD` to the complete `runtime/` directory produced by `prototype/emulators/build-ppsspp-2.0.sh`.

When repacking a v0.2.1 or earlier SYSTEM for v0.2.2, set `PLUMOS_PPSSPP_BUILD` to the path of `PPSSPPSDL` built from the current sources. The full build applies the PPSSPP changes when it builds the emulator from source.

Set `PLUMOS_ENABLE_FLYCAST_MALISX2=1` for the full emulator build to include the experimental Flycast Vulkan profile. When repacking a SYSTEM, build its two binaries with `bash prototype/emulators/build-flycast-malisx2.sh PREPARED_BUBBLE_SOURCE NEW_OUTPUT_DIRECTORY` and set `PLUMOS_FLYCAST_MALISX2_BUILD` to that output directory. The prepared source comes from `prototype/emulators/prepare-bubble-source.sh`. Choose `RA: flycast_malisx2` in the Dreamcast game's core menu to use this route.

For the ParaLLEl N64 and ares N64 profiles, build with `prototype/emulators/build-parallel-n64-vulkan.sh` and `prototype/emulators/build-ares-n64.sh`. Pass the output directories to a SYSTEM repack as `PLUMOS_PARALLEL_N64_VULKAN_BUILD` and `PLUMOS_ARES_N64_BUILD`. Both Vulkan profiles use the same RetroArch Vulkan runtime as the other MaliSX2 cores.

The full emulator build includes `RA: MUPEN64-MALISX2`. For a SYSTEM repack, run `bash prototype/emulators/build-n64-malisx2.sh NEW_OUTPUT_DIRECTORY` and set `PLUMOS_N64_MALISX2_BUILD` to that output directory. If the base SYSTEM needs Vulkan RetroArch, pass `--retroarch-only` to the RetroArch build above and set `PLUMOS_RETROARCH_VULKAN_BUILD` to the resulting `retroarch-vulkan` executable.

The full emulator build includes `SA: MUPEN64PLUS-GLIDEN64`. When repacking a SYSTEM that lacks this profile, run `bash prototype/emulators/build-mupen64plus-gliden64.sh NEW_OUTPUT_DIRECTORY` and pass that directory in `PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD`. The profile uses the vendor OpenGL ES driver and HLE RSP. It accepts uncompressed `.z64`, `.n64`, and `.v64` ROMs. The common N64 default is `RA: parallel_n64`. [Launch and save locations](../user/supported-systems.md#n64)

The full emulator build includes `RA: SWANSTATION-MALISX2` alongside the default `RA: pcsx_rearmed`. When repacking a SYSTEM that lacks the core, run `bash prototype/emulators/build-swanstation-malisx2.sh NEW_OUTPUT_DIRECTORY` and pass that directory in `PLUMOS_SWANSTATION_MALISX2_BUILD`. It uses the shared RetroArch Vulkan runtime, native resolution, MMap fastmem, and synchronous ALSA with a 96 ms buffer by default. [Launch and save locations](../user/supported-systems.md#playstation)

Set `PLUMOS_ENABLE_ARMSX2=1` in the full emulator build to include the experimental `SA: ARMSX2-MALISX2` PS2 route. For a SYSTEM repack, run `bash prototype/emulators/build-armsx2.sh NEW_OUTPUT_DIRECTORY` and set `PLUMOS_ARMSX2_BUILD` to the output directory. Docker verifies the SHA-256 hashes of the pinned source and Android PGO profile, then builds the Linux ARM64 SDL executable and stages its matching resources and runtime library. The memory clock floor during play is 1056 MHz on devices that support it. Put PS2 games in `Roms/ps2/` and the BIOS dumped from your own console in `BIOS/ps2/`. Press FN or SELECT + START to open the emulator menu. [Save locations](../user/storage.md)

The full emulator build includes `SA: YABASANSHIRO-PIRRY`, the default Saturn launcher. When repacking a SYSTEM that does not already contain the updated Pirry build, run `bash prototype/emulators/build-yabasanshiro-pirry.sh NEW_OUTPUT_DIRECTORY` and set `PLUMOS_YABASANSHIRO_PIRRY_BUILD` to the output directory. The standalone GLES build raises the memory clock floor to 1056 MHz on supported devices while the emulator runs and restores the previous value on exit.

Run `prototype/verify-rk3566-update.sh IMG BUILD_RUNTIME_UPDATE_PY SIGNING_KEY` for a v0.2.0 test image. It drives the shipped System Update menu in Docker, verifies the signature with the embedded public key, and tests application, rollback before confirmation, and successful confirmation.

## Runtime update packages

New builds embed `prototype/update/rk3566-update-public.pem`. Before signing a release, derive the public key from the RK3566 signing key and confirm that it matches the embedded key. Keep the private key in protected storage outside Git and the build artifacts. [User update guide and v0.1.x migration](../user/updates.md)

The generated `build-runtime-update.py` packages the unpacked frontend runtime. Use `--base-dir` and `--base-version` for a version-specific delta and `--signing-key` with the key matching the public key included in the installed runtime. Starting with v0.2.0, the package uses the filename `plumos-rk3566-runtime-<version>.tar.gz`, device ID `rk3566`, and vendor runtime `rk3566-plumos-r1`. Check the current options with `build-runtime-update.py --help`. Test the signature, version checks, apply and rollback on a spare card before shipping an update. Runtime packages update frontend files; new boot assets or operating-system files require a new image or SYSTEM as appropriate. [Runtime update design](../rk3566-runtime.md)
