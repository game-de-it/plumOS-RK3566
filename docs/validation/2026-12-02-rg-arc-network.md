# RG-ARC-Sの保存済みWi-FiとSSHの起動

従来のSYSTEMで、保存済みSSIDに接続しIPv4を取得した状態でもSSHの待ち受けはなかった。`services.conf` に設定がない場合、コントローラーFEはSSHをONと表示し、サービス管理側は無効と扱っていた。未設定時の表示をサービス管理と同じOFFにそろえた。実機では依頼に従ってSSHを明示的に有効化し、`ssh_enabled=1` を保存した。

plumOS-Bubbleの `4804579` ではWi-Fi復旧をFEの起動から切り離しており、plumOS-MFの `46d75f5` とplumOS-V90Sの `aa5df22` ではSSHのサービス管理とプロセスの状態確認を整備していた。RK3566でも有効なサービスの起動をWi-Fiのアソシエーション・DHCP待ちから分離した。ループバックを起動時に有効化し、RG-ARCでは保存済みSSIDとのアソシエーションが遅れた場合に、リンク成立後のIPv4取得を最大3回追加で試行する。

従来のSYSTEMでもWi-Fi接続後に `START → Apps → Update PortMaster` を実行すると、公式stableの情報を取得し、`PortMaster is current: 2026.06.23-0015 (stable)` と終了コード0を記録した。前回の名前解決エラー時の結果は別記録に残した。 [前回のApps検証](2026-12-02-rg-arc-apps.md)

## RG-ARC-S実機の結果

SDを焼き直さず、Dockerで生成したSYSTEMをUSB ADBで既存SDに転送し、試験起動した。照合したSHA-256は `de1d44a0ab393d9d5a5362facb3c80537d08ed29a79f8f9a35d6204165511684`。保存済みのWi-Fi設定ファイルは試験前後で一致した。

- 修正版では再起動から4.25秒、別の再起動から4.48秒の観測時点でSSHがTCP 22番を待ち受け、FEのネットワーク情報は `SSH: START` を表示した。USB ADBでTCP 22番を転送し、MacからパスワードでSSHにログインできた。従来のSYSTEMでも、Wi-Fi接続後に手動でSSHを起動するとMacからWi-Fi経由で同じ認証に成功した。
- 試験開始時の従来SYSTEMでは、再起動後にSSIDを再入力せずIPv4を取得し、その接続でFEのUpdate PortMasterまで完了した。
- 修正版を再起動すると、保存済みSSIDはスキャン結果に出るが、`CTRL-EVENT-ASSOC-REJECT status_code=1` と `CTRL-EVENT-SSID-TEMP-DISABLED reason=CONN_FAILED` を記録し、IPv4取得に進まない起動を確認した。2回目は起動から少なくとも164.90秒間、IPv4を取得しなかった。従来のSYSTEMに戻して再起動した比較試験でも13.65秒と19.92秒に同じアソシエーション拒否が出た。接続所要時間の改善は判定できていない。
- 省電力設定の一時解除、`wext`、HT/VHTの一時無効化、WPA2/CCMPへの一時限定でも接続は回復しなかった。これらの試験設定は保存していない。
- 修正版で `START → Apps → Update PortMaster` を再実行すると、Wi-Fi未接続のため名前解決で止まり、`app_finish portmaster_update rc=1` だった。接続済みの従来SYSTEMでの終了コード0と区別して記録した。修正版での自動接続から更新完了までの通し試験は未完了。
- USB ADB経由のSSH認証を再確認して修正版を実機の既定に設定した。`active`、`default`、`healthy` の一致を確認した。
