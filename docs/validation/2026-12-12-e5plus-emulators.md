# GameMT E5 Plus 共通ユーザーランド試験

[専用試験SD](2026-12-12-e5plus-inventory.md) の初回起動後に実施。Linux 4.19.219+。
実機のFEからNESと既定のN64を起動。それ以外はFEを一時停止して搭載済みの起動スクリプトを使用した。
すべてp5のRomsから読み込み。試験後はFEに復帰。SDの焼き直し、OS更新、電圧変更なし。

## 入力・音量

- 実ボタンのFNはBTN_MODE (316)。L3・R3は317・318、十字キー上下左右は544〜547。
  A/B/X/Yは305/304/307/308、L1/R1/L2/R2は310/311/312/313、SELECT/STARTは314/315。
  L2は再試験で2回とも検出。
- retrogame_joypadの左はABS_X/Y、右はABS_Z/RZ。4軸とも−1800〜1800、解放後0。
  各ゲーム内でのアナログ操作は未検証。
- 音量−を2回、＋を1回の再試験でadc-keysから114、114、115を検出。
  音量サービスが開いている入力は電源とゲームパッドだけ。adc-keysに−と＋を再送しても、
  FEとゲームの両方で設定値は8→8→8。サービスの入力デバイス選択に対応が必要。

## 映像と音声

FEは横長。DRMの表示中の720×1280バッファをFEと同じ方向で読み出したところ、
下表の全経路でゲームが90度横倒しだった。表示できたメニューも同様。
縦画面内にゲームが縮小されており、横持ち時の正しいアスペクト比は未合格。
FE用の機種分岐だけでは各エミュレータの描画経路に反映されない。

| 経路 | ソフト | FN後のメニュー画像 | 音声の短時間観測 |
|---|---|---|---|
| RA QuickNES | Binary Land | 確認 | 2秒でXRUN検出なし |
| PicoArch gpSP | Super Mario Ball | 確認 | XRUN検出なし |
| PPSSPP 2.0 MaliSX2 | MARIO_FUSION | 確認 | XRUN検出なし |
| DraStic | マリオカートDS | 2回ともゲーム画面のまま。要再調査 | XRUN検出なし |
| YabaSanshiro Pirry | Burning Rangers | 確認 | XRUN検出なし |
| RA Flycast 2021 MaliSX2 | Crazy Taxi | 確認 | XRUN検出なし |
| RA Mupen64Plus-Next MaliSX2 | マリオカート64 | 確認 | 再試験で78サンプル中6サンプルがXRUN、trigger_timeは49種類 |
| RA ParaLLEl N64（FE既定） | マリオカート64 | 確認、実ボタンも利用者確認 | 4秒と追加15秒でXRUN検出なし、内蔵スピーカーの出音を利用者確認 |
| PCSX-ReARMed単体 | Descent | 確認 | XRUN検出なし |

FNは実キーと同じイベントを送信。DraSticはメニュー入力と画面合成のどちらで問題があるか未確定。
音声は原則4秒間、約50msごとにALSAの状態を観測。XRUNのサンプル数は音切れ回数とは異なる。
起動・タイトル付近の試験であり、同一場面の性能比較、ゲーム全編の聴感、スリープ復帰は未試験。

## CPUと接続

4コアオンライン。上記試験のarmclk観測値は全て1416 MHz。
cpufreq-dtが初期化待ちで、policy0なし。N64とDCではCPUポリシー設定不可の警告、
カーネルではrockchip-dmcのCPU policy NULLを確認。
測定中の最高温度は約48.3℃。CPU周波数制御と音切れの因果は未確定。
終了後もOTGのUSB ADBはconfigured、Wi-Fiはup。
