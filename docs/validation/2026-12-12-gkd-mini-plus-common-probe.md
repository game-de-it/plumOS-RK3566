# GKD mini PLUS 共通SDの起動試験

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
