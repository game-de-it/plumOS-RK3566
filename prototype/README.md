# plumOS-RK3566 RG353M試作

共通イメージを組み立てる場合は、現行のビルドガイドを参照してください。[日本語](../docs/developer/build.ja.md) · [English](../docs/developer/build.md)

RG353Mの内蔵液晶とゲームパッドで、GKD mini PLUS由来のplumOSフロントエンドを確認するためのイメージです。mini PLUSのコミット `baa7143a0bddb1aef5ebc8ee0c8c3358a6aa8d35` を使用しています。ゲーム・エミュレーター・機種固有メニューの移植はこの試作の検証対象外です。

## ADBでの実機更新

既に起動できる試作SDを開発用に使います。アプリや設定はUSB ADBで転送し、サービス再起動で反映できる変更はその場で確認します。起動時に読まれる変更はADBで配置し、同じカードを差したまま再起動して確認します。イメージの書き直しは、新規カードを作る場合や、現在のSDへADBで安全に適用できない変更がある場合に行います。

既存の試作SDにグラフィック起動ロゴとフロントエンドの修正を反映する例です。`build-boot-splash.sh` で起動画面を準備し、`build-frontend.sh` で生成した修正版バイナリを指定します。

```sh
./prototype/deploy-boot-overlay.sh /path/to/compiled/plumos-controller-ui
./output/adb shell 'systemctl --no-block reboot'
./output/adb wait-for-device
./output/adb shell 'cat /etc/issue; cat /tmp/plumos-fe-ready'
```

デプロイは転送内容をSHA-256で確認し、JELOSの `post-sysroot.sh` に、ロゴとフロントエンドの `bin` ディレクトリを読み込む設定を置きます。起動時の照合に失敗した場合は内蔵の `SYSTEM` のファイルで起動します。独自の `post-sysroot.sh` を先に置いている場合は、その内容を調べてから組み合わせます。

## 新規SDカードと実機確認

1. `output/plumOS-RK3566-rg353m-12GiB.img` を12 GiB以上の予備のmicroSDに書き込み、RG353MのTF1へ挿します。`p4` は8 GiBのext4管理領域、`p5` は利用者用FAT32です。初回は利用者領域を確認してマウントし、完了画面を表示します。評価時はTF2を空にします。
2. フロントエンドが表示されたら、十字キーでカーソルを移動し、STARTでメニューを開き、Aで項目を開いてBで戻れるか確認します。表示の向きも確認します。
3. Macをロック解除して、データ通信対応のUSBケーブルでRG353MのOTG端子と接続します。macOSにアクセサリの接続許可が表示されたら許可します。

Macでの確認とアプリの転送例です。コマンドはプロジェクトのディレクトリから実行します。

```sh
(cd output && shasum -a 256 -c plumOS-RK3566-rg353m-12GiB.img.sha256)
./output/adb devices -l
./output/adb shell 'cat /tmp/plumos-fe-ready; cat /proc/cmdline'
./output/adb shell 'cat /run/plumos-353m/init.log; grep " /storage/user " /proc/mounts'
./output/adb shell 'tail -n 25 /run/plumos-353m/frontend-actions.log'
./output/adb shell 'mkdir -p /storage/plumos-353m/apps'
./output/adb push ./my-app /storage/plumos-353m/apps/
./output/adb shell 'ls -l /storage/plumos-353m/apps/my-app'
```

ADBはUSB専用で、試作機のrootシェルを認証なしで公開します。手元で管理する開発機用です。アプリと試作フロントエンドの設定は `/storage/plumos-353m` に置かれます。ROM・BIOS・画像は `/storage/user` の `Roms`、`BIOS`、`Images` に置きます。

## 書き込み前の実機検証

元のJELOSを起動したRG353Mで、一時サービスからフロントエンドを動かして確認しました。最初の描画完了マーカーが作成され、プロセスが内蔵液晶用のDRMと`retrogame_joypad`のevdevを開きました。USB ADBはMacからrootシェルを実行でき、テストファイルをpush・pullしてバイト一致を確認しました。その後、試作SDでの起動、表示、実ボタンによる画面遷移を[実機検証記録](../docs/validation/2026-11-22-rg353m-prototype.md)にまとめました。

## Git履歴から反映した対策

| 繰り返し出た症状 | 参照コミットと今回の対策 |
| --- | --- |
| ロゴ停止、デバイスが複数同時に消失 | RK2020 `b42f34f`・`aa28666`、Pixel2 `1f27134`。JELOSのGPT、ブート領域、カーネル、DTB、extlinux、storageを照合し、更新したSquashFSをFATから再抽出して照合する。 |
| 初回ストレージ処理やネットワーク待ちで画面が出ない | MF `8934ba5`・`2d2cce8`・`ad0af44`、mini PLUS `ee3a984`、plumOS-Bubble `bac590e`、V90S `0391a28`。JELOSの既存マウント経路を使い、フロントエンドはWi-FiやTF2に依存させず、デバイス待ちとライブラリ走査に上限を設ける。 |
| 黒画面、描画の取り合い、表示と入力のずれ | plumOS-Bubble `f682c81`、RK2020 `0f499d6`、Pixel2 `c55da25`。JELOSの既存サービスから1プロセスだけ起動し、画面は内蔵DSIを優先するmini PLUSのDRM描画、入力は実機のudevパスを使う。 |
| USBは見えるがADBが応答しない | Pixel2 `ecf4d16`・`758dfbd`、MFのADB管理スクリプト。FunctionFSの準備を待ってRG353MのDWC3にbindし、USB切断でbindが解除された場合は再取得する。 |
| アーカイブやビルドが成功しても起動ファイルが古い | mini PLUS `427c28a`、MMF `b4673b7`、XU20V32 `c3a3547`。実際のsystemd起動パスとADBの有効化リンクを完成イメージのSquashFSで確認する。 |

参照した履歴は **plumOS-Bubble、mini PLUS、MF、pixel2_v2、RK2020、V90S V2、XU20V32、A30、MMF**。各機種のコミットを調べる際は、mini PLUSの `plumOS_gitlog_problem_solution_guide.ja.md` も併用しました。

## ビルド入力

- JELOS 20240206 RK3566のrawイメージ。元の `SYSTEM` のMD5は `44d5c32ff0154fa8375ed45eff14a9c5`。
- macOS ARM64用 Zig 0.15.2、SquashFS Tools 4.7.5（LZO有効、macOSでは `st_atim=st_atimespec`）、mtools 4.0.49。
- Debian bookworm ARM64の `libpng-dev`、`libfreetype-dev`、`libdrm-dev`、`zlib1g-dev` のヘッダ。リンク対象はJELOS由来の共有ライブラリ。
- Standalone Linux adbd `v36.0.1-linux.2` のARM64静的ビルド。使用した配布tarballのSHA-256は `ba3935056777932addc3de1cdbd25194f0942f796575b5ea5668a9ef32c95117`。[ソースとビルド情報](https://github.com/happyme531/standalone-linux-adbd/tree/v36.0.1-linux.2)

ビルドスクリプトは作業ディレクトリの `tools/`、`refs/mini-PLUS/`、`debian/sysroot/` に上記の入力があることを前提にします。`build-frontend-docker.sh` と `build-boot-splash.sh` でフロントエンドと起動画面を準備します。新規カード用には、既知のJELOSイメージの複製を同じplumOS-BubbleのARM64 Docker環境でパーティション分けします。

```sh
./prototype/build-image.sh /path/to/JELOS.img /path/to/build-work "$PWD/output/plumOS-RK3566-rg353m-12GiB.img" 12
```

末尾の数値はイメージの大きさ（GiB、既定12）です。大きいカードの容量を利用者領域へ割り当てる場合は、カードの実容量以下の値をビルド時に選びます。初回起動ではパーティションを書き換えません。

## plumOS-Bubble由来のPID 1を試す

小容量の初回セットアップ付きseedの導入、起動時間、ADB復旧手順は[RG353MのplumOS init移行](../docs/validation/2026-11-22-rg353m-native-init.md)を参照してください。以下は固定レイアウト版の手順です。

RetroArch・PicoArch・Standaloneを組み込むDocker手順と実機結果は[RG353Mのエミュレータと音声ルーティング](../docs/validation/2026-11-22-rg353m-emulators.md)にあります。

新しいSDイメージでは、JELOSのinitramfsの引き渡し先をplumOS initに接続しています。ビルドで記録した `PARTUUID` と同一SD上の `p5` を照合し、FAT32を `/storage/user` にマウントします。

旧systemd試作のSDで `PLUMOS_TRY_PID1=1` を付けて `deploy-boot-overlay.sh` を実行すると、次の1回だけJELOSが呼び出すinitの箇所にplumOSの `init` をバインドします。起動時に試行フラグを消費するため、その次の再起動は元の起動経路へ戻ります。

FEの再試行と電源要求の処理は、plumOS-Bubble `ec81d42c0c2c39e7a32973bfe4df9b3027512a5d` のSystem側 `/init` を参照しています。USB ADBを並列に起動し、入力デバイスはsysfsからも検出できます。既存のライブラリキャッシュがある場合はFE表示前の全走査を省きます。[plumOS-BubbleのSystem側init](https://github.com/game-de-it/plumOS-Bubble/blob/ec81d42c0c2c39e7a32973bfe4df9b3027512a5d/rootfs/bubble-frontend/init)

Docker環境では `./prototype/build-frontend-docker.sh BUILD_WORK JELOS_SYSTEM` を使います。固定したplumOS-Bubbleコミットの `docker/bubble-tools/Dockerfile` からARM64ビルド環境を作り、JELOSの共有ライブラリにリンクしてFEをビルドします。出力は既存と同じ `BUILD_WORK/compiled` に生成されます。

## 複数機種向けのSDイメージ

既定のSDイメージには7機種分のJELOS DTB、RGB30r2用のDTB、RG-ARCシリーズ用のBSP DTBを収録します。U-BootはRGB30が選ばれたときにI²CでCPUレギュレーターを識別し、TCS452x（`0x1c`）では既存のDTB、FAN53555（`0x40`）ではr2用のDTBを読み込みます。RG-ARCはROCKNIXと同じADCチャンネルと値（ch1・183）を使い、既存のRockchip機種判定で選びます。RG-ARCのDTBでは内蔵eMMCを無効にし、TF1を起動用、TF2を利用者カードとして扱います。

リポジトリのルートで、実機起動確認済みのJELOS再ビルド版、完成済みの `SYSTEM`、起動画像3種を収めたディレクトリを指定します。`RK3568_BL31_ELF` はrkbin内の `bin/rk35/rk3568_bl31_v1.42.elf` です。[JELOSソースと対応するリビジョン](../docs/jelos-20240206-source.md) · [SDイメージの検証記録](../docs/validation/2026-11-25-rgb30-unified-image.md)

```sh
./prototype/build-rk3566-uboot.sh JELOS_UBOOT_CHECKOUT RK3568_BL31_ELF u-boot.itb
./prototype/build-bubble-sd.sh JELOS_IMG BUILT_SYSTEM BOOT_SPLASH_DIR plumOS-RK3566.img u-boot.itb
./prototype/verify-bubble-sd.sh plumOS-RK3566.img
```

基板の切り分けには `PLUMOS_RGB30_CPU_REGULATOR=tcs452x` または `fan53555` で固定できます。この場合は5番目の引数を省略し、元のU-Bootを使います。FAN53555固定時には元のRGB30 DTBが `plumos-board/rk3566-rgb30-tcs452x.dtb` に保存されます。
