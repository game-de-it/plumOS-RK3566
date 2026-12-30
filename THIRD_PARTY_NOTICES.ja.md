# plumOS-RK3566の第三者ライセンス

[English](THIRD_PARTY_NOTICES.md)

plumOS-RK3566が独自に作成したソフトウェアと文書には[MITライセンス](LICENSE)を適用します。上流コードやそれを改変した部分には上流のライセンスと著作権表示を引き継ぎます。ファームウェア、バイナリ、フォント、画像などにも、それぞれの配布条件が適用されます。

エミュレータの一覧は、RG353Vで実機検証した `SYSTEM`（SHA-256 `4c3a44d5ba2e7cce6aa066ca93849d49479e393f20f30ccc617a899f64134bfd`）を基にしています。以下の `licenses/`、`components/`、`apps/`、`share/` は、そのSYSTEM内の `/usr/lib/plumos-353m/frontend` を基準としたパスです。

## ブートとハードウェア

| コンポーネント | ライセンスと根拠 |
| --- | --- |
| JELOS 20240206の起動スクリプトとinitramfs | JELOSのソフトウェアはGPLバージョン2、BusyBox 1.36.1はGPL-2.0-onlyです。JELOSの初期ブート処理を引き継いでいます。[ソースとビルド情報](docs/jelos-20240206-source.md) |
| Linux 4.19.172、DTB、Realtek Wi-Fiカーネルモジュール | カーネルはGPL-2.0-onlyです。一部のユーザー空間向けヘッダーにはLinux syscall例外があり、デバイスツリーのソースは各ファイルの表記に従います。Realtekの `8821cs.ko` と `8723ds.ko` はGPLを宣言しています。RTL8723DSのWi-Fiファームウェアは固定したドライバーのソースに内蔵されています。[カーネルソース](https://github.com/JustEnoughLinuxOS/rk356x-kernel/tree/c741d56477939654bb4056be240f93d1ad1ae91e) |
| RG-ARC用BSP DTB | RetroGFXのRockchip BSPツリーにあるDTSから生成します。GPLバージョン2の条件は上流の `COPYING` に記載されています。[DTS](https://github.com/RetroGFX/rk356x-kernel/blob/3e709e40909016fdf4394d56544ab86a3bd5603d/arch/arm64/boot/dts/rockchip/rk3566-rg-arc-linux.dts) · [ライセンス](https://github.com/RetroGFX/rk356x-kernel/blob/3e709e40909016fdf4394d56544ab86a3bd5603d/COPYING) |
| U-Boot | GPLバージョン2です。大半のファイルはそれ以降のバージョンも選択でき、一部には個別の例外があります。RGB30・RG353V向けの変更は同ソースへのパッチとして提供しています。[対象リビジョンのライセンス](https://github.com/JustEnoughLinuxOS/rk356x-uboot/blob/97c658238f7ccd436fbdede451bfd7488514a5c8/Licenses/README) 共通SD用SPLはU-Boot 2024.10とROCKNIX 20241120のパッチを使用します。[U-Boot 2024.10](https://github.com/u-boot/u-boot/tree/v2024.10/Licenses) · [ROCKNIX 20241120](https://github.com/ROCKNIX/distribution/tree/20241120/projects/Rockchip/devices/RK3566/packages/u-boot-Generic/patches) |
| Rockchip rkbinのDDR、SPL、BL31 | 採用したリビジョンの[Rockchip Binary Software License Agreement](docs/licenses/rockchip-rkbin.txt)に従います。Rockchipプラットフォームや同梱文書に関する条件があります。[ファイル名とリビジョン](docs/jelos-20240206-source.md) |
| Arm Maliユーザー空間ドライバー | プロプライエタリ。JELOSのレシピではBifrost G52 g13p0を `libmali.so.1.9.0` として収録しています。実際に配布するバイナリに適用される契約を確認します。[JELOS収録のMali契約文](docs/licenses/jelos-mali-eula.txt) |
| RGB20 Pro用Arm Maliカーネルモジュール | GPL。plumOS-RN 20241121のr51p0-00eac0を使用します。[RN側のソース取得とビルド設定](https://github.com/game-de-it/plumOS-RN/blob/20241121/packages/kernel/drivers/mali-bifrost/package.mk) |
| Realtek RTL8821CSのBluetoothファームウェアと設定 | JELOSのレシピでは `rtl8821c_fw` と `rtl8821c_config` をApache-2.0と表記しています。同梱の2ファイルはレシピの入力ファイルとSHA-256が一致しました。公開前に上流の著作権表示とライセンス全文を確認します。[JELOSのレシピ](https://github.com/JustEnoughLinuxOS/distribution/blob/f8cac7b92040d734506e238f5a44560a4f0e81b0/packages/kernel/linux-firmware/RTL8821CS-firmware/package.mk) |
| JELOSのブランド素材とplumOSの起動画像 | 残っているJELOSのブランド素材・画像はCC BY-NC-SA 4.0です。圧縮されたリソースも含め、公開イメージ内のファイルを確認します。plumOS-mini-PLUSから取り込む起動画像は、画像自体の出典を確認します。[JELOSのライセンス](https://github.com/JustEnoughLinuxOS/distribution/blob/f8cac7b92040d734506e238f5a44560a4f0e81b0/LICENSE.md) · [起動画像の生成手順](prototype/build-boot-splash.sh) |

## FE、エミュレータ、Apps

| コンポーネント | ライセンスと根拠 |
| --- | --- |
| plumOS-BubbleのFE、ランチャー、独自ツール | plumOS-Bubble独自コードはMITです。FEに同梱した `LICENSE` に従います。plumOS-Bubbleが取り込んだ第三者素材にも固有の条件があります。[plumOS-Bubbleの第三者ライセンス](https://github.com/game-de-it/plumOS-Bubble/blob/main/THIRD_PARTY_NOTICES.md) |
| RetroArchとアセット | RetroArchはGPL-3.0-or-laterです。アセットにはCC BY 4.0の素材が含まれ、個別のフォントや画像にはそれぞれの表記が適用されます。同梱の `licenses/RetroArch-COPYING`、`licenses/RetroArch-Assets-COPYING`、`licenses/RetroArch-Assets-README.md` を参照してください。 |
| RetroArchシェーダー | GBA Native LCDとMGB Native LCDはMIT、CRT-PiはGPL-2.0-or-laterです。各プリセットとライセンス、出典は `share/retroarch/shaders/` の同梱ディレクトリにあります。 同梱の[GLSL](https://github.com/libretro/glsl-shaders/tree/a35069864b4bf30f8c8e740d57206543fb7e745e)と[Slang](https://github.com/libretro/slang-shaders/tree/5abc83746610d90cced73d6fbe66538a2335fee1)は作品ごとにライセンスが異なります。各ソースのヘッダー、同梱のライセンス、素材の表示を参照してください。 |
| RetroArch・PicoArchのコア | [コア一覧](docs/licenses/libretro-cores.tsv)に136プロファイル分のライセンス表記、同梱文書パス、ソースとリビジョンを掲載しています。Snes9x系、FinalBurn系、Genesis Plus GXなどには非商用条件や独自条件があります。各ライセンス本文で対象範囲と条件を確認してください。 |
| PicoArch | 本体の独自コードはBSD-3-Clauseです。libpicofeにはGPL・LGPL・MAMEの選択肢があり、一部のフィルターはMITです。同梱の `licenses/picoarch-LICENSE` を参照してください。 |
| PCSX-ReARMed・Yaba Sanshiro単体版 | GNU GPLバージョン2の本文を同梱しています。バージョンの選択条件と依存コードはソースの各表記に従います。同梱の `licenses/pcsx-rearmed-standalone-COPYING` と `licenses/yabasanshiro-LICENSE` を参照してください。 |
| SwanStation MaliSX2 | GPL-3.0-or-laterを適用し、同梱の依存コードにはそれぞれの条件が適用されます。同梱の `licenses/SwanStation-MaliSX2-LICENSE` を参照してください。 [ソース](https://github.com/libretro/swanstation/tree/631f0fb31b809e0f889d7c551fe695788e39c1d3) |
| YabaSanshiro-Pirry単体版 | `emulator/standalone/yabasanshiro-pirry/COPYING.txt` にGNU GPLバージョン2の本文を同梱しています。依存コードの条件はソースの各表記に従います。 [ソース](https://github.com/pirrypirrypirry/yabasanshiro-pirry/tree/381d4ad9e7118c928231513413318fe18fae138b) · [ビルド手順](prototype/emulators/build-yabasanshiro-pirry.sh) |
| PPSSPP単体版 | GPL-2.0-or-laterです。PSPSDKなどに個別の著作権・ライセンス表示があり、`licenses/ppsspp-LICENSE.txt` に収録されています。[上流](https://github.com/hrydgard/ppsspp) |
| MaliSX2とVulkanローダー | PPSSPP、PlayStation、N64、Flycast、ARMSX2のVulkan経路で使用します。MaliSX2 0.6.1はMITで、同梱のMesaコードには個別の条件があります。DebianのVulkanローダーはApache-2.0などのファイル別条件に従います。`emulator/standalone/ppsspp/vulkan/licenses/` に各文書を収録します。[MaliSX2のソース](https://github.com/bmdhacks/malisx2/tree/v0.6.1) |
| Mupen64Plus＋GLideN64単体版 | GLideN64はGNU GPLバージョン2です。固定したソースのリビジョンとコア・各プラグインのライセンスは `emulator/standalone/mupen64plus-gliden64/licenses/` に収録します。 [ビルド手順](prototype/emulators/build-mupen64plus-gliden64.sh) |
| Mupen64Plus-NextとParaLLEl-RDP・ParaLLEl-RSP | N64のMaliSX2経路で使用します。上流のGPL-2.0と、同梱するRDP、RSP、GNU lightningのライセンス文書は `licenses/Mupen64Plus-Next-MaliSX2-LICENSE` に収録します。[使用したソース](https://github.com/libretro/mupen64plus-libretro-nx/tree/98c1b0d877542b01314b3b04272282ba223b65b3) |
| ParaLLEl N64 | GLESとVulkanで同じGPLのコアを使います。コアと各コンポーネントのライセンス文書は `licenses/ParaLLEl-N64-Vulkan-LICENSE` に収録します。[使用したソース](https://github.com/libretro/parallel-n64/tree/7baf0f5ceb592682c945d2212eb76faf8d6dd681) |
| ares N64 libretro | コアのISCライセンスと、ParaLLEl-RDP、SLJITのライセンス文書は `licenses/ares-N64-LICENSE` に収録します。[使用したソース](https://github.com/altiereslima/Ares-n64-Libretro/tree/920026ea1117bea52b0f6d616ebe28f9d79d7260) |
| ARMSX2単体版（追加のPS2経路） | ARM64 SDL版のGPLv3ライセンスとソース・ビルド手順の参照先を `emulator/standalone/armsx2/licenses/` に収録します。同梱素材のライセンス表示は `resources/` 以下にあります。[対応するソースとビルド手順](https://github.com/ARMSX2/ARMSX2/tree/c727c2d13c973a8144cf5abfb553b060d0c90d01) |
| OpenBOR単体版 | エンジンはBSD-3-Clauseです。ゲームパックには個別の条件があります。同梱の `licenses/openbor-LICENSE` を参照してください。 |
| DraStic | `steward-fu/nds` の統合コードはLGPL-2.1-onlyです。DraSticの実行ファイルはプロプライエタリで、統合コードのライセンス表記と上流のリリースREADMEだけでは公開再配布の権限を確認できていません。同梱の `licenses/steward-fu-nds-LGPL-2.1` と `licenses/drastic-upstream-NOTICE.txt` を参照してください。 |
| Pyxel、Python、pygame、NumPy、Pillow | PyxelはMIT、CPythonはPSFライセンスと旧版由来の条件、pygameはLGPL-2.1、NumPyはBSD-3-Clause、PillowはHPNDです。同梱ライブラリや素材の表記も含め、`apps/pyxel/site/` 以下の `*.dist-info` 内の文書とCPythonのライセンス文書を保持します。 |
| FreeJ2ME-PlusとJava | FreeJ2MEのコードはGPL-3.0です。ObjectWeb ASMなどには個別の条件があります。OpenJDKはGPL-2.0とClasspath例外を適用し、モジュール別文書を `share/libretro-system/freej2me-plus/freej2me_plus_runtime/linux-arm64/legal/` に収録しています。同梱の `licenses/freej2me_plus-LICENSE` も参照してください。 |
| PortMaster | 採用したGUIはMITです。補助ツール、フォント、ライブラリ、取得した各ポートには個別の条件があります。`apps/portmaster/upstream/PortMaster/licenses/` を参照してください。[採用したGUIのライセンス](https://github.com/PortsMaster/PortMaster-GUI/blob/2026.06.23-0015/LICENSE) |
| NextCommander | [採用したリビジョン](https://github.com/LoveRetro/NextCommander/tree/49c24bb67c12aea8078f48c833815f9ef2dcc5e2)のルートに独立したライセンス文書がなく、本体の条件を確認します。Source Code ProはSIL OFL 1.1です。その他の同梱フォントは個別に確認します。 |
| Music Playerと音声ルーティング | plumOS-A133P由来のプレイヤーとplumOSの音声ルーターはMITです。[FFmpeg](https://ffmpeg.org/) 5.1.9の共有ライブラリはLGPL-2.1以降です。M+フォント、補完文字（SIL OFL 1.1）、ALSA、libgme、libopenmptなどの配布条件は `share/doc/music-player/`、音声ルーターは `licenses/plumos-audio-router-MIT.txt` を参照してください。[ビルド構成](prototype/music/Dockerfile) |
| Muse | [Muse Gadget SDK](https://github.com/meta/muse-gadget-sdk/tree/decedeb4bfef030e7a7cfdef6bbefaf470697944) (Apache-2.0), [FFmpeg 5.1.9](prototype/muse/build-ffmpeg.sh) (LGPL-2.1-or-later), M+ (LICENSE_E), GNU Unifont (OFL-1.1). SDKとフォントのライセンスは `apps/muse/app/`、Python依存パッケージのライセンスは `apps/muse/lib/*.dist-info/`、FFmpegのライセンスは `share/doc/music-player/COPYING.LGPLv2.1` に収録。 |

## システムツールとライブラリ

| コンポーネント | ライセンスと根拠 |
| --- | --- |
| BusyBox、Bash、GNU coreutils | BusyBoxはGPL-2.0-only、BashとGNU coreutilsはGPL-3.0-or-laterです。Debianパッケージの文書と、ネットワークツールに同梱したBusyBoxの文書を保持します。 |
| Debianのutil-linux/fdisk、e2fsprogs、dosfstools、kmod | util-linux/fdiskとe2fsprogsにはGPL、LGPLなどのファイル別条件があります。dosfstoolsはGPL-3.0-or-later、kmodはGPLとLGPLです。各パッケージの著作権文書を参照してください。 |
| Dropbear、OpenSSH SFTP、OpenSSL、Samba | DropbearはMIT系の条件と依存コードの個別表記、OpenSSHはBSD・ISC系などの個別表記に従います。OpenSSL 3はApache-2.0、SambaはGPL-3.0-or-laterで、個別ライセンスのライブラリも含みます。 |
| wpa_supplicant、ALSAツール、Info-ZIP UnZip | wpa_supplicantとwpa_cliはBSD-3-Clause、ALSAツールはGPLとパッケージ内の個別条件、UnZipはInfo-ZIPライセンスです。 |
| 共有ライブラリ、CA証明書、タイムゾーンデータ | 各共有ライブラリ、Sambaモジュール、ALSAデータ、`ca-certificates`、`tzdata` は、採用したDebianパッケージの文書を参照してください。例としてglibc・ALSAの共有ライブラリはLGPL、SDL2はzlib、GCCランタイムは該当部分にランタイム例外が適用されます。 |
| RGB10 Max 3 用の表示ライブラリ | Rockchip の librga は Apache-2.0、SDL2 2.32.0 は zlib ライセンスです。librga のバイナリは参照用の JELOS 20240206 SYSTEM に由来し、ヘッダーは固定した JELOS のソースを使用しています。 [RGA ソース](https://github.com/JustEnoughLinuxOS/linux-rga/tree/df26244eb0c3991df319d4276ab80e8c0bf91f64) · [RGA ライセンス](docs/licenses/linux-rga-Apache-2.0.txt) · [SDL2 ライセンス](https://github.com/libsdl-org/SDL/blob/release-2.32.0/LICENSE.txt) |
| Standalone Linux adbd | 採用した `v36.0.1-linux.2` のソースは[Apache-2.0](docs/licenses/standalone-linux-adbd-Apache-2.0.txt)です。静的実行ファイルに組み込まれた依存関係にも個別の条件があるため、ビルドで使用した各ソースの表記を保持します。[対象ソースとビルド情報](https://github.com/happyme531/standalone-linux-adbd/tree/v36.0.1-linux.2) |

[Debianパッケージ一覧](docs/licenses/debian-runtime.tsv)には、検証済みSYSTEMとDockerランタイムで少なくとも1ファイルがバイト単位で一致した164パッケージを掲載しています。バイナリとソースのバージョン、およびDebianの著作権文書の表記を記録しています。CA証明書バンドルのような生成物と、別のレイヤーでビルドしたファイルは個別に出典を確認します。

リリースごとにDebian由来の実行ファイルと共有ライブラリをDockerのビルド環境で確認し、ソースパッケージ名とバージョンに対応付けます。該当する `/usr/share/doc/<package>/copyright` と、そこから参照されるライセンス本文を保持してください。[Dockerランタイムの構築手順](prototype/build-runtime-system.sh) · [Debianの著作権文書規定](https://www.debian.org/doc/debian-policy/ch-docs.html#copyright-information)

公開前に、最終SDイメージとSYSTEMの内容をこの一覧と照合します。フォント、画像、静的リンクされた依存関係も対象です。各ライセンスが求める文書、対応ソース、ビルドスクリプト、パッチを揃え、条件が未確認の素材やバイナリは公開物に含める前に許諾を確認します。[リリース時の確認項目](docs/developer/release.ja.md)
