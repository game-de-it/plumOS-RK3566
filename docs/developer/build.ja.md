# 共通SDイメージのビルド

[English](build.md) · [開発者ガイド](README.ja.md)

コマンドはリポジトリのルートから実行します。ホストにBash、Git、Python 3、`shasum`、`linux/arm64` コンテナを実行できるDockerと、ビルド領域・展開済みイメージ・圧縮イメージを保存する空き容量が必要です。イメージの生成と検証では、ループデバイスを使える特権コンテナへイメージファイルを渡します。

## 入力

| 変数 | 入力 |
| --- | --- |
| `BUBBLE_GIT` | plumOS-Bubbleのコミット `ec81d42c0c2c39e7a32973bfe4df9b3027512a5d` を含むローカルGitリポジトリ |
| `V90S_GIT` | V90Sツールチェーンのコミット `bc49dafe782173f35ab557035fa96ba81564038d` を含むローカルGitリポジトリ |
| `JELOS_IMG` | 検証済みJELOS 20240206再ビルド版の展開済みイメージ。生成スクリプトはrawのSHA-256 `281bf1c1faf7f4c9d044f59677075fbb9af99d2a8d01f873c23c13587668c73f` を照合。 |
| `JELOS_SYSTEM` | 対応する入力から取り出したハードウェアサポート用SYSTEM。組み立て時にSHA-256 `b0028dc48926ad49ab2d0156fec2c64f16f406e2f463ded4cc84eb8dcaac4a83` を照合。 |
| `STATIC_ADBD` | 実行可能なARM64静的リンク版の `adbd` |
| `JELOS_UBOOT` | コミット `97c658238f7ccd436fbdede451bfd7488514a5c8` を含むローカルのJELOS U-Boot Gitリポジトリ |
| `BL31` | 対応するRockchip rkbinから取り出した `rk3568_bl31_v1.42.elf` |
| `BOOT_SPLASH_DIR` | `boot-splash.xrgb`、`provision-start.xrgb`、`provision-error.xrgb` を収めたディレクトリ。準備済み素材かmacOS ARM64用の生成スクリプトを使用。 |
| `GKD_MINI_PLUS_BOOT` | mini PLUSの起動用ファイルを収めたディレクトリ。`mini-release-prefix.bin`, `mini-boot-live.tar`, `mini-runtime.tar`, `initrd-wifi-adb.gz` |
| `GKD_BOOT_PREFIX` | 検証済みのGKD Bubble用SDイメージの先頭16 MiB。1 MiBの位置にある純正FITを照合して使用します。 |
| `GKD_BOOT_BUNDLE` | 検証済みのGKD Bubbleのブートファイルを収めたtar。`Image`、`dtbs/`、`initramfs-rk3566-gkd-transport-v2.cpio.gz` が必要です。 |
| `RGB20PRO_BOOT_DIRECTORY` | RGB20 ProのRN起動ファイルを採取したディレクトリ。`KERNEL`、`rk3566-powkiddy-rgb20-pro.dtb`、`modules-6.11.4/` とその中の `SHA256SUMS`、対応する `mali_kbase.ko` が必要です。 |
| `RGB20PRO_RN_BOOT_PREFIX` | RGB20 Proで起動確認済みのRN SDイメージの先頭16 MiB。照合後、DDR初期化プログラムとRN U-Boot FITを取り出します。 |
| `UBOOT_2024_10_TARBALL` | U-Boot v2024.10の[Gitタグのソースアーカイブ](https://github.com/u-boot/u-boot/archive/refs/tags/v2024.10.tar.gz)。 |
| `ROCKNIX_UBOOT_PATCHES` | SPL生成スクリプトが照合する6本のパッチを収めたディレクトリ。[ROCKNIX 20241120のRK3566向けU-Bootパッチ](https://github.com/ROCKNIX/distribution/tree/20241120/projects/Rockchip/devices/RK3566/packages/u-boot-Generic/patches)を使用します。 |
| `RELEASE_VERSION` | リリース候補に付けるバージョン。 `PLUMOS_RUNTIME_VERSION` として渡します。 |

各入力は絶対パスで指定します。ソースの固定値と参照イメージの照合結果は別途記録しています。ロゴ生成スクリプトには、固定した素材を `refs/mini-PLUS` と `refs/Bubble` に、ホスト用Zigを `tools/` に置いた作業ディレクトリを渡します。出力は `compiled/boot-splash/` に生成されます。[JELOSの由来](../jelos-20240206-source.md) · [ADBの入力情報](../../prototype/README.md#ビルド入力) · [ロゴ生成スクリプト](../../prototype/build-boot-splash.sh)

RGB20 Pro用の `mali_kbase.ko` は、[plumOS-RN 20241121の配布版](https://github.com/game-de-it/plumOS-RN/releases/tag/20241121)から取得します。配布tarをSHA-256で照合し、`target/SYSTEM` を取り出します。このSquashFS内の `usr/lib/kernel-overlays/base/lib/modules/6.11.4/mali-bifrost/mali_kbase.ko` を採取済みモジュールと同じ `modules-6.11.4/` に置きます。イメージ生成時にモジュールのハッシュと対応カーネルの版を照合します。

## ビルド

上記の入力変数を設定し、新しい作業ディレクトリを使います。リリース候補では `PLUMOS_BUBBLE_CATALOG_FILTER` を設定せず、全カタログをビルドします。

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

SYSTEMの生成では `SYSTEM`、`rk3566-userland.squashfs`、`SHA256SUMS`、`build-runtime-update.py` が出力されます。共通IMGから直接起動する機種は、RN由来のDDR初期化プログラムとU-Boot 2024.10を基にしたSPLを共有します。SPLはRNのADC基板判定でRGB20 Proを識別し、4 MiBの位置に置いた起動確認済みRN FITを読み込みます。他の機種や判定失敗時は、6 MiBの位置のJELOS FITを選びます。このFITはイメージ生成の第5引数で渡します。JELOS FITのビルドでは、新しいSPLが従来と同じセクタからデータを読めるよう、ヘッダーの長さを調整します。

共通SDのGPTでは、p1（`uboot`）がLBA 12288〜24575を占めます。先頭の6 MiB位置にJELOS用FIT、8 MiB位置にGKD mini PLUS純正FITを格納します。p1全体を単一のFITで上書きすると両機種の共存ができなくなります。初回処理はこの配置を検査します。既存SDのSystem UpdateではGPTや起動領域を変更しません。

p3ではRNのbootflowが `/boot/extlinux/extlinux.conf` を使い、JELOS U-Bootは `/plumos-jelos/extlinux/extlinux.conf` を使います。GKD Bubbleは本体側ファームウェアから1 MiBの位置にある純正FITを読み込み、ルートの `boot.scr` で純正カーネル、DMCを有効にしたDTB、共通GPT向けinitramfsを選びます。RNカーネル内蔵のinitramfsもplumOS initへ引き継ぎます。各経路は共通SYSTEMとp5の初回セットアップを使います。生成物は `.img`、`.img.gz`、`.img.sha256` です。

E5 Plusの共通起動試験では、E5 Plusの表示補正を含むSYSTEMを使い、`build-rk3566-release-system.sh` と `build-bubble-sd.sh` の両方で `PLUMOS_E5PLUS_BOOT` に `KERNEL`、`rk3566-evb2-lp4x-v10-linux.dtb`、`8733bs.ko` の入ったディレクトリを指定します。上記のGKD・RN入力と再ビルドしたJELOS FITも必要です。[機種判定の制約と試験記録](../validation/2026-12-12-e5plus-common.md)を確認してください。

E5 Plusを含む場合、SYSTEMの再構成時にFile ManagerとGame Gear FEを再ビルドします。現行のパネル補正を含む `stage-bubble-apps.sh` の出力を `PLUMOS_APPS_BUILD` に指定すると、この2つを再利用できます。

Music Playerは共通の新規ビルドとSYSTEM再構成のどちらでも [prototype/music](../../prototype/music) からビルドします。単体ビルドはリポジトリ直下で `bash prototype/music/build.sh NEW_DIRECTORY "$BUBBLE_GIT"` を実行します。ビルド時に画面の回転・拡大処理、専用ライブラリの解決、チェックサムを検査します。旧版とは依存関係が異なるため、ランチャー、実行ファイル、ライブラリ、ライセンス、マニフェストを一緒に組み込みます。利用者の設定は `state/apps/music-player/music-v2` に保存します。

## Muse

新規ビルドとSYSTEM再構成のどちらも [Muse](../../prototype/muse) を標準で組み込みます。`prepare.sh` は `SDK_REVISION` で固定したSDKを取得します。既存の同一リビジョンを使う場合は `MUSE_SDK_CHECKOUT` にチェックアウトの絶対パスを指定します。アカウントや個人用トークンは不要です。`stage.py` でAppsに登録し、`verify.sh` でSYSTEM内のPython、ライブラリ、言語ファイルとチェックサムを検査します。PC用のMuse Setupは別配布です。

## 検証と配布ファイル

```sh
./prototype/verify-bubble-sd.sh "$work/plumOS-RK3566.img"
(cd "$work/system" && shasum -a 256 -c SHA256SUMS)
(cd "$work" && shasum -a 256 -c plumOS-RK3566.img.sha256)
```

SYSTEM生成時はフロントエンドのカタログ、各ランチャー、Appsの依存ファイル、コンポーネントのチェックサムを照合します。rawイメージの検証では、パーティション構成、初回セットアップ、既存ユーザーデータの保持と試験SYSTEMからの復旧をコンテナで確認します。実機試験の記録には使ったイメージのハッシュを残します。[リリース時の確認](release.ja.md)

rawイメージとして配布するときは、検証済みの `.img.gz` と対応するチェックサムを用意します。調査用にソースのコミット、ツールと入力のバージョン、圧縮前後のハッシュを保存します。

## 検証済みSYSTEMからの試験イメージ

RGB10 Max 3のWi-Fi試験版などを基にする場合は、`prototype/build-rk3566-release-system.sh BASE_SYSTEM "$BUBBLE_GIT" "$RELEASE_VERSION" NEW_OUTPUT_DIRECTORY` でFEを再ビルドし、検証済みのドライバーとエミュレータを含むSYSTEMを再梱包します。診断名を変更したRetroArchを組み込む場合は、ビルド済みバイナリを第5引数に渡します。共通SDイメージの生成には、上記と同じJELOS入力、起動素材、JELOS FIT、共通SPLを渡します。

SYSTEMの再梱包時はPPSSPP 2.0をDockerでビルドし、同梱のPPSSPP 1.20.4も維持します。検証済みの2.0を再利用する場合は、`prototype/emulators/build-ppsspp-2.0.sh` が生成した `runtime/` ディレクトリを `PLUMOS_PPSSPP20_BUILD` に指定します。

v0.2.1以前のSYSTEMを基にv0.2.2を作る場合は、現行ソースでビルドした `PPSSPPSDL` のパスを `PLUMOS_PPSSPP_BUILD` に指定します。フルビルドではPPSSPPの修正もソースから適用されます。

全エミュレータのビルドで `PLUMOS_ENABLE_FLYCAST_MALISX2=1` を指定すると、FlycastのVulkan経路を比較用に収録できます。SYSTEMを再梱包するときは、`prototype/emulators/prepare-bubble-source.sh` で準備したソースを使い、`bash prototype/emulators/build-flycast-malisx2.sh PREPARED_BUBBLE_SOURCE NEW_OUTPUT_DIRECTORY` で2つのバイナリを生成します。その出力先を `PLUMOS_FLYCAST_MALISX2_BUILD` に指定してください。実機ではDreamcastのゲームのコア選択から `RA: flycast_malisx2` を選びます。

全エミュレータのビルドには `RA: MUPEN64-MALISX2` が含まれます。SYSTEMを再梱包する場合は `bash prototype/emulators/build-n64-malisx2.sh NEW_OUTPUT_DIRECTORY` の出力先を `PLUMOS_N64_MALISX2_BUILD` に指定します。元のSYSTEMにVulkan版RetroArchがない場合は、上のRetroArchビルドに `--retroarch-only` を渡し、生成した `retroarch-vulkan` のパスを `PLUMOS_RETROARCH_VULKAN_BUILD` に指定してください。

通常のエミュレータビルドには `SA: MUPEN64PLUS-GLIDEN64` が含まれます。この経路を含まないSYSTEMを再梱包する場合は、`bash prototype/emulators/build-mupen64plus-gliden64.sh NEW_OUTPUT_DIRECTORY` の出力先を `PLUMOS_MUPEN64PLUS_GLIDEN64_BUILD` に指定します。ベンダーのOpenGL ESドライバーとHLE RSPを使用し、展開済みの `.z64`、`.n64`、`.v64` に対応します。共通イメージのN64の既定は `RA: parallel_n64` です。 [起動方法とセーブの保存先](../user/supported-systems.ja.md#n64)

通常のエミュレータビルドには、PlayStationの既定 `RA: pcsx_rearmed` に加えて `RA: SWANSTATION-MALISX2` が含まれます。このコアを含まないSYSTEMを再梱包する場合は、`bash prototype/emulators/build-swanstation-malisx2.sh NEW_OUTPUT_DIRECTORY` の出力先を `PLUMOS_SWANSTATION_MALISX2_BUILD` に指定します。共通のRetroArch Vulkanランタイムを使い、既定は内部解像度1倍、MMap fastmem、同期ALSAの96 msバッファです。 [起動方法とセーブの保存先](../user/supported-systems.ja.md#playstation)

`PLUMOS_ENABLE_ARMSX2=1` を指定すると、PS2向けの試験経路 `SA: ARMSX2-MALISX2` を収録します。SYSTEMの再梱包では `bash prototype/emulators/build-armsx2.sh NEW_OUTPUT_DIRECTORY` を実行し、`PLUMOS_ARMSX2_BUILD` に出力先を指定します。Dockerは固定したソースとAndroid版のPGOプロファイルのSHA-256を照合し、Linux ARM64 SDL版をビルドします。実行ファイル、同じリビジョンのリソース、実行時依存ライブラリを収録します。起動中のメモリ下限は、機種が対応していれば1056 MHzです。PS2のゲームは `Roms/ps2/`、実機から吸い出したBIOSは `BIOS/ps2/` に配置します。メニューはFNまたはSELECT＋STARTで開きます。[保存先](../user/storage.ja.md#セーブとバックアップ)

エミュレータ一式のビルドにはセガサターンの既定ランチャー `SA: YABASANSHIRO-PIRRY` が含まれます。`build-rk3566-release-system.sh` は再梱包時にもPirryを現行パッチでビルドします。事前に `bash prototype/emulators/build-yabasanshiro-pirry.sh NEW_OUTPUT_DIRECTORY` を実行した場合は、同じリビジョンとパッチで作成した出力先を `PLUMOS_YABASANSHIRO_PIRRY_BUILD` に指定して再利用できます。対応機種ではゲームの実行中のみメモリ下限を1056 MHzに設定し、終了時に復元します。

v0.2.0試験イメージは `prototype/verify-rk3566-update.sh IMG BUILD_RUNTIME_UPDATE_PY SIGNING_KEY` で確認できます。Docker内でイメージの標準System Updateメニューを操作し、内蔵公開鍵で署名を照合します。次回起動相当の適用、未確定時の復旧、正常確定も同じ更新プログラムで試験します。

ParaLLEl N64とares N64をSYSTEMへ追加する場合は、`prototype/emulators/build-parallel-n64-vulkan.sh` と `prototype/emulators/build-ares-n64.sh` でビルドします。SYSTEM再構成時は、それぞれの出力ディレクトリを `PLUMOS_PARALLEL_N64_VULKAN_BUILD` と `PLUMOS_ARES_N64_BUILD` に指定します。両コアのVulkan経路は、ほかのMaliSX2コアとRetroArch Vulkanを共有します。

## ランタイム更新パッケージ

新規ビルドには `prototype/update/rk3566-update-public.pem` を収録します。配布用パッケージはこの公開鍵に対応するRK3566の秘密鍵を使い、署名前に秘密鍵から取り出した公開鍵が収録済みの公開鍵と一致することを確認します。秘密鍵はビルド成果物やGitに含めず、保護された場所に保管します。[ユーザー向け更新手順とv0.1.xからの移行](../user/updates.ja.md)

生成された `build-runtime-update.py` は、展開したフロントエンドランタイムをパッケージ化します。特定の版を起点にする差分では `--base-dir` と `--base-version`、署名にはインストール済みランタイムの公開鍵に対応する `--signing-key` を指定します。v0.2.0以降のパッケージは `plumos-rk3566-runtime-<version>.tar.gz` 形式で、機種IDは `rk3566`、ベンダーランタイムIDは `rk3566-plumos-r1` です。引数の詳細は `build-runtime-update.py --help` で確認できます。配布前に予備カードで、署名とバージョンの照合、適用、ロールバックを試験します。ランタイムパッケージが更新するのはフロントエンド側のファイルです。ブートファイルやOS本体の変更には、必要に応じてイメージまたはSYSTEMを使用します。[ランタイム更新の仕組み](../rk3566-runtime.md)
