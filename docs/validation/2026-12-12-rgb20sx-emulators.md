# RGB20SX 代表エミュレータの実機試験

[機種判定修正後の共通SD](2026-12-12-rgb20sx-common-sd.md)を使用。TF1のp5にあるゲームを通常のFEから起動した。720×720のDRM出力を取得し、内蔵RK817のALSA再生位置を確認。入力は前回の実ボタン測定に合わせて実機のretrogame_joypadに送った。

| FEからの起動経路 | タイトルと確認場面 | 表示 | 内蔵PCM | FN単押し |
| --- | --- | --- | --- | --- |
| RA / Flycast 2021 MaliSX2 | Crazy Taxi、運転手選択から走行 | 720×540 | 48 kHz | Quick Menu、復帰後も可 |
| PicoArch / gpSP | Super Mario Ball、起動ロゴ | 約720×480 | 48 kHz | PicoArchメニュー |
| DraStic | マリオカートDS、メインメニュー | 720×540、単画面 | 44.1 kHz | DraSticメニュー |
| PPSSPP 2.0 / MaliSX2 | Mario Fusion、タイトルと設定 | 720×408 | 44.1 kHz | ポーズメニュー |
| PCSX-ReARMed 単体 | Descent、起動映像 | 4:3枠 | 48 kHz | PCSXメニュー |
| YabaSanshiro-Pirry | Burning Rangers、起動ロゴとオープニング | 720×540枠 | 44.1 kHz | Pirryメニュー |
| RA / ParaLLEl N64 | マリオカート64、ゲーム選択、ルイージサーキット | 720×540 | 48 kHz | Quick Menu |

各画面は正立し、左右やメニューの欠けは見られなかった。映像内の黒帯は表示枠と区別した。GBAのROM別指定は試験後に既定の継承へ戻した。全経路で2chのPCMがRUNNINGとなり再生位置が進んだ。実音の聴取や長時間の連続性を保証する試験ではない。

## 入力とスリープ

- 左X/Y、右X/Y（ABS 0/1/3/4）に個別に±1700を送信。SDL2の軸0/1/2/3がそれぞれ−30948、30947となり、他軸は中立の−1を維持。RAの左右軸割り当ても一致。マリオカート64では左スティックで1Pから2Pへ移動し、1Pへ戻してレース中の操舵も確認した。右スティックはSDL入力までで、右スティックを使うゲーム内の動作は未確認。
- Crazy Taxiのプレイ中に電源メニューでSleepを選択。mem（s2idle）に入りRTCで14秒後に復帰。カーネルの成功回数が0から1に増えた。復帰前後のRetroArchのPIDは同一。走行画面、入力、FN、音声再生位置、ADB、Wi-Fiリンクの復帰を確認した。電源ボタンでの手動復帰は未試験。

## N64の音声

Ondemand、48 kHz、遅延設定64 ms、3072フレームのまま比較。最初のPCM再生から4秒×7区間、約30 msごとにALSAの状態を採取した。XRUNは観測サンプル数であり、耳で聞こえた音切れの回数ではない。

- 標準alsaはXRUNを30サンプル検出。デモ走行やコース選択でも発生した。停車中にDMC下限を324→780→324 MHzで比較したが、各16秒でXRUNはいずれも0サンプルだった。DMC変更は採用しなかった。
- alsathreadの比較ではXRUNと区間内のtrigger_time変化がともに0。比較時にRAの設定保存で共通設定が書き換わったため元のalsaへ戻した。Dockerビルドでは機種判定結果がRGB20SXかつコアがparallel_n64のときだけ、一時設定を使って音声ドライバーを変更する。タイトル名による分岐はない。

## 修正後の確認

Dockerの共通SYSTEMビルドでFE 212プロファイルとApps、同梱9部品の検査を通過。SYSTEMのSHA-256は `66309eb825db070bb7b4c63077198e8f8542fe2ac67c2bfc4a7611f5763a70fc`。SDを焼き直さずADBから転送して検証し、trialで再起動した。

- 通常FEから再度マリオカート64を起動。Ondemandのまま、一時設定とalsathreadの適用を確認。28秒間の再測定でXRUNも各区間内のtrigger_time変化も0。デモ走行、FNメニュー、終了後の一時設定の削除、共通設定のalsa維持を確認。
- 続けてGB『Aretha』をGambatteで起動。720×648、48 kHz・2ch、再生位置の進行とFNのQuick Menuを確認。音声ドライバーの上書きなし。生成されたランチャーの該当分岐をRGB30、RGB20SX、RGB20 Proと3コアの計9通りで模擬検査した。
- Wi-Fiと自動時刻同期も復帰。keepで通常起動用に設定し、active、healthy、defaultの一致を確認。FEのTOPに戻した。N64とGB以外の試験はN64音声修正前に実施した。
