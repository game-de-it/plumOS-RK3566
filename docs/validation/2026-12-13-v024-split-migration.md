# v0.2.4 配布候補の再生成とBIOSを含むSD2移行

ソースは a866129。Backup と Restore を分離した共通FE、更新画面、Pirryの描画修正とメニュー色変更を含む。前回候補と同名のため以下のSHA-256で識別する。BIOS、ROM、セーブ、署名秘密鍵は配布しない。

## ファイルの照合

```text
81fbe7de585ef12de8d425a450d433546dad7e961ab33be4ffa4025db98653c5  plumOS-RK3566-v0.2.4.img
b19bafffadbc1c9a418440e6ba2222653400aaabc1b6edd20276149f09dd90c1  plumOS-RK3566-v0.2.4.img.gz
401d0aff1e58b0a6c47acb47675c82fde75a1efcdf60577a89fea9fd37a5c09a  plumos-rk3566-runtime-0.2.4.tar.gz
```

- Dockerで共通IMGと署名済み更新ファイルを作成。圧縮を展開してIMGと照合し、先頭16 MiBが前候補と一致。初回起動処理、p5、再起動時の継続、既存データ保持、SYSTEM復旧の検査に合格。
- 外側と内側の署名を配布公開鍵で検証。v0.2.3との差分6,800件が最終IMGから取り出したSYSTEMと一致。
- Docker内のv0.2.3から標準メニューで更新し、未完了時の巻き戻しと再適用を検査。Backup → Include SD1 BIOS を選んでSD2へ保存し、新IMGのSYSTEMで Restore → Restore from SD2 を実行。テスト用BIOS、PPSSPPのテストデータ、グランディアのバックアップRAMとスロット2・3のステートと画像を照合。

## RG-ARC-S

- 旧候補の差分を更新前バックアップから戻して6,800件を照合。配布版v0.2.3のSYSTEMとFEを確認した。実行中の一時FEは外して再起動。新しい署名付きファイル1本をupdatesに配置し、SHA-256を照合。START → System Settings → System Update を1回実行した。
- 480×640の画面に90度回転して表示。カーネル起動から約14秒で進捗表示開始、約111秒で完了処理。Base OS 0.2.3、plumOS 0.2.4、runtime_healthy。署名済み差分の全6,800件が実機の内容・権限と一致。
- 新しい Backup & Restore → Backup で Include SD1 BIOS のみを追加で選択。Backup to SD2 で Verified を確認。既存のバックアップを残したまま別の日時に保存。実機とPCでSHA-256を検証し、展開した全9件をSD1と照合。内訳はバックアップRAM、ステート2件、スロット画像2件、作業画像、FE設定、履歴、サターンBIOS。
- 実機で作った2世代のバックアップのコピーをDockerで新IMGのSYSTEMに提示。Restore でBIOSを含む新しい方が初期選択され、復元後の9件が原本と一致した。

## 新IMGでのRG-ARC-S実機復元

- Base OSとランタイムはともに0.2.4。SYSTEMのSHA-256は新IMGと一致。SD1のp5と従来のSD2をマウント。Pirryの保存先は未作成だったが、p5に既存のBIOSと更新ファイルが残っていた。BIOSを退避して認識先にファイルがないことを確認し、更新ファイルには触れなかった。
- ADBでキー入力を送り、START → System Settings → Backup & Restore → Restore で 20261213-204803 を選び、Restore from SD2 を実行。RESTORED. REBOOT NOW. の表示後、標準メニューで再起動。復元直後と再起動後の両方で、BIOSを含む全9件のSHA-256が移行元と一致した。
- FEから『グランディア』日本版ディスク1を起動。Pirryの起動引数で外部BIOSの指定を確認。FNメニューからスロット2で戦闘中のコマンド選択に復帰。スロット3では戦闘直前から戦闘に入り、ジャスティンのコマンド選択まで進んだ。両方の画面でキャラクターと文字を確認。背景だけになる症状は再現せず。
- PCMはRUNNING。聴感は未確認。ロード後もバックアップRAM、両ステートと各画像の計5件は元のSHA-256と一致。SD2側もSHA256SUMSの全項目が一致した。

### 復元後のグランディアの動作速度

RG-ARC-Sでスロット3から戦闘に入り、同じコマンド選択画面のまま一時的にPerformanceへ切り替えた。Pirryの画面表示はOndemandで45 fps、Performanceで60・59・59 fps、Ondemandへ戻すと47 fps。いずれもskip=0。これらは各時点の表示値で、長時間平均ではない。Performance時の実測はCPU 1.8 GHz、GPU 800 MHz。利用者もPerformanceで60 fps近くで動作することを確認した。既定設定は変更していない。
