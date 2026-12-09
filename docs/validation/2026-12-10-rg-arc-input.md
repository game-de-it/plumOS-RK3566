# RG ARC-S エミュレータ入力の再試験

## Mupen64Plus＋GLideN64単体版

前回のRG ARC-Sの確認は描画とPCM出力までだった。修正前の実機ログでは
SDLが内蔵パッドを1台検出していたが、`retrogame_joypad` の自動設定が
見つからず、コントローラー1がキーボードにフォールバックしていた。

実機で使用するSDL2で内蔵パッドのボタン番号を照合した。RG ARCのDTモデルに
専用の設定を追加し、十字キーをN64のControl StickとD-padに、印字どおりの
A/BをN64のA/Bに、残りの4つの表面ボタンをCボタンに割り当てた。
RG353Mの設定は既存のボタン番号と軸を維持した。

Wi-Fi SSHで既存SDのランチャーを更新し、フロントエンドから『マリオカート64』を
起動した。ログでSDLジョイスティック0をコントローラー1として使用していることを
確認した。本体内蔵パッドと同じevdevイベントを送り、STARTでモード選択へ進み、
Aで決定し、十字キーの右でキャラクター選択がマリオからルイージへ移ることを
DRMキャプチャで確認した。SELECT＋STARTでフロントエンドへ戻った。
Dockerで更新後のランタイムを検証し、210個のFE経路と単体版ランチャーの
コンポーネントチェックサムが一致した。

## ほかの起動経路

SD2の既存ROMを使い、通常のエミュレータランチャーを実機で起動した。
START、A、方向キー、メニューキーを送った前後の画面を比較した。
ゲーム内の反応とエミュレータメニュー内の反応は、下表のとおり確認範囲が異なる。

| 起動経路 | 確認できた入力 |
| --- | --- |
| RetroArch・FC、GB、GBA、メガドライブ、Game Gear | クイックメニューを開き、項目移動。FC『Binary Land』でSTART後のゲーム画面、Game Gear『Columns』でゲームモード選択を確認。 |
| RetroArch・MAME 2003+、MAME 2010 | 『Double Dragon』でクイックメニューと項目移動。 |
| RetroArch・Flycast、Flycast Xtreme、Flycast 2021、Flycast MaliSX2、Flycast 2021 MaliSX2 | 『Crazy Taxi』を使ってクイックメニューと項目移動。 |
| RetroArch・PCSX-ReARMed、SwanStation MaliSX2 | 『RUNABOUT-2』を使ってクイックメニューと項目移動。 |
| RetroArch・ParaLLEl N64既定版、ParaLLEl N64 Vulkan、Mupen64Plus-Next GLES | 『マリオカート64』を使ってクイックメニューと項目移動。Mupen64Plus-Next MaliSX2のゲーム内十字キーは前回の確認記録を参照。 |
| RetroArch・YabaSanshiro、Beetle Saturn | 『Burning Rangers』を使ってクイックメニューと項目移動。Beetle Saturnは日本版BIOSを試験用ディレクトリに用意して再試験した。 |
| PicoArch・gpSP | 『マリオカートアドバンス』でタイトルから1P選択へ進んだ。 |
| DraStic | 『マリオカートDS』のゲームメニューとエミュレータメニューで入力による画面変化を確認。 |
| 単体版YabaSanshiro、Pirry | FNでエミュレータメニューを表示し、項目移動を確認。 |
| PPSSPP MaliSX2／OpenGL ES | 『Mario Fusion』でFNメニューを開き、方向キーでフォーカスを移動。 |
| PCSX-ReARMed単体版、ARMSX2 | FNメニューを開き、方向キーでフォーカスを移動。 |
| OpenBOR | 『Crisis Evil 1』でタイトルからモード選択へ進んだ。 |
| Pyxel | 『Dungeon Antiqua』でタイトルメニューからゲーム内メニューを開閉した。 |

`RA: PARALLEL-N64 GLES` と `RA: ARES N64` は『マリオカート64』を使って
再試行した。どちらも内蔵パッドを列挙したが、DRMから取得した画面で
入力による応答を判定できず、合格扱いにしていない。
RG ARC-D、レース中の操舵、各コアの全ゲーム・全ボタンの組み合わせは未確認。
