# RG-ARC-SのAppsと追加検証

RG-ARC-Sの内蔵画面とSD2で、`START → Apps` の表示10項目を確認した。ADBから本体と同じ入力イベントを送り、画面の向きはDRMのキャプチャで照合した。

## Apps

| 項目 | 実機結果 |
| --- | --- |
| Scraping | SD2のGB・GBA・メガドライブ・NESから各1本のCRCが一致し、4本のボックスアートを取得。BでAppsに戻った。 |
| File Manager | 横向きを修正。SD2のGame Gearフォルダーを開き、`Columns [V1.0].gg` の表示と `Quit` からAppsへの復帰を確認。 |
| Music Player | 横向きを修正。SD2の試験用ステレオWAVをAで再生し、内蔵PCMの再生位置が約1秒で48,176フレーム進んだ。BでAppsに戻った。試験用WAVは削除した。 |
| RetroArch | RG-ARCではAppsのメニューを、パネル回転に対応するKMS GLESで起動。メインメニューを操作し、`Quit` からAppsへ正常に戻った。 |
| Pyxel Setup | 同梱のPyxel 2.9.3、pygame 2.6.1、NumPy、Pillowの読み込みと終了コード0を確認。 |
| PortMaster | 横向きを修正。SDLが640×480を報告し、初回画面、Bによる終了確認、Aによる終了、Appsへの復帰を確認。 |
| Update PortMaster | FEから実行し、更新結果画面まで確認。GitHubの名前解決がタイムアウトし、配布ファイルの取得・適用には到達しなかった。 |
| Repair SD2 | 二重確認を表示。実機の利用者カードへの書き込み修復は実施していない。 |
| Game Gear | SD2の『Columns』を表示し、AでRetroArchに渡した。タイトル画面と内蔵PCMの進行を確認。ゲーム終了後にGame Gearへ戻り、`SELECT → GGFEを終了` からAppsへ戻った。試験ROMはSD2に保持した。 |
| PPSSPP | MaliSX2/Vulkanの単独メニューと『Mario Fusion』のアイコンが正しく表示された。`EBOOT.PBP` を起動し、FNでポーズメニューを開き、`Exit to menu → Exit` でAppsへ戻った。 |

File Manager、Music Player、Game GearはFEと共通のDRMレンダラーから再ビルドした。パネル回転変数を初期化経路より前で宣言し、NextCommanderのC++ビルドで起きていた `goto` による初期化の飛び越しを解消した。PortMasterはパネル用SDLを使用する。内蔵DSIが縦長のRG-ARCとRGB10 Max 3の経路で有効になる。AppsのRetroArchで指定するGLESは起動時の一時設定。

## 周辺機能

- Music Playerを開いたまま `mem` / `s2idle` に入り、12秒のRTCで復帰した。boot IDとMusic PlayerのPIDは同じで、USB ADBが再接続した。再生終了後にスリープへ入ったため、復帰後はAで再度再生し、同じプロセスで内蔵PCMが進むことを確認した。
- 輝度の `START＋右／左` で設定が `10 → 11 → 10`、バックライトが `28 → 39 → 28` と変化した。
- 音量ボタンで実行時の音量が `8 → 9 → 8` と変化した。
- SD2の読み取り専用チェックでは、FATのダーティビットと、ルートディレクトリにだけ存在するボリュームラベルを検出した。チェック後はSD2の読み書きマウントに戻った。
- スリープ復帰後、保存済みSSIDへの自動再接続を確認できなかった。USB ADBは復帰した。通常再起動でもWi-Fiのアソシエーションを繰り返す状態が再現した。
- HDMIとUSB DACは接続されていなかった。RG-ARC-Dは今回の試験対象外。

組み込み版SYSTEMは `88e8591944f18ba1c3275e36f8d5884eed87fce1ac173825a4b1ad5040a89a02`。Dockerで生成し、ADBで転送して試行起動した。p5とSD2の読み書きマウントを確認し、既存TF1の既定SYSTEMに設定した。
