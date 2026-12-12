# RGB20 Proの代表エミュレータ試験

2026年12月12日（JST）。共通SDをRGB20 Proで起動し、USB ADB経由で操作した。テストにはTF1のp5にあるROMを使い、通常のフロントエンドから起動した。内蔵DSIは1024×768、CPUガバナーは通常のOndemand。ボタンとスティックの試験では `retrogame_joypad` の入力イベントを送信した。

## 起動時に見つかった問題

NESの最初の起動は、RNのALSAカード `rk817ext` とミキサー `Playback Mux` を従来のRK817用処理が認識できず、音声初期化で終了した。RGB20 ProのRN経路で既存の音声ルーターに `rk817ext` を渡し、RNのDTBが使うHPOL/HPORを `Playback Mux=HP` で選ぶようにした。

音声初期化を修正した後は、OpenGL ESの初期化が `/dev/mali0` の欠落で失敗した。起動中のカーネルとSHA-256が一致するplumOS-RN 20241121の配布物からMali kernel DDK r51p0-00eac0を取り出した。モジュールのSHA-256は `d962dc6321e7fbe022495dd35a56e20265096f8a3a549c301563312dce76bfea`、vermagicは `6.11.4 SMP preempt mod_unload aarch64`。RGB20 Proの起動時にだけロードするよう、共通IMGのSYSTEM組み立てへ追加した。[RN配布版](https://github.com/game-de-it/plumOS-RN/releases/tag/20241121) · [RNのカーネルモジュール用レシピ](https://github.com/game-de-it/plumOS-RN/blob/20241121/packages/kernel/drivers/mali-bifrost/package.mk)

## 実機結果

| 経路 | 試験結果 |
| --- | --- |
| NES — RetroArch／QuickNES | 『Binary Land』のタイトル、STARTでステージ開始、SELECT＋BのQuick Menu、終了後のFE再表示を確認。 |
| GBA — PicoArch／gpSP | 『スーパーマリオボール』の起動とゲーム画面、SELECT＋STARTのメニュー、メニューからの終了を確認。試験用のROM別コア選択は確認後に既定の継承へ戻した。 |
| N64 — RetroArch／ParaLLEl N64 | 『マリオカート64』のタイトルとデモ走行、STARTでゲーム選択画面へ進むこと、SELECT＋BのQuick Menuを確認。実際のレース中の操舵は未確認。 |
| ドリームキャスト — RetroArch／Flycast 2021 MaliSX2 | 『Crazy Taxi』を既定のVulkan経路から起動。モード・運転手を選択し、走行画面とステアリング、SELECT＋BのQuick Menuを確認。 |
| PSP — PPSSPP 2.0／MaliSX2 | 『Mario Fusion』をEBOOT.PBPから起動。タイトル、ゲーム開始、SELECT＋STARTのポーズメニュー、終了を確認。 |

各経路で内蔵のALSA PCMが `RUNNING` となり、再生位置の進行を確認した。測定はカーネルから取得したPCM状態による。スピーカーの実音や長時間プレイ時の音飛び、FPSは別途確認が必要。

PPSSPP 2.0の既定の `AudioBufferSize=256` では、ゲーム起動直後にALSAの `-EPIPE` からの復旧を2回記録した。ゲーム開始後の約1.75秒のPCM採取では位置が連続して進んだ。起動時を含む音声の連続性は未解決。N64でも最初の採取区間でPCM位置のリセットを1回観測したが、追試区間では連続して進んだ。

ドライバーを含むDockerビルドのSYSTEM `b7af0e26c977036410e7abbc9e51467414486352ec1d43cd3d4075e47293e369` を既存のSDに試験適用し、再起動時に `mali_kbase` が自動で読み込まれることを確認した。先に修正したUSB ADBの自動復旧も再度動作し、p5とFEが復帰した。このSYSTEMからNESを起動し直し、PCMと終了後のFEを確認した。PPSSPPのアンダーラン計測とN64のゲーム選択画面もこのSYSTEMで確認した。検証を終えたSYSTEMを既定に設定し、FEへ戻した。
