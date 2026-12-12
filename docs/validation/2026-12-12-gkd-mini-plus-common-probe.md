# GKD mini PLUS 共通SDの起動試験

## 2026-12-13 共通試験IMG r7の起動結果

所持する全11機種（RGB30のr1・r2を別々に数えて12台）で、同じr7のSDからFEが表示された。

| 確認範囲 | 機種 |
| --- | --- |
| FE表示とADBによる起動経路・SD先頭16 MiB・SYSTEM・p5の照合 | RG353M、GKD mini PLUS、RG353V、GameMT E5 Plus |
| 利用者によるFE表示の目視確認 | GKD Bubble、RG-ARC-S、RG503、RK2023、RGB30 r1、RGB30 r2、RGB20 Pro、RGB20SX |
| 実機未所持のためr7未確認 | RGB10 Max 3、RG353PS、RG-ARC-D |

RGB10 Max 3とRG353PSの過去の動作報告は旧版のもの。RG-ARC-Dの内蔵Androidがある状態での起動可否は未確認。今回の追加確認はFE表示までで、各機種での新規初回セットアップやエミュレータの再試験は含まない。

## 初期のmini PLUS固定試験IMG

この試験IMGは **GKD mini PLUSでのみ起動すること**。初回計測後にSPLを交換するまで、再起動してもmini PLUSの指定が残る。機種の自動判定と共通SDの実機試験は未完了。配布用のIMGには使用しない。

- IMG 名は `plumOS-RK3566-common-mini-PLUS-probe.img`。展開後の SHA-256 は `afc09bf24ae307eca16ffc5769b792dfa7906e15a56cb2d6125231dcf460e109`。
- 共通SDの通常のビルド入力に加え、SPLとIMGの両ビルドで `PLUMOS_MINI_PROBE=1` を明示する。IMG生成時は `PLUMOS_GKD_MINI_PLUS_BOOT` に `mini-release-prefix.bin`、`mini-boot-live.tar`、`mini-runtime.tar`、[動作確認済みのinitrd-wifi-adb.gz](2026-12-11-gkd-mini-plus-adb.md) を含むディレクトリを指定する。
- 計測用SPLはSDのLBA 0x3fffにある指定を読み、6 MiBの純正FITを選択する。起動時にこの指定を書き換えない。初期化処理は共通のDDRを使用する。純正FITの6個のデータをハッシュ検証し、SPLでOP-TEEの表記を認識させた。
- 純正U-Bootの制御用DTBにある機種名を照合してから、mini PLUS用カーネル、純正DTB、右FN用オーバーレイ、Wi-Fi・USB対応initramfsを読み込む。この照合はSPLでの実機判定を代替しない。
- 統合前の共通IMGと比較し、先頭32 KiB、DDR、1 MiB以上6 MiB未満、8 MiB以上16 MiB未満、末尾の予備GPTが一致した。機種選択を固定した試験中は、これらの領域が一致しても他機種で起動してはいけない。
- DockerでIMGの複製を使い、p5作成、再起動時の継続、既存データの保持、SYSTEMの試験更新と復旧を確認した。展開版・圧縮版ともにSHA-256を照合した。実機の液晶表示、FE、ADB、機種判定用の計測は未確認。

## 共通SPLでの起動失敗と純正経路の再試験

mini PLUSではLEDが一瞬点灯して振動し、画面は暗いままだった。試験SDのp3はFAT検査に合格した。p4は約33.6 MBのままでp5は未作成。SDの直接読み取りは許可されず、IMGとの完全一致と停止位置は未確認。初回セットアップ完了前に停止したことだけが分かっている。

[切り分け用ビルド](../../prototype/build-mini-plus-native-probe.sh)で、共通試験IMGからmini PLUS限定の試験IMGを生成した。先頭16 MiBは以前起動した専用IMGと完全に一致。共通のSYSTEMとp4以降を維持し、純正用の起動スクリプトに戻してRNのextlinuxを一時無効化した。Docker上の複製でp5作成、継続起動、利用者データ維持、SYSTEM更新と復旧を確認した。実機確認は未実施。今回の試験でDDR、SPL、FIT、起動スクリプトのどれが原因かを単独で断定することはできない。

SHA-256 は `83c7cd3c1e78483b06f9544a6728c75bc0ed28434d47a917957d433f8ab2a3a3`。

## 純正起動での実測と共通スクリプト修正

純正経路の試験SDでFEが起動した。ADBからLBA 34〜32767のSHA-256を照合し、純正の起動領域と一致した。カーネルは `4.19.193-g5a07852a55cf-dirty`、ルートは `/flash/SYSTEM`、画面は640×480。p4は4 GiB、p5は約110.4 GiBで、`/storage/user` にVFATで読み書き可能。USBはconfiguredだった。

SARADCの128回の読み取りでCH1は521〜525（中央値522）。RG353Mの基準517と許容幅が重なる。CH0、2、3の中央値は521、522、522。メモリは1 GiB。充電ICのBQ25890、加速度センサーSC7A20、24C02はBubbleのDTBにもある。単一のADC値やこれらのデバイス名だけでSPLを切り替えない。

純正のDDR、SPL、U-Bootを維持し、boot.scrだけを変更して再起動を繰り返した。旧条件では判定を通過せず、診断用の退避経路で起動した。実行中の制御用DTBから取得したmodelは `GameKiddy GKDmini PRO UBOOT`。FIT内の `GameKiddy GKDmini PRO UBOOT-1` と異なっていた。両表記に対応し、診断処理を除いた共通boot.scrでFE、ADB、p5の復帰を確認した。BubbleのLCD・HDMI分岐は模擬試験のみ。

修正したboot.scr（SHA-256 `4825b10c1f7e36f1996696324ccb9c73625978701e62b70d7c3a431f5f5dcd36`）を最初の共通試験IMGに反映した。r2のSHA-256は `54869e115b008611dd3cfb66da2b764567fb8b9a97ad7bf7fbd5c1ad00e2ad20`。先頭16 MiBとSYSTEM、p4以降は変更していない。共通SPLからの実機起動は未確認。引き続きmini PLUS固定の試験IMGである。

## 2026-12-13 共通試験r2とDDRの切り分け

r2は液晶にGKDロゴが現れず、ADBにも接続できなかった。Macで確認した試験SDはp4が初期サイズで、p5は存在しなかった。p3の読み取り専用FAT検査は終了コード0。直接読み取りはmacOSに拒否され、SDとr2の完全一致は未確認。SDに書き込みは行っていない。純正経路で動いたboot.scrの修正だけでは解消を確認できず、停止段階は未確定。

[DDR比較用スクリプト](../../prototype/mini-plus-ddr-probe.py)はr2のIMG、純正mini-boot-prefix.bin、出力ディレクトリの順に指定する。r3はmini PLUS固定のまま、DDR初期化プログラムをRN V1.21から純正V1.10へ変更した。両者は59,392バイトで、変更範囲はLBA 68〜183とRKNSヘッダー内のSHA-256二箇所のみ。SPL、各FIT、boot.scr、SYSTEMを含めた残りの領域はr2と一致。共通配布版のDDRは変更していない。

r3のSHA-256は `a3132cdb1b7a3bf14acb9be07afa63347a4b6d19459044a42b5a6f78d0d638e7`。実機での起動は未確認。
Dockerでは検査用コピーのDDR期待値のみを純正V1.10に合わせ、p5の作成、再起動時の継続、既存データ保持、SYSTEM更新・復旧を確認した。

## r3の結果と8 MiBの純正FITを使用するr4

r3でもGKDロゴは表示されなかった。純正起動領域を使った試験ではGKDロゴに続いてplumOSロゴが表示された。SDなしでは未挿入を示す画面が出る。この違いだけではSD上のSPLが実行されたかは判定できない。Macで確認したカードはp5未作成、p3のFAT検査は終了コード0。DDRをV1.10に変えるだけでは解消しなかった。

r3の共通SPLはmini PLUS指定を見て6 MiBのFITを選ぶ設計だが、本体側の起動処理が8 MiBにある純正FITを必要とする可能性がある。[比較用スクリプト](../../prototype/mini-plus-fit-probe.py) でr3のIMG、純正mini-boot-prefix.bin、出力ディレクトリを順に指定し、8 MiB以上10 MiB未満だけを純正の内容に置き換えた。6 MiBのFITと8 MiBの純正FITはヘッダー長の表記が異なるが、正規化したFITの末尾までオフセット8以降の内容は一致する。DDR、共通SPL、機種固定指定、6 MiBのFIT、boot.scr、SYSTEMなど置換範囲外の全バイトはr3と照合した。

**r4はmini PLUS専用の切り分け用。** 8 MiBにJELOS用FITは残っていない。実機起動は未確認。起動に成功しても、どのSPLが読んだかを断定するには追加の検証が必要。SHA-256 は `42c4a40116782d7112bad5158eaf6195b1fda30c16e3e261b1e13e4e0f255fd0`。
Dockerの検査用コピーでは純正DDRと8 MiBの純正FITを照合し、p5作成、再起動時の継続、既存データ保持、SYSTEM更新・復旧を確認した。

## 2026-12-13 r4の実機結果と共通試験r5

r4でmini PLUSのFEが表示された。USB ADBから先頭16 MiBを読み取り、初回セットアップで変更されたLBA 0〜3を除いて元のIMGと一致した。p4は4 GiB、p5は約110.4 GiBのVFATで `/storage/user` に読み書き可能。初期化完了ファイル、Roms、Images、BIOSが存在した。カーネルは `4.19.193-g5a07852a55cf-dirty`、640×480、USBはconfigured。boot.scr、純正カーネル、initrd、SYSTEMは純正起動経路での確認時と同じSHA-256だった。

r3からの変更は8〜10 MiBのみで起動に成功した。LinuxにどのSPLが実行されたかを示す記録はなく、本体側が8 MiBを読むという仮説は未確定。

### r5のビルドと検査

[共通SPLビルド](../../prototype/build-rk3566-rn-spl.sh)に `PLUMOS_MINI_SHARED=1` を指定する。従来のBubble・RGB20 Pro・E5 Plusを含む[共通SDビルド](../../prototype/build-bubble-sd.sh)では、このSPLと前述の `PLUMOS_GKD_MINI_PLUS_BOOT` を指定する。両方で `PLUMOS_MINI_PROBE` は指定しない。DDRは従来の共通版V1.21を使用する。

| SD先頭から | 内容 | 検査 |
| --- | --- | --- |
| 1 MiB | Bubble純正FIT | r4と一致 |
| 4 MiB | RGB20 ProのRN FIT | 使用範囲はr4と一致 |
| 6 MiB | JELOS FIT | 従来の8 MiBから内容を維持して移動 |
| 8 MiB | mini PLUS純正FIT | r4実機から読み取った内容と一致 |
| 12 MiB | 共通resource | r4実機と一致 |

SD用SPLの機種固定指定を除去。分岐関数の模擬試験でADC値231〜259は4 MiB、その他および読み取り失敗時は6 MiBを選択。全1,024値、eMMC、他の要求セクターを検査した。mini PLUSはADCで判別していない。r5のmini PLUS実機結果は下記を参照。既存機種では同じSDを使って回帰試験する。

Docker上で初回セットアップ、p5作成、再起動時の継続、既存データ保持、SYSTEM更新・復旧を確認した。r5の展開後SHA-256は `6cb8320ce7383959def78545a3e99a16fece9c475d2c3525326a9082b70e531e`。圧縮版と展開版を照合済み。

## 2026-12-13 r5のmini PLUS実機確認

FE表示後にUSB ADBで確認した。SDの先頭16 MiBとr5の差分はパーティション表のLBA 0〜3のみ。機種固定用の指定はなく、SD上には共通DDR V1.21と共通SPL、6 MiBに従来のJELOS用FIT、8 MiBにr4実機と同じmini PLUS用FITがある。Linux側には実行したSPLを特定できるログがなく、SD上の配置と実行履歴は区別する。

- 機種名は `GameKiddy GKDmini PRO`。純正カーネル `4.19.193-g5a07852a55cf-dirty`、640×480、FE稼働、USB configured。カーネル、DTB、initrdのハッシュは実機確認済みの純正経路と一致。
- `/flash/boot.scr` と `/flash/SYSTEM` はr5のIMGから直接読み出した各SHA-256と一致。ルートは `/flash/SYSTEM` を使うloop0のSquashFS。
- 初回セットアップ完了ファイルは `v1`。p4は4 GiB、p5はLBA 12615680〜244277214で、`/dev/mmcblk1p5` が `/storage/user` にVFATで読み書き可能な状態でマウントされていた。容量約110.4 GiB、空き約109.0 GiB。Roms、BIOS、Imagesを確認。今回の確認は読み取りのみ。

## 2026-12-13 r5の既存機種とRG353M専用の比較用r6

同じr5でRG-ARCは起動したとの実機報告あり。RG353MではLEDのみ点灯し、ロゴは一度も表示されず、ホストのUSB一覧にも現れなかった。停止位置と実行されたSPLは未確定。RG-ARCの起動だけでは、どちらの機種がどの位置からFITを読んだかは特定できない。

[比較用生成スクリプト](../../prototype/rg353m-fit-mirror-probe.py) に展開済みr5と出力ディレクトリを指定。6 MiB位置のJELOS用FITをパディング込みで8〜10 MiBにも複製した。生成後の全バイト照合で、対象外の領域（GPT、DDR、SPL、6 MiBのFIT、resource、boot.scr、SYSTEMを含む）はr5と一致。展開済みr6のSHA-256は `7dad48679d9c68d867b5e3f3aae5268da638c298d7e6f9bf1264be596850cc49`。別途チェックサム照合済み。

r6はmini PLUS用FITを含まないためRG353Mだけで試す。以下の実機試験で起動できれば8 MiB位置の内容への依存を疑う。同じ症状なら、既存機種で起動実績のあるSPLとの比較を進める。r5ではmini PLUSで初回セットアップ済みのSDを使ったため、必要に応じて初回起動の順序も揃えて再確認する。

### r6のRG353M実機結果

起動成功。USB ADB（configured）から読み取りのみで確認した。機種は Anbernic RG353M、カーネルは 4.19.172、表示モードは640×480。FEの plumos-controller-ui が稼働していた。SDのp3は /flash に読み取り専用、/flash/SYSTEM は loop0 でルートにマウント。初回セットアップの ready は v1。p5はLBA 12615680から始まり、/storage/user にVFATで読み書き可能な状態でマウントされていた（228.2 GiB）。

実機SDの先頭16 MiBとr6の差分はパーティション表（LBA 0〜3）とRockchip VendorStorage（7168、7170、7295）のみ。6 MiB、8 MiBの両FITはJELOS用で一致。実行したSPLやFITの読み出し位置は未特定。mini PLUSで確認したr5のp5は110.4 GiBで、今回は別容量のカード。8 MiB位置への依存を切り分けるには同じカード・同じ初期化状態で比較する必要がある。r6は共通版として採用しない。

### r5のAndroid内蔵機と起動順の調査

利用者報告ではr5でRG353M、RG353V、E5 Plusが起動せず、RG-ARC、RGB30、RG503は起動した。RG353Mはr6でADB確認済み。RG353VとE5 Plusの追試結果は下記参照。

r6起動中のRG353Mで内蔵eMMCの初期ブート領域を読み取り専用で調査。RKNSとU-Boot SPL 2017.09（2021-04-13）を確認した。埋め込みDTBの chosen/u-boot,spl-boot-order はSD（fe2b0000）がeMMC（fe310000）より先。SPLには uboot、spl: partition error、Trying fit image の文字列がある。JELOS側のRockchip系ソースでは common/spl/Kconfig の既定名は uboot で、common/spl/spl_mmc.c の mmc_load_image_raw_partition は名前から開始位置を取得できる。SDのubootはp1、LBA 16384（8 MiB）。内蔵SPLが実行されたことや位置の決定方法は未確定で、SD優先設定だけでは判別できない。

内蔵SPLがSD上のubootを直接読む場合、SD用SPLに追加した6 MiBへの分岐を通らない。[E5 Plusの識別処理](../../prototype/patches/rk3566-uboot-e5plus.patch)はJELOS用FIT内のU-Bootで行うため、そのFITが実行されない場合は機種判定に到達しない。Androidの消去や内蔵ストレージの変更は行っていない。

### r6の追試と次の切り分け

利用者がr6でRG353M、RG353V、E5 Plusの3機種すべての起動を確認した。RG353VとE5 Plusは起動の報告のみ。r5で失敗した全3機種で、8 MiBにJELOS用FITを戻したr6が起動した。固定位置を参照するのかGPTのubootを参照するのかは、r5とr6で両者が同じ位置なので判別できない。

mini PLUSで起動実績がある専用SD先頭のMBRは第1領域がLBA 32768、GPTヘッダーなし。8 MiBにある純正FITに対応するGPTのubootがなくても起動できる。ただしGPTが存在する場合の検索順は不明。純正FITとJELOS用FITはU-Boot以外にもATF構成とOP-TEEの有無が異なる。次の候補は、r5の両FITをそのままにしてGPTのp1先頭だけを6 MiBに移動し、終端を12 MiBに維持する試験。初回セットアップのp1検査は試験構成の正確な開始位置とサイズに合わせる必要がある。

## r7のGPT参照と固定位置の切り分け

[Docker生成スクリプト](../../prototype/build-mini-plus-gpt-probe.sh)に展開済みr5と出力ディレクトリを指定。r7のSHA-256は `10ae99c3590d97ba1ed58a71ebb6d619414dd3490aa340878bf20f5f4b36d494`。実機結果は未確認。

- GPTのuboot（p1）をLBA 12288〜24575（6〜12 MiB）に変更。主・予備GPTのCRCとエントリの一致を確認。p2以降の配置とGUIDを維持。r7のp4内の初回処理だけが新しいp1形状を要求する。通常版の判定は維持。
- LBA 34からp3末尾までr5と全バイト一致。JELOS用FITは6 MiB、mini PLUS純正FITは8 MiB。両方がp1に入るためp1を一括上書きしないこと。
- DockerでSYSTEMを全展開する方式では更新用コピーのハッシュ不一致が2回発生。初回のホスト空きは約124 MiB。原因は未確定。SYSTEMの独立したコピーをSquashFSとしてマウントし、書き込み用の一時層を重ねる方式で再試験。診断時は元とコピー2つのSHA-256が一致。追加のsyncや事前ハッシュ採取を外した状態でも、`PLUMOS_VERIFY_MOUNT_SYSTEM=1 bash prototype/verify-bubble-sd.sh <r7.img>` でp5作成、再起動相当の再接続、既存データ保持、SYSTEM試験更新、復旧に成功。実機上の更新試験ではない。
- RG353Mで起動確認後、同じSDでmini PLUSを試す。どちらも起動した場合はRG353V、E5 Plusでも確認する。起動結果のみから実行されたSPLを断定しない。

### r7のRG353M実機確認

USB ADBで読み取りのみ実施。Anbernic RG353M、4.19.172、640×480、USB configured、FE稼働。SDの主GPTヘッダーとエントリ配列のCRCが正常で、p1〜p3はr7と一致。ubootはLBA 12288から12288セクター。SD先頭16 MiBとr7の差分はLBA 0〜3とVendorStorageの7168、7170、7295だけ。6 MiBのJELOS、8 MiBのmini PLUS純正FITはそれぞれr7と一致した。

p3は /flash、p4は4 GiBで /storage、p5はLBA 12615680から /storage/user にVFATで読み書き可能（110.4 GiB）。初回セットアップ完了は v1。Roms、BIOS、Imagesを確認。loop0は /flash/SYSTEM を使用し、SHA-256はDocker試験のr7と一致（a70111bc345895438e7b892413e42e73268180ff2b4971825139a160c3f29754）。

RG353Mでは8 MiBにmini PLUS純正FITを残しても起動できた。GPTのuboot参照と整合するが、実行されたSPLは未特定。次は同じSDでmini PLUSの起動とp5の継続利用を確認する。

### r7のmini PLUS実機確認（RG353Mから同じSDを移動）

USB ADBで読み取りのみ実施。機種名は GameKiddy GKDmini PRO、純正カーネル 4.19.193-g5a07852a55cf-dirty、640×480、USB configured、FE稼働。SD上のImage、initrd.gz、mini PLUS用DTBのSHA-256は検査済みの値と一致。loop0の /flash/SYSTEM もRG353Mでの実測値と一致した。

SD先頭16 MiBはRG353M起動後の読み出しと全バイト一致。主GPTのCRCが正常で、p1〜p5のエントリはGUIDを含め同一。6 MiBと8 MiBの両FITはr7と一致した。ready は v1、p4は /storage、p5は /storage/user にVFATで読み書き可能（110.4 GiB）。Roms、BIOS、Imagesを確認。RG353Mで作成したp5を引き継いで両機種で起動できた。mini PLUSからの新規初回セットアップと、RG353V、E5 Plusのr7起動は今回の試験範囲外。

### r7のRG353V実機確認（mini PLUSから同じSDを移動）

USB ADBで読み取りのみ実施。Anbernic RG353V、カーネル4.19.172、640×480、USB configured、FE稼働。SD先頭16 MiBはRG353M、mini PLUSの両方の起動後と全バイト一致。主GPTのCRCは正常でp1〜p5を維持し、6 MiBと8 MiBの両FITはr7と一致。loop0の /flash/SYSTEM のSHA-256も両機種と一致した。

初回セットアップ完了は v1。p4は /storage、p5は /storage/user にVFATで読み書き可能（110.4 GiB）。Roms、BIOS、Imagesを確認。r5で起動できなかったRG353Vがr7で起動した。E5 Plusのr7確認は未実施。

### r7のE5 Plus実機確認（RG353Vから同じSDを移動）

ホスト側でADBを再起動して接続し、実機は読み取りのみ。GameMT E5 Plus、Linux 4.19.219+、`plumos.boot=e5plus-common`、`fbcon=rotate:1`、720×1280、USB configured、FE稼働を確認。FAN53555ドライバーが0-0040にバインドされ、CPU 0〜3がオンライン、policy0はondemand。E5 PlusのKERNEL、両DTB、extlinux.confのSHA-256はr7のFATから直接取得した値と一致。loop0の /flash/SYSTEM も前の3機種と一致した。

E5 PlusではSDがmmcblk0。SD先頭16 MiBはRG353M、mini PLUS、RG353Vの各起動後と全バイト一致。主GPTのCRC正常、p1〜p5のエントリを維持、6 MiBと8 MiBのFITはr7と一致。ready は v1、p4は /storage、p5は /storage/user にVFATで読み書き可能（110.4 GiB）。Roms、BIOS、Imagesを確認。

同じr7のSDで4機種の起動とp5の引き継ぎに成功。r5で失敗したAndroid内蔵3機種もすべて起動した。実行されたSPLの特定、mini PLUSからの初回セットアップ、通常の共通IMGビルドへの取り込みは今回の確認範囲外。
