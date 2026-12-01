# RG-ARC向け共通イメージの起動準備

ROCKNIXが採用するU-BootのRG-ARC識別値はSARADCのch1で183。SとDは同じ値を使い、ROCKNIX側はeMMCの有無を見て機種を区別する。今回のplumOSはTF1起動用に、両機種の識別値に共通のBSP DTBを割り当てる。KNULLIのRG-ARC-Sで採用されているRetroGFXのBSPソースを固定して使用した。DTB上のモデル名は `Anbernic RG ARC`。TF1は `mmc1`、TF2は `mmc2`、eMMCコントローラーは無効。RG-ARC-DのAndroidが入ったeMMCの扱いは、ROCKNIXの案内と実機の起動条件を参照する。 [ROCKNIX RG-ARCガイド](https://rocknix.org/devices/anbernic/rgarc/) · [ROCKNIXのU-Boot構成](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/devices/RK3566/packages/u-boot-Generic/package.mk) · [U-BootのADC・eMMC判定](https://github.com/u-boot/u-boot/blob/v2026.01/board/anbernic/rgxx3_rk3566/rgxx3-rk3566.c) · [KNULLIのBSP入力](https://github.com/knulli-cfw/knulli-linux/blob/knulli-main/package/kernels/kernel-rk3566-bsp/kernel-rk3566-bsp.mk)

SDのRockchip `resource` パーティションに識別用のDTBエントリを足し、`FDTDIR` が読む起動パーティションにも同じDTBを入れた。既存の8エントリの内容、IDB、VendorStorage、GPTを元のイメージと照合した。既存の4.19カーネルとU-Boot FITを使う。改訂版では、内蔵DSIが縦長のモードを返す場合に、ロゴとフロントエンドを右に90度回転する。回転方向はLinuxのRG-ARC用パネル定義に従った。 [LinuxのRG-ARCパネル定義](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3566-anbernic-rg-arc.dtsi)

## Dockerでのイメージ検査

改訂版の `plumOS-RK3566-RG-ARC.img.gz` のSHA-256は `459d30eefb3fe48532572b764dc904db42de419b2908ae6a043314a182cf3778`。初版は `3ce3e049b3924f7acb93024ced6090406efa7b44c88f06ddfc6f930284f9be25`。両方でDTBの選択名とSHA-1、起動パーティションのDTBとの一致、GPT、FAT・ext4、初回起動のp5作成と再起動後の継続、更新試行と復旧を検査した。RG-ARC-Dの実機起動は確認待ち。

## RG-ARC-S実機での表示確認

初版のSDでロゴ・初期セットアップ・フロントエンドが上下逆に表示された。ADBで `Anbernic RG ARC` のDTB、480×640のDSIモード、p5のマウントを確認し、`/flash/SYSTEM.md5` とFEのハッシュを初版と照合した。ADBで改訂版の `SYSTEM` を転送し、`boot-system` の試行起動に設定した。ロゴ用と初期セットアップ用の `boot-splash` を、改訂版から抽出した同じバイナリに差し替えた。

再起動要求の直後はADBが戻らず、次の起動で再接続した。ロゴとフロントエンドが正しい向きになったことを利用者が実機画面で確認した。ADBで改訂版の `SYSTEM` が起動済みかつ正常判定済みであることを確認し、次回以降の既定に設定した。p5を維持し、初期セットアップは再実行せず、同じ描画バイナリのSHA-256がロゴ用と初期セットアップ用の両方で一致することを確認した。

## RGB30のYabaSanshiro表示

従来の単体版で720×720の画面に4:3を指定すると、旧処理は幅960・開始位置X=-120を計算した。従来版と既定のPirryで、SDLが返す実際の描画バッファの寸法にアスペクト比を保って収めるよう変更した。720×720の4:3では720×540、上下各90ピクセル。両版をDockerでビルドし、描画領域の計算を正方形・縦長・横長、4種のアスペクト設定と回転の組み合わせ80条件で検査した。改訂版の `SYSTEM` に両版を組み込み、ビルド成果物と同梱バイナリのSHA-256が一致することを確認した。RGB30実機での確認待ち。
