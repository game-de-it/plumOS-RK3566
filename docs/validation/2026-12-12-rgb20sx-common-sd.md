# RGB20SX 共通SDでの起動と入力試験

[plumOS-RNでの採取結果](2026-12-12-rgb20sx-rn-inventory.md)と比較した。RG ARC-Sで使用した共通SDのSYSTEMは `383944181ef0547e82db3794ab09dca6348e1bea8ab2931b1333bd17ce3aaf2b`。SDの再作成、カーネル、DTB、SYSTEMの変更は行っていない。

## 起動と画面

- 実機はRGB20SX。稼働中のDTのmodelは `Powkiddy RGB30` で、CPU電源はI²C0の0x40にあるFAN53555。既存のRGB30 r2用経路と整合する。Linux 4.19.172、4コアオンライン、Ondemand。CPU設定上限1992 MHz、GPU上限800 MHz、DMC上限1056 MHz。負荷時の到達値は未計測。
- p5は /storage/user にマウント済み。TF2に相当するmmcblk2は列挙されておらず、SD2は未検証。今回はTF1の利用者領域にあるGB『Aretha (Japan)』をFEから起動した。
- DRMから取得したFEは720×720、3列×3段。GBは720×648で上下に36ピクセルずつ余白があり、160:144の比率。いずれも正立。
- 本体のRTCとシステム日付が2018年のままだった。時刻の変更は行っていない。

## 入力

利用者が実機を操作し、各evdevのイベントを読み取った。両スティックとも時計回りの入力を確認。範囲は左X/Yと右Xが−1800〜1800、右Yが−1800〜1790。終了時は順に0、−12、0、4で全軸ともflat 32以内。押し込みは317/318、十字キーは544〜547、A/B/X/Yは305/304/307/308、L1/R1/L2/R2は310〜313、SELECT/STARTは314/315。物理FNは1つで、ゲームパッドから316（BTN_MODE）の押下・解放を受信した。GPIO側では音量キーの115、114を検出した。

## 通信

- USBはOTG接続のまま起動し、MacのADBをNATIVE方式に切り替えた後で接続できた。UDCはconfigured、high-speed。どちらの変更が効いたかは未分離。
- Wi-FiはSDIOの024C:D723が存在したがwlan0なし。現行の専用ドライバー読み込み条件はRGB10 Max 3に限定される。SYSTEM内の4.19.172用8723ds.koを手動ロードし、標準ネットワーク処理を実行すると保存済み設定で接続、スキャン3件。今回の手動ロードは再起動で失われる。

## 音声とメニュー

GB『Aretha』はRetroArchのGambatteで起動。SDに保存されていた同時出力設定はこの機種ではAutoとして表示され、RK817はHP経路、ALSAは48 kHz・2ch・S16_LEでRUNNING。約1秒間でhw_ptrが82688から131008に進んだ。利用者が内蔵スピーカーからの音、音量ボタンでの調整、物理FNキー1回でのRetroArchメニュー表示を確認した。他のエミュレータのFN、イヤホンとUSB DACは未試験。

## 次回の注意点

- RGB30用にFNなしを前提とした分岐がある。今回の個体は物理FNを備えるが、RGB30 r2と同じADC範囲・CPUレギュレーターなので、これだけでRGB20SXと確定しない。
- Wi-Fiはモデル名に加えてSDIO IDを確認する必要がある。今回3件のスキャン結果と保存済み設定での接続を確認したのは手動ロード後であり、再起動後の自動接続は未確認。
- /flash/boot/extlinux/extlinux.conf はRGB20 Pro向けRN経路の設定。ファイルの存在だけで起動先を判定せず、実行中のカーネルとDTを照合した。

## 追試　機種判定・Wi-Fi・自動時刻同期の修正後

初回の起動ログは stage=driver で停止していた。ドライバーの手動ロードと保存済み設定での接続後に標準の時刻同期を実行すると、2018年だったシステムとRTCの両方が同期した。以下の再起動試験中は手動接続、時刻設定、モジュール挿入を行っていない。

- 共通のU-Boot、カーネル、DTBは変更なし。DTが Powkiddy RGB30、I²C0の0x40がfan53555、SDIOが sdio:c07v024CdD723 の場合のみ、ユーザーランドで Powkiddy RGB20SX と判定する。FEにこの機種名を渡し、ネットワーク処理で既存の8723dsをロードする。SDには機種判定を保存しない。
- 保存済みネットワークへの接続が遅れる場合はsupplicant動作中にDHCPを再試行する。IP取得後の時刻同期は失敗時に5秒、さらに15秒待って再試行する。自動時刻設定は毎回尊重する。
- Dockerの build-rk3566-release-system.sh で冒頭のSYSTEMをベースに0.2.3を再構築。FE 212プロファイル、Apps、同梱9コンポーネントの検査を通過。SYSTEMのSHA-256は d2b2f9824575c508dda6e072da7cf116ed9e974274d8e7264e3f25e1a98ff39c。ADBで既存SDに転送し、ハッシュ検証後にtrial、keep、通常再起動の順で確認した。

| 起動 | FE起動確認 | Wi-Fi | NTP同期確認 | システムとRTCの差 |
| --- | --- | --- | --- | --- |
| trial | 6.00秒 | 12.75秒でリンクあり、15.73秒でIP取得済み | 15.73秒 | 0秒 |
| 通常 | 6.01秒 | 13.50秒で接続完了 | 15.67秒 | 1秒 |

時刻はカーネル起動後の観測時点。両回ともADB復帰、p5マウント、FEプロセスの機種名、8723ds、wlan0のcarrier=1、WPAのCOMPLETED、IP取得、pool.ntp.orgの同期成功を確認。通常起動時にactive、healthy、defaultが一致し、nextとpendingは空。

RGB30 r1・r2は実機未再試験。[ROCKNIXのRGB30仕様](https://rocknix.org/devices/powkiddy/rgb30/)のRTL8821CSを想定し、prototype/test-rgb20sx-network.shで両構成の従来のmodprobe経路、SDIO未検出、異なるID、Wi-Fi無効、RGB10 Max 3の専用経路を検査した。実測した3条件が完全に同じ別基板は区別できない。
