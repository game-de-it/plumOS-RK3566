# GameMT E5 Plus 共通SDでの動作確認

[共通起動とRG503での確認](2026-12-12-e5plus-common.md)に使ったSDをE5 Plusへ戻して実施。専用SDの結果は含めない。

## 共通試験IMGでの確認

起動引数は `plumos.boot=e5plus-common`。p5は110.4 GiB、/storage/user にマウント。Wi-Fi接続、OTGでADB、音量8→7→8、START＋左右で輝度28→20→28を確認。入力は本体のevdevに試験イベントを送信した。

以下はFEと同じランチャーを直接起動し、起動・タイトル付近のDRM画像とFNメニューを確認。ALSAの内蔵PCMを約50 ms間隔で4秒ずつ観測。全経路で採取時点はRUNNING。聴感や全編の性能を保証する試験ではない。

| 経路 | タイトル | 画面と操作 |
| --- | --- | --- |
| PCSX-ReARMed 単体 | Descent | 正立、FN、Quit |
| PPSSPP 2.0 / 1.20.4 各MaliSX2・GLES | MARIO FUSION | 4通りで正立、FN |
| PicoArch gpSP | Super Mario Ball | 正立、FN |
| OpenBOR | Crisis Evil | 正立、イントロ後にFN |
| YabaSanshiro-Pirry | Burning Rangers | 正立、FN |
| Flycast 2021 MaliSX2 | Crazy Taxi | 正立、FN |
| DraStic | マリオカートDS | 正立、FN、ゲームへ復帰 |
| Mupen64Plus GLideN64 単体 | マリオカート64 | 正立、専用メニューなし |
| RA Mupen64Plus-Next MaliSX2 | マリオカート64 | 正立、FN |

- PPSSPP 2.0 GLESの初回4秒でtrigger_timeは11種類。再試験のゲーム20秒、メニュー3秒、復帰後12秒は各区間で1種類、388/58/233標本すべてRUNNING。初回の変化は再現せず。
- DraSticはゲーム20秒で390標本RUNNING。メニュー停止中の3秒は58標本が同じXRUN状態。Bで戻り12秒間234標本すべてRUNNING。停止中の状態とゲーム中の音切れは区別した。
- ParaLLEl N64＋マリオカート64でPerformanceを試験。タイトルとFNメニューが正立。22秒間で432標本RUNNING。CPU 1992 MHz、GPU 800 MHz、DMC 780 MHzを確認。終了後はOndemand、GPU下限200 MHz、DMC下限324 MHzに復帰。

## Appsの回転修正

File ManagerとMusic Playerの横倒しを再現。元のSYSTEMではGame Gear FEも含め、パネル補正の古い実行ファイルが残っていた。E5 Plusを含む再構成では3本を自動ビルドする。共通・専用SDの両方で、格納された実行ファイルに機種判定文字列があることを検査する。この検査は描画そのものの確認を代替しない。

Dockerの自動ビルドで212プロファイルと9コンポーネントの検査に合格。新しい検査で旧SYSTEMを拒否し、修正版を受理。修正版SYSTEMのSHA-256は `e7f3685b12a4b89a9fb786513c7382dbc2dfe0d6d793e076d11505be3809dde9`。

## 同じSDでの適用と再試験

ADBでp4にSYSTEMを転送し、SHA-256照合後にboot-systemのtrialで再起動。共通起動引数とp5を維持。3本の正立表示を確認後にkeepで採用し、active・healthy・defaultの一致とpending・nextが空であることを確認。工場版は/flashに残る。既存IMGのファイルそのものは差し替えていない。

- AppsのFile Managerは左右両ペインが正立しQuitで終了。Music Playerは試験WAVを再生しPCMがRUNNING。試験WAVのみ削除。Game Gear FEは4:3で全体が収まり、Columnsの起動、ゲームからの復帰、GGFE終了まで確認。
- FEとColumnsプレイ中の2回、電源メニューからSleepを選択。カーネルのmem（s2idle）に入りRTCで各15秒後に復帰。FEと実行中のRetroArchは同一PID。ゲーム音声はRUNNINGに復帰しFNでQuick Menuを表示。ADBはconfigured、Wi-Fiは復帰直後のdormantからupになりIPv4を取得。復帰後のSDLで左右スティック4軸それぞれ−32768、32767、中央への復帰を確認。
- AppsのPPSSPP 2.0と1.20.4を個別起動。バージョン表示、ゲームアイコン、右側の操作項目とExitからの復帰を確認。Update PortMasterはstableが最新でRC=0。ScrapingでGBAのSuper Mario Ballのボックスアート1件取得。修正前にもRetroArch単独起動、Pyxel SetupのRC=0、PortMasterの初回案内とB→Aでの終了を確認。
- FE一覧からPS2のVirtua RacingをARMSX2＋MaliSX2で起動。ゲーム画面とFNメニューが正立。起動後の10秒間196標本RUNNING。Close Gameから保存なしで終了しFEに復帰。既知の[日本語タイトルの文字欠けと追加パッチの警告](2026-11-29-rg353m-armsx2-malisx2.md)は残る。
- PortsのPlayloadで選択変更、SELECT＋STARTで終了。PyxelのFinardryは日本語タイトルからExitで復帰。両方とも正立、PCMはRUNNING。試験ROMは利用者領域に維持。

## 利用者による実機確認

- イヤホンの抜き差しで音声出力が正常に切り替わった。
- USB DACの抜き差しでも音声出力が正常に切り替わった。
- 実際に音を聞いた範囲で音飛びはなかった。
- 本体の電源ボタンでスリープから正常に復帰した。

## 未確認項目と継続課題

ARMSX2のメニューに表示される日本語タイトルの文字欠けは別途調査する。

SD2修復、全タイトルの長時間性能は未確認。修正版を含むSD全体の再生成・他機種での再試験は未実施。
