# RGB20 Proのエミュレータメニュー

2026年12月12日（JST）。既存の共通SDでRGB20 Proを使用。DockerでSYSTEMを再梱包し、USB ADBからSHA-256を照合して起動候補に追加した。最終SYSTEMのSHA-256は `d65dbd4eb1d8c3a985d6451215a47959074f5e6074a0385eb19484fa11b4e42c`。OSの表示は `0.2.3`。起動後に同じハッシュが選択され、FE・USB ADB・p5の読み書きマウントを確認した。確認後にそのSYSTEMを実機の既定に設定した。試験は通常のFE経路から起動し、内蔵パッドと同じevdevに操作を送り、実機のDRM走査バッファで確認した。

## 修正

- PicoArchと対応単体版のFN変換にはRGB20 Proが含まれていたが、DraSticのSDLが処理するSELECT＋STARTの対象から漏れていた。RGB30、RK2023、RGB20 Proの設定を共通一覧から生成し、Dockerの新規組み立てと既存SYSTEMの再梱包に適用した。
- DraSticとPCSX-ReARMed単体版でSDLのKMS初期化が失敗した。RGB20 ProのRNカーネルでは、SDLが表示カードを探索した際の一時FDをDRMブローカーが保持すると、描画用FDがDRM masterを取得できなかった。RGB20 Proで単体エミュレータを起動するときは有効なSDLヒント `SDL_KMSDRM_DEVICE_INDEX=0` を設定し、カードを直接選択する。描画用FDのブローカーへの引き渡しは継続する。
- 生成後の検証で発行済みSYSTEMの古いショートカット、DraSticの入力対応を欠くARM32 SDL、KMSカード選択に対応していない描画用SDLを検出する。再適用してもランチャーに処理が重複しないことと、書き換え後のコンポーネントチェックサムを確認した。最終SYSTEMでは212件のFEプロファイル、表示対象のApps、9コンポーネントの成果物検証が通過した。

## 実機結果

| 経路 | 結果 |
| --- | --- |
| DraStic — 『マリオカートDS』 | SELECT先押しとSTART先押しの両方でDraSticのメニューを表示。十字キーで項目を移動し、Bで同じrunnerのままゲームに戻り、`Exit DraStic` で終了コード0とFEへの復帰を確認。スピーカー向けPCMは8回の採取すべてで `RUNNING` となり、再生位置が進んだ。 |
| PCSX-ReARMed単体版 — 『Descent』 | FEから単体版を選んで起動し、タイトル表示後にSELECT＋STARTでメニューを開いた。`Exit` で終了コード0とFEへの復帰を確認。 |
| YabaSanshiro-Pirry — 『Burning Rangers』 | 既定経路で起動し、SELECT＋STARTでメニューを表示。Bで復帰し、内蔵スピーカー向けPCMの進行、オープニングの描画、通常終了でのFE復帰を確認。 |
| OpenBOR — 『Crisis Evil』 | ステージを開始し、SELECT＋STARTで `PAUSE` を表示。十字キーで `End Game` に移動し、通常操作でタイトルへ戻り、`Quit` でFEへ復帰した。 |

単体版Mupen64PlusのSELECT＋STARTはFEへの終了、ARMSX2はポーズメニューというそれぞれの既定を実装から照合した。RetroArch、PicoArch、PPSSPPの既存のRGB20 Pro実機結果も照合した。[代表エミュレータの実機結果](2026-12-12-rgb20pro-emulators.md)

DraSticの表示対策を個別に入れた途中のSYSTEMで、起動後すぐに終了する操作で終了コード137が一度出た。最終SYSTEMで、メニュー表示・復帰を含む試験と起動直後に終了する試験を行い、両方とも終了コード0で、DraSticの作業マウントが片付いた。

RGB30とRK2023の割り当てはビルド時に照合した。今回の実機はRGB20 Proで、他機種での再試験や全タイトルの試験は実施していない。[日英の操作ガイド](../user/operation.ja.md#機種別のエミュレータメニュー)
