# GameMT E5 Plus 共通SD起動試験

対象は専用SDで確認した1台。共通IMGの実機起動は未確認。専用SDでのエミュ試験は共通IMGの合格には数えない。

## 経路と制約

- SARADC ch1は1023でRG503の判定と重なる。RNのDDR・SPLから8 MiBのJELOS FITに進み、液晶初期化前のresource選択でRG503候補に限り、U-BootのMMC0（SDHCI）のメーカー0x70、製品名TB2816を照合する。シリアル番号は使用しない。eMMCの内容を変更する処理は追加していない。
- 一致した場合に限り、追加したE5 Plusのresource DTBと `/plumos-e5plus/extlinux.conf` を選ぶ。E5 Plusのカーネルと純正DTBを格納し、0x1cに応答がなく0x40のIDが0x88のときのみFAN53555用DTBをLinuxに渡す。SYSTEMと初回セットアップは共通。
- eMMCが読めない場合や別型番ではRG503候補のままとなる。他のE5 Plus基板には未対応。実機ではまず `/proc/cmdline` の `plumos.boot=e5plus-common`、機種名、4.19.219+、p5、CPU電源とpolicy0を確認する。RG503での負の対照試験も必要。

## 生成物の検査

- 前回のRGB20 Pro共通試験IMGと先頭8 MiBが一致。既存resource 9件の名前と内容を照合し、追加がE5 Plusの1件だけであることを確認。
- 判定部分をCで抽出し、候補なし、別機種、追加DTBなし、eMMCなし、一致、型番違い、メーカー違いの7ケースを模擬試験。実際のU-BootでのeMMC初期化は評価対象外。
- Dockerで共通IMGを生成。起動ファイル、Wi-Fiモジュール、初回p4拡張とp5作成、再開、既存データ保持、SYSTEM更新と復旧の検査に合格。

```text
02e64074ac8503f9159d7aa826c1739aaf1a75030df4cbd636a3c83fd5f54730  plumOS-RK3566-common-E5Plus.img
1f1196e953d36db7dbff6bb99f200f3668178ec52c73a7689a8b6d430e9f2dc5  plumOS-RK3566-common-E5Plus.img.gz
```
