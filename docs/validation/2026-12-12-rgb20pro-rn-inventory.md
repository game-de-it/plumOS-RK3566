# Powkiddy RGB20 ProのplumOS-RN実機調査

2026年12月12日（JST）。plumOS-RN 20241121を起動したRGB20 Proから、SSHで読み取り専用の調査を行った。機種名は `Powkiddy RGB20 Pro`、互換名は `powkiddy,rgb20-pro` と `rockchip,rk3566`。実行中のカーネルはAArch64 Linux 6.11.4、PID 1はsystemd、デバイスツリーが報告するU-Bootは2024.10。

| 項目 | 実機で確認した内容 |
|---|---|
| ブート | GPTのTF1。0x8000にRockchipの初期ローダー、0x800000にU-Boot FIT。RNのp1は `/flash`、p2は `/storage`。extlinuxは `/KERNEL` と `FDTDIR /` を指定し、ブート領域に `rk3566-powkiddy-rgb20-pro.dtb` がある。 |
| 液晶 | 内蔵DSIの有効モードは1024×768、60 Hz。パネルは `powkiddy,rgb20-pro-panel` で、現在のドライバーは `panel-powkiddy`。バックライトは0〜255。HDMIは未接続。 |
| 入力 | `rocknix-singleadc-joypad` が `retrogame_joypad` として動作。 `ABS_X/Y/RX/RY` の4軸は各−1800〜1800、デッドゾーンの報告値は32。DTBは `BTN_MODE` を定義している。実機には物理FNキーがない。音量ボタンは別のGPIO入力。 |
| 音声 | ALSAのHDMIはカード0、内蔵RK817 Codecはカード1（`rk817ext`）。 `Playback Mux` に `HP` と `SPK` がある。番号は現在の起動順。 |
| Wi-Fi | RTL8723DSがSDIO ID `024C:D723` で接続され、 `rtl8723ds` ドライバーで動作。現行RK3566のRGB10 Max 3と同じID。 |
| SD | TF1は `fe2b0000.mmc`（mmc1）。 `fe2c0000.mmc`（mmc2）も有効で、今回の起動ではカードは列挙されていない。SD2のマウントと読み書きは未確認。 |
| USB | `fcc00000.usb` のDWC3 UDCが存在し、DTBはPeripheral指定。調査時のUDCは未接続、SSHはWi-Fi経由。USB ADBの実機動作は未確認。 |
| 電源・性能 | RNではCPU 4コアがオンラインで、最大OPPは1,800 MHz。GPUの最大OPPは800 MHz。 `mem` の選択は `deep`。スリープ復帰は未試験。 |

RNのKERNEL、ブート領域の先頭16 MiB、extlinux設定、配布DTB、稼働中のFDT、カーネル設定をローカルに保存し、ハッシュを記録した。物理ボタンの押下試験、スピーカー・ヘッドホンの聴感、HDMI、SD2、USB ADBは移植後に確認する。

既存共通IMGのJELOS側はLinux 4.19.172を使う。RGB20 Proの液晶とADC切替式のスティックにはRN固有のドライバーとDTBの組が必要であり、採取した6.11.4用DTBを4.19.172へそのまま入れる構成は前提にしない。起動済みのRNの組でRK3566ユーザーランドを検証する場合も、RNのp1/p2と共通IMGのp3/p4/p5の引き継ぎ、ボード判定、カーネルに合うモジュールの組み込みが必要になる。

[plumOS-RN](https://github.com/game-de-it/plumOS-RN) · [ROCKNIXのRGB20 Pro資料](https://rocknix.org/devices/powkiddy/rgb20-pro/)

## RK3566ユーザーランドの試験SD

`build-rgb20pro-trial-sd.sh` でRGB20 Pro専用の試験イメージをDockerから生成した。RNのRockchipローダーとFIT、Linux 6.11.4、RGB20 ProのDTBをバイト単位で維持した。RNと同じTF1のp1からextlinuxで起動し、追加のinitramfsでRK3566のSYSTEMをマウントして共通のplumOS initへ引き継ぐ。p2はRNと同じ位置に作成した固定サイズのSTORAGE、p3はROM等を置く固定サイズのPLUMOS。共通IMGとの起動統合は実機確認後の作業。

RNの同じカーネルから採取した左右スティック用ドライバー、USB FunctionFS、RTL8723DSとその依存モジュールを収録した。RK3566のフロントエンドは稼働中のパネル解像度と `retrogame_joypad` の入力を使う。

DockerでGPT、各ファイルシステム、RNのローダー・カーネル・DTBの一致、initramfs、モジュールの一致、SYSTEMから取り出したフロントエンドの実行を確認した。RGB20 Pro実機での起動・液晶・左右スティックの操作は書き込み後に確認する。

| ファイル | SHA-256 |
|---|---|
| `plumOS-RK3566-RGB20PRO-test.img` | `8a346997a2a8cd231676bb19247cdab844ade3e2e9058cf80afab90c37e0a554` |
| `plumOS-RK3566-RGB20PRO-test.img.gz` | `7f9ce1e594ef8e9f8627b0ace612d87b470e6201ed1d4abdb0af0025689fd854` |

## 起動ループ後の引き継ぎ修正

最初の試験IMGをRGB20 Proで起動したところ、利用者から起動ループの報告があった。Macで試験SDを確認し、起動パーティションのカーネルとDTBは動作済みのRNと一致した。起動中のログを取得できておらず、ループを起こした箇所は未確定。

RNカーネルから内蔵initramfsを取り出して、元の `/init` が `/flash/SYSTEM` と `/storage` をマウントし、カーネルと同じ版のモジュールディレクトリを確認した後、 `/usr/lib/systemd/systemd` に制御を渡すことを確認した。修正版は元のextlinux設定へ戻し、この引き継ぎ先をRGB20 Pro用の起動スクリプトへのリンクとした。起動スクリプトは6.11.4用ドライバーを読み込み、共通のplumOS initを起動する。Dockerでモジュールディレクトリ、リンクの解決先、左右スティック用モジュールの一致を確認した。

既存の試験SDでは、元のファイルのバックアップを作ってから `SYSTEM`、`SYSTEM.md5`、`extlinux/extlinux.conf` を差し替えた。読み戻したSYSTEMのSHA-256は `72313012ce618ad8ca8ae74e3cb3ddda98f42bfaeafd79df19a164f1b9dff186`。差し替え後もカーネルとDTBはRNと一致した。

## 引き継ぎ修正版の実機確認

差し替えた試験SDから起動し、plumOSの `init` とFEが動作した。TF1のp2は `/storage`、p3は `/storage/user` にマウントされた。Wi-Fiで接続し、USBガジェットの再バインドとホスト側ADBの再起動後にUSB ADBからシェルを開けた。

内蔵DSIは1024×768で、FEの実際の走査バッファを取得し、横向きで上下が正しいことを確認した。RGB20 Proの内蔵液晶ではFEを640×480のレイアウトで描き、1024×768へ1.6倍に拡大するよう変更した。Dockerで再ビルドしたFEをADBで既存の試験SDに適用し、起動したバイナリのハッシュと適用後の画面を確認した。共通のDockerビルドでも同じパッチを適用する。

| スティック | 入力軸 | 実測値 |
|---|---|---|
| 左 | `ABS_X`、`ABS_Y` | 両軸とも−1800〜1800 |
| 右 | `ABS_RX` | −1800〜1800 |
| 右 | `ABS_RY` | −1800〜1568 |

利用者が左右のスティックを操作し、ADB経由で `retrogame_joypad` の4軸すべてが中心から正負両方向に反応することを確認した。FNの代替は既存の共通入力と同じく、RetroArchがSELECT＋B、対応するPicoArchと単体エミュレータがSELECT＋STARTとした。後者のビルドをRGB20 Proで実行して内蔵の入力デバイスを開けることまで確認した。ゲーム内でのメニュー表示は未試験。

## 共通SDイメージへの統合

実機でADCチャンネル1が245を返し、ROCKNIX 20241120のRGB20 Pro判定値と一致した。共通U-Bootでは225〜265の範囲でRGB20 Proの起動経路を選ぶ。既存のRockchip resource内のADC値と許容差±30を照合し、既存の機種判定と重ならないことを確認した。[ROCKNIX 20241120のRGB20 Pro判定](https://raw.githubusercontent.com/ROCKNIX/distribution/20241120/projects/Rockchip/devices/RK3566/packages/u-boot-Generic/patches/004-rgb20pro.patch)

共通SDのローダーから、p3の専用extlinux設定を使い、動作済みのRNのImageとDTBを読み込む。RNカーネル内蔵のinitramfsに共通p3とp4のUUIDを渡す。共通SYSTEMのplumOS initは、RGB20 Proかつ6.11.4の場合にだけ対応ドライバーを読み込み、以後は共通のp5初回セットアップとFE起動へ進む。この構成での電源投入からの実機確認は、専用SDでの確認とは別に行う。

Dockerで、RNのImage・DTB・モジュール、共通GPT、p5の初回作成と再起動後の続行、既存データの保持、SYSTEMの更新と復旧を確認した。直前の共通IMGと比較し、先頭ローダー、GKDのFIT、Rockchip resource、JELOSとGKDのカーネル・DTB・起動設定が一致した。GKDのinitramfsも展開後のファイル内容が一致した。RGB20 Pro用FEの拡大、FN代替を含むヘルパー、RetroArchの共通描画設定を生成後のSYSTEMから読み戻した。共通IMGを使用したRGB20 Proと既存機種の実機起動試験は未実施。

| ファイル | SHA-256 |
|---|---|
| `plumOS-RK3566-RGB20PRO-common-test.img` | `553768ce3ed5455a3c1cf7be85c0b1a4a4fbdf009d673748721e231a52d8f305` |
| `plumOS-RK3566-RGB20PRO-common-test.img.gz` | `fee4c804afd73e4b6b880edff5c5e8b07f612471dc7e2e119541b157355a8650` |

この共通IMGを予備SDに書き込んでRGB20 Proの電源を入れると、内蔵液晶が黒いままだと利用者から報告があった。ホストのUSB一覧に本体が現れず、ホスト側のADBを再起動しても端末は列挙されなかった。専用試験SDで使用したWi-FiアドレスもICMP、SSH、ADB用TCPポートへの応答がなかった。起動ログは取得できておらず、起動が止まった段階は未特定。

### 黒画面後のSD読み戻し

電源を切った後の試験SDをMacで読み取り専用で調べた。p1のU-Boot FITとp2のRockchip resourceは、生成した共通IMGとバイト単位で一致した。p3のFAT32は読み取り専用の検査に合格し、RGB20 Pro用のextlinux設定、RNカーネルとDTB、共通SYSTEMを含む27ファイルのSHA-256がすべて一致した。p3の読み戻しイメージのバイト差分はFAT32の未割り当てクラスタに限られた。パーティション外にあるSD先頭のDDR初期化コードとSPLは、macOSの生デバイス読み取り制限のため照合できていない。

p4は出荷時の32 MiBで、内容は生成した共通IMGとバイト単位で一致した。`partition-id`、`original.sfdisk`、`target.sfdisk`、`ready`、`rgb20pro-handoff.log` はなく、p5も存在しなかった。macOSのGPT検査はパーティション表がカード全域を使っていないと報告した。これは初回セットアップ前の小容量イメージの構成と整合する。試験SDへの修復や書き込みは行っていない。少なくとも起動が初回セットアップのパーティション作成まで進んだ痕跡はなかった。

### 二度目の起動後の先頭ローダー確認

二度目も電源LEDが点灯し、内蔵液晶は黒いままだった。今回はmacOSのターミナルで生デバイスを読み取り、SD先頭16 MiB全体が共通試験IMGと一致することを確認した。先頭16 MiBのSHA-256は `5d2e063711f3a08ce11bf50797ff7b6a70921433c45497ba35d1a80778df9183`。p4も試験IMGと再度照合し、32 MiBから拡張されておらずp5がないことを確認した。

| 起動段階 | 実機で起動した専用SD | 黒画面になった共通SD |
|---|---|---|
| DDR初期化 | v1.21 | JELOS系のv1.16 |
| SPL / U-Boot | RN系の2024.10 | JELOS系の2017.09 |
| カーネル・DTB | RN 6.11.4とRGB20 Pro用DTB | 同じRNカーネルとDTBをp3に収録し、共通U-Bootの基板判定で選択する設計 |

共通SDに初期ローダーは正しく書き込まれている。DDR初期化、SPL、U-Bootでの基板判定、RNカーネルへの制御移譲のどこで止まったかは、起動ログがないため未特定。次の切り分けでは共通GPT・SYSTEMを使い、実機で起動したRNのDDR初期化・SPL・U-Bootの一式を使う場合にp3のRNカーネルから起動できるかを比較する。

### RNローダーを使う共通構成の切り分け用IMG

`prototype/build-rgb20pro-rn-common-probe.sh` で、黒画面になった共通試験IMGを土台に、SD先頭のDDR初期化・SPLと8 MiB位置のFITを起動済みRNの採取データから置き換えた。RNのU-Boot 2024.10は標準のbootflowでEFI Systemのp3を起動候補にできるため、GPTを維持したまま、既存のRGB20 Pro用設定をp3の `/extlinux/extlinux.conf` にも配置した。設定は既存のRN ImageとDTBを参照し、共通p3・p4のUUIDをカーネルへ渡す。[U-Boot 2024.10のGPT判定](https://raw.githubusercontent.com/u-boot/u-boot/v2024.10/disk/part_efi.c) · [bootflowによるパーティション探索](https://raw.githubusercontent.com/u-boot/u-boot/v2024.10/boot/bootdev-uclass.c)

Dockerで主・副GPT、p4の全データ、p3に元からある全ファイルの一致を確認した。共通SYSTEMとRNカーネル・DTBを含む。FAT32検査に合格し、イメージの複製を使ったp5作成、再起動相当の初回セットアップ続行、SYSTEM更新と復旧の試験にも合格した。RGB20 Pro実機での起動は未確認。

| ファイル | SHA-256 |
|---|---|
| `plumOS-RK3566-RGB20PRO-RN-boot-test.img` | `0cc8458f6a25cb225e0ff85ec60f00be7269caec266ebcf62f445aa26399b14b` |
| `plumOS-RK3566-RGB20PRO-RN-boot-test.img.gz` | `5ba7045bcd39a45fd66c096fb05d9a3ef1194115cd08f4be49cf98bfde9754e1` |

### RNローダーの切り分け用IMGでの実機起動

利用者が切り分け用IMGを書き込んだRGB20 ProでFEの表示を確認した。USB ADBから、TF1のDDR・SPL領域とU-Boot FIT領域のSHA-256が起動済みのRNの採取データと一致することを確認した。実行中のDTBはU-Boot 2024.10を報告し、カーネルはRNの6.11.4。カーネル引数は共通p3・p4のUUIDを指定していた。RN内蔵initramfsの引き継ぎログがあり、PID 1はBusyBoxから `/usr/lib/plumos-353m/init` を実行していた。

TF1の `/dev/mmcblk1p3` は `/flash`、4 GiBに拡張されたp4は `/storage` にマウント済み。新規のp5はLBA 12615680から作成され、ラベル `PLUMOS` のFAT32として `/storage/user` に読み書き可能でマウントされていた。 `Roms`、`BIOS`、`Images` とセットアップ完了マーカー `ready=v1` を確認した。FEプロセスも稼働していた。

### RNと既存機種の経路を収めた共通試験IMG

SD先頭には、起動確認済みのRNと同じDDR v1.21のプログラムと、Dockerで再ビルドしたU-Boot 2024.10ベースのSPLを配置した。SPLはADCチャンネル1をRNの基板判定テーブルで読み、RGB20 Proと判定した場合は4 MiBのRN FITを使う。それ以外の判定とADC読み取り失敗時は8 MiBのJELOS FITを使う。判定ロジックと元のテーブルをホスト上で実行し、ADCの全1024値、読み取りエラー、SD以外の読み込みについて分岐を確認した。基板判定値245に対する選択範囲は231〜259。 [ROCKNIXの基板判定パッチ](https://raw.githubusercontent.com/ROCKNIX/distribution/20241120/projects/Rockchip/devices/RK3566/packages/u-boot-Generic/patches/004-rgb20pro.patch) · [U-Boot SPLのMMC読み込み](https://raw.githubusercontent.com/u-boot/u-boot/v2024.10/common/spl/spl_mmc.c)

4 MiBのRN FITは実機で起動した切り分け用IMGと一致する。JELOS FITは外部データの先頭にあるセクタ境界までのパディングをヘッダーに含め、既存の8データのハッシュとBL31への制御移譲で使う設定を確認した。GKD純正FITは1 MiBに維持し、GKD用のルートの `boot.scr` はスクリプト本体が従来と一致する。共通p3ではRNの設定を `/boot/extlinux/`、JELOSの設定を `/plumos-jelos/extlinux/` に配置した。既存機種のカーネル・DTB、Rockchip resource、初回セットアップ前のGPT、RGB20 Pro用カーネル・DTBとカーネル引数を参照IMGと照合した。SYSTEMは従来の共通IMGの入力から再梱包し、RN用モジュールを含めた。

生成したIMGをDockerのループデバイスで検査した。初回のp5作成・FAT32マウント、再起動後相当のセットアップ続行、既存ユーザーデータ保持、試験SYSTEMの選択と標準SYSTEMへの復旧を確認した。圧縮版の展開結果もrawと一致した。今回の共通IMGの電源投入からの実機起動は未確認。SDから直接起動する機種はDDR・SPLを共有するため、RGB20 Proと既存機種で同じSDを使った起動確認が必要。

| ファイル | SHA-256 |
|---|---|
| `plumOS-RK3566-RGB20PRO-shared-boot-test.img` | `611b9f18dc450b7d90608bb98e2292b7f6645a6e5c24a812456ad3639e07a264` |
| `plumOS-RK3566-RGB20PRO-shared-boot-test.img.gz` | `93c12314c9cf9f6f790c4642487c97ead24edd9d1cff6544f2c85ab94ec94d75` |

### 共通試験IMGのRGB20 Pro実機起動

利用者が共通試験IMGを書き込んだSDから起動し、RGB20 ProでFEの表示を確認した。Wi-Fi経由のSSHで、SD上のDDR・SPL領域、4 MiB位置のRN FIT、8 MiB位置のJELOS FITのハッシュを生成IMGと照合した。実行中の機種情報は `Powkiddy RGB20 Pro`、U-Bootは `2024.10`、カーネルは `6.11.4`。RN内蔵initramfsの引き継ぎマーカーを確認し、PID 1の実体がBusyBoxで、起動スクリプトの参照先がplumOS initであることも確認した。

TF1のp3は `/flash`、p4は `/storage` にマウントされていた。LBA 12615680から作成された `/dev/mmcblk1p5` はラベル `PLUMOS` のFAT32で、`/storage/user` に読み書き可能でマウント済み。初回セットアップの完了マーカー `v1` と `Roms`、`BIOS`、`Images` を確認した。

USB ADBはMacから列挙されなかった。SSHからはadbdが動作し、ガジェットが `fcc00000.usb` にバインドされているものの、USBコントローラーの状態は `not attached` と確認した。USBの接続不良の原因は未特定。同じSDでのRG353M起動試験は未実施。

### RGB20 ProのUSB ADB復旧

起動時にDWC3が制御エンドポイントの有効化に失敗し、`failed to enable ep0out` を記録していた。USB PHYはデータ接続を検出して `USB=1`、`SDP=1` だったが、UDCは `not attached` で、MacにUSB機器として現れなかった。SSHからUDCの `soft_connect` で論理切断し、1秒後に再接続すると、ケーブルを挿したまま `configured`、`high-speed` になり、MacからUSB ADBでrootシェルを開けた。[Linux DWC3のエンドポイント初期化](https://github.com/torvalds/linux/blob/v6.11/drivers/usb/dwc3/gadget.c#L2715-L2740)

RGB20 ProのRN経路に限り、USB PHYがデータ接続を報告し、かつUDCが約2秒間 `not attached` のままなら、論理切断と再接続を1回行うようにした。通常の接続中と充電専用接続では実行しない。Dockerの共通IMG用SYSTEM生成経路で修正版をビルドし、実機の既存SDへp4のSYSTEM試験起動機能で適用した。

ケーブルを挿したまま試験起動し、MacのUSB ADB、FE、p5の読み書きマウントを確認した。この再起動では元の初期化エラーは発生しなかった。別途、実機のUDC状態の読み取りを一時的に `not attached` に置き換え、PHYは接続状態を保ったままUSBを論理切断した。自動再試行のログが1回出力され、上書きを解除した後、MacからUSB ADBでrootシェルを開けた。

修正版を既定へ設定してもう一度通常再起動すると、同じDWC3の初期化エラーが起動後2.938秒で再発した。今回は自動再試行が1回実行され、ケーブルを抜き差しせずにUSBが `configured`、`high-speed` へ復帰した。起動後12.06秒の計測時点でMacからUSB ADBのrootシェルを開け、FEとp5のマウントを確認した。ローカルで適用したSYSTEMのSHA-256は `4ae5a3124f57e3b715e03e42ba4646740d09221a75c029f9d9376c11455712c4`。

### 同じ共通SDでのRG-ARC起動

RGB20 Proで起動した共通SDをRG-ARCへ移し、Wi-Fi経由のSSHで確認した。SD先頭のSPL領域、RN FIT、JELOS FITのSHA-256はRGB20 Proでの読み戻しと一致した。実行中のモデルは `Anbernic RG ARC`、カーネルは既存機種向けの `4.19.172`、PID 1の実体はBusyBoxで、起動スクリプトはplumOS initを指していた。RGB20 ProのADB修正を含むSYSTEMが引き続き使われ、FEの準備完了を確認した。

TF1のp5は `/storage/user`、SD2は `/run/media/sd2` に、いずれもFAT32で読み書き可能にマウントされていた。MacのUSB ADB一覧にRG-ARCは現れなかった。実機でadbdとガジェットのバインドを確認したが、USB PHYの表示は `DCP=1`、`USB=0`、UDCの状態は `not attached` だった。
