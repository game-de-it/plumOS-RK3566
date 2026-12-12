# GameMT E5 Plus 共通SD起動試験

対象は専用SDで確認した1台。共通IMGでの実機起動を確認。専用SDでのエミュ試験は共通IMGの合格には数えない。

## 経路と制約

- SARADC ch1は1023でRG503の判定と重なる。RNのDDR・SPLから8 MiBのJELOS FITに進み、液晶初期化前のresource選択でRG503候補に限り、U-BootのMMC0（SDHCI）のメーカー0x70、製品名TB2816を照合する。シリアル番号は使用しない。eMMCの内容を変更する処理は追加していない。
- 一致した場合に限り、追加したE5 Plusのresource DTBと `/plumos-e5plus/extlinux.conf` を選ぶ。E5 Plusのカーネルと純正DTBを格納し、0x1cに応答がなく0x40のIDが0x88のときのみFAN53555用DTBをLinuxに渡す。SYSTEMと初回セットアップは共通。
- eMMCが読めない場合や別型番ではRG503候補のままとなる。他のE5 Plus基板には未対応。実機ではまず `/proc/cmdline` の `plumos.boot=e5plus-common`、機種名、4.19.219+、p5、CPU電源とpolicy0を確認する。RG503での対照試験は下記参照。

## 生成物の検査

- 前回のRGB20 Pro共通試験IMGと先頭8 MiBが一致。既存resource 9件の名前と内容を照合し、追加がE5 Plusの1件だけであることを確認。
- 判定部分をCで抽出し、候補なし、別機種、追加DTBなし、eMMCなし、一致、型番違い、メーカー違いの7ケースを模擬試験。実際のU-BootでのeMMC初期化は評価対象外。
- Dockerで共通IMGを生成。起動ファイル、Wi-Fiモジュール、初回p4拡張とp5作成、再開、既存データ保持、SYSTEM更新と復旧の検査に合格。

```text
02e64074ac8503f9159d7aa826c1739aaf1a75030df4cbd636a3c83fd5f54730  plumOS-RK3566-common-E5Plus.img
1f1196e953d36db7dbff6bb99f200f3668178ec52c73a7689a8b6d430e9f2dc5  plumOS-RK3566-common-E5Plus.img.gz
```

## 共通SDでの実機起動

- FE表示後にOTGのUSB ADB（configured、high-speed）で確認。モデルはGameMT E5 Plus、起動引数に `plumos.boot=e5plus-common` と `fbcon=rotate:1`、Linux 4.19.219+。DSIは720×1280。FE起動完了マーカーは6.92秒。電源投入からの実測ではない。
- 生成IMGとSDでE5 Plus用KERNEL、extlinux.conf、両DTB、SYSTEMのSHA-256が一致。loop0は /flash/SYSTEM、active=factory、試験更新なし。先頭16 MiBの差はGPT関連のLBA 0〜3とRockchip vendor領域の7168、7170、7295のみ。SPL、各FIT、resourceは一致。
- 初回処理の記録は変更前p5なし、変更後p5あり、ready=v1。p4はext4で3.7 GiB、p5はFATで110.4 GiB、/storage/userへ読み書き可能でマウント。Roms、BIOS、Imagesを確認。
- 実行中のデバイスツリーはfan53555@40。ドライバーがOption 8 Rev 1を検出。CPU 4コア、Ondemand 408〜1992 MHz、GPU上限800 MHz、DMC上限780 MHz。上限は設定値で、Performance負荷試験は別途必要。
- 8733bsをロードし、Wi-Fiスキャンで9件検出。ネットワーク設定ディレクトリは空で、wpa_supplicantの登録先は0件。未接続のため再接続試験は未実施。

## 同じSDでのRG503起動

- E5 Plus初回設定後のSD先頭16 MiBとRG503で読み戻した先頭16 MiBが完全一致。RG503もSARADC ch1は1023。ADBで機種名Anbernic RG503、Linux 4.19.172、起動引数にE5 Plus専用マーカーがないことを確認した。
- 生成IMGのJELOS用KERNEL、RG503 DTB、plumos-jelosのextlinux.conf、共通SYSTEMとSD上の各SHA-256が一致。両機のSYSTEMは `a53a957ed43ec8a9f13d3560e7cc3aa16ff6eab4307fad6d3be9b6f4734c0c67`。active=factory、loop0は /flash/SYSTEM。
- DSIは初期化中に2回 -517 を記録後、約0.98秒で接続に成功。OLED用パネルが有効で960×544p60。FE起動完了マーカーは6.47秒。起動後33〜63秒にFEのPIDは変化なし。USB ADBはconfigured、high-speed。
- p4は4 GiB。p5はmmcblk1p5、110.4 GiB、/storage/userにFATで読み書き可能。初回設定済みマーカーv1とRoms、BIOS、Imagesを確認。E5 Plusのmmcblk0とはデバイス番号が異なる。CPUは4コア、Ondemand。
- 今回の2台では共通SDで経路を切り替えられた。他のeMMC型番や読み取り失敗時は未検証。
