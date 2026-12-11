# GKD mini PLUSのエミュレータと入力

2026年12月11日（JST）。GKD mini PLUS純正カーネルで起動する試験SDを使用した。ADBで起動ファイルとランチャーを更新し、SDの再書き込みは行わなかった。再起動後もUSB ADBで接続できた。試験ROMはTF1の利用者領域（p5）に配置した。

## FNキー

実機の右FNは入力コード704、左FNは316だった。GKD Bubbleと共通のDTオーバーレイをmini PLUSのブートスクリプトから適用した。再起動後は右FNが316（BTN_MODE）、左FNが704になった。通常のFEからタイトルを選び、実機の内蔵パッドと同じ入力イベントを送ってメニューの表示を確認した。

## 十字キーと左スティック

RG ARCで使っているRetroArchの割り当てをmini PLUSにも適用した。対象はN64とFlycastの各コアで、十字キーの方向を左スティックにも送る。利用者のゲーム別、フォルダー別、コア別リマップや既存のスティックボタン指定を優先する。

純正ドライバーから、物理スティックのない本体でもADC軸が報告されていた。計測では十字キーを押しても左軸がほぼ中立付近（X=-528、Y=565）に留まっていた。mini PLUSでボタンの既定割り当てを追加する場合に、その方向のADC軸を無効化した。既定のParaLLEl N64とFlycast 2021 MaliSX2の通常ランチャーを通した入力計測で、4方向の左スティック値がそれぞれ最大値（±32767）まで変化し、解放時に0へ戻ることを確認した。デジタル方向入力も同時に届いた。

## 表示・音声

PPSSPP 2.0のVulkan起動時に、カーネルのディスプレイコントローラーでIOMMUエラーが発生した。GKD Bubbleで使っているプライマリプレーンの補正をmini PLUSにも適用した。補正後はPPSSPP 2.0と1.20.4の両方でゲーム画面とメニューが表示され、試験中に同じIOMMUエラーは再発しなかった。Vulkan版RetroArchにも同じ補正を適用した。

| FEから起動した経路 | 実機で確認した内容 |
|---|---|
| NES — RetroArch／QuickNES | 『Binary Land』のゲーム画面、右FNでQuick Menuが開くこと、左FNでゲーム画面が続くことを確認。 |
| GBA — PicoArch／gpSP | 『スーパーマリオボール』の起動画面、右FNでPicoArchメニューが開くこと、左FNで起動が続くことを確認。 |
| N64 — RetroArch／ParaLLEl N64 | 『マリオカート64』のレース中に十字キーで左右へ操舵できた。右FNでQuick Menuも表示できた。 |
| ドリームキャスト — RetroArch／Flycast 2021 MaliSX2 | 『Crazy Taxi』の走行画面、十字キーによる操舵、右FNで開くQuick Menuを確認。 |
| PSP — PPSSPP 2.0／MaliSX2 Vulkan | 『Mario Fusion』のゲーム画面と右FNで開くメニューを確認。 |
| PSP — PPSSPP 1.20.4／MaliSX2 Vulkan | 『Mario Fusion』のタイトル画面と右FNで開くメニューを確認。 |

音声は各経路の内蔵スピーカー向けPCMがRUNNINGで、再生位置が進むことを確認した。実際に聞こえる音や音飛びの有無はこの試験では判定していない。ここでの結果はmini PLUS専用試験SDのもので、共通配布IMGおよび全コア・全タイトルの動作は試験範囲外。

[mini PLUSのブートスクリプト](../../prototype/boot-system/gkd-mini-plus-boot.cmd) · [GKDの入力オーバーレイ](../../prototype/gkd-bubble-input-overlay.dts)

## 内蔵スピーカーの無音

利用者から無音の報告を受け、FEから起動していたRetroArch／gpSPの『スーパーマリオボール』で再調査した。PCMはRUNNINGで、再生位置は進行していた。RK817のミキサーは `Playback Path=SPK` だった。同じゲームとプロセスのまま `SPK_HP` に変更すると、利用者が内蔵スピーカーから音が聞こえることを確認した。[従来のmini PLUS版での調査記録](https://github.com/game-de-it/plumOS-mini-PLUS/blob/76a4d43ad5d88ec5449016234edabf9b1a2b1850/docs/validation/2026-10-21-mini-plus-sd2-rom2-emulator-audit.md#nes-audible-audio-correction)

mini PLUSのスピーカー経路に `SPK_HP` を指定し、ヘッドホン出力にはカーネルが提供する `HP` を指定した。起動時の音声監視とランチャーの音声初期化で同じ設定を使う。DockerのSYSTEM生成ではキャッシュ済みのSYSTEMを使う場合も、現在の音声ルーティングを取り込む。

実機ではゲームを続けた状態で修正版の音声監視を起動し、`SPK_HP` とPCMの進行を再確認した。修正版SYSTEMをDockerで作成し、ADBで転送した。SD上でSHA-256を照合し、既存の試験起動機能で次の起動に指定した。この時点で実機の再起動は保留した。
