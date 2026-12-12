# GameMT E5 Plus の表示・入力・電源管理

[修正前の試験](2026-12-12-e5plus-emulators.md)と同じ試験SDを使用。内蔵ストレージには書き込まない。

## 表示と入力

- 物理走査は720×1280。横持ちの論理座標は1280×720。FEと同じ90度の回転を表示処理に追加した。反対方向のRGB10 Max 3、RG-ARCの6ボタンやスティックなしの設定は流用しない。
- 音量の実入力はadc-keysの114と115。E5 Plusのモデル名を確認してからデバイス名で選択する。event番号には依存しない。
- DraSticはretrogame_joypadを開いており、マリオカートDSのゲーム内メニューで316を送ると設定メニューが開き、Bでゲームへ戻った。起動直後の一度の画像でFNの成否を判定しない。入力設定の変更なし。
- 初回の一時差し替えではDraSticの実行ディレクトリが別のoverlayになり、runner単体へのbind mountでは回転を確認できなかった。SYSTEM組み込み後の試験と区別する。

## CPU電源

純正DTBが指定するI²Cバス0の0x1cではレジスタ3の読み出しに失敗。0x40では0x88を取得し、既存のRGB30用FAN53555判定と一致した。温度保護とCPUの動作点は変更しない。

試験SDビルドは純正DTBが既定。実測した基板向けの別DTBは
`PLUMOS_E5PLUS_CPU_REGULATOR=fan53555` を指定した場合のみ生成する。
純正DTBのSHA-256、モデル名、cpu-supplyの参照をチェックし、元ファイルも残す。
この指定は他の基板への自動判定ではない。

## スリープ

純正DTBで標準のplumos-safe-shutdownを使用。ADBシェル直下ではUSB切断時に復帰処理のログが途切れ、Wi-Fiがdownのままになった。端末側でsetsidを使ってUSBセッションから切り離し、mem（s2idle）で再試験。RTCを12秒に設定し、12秒後にresumedを記録。FEのPIDは同じで、ADB再接続とwlan0のupを確認。電源ボタンによる復帰は未試験。

## SYSTEM組み込み後

Dockerで共通ランタイムを再構成し、212プロファイル、表示対象Apps、9コンポーネントの検査を通過。旧DraSticの配布URLは404だったため、保存済みの同一リビジョン（b88e6b75）のパッチ適用済みソースからrunnerを再コンパイルした。PPSSPP 1.20.4も既存のソースキャッシュを使用。新規環境からの全ソース取得は未検証。

SYSTEM SHA-256 は `616e53172c15876df21543813720eb41fe87850885051e77b53471cca255d12c`。
ADBでp4に転送して照合。比較用のbind mountが残り初回の再起動要求は安全にキャンセルされた。解除後の試験起動でactiveとhealthyが一致し、動作確認後にkeepでdefaultも一致。p5は/storage/userに読み書き可能。純正DTBを使用し、CPUは4コア、armclk観測値1416 MHz、policy0未登録。

FEの起動スクリプトを使用。画面はDRMの表示バッファを横持ち方向で確認し、FNは実測した316を送信。音声は各4秒、約50ms間隔でALSAを観測。ゲーム全編の速度や聴感は未評価。

| 経路 | 表示とFN | 音声 |
|---|---|---|
| DraStic | 正立、ゲーム開始後のメニューも正立。実行中のrunnerのハッシュを照合 | XRUN観測なし |
| PPSSPP 2.0 / 1.20.4 Vulkan | 両方正立。1.20.4はFNの1秒後に黒、再試験で4秒後にメニュー確認 | XRUN観測なし |
| ParaLLEl N64 | 4:3で正立、メニュー確認 | XRUN観測なし |
| PicoArch gpSP / Pirry / Flycast 2021 MaliSX2 | 正立、メニュー確認 | XRUN観測なし |
| Mupen64Plus-Next MaliSX2 | 起動ロゴとメニューの向き確認 | 78標本中13標本でXRUN。GPU 800 MHz。原因未確定 |

PCSX-ReARMed単体は同一のSDL2を一時適用した段階で画面とメニューを確認。ARMSX2、OpenBOR、Pyxel、PortMaster、Mupen64Plus単体はソースまたはパッケージ確認のみ。音量キー相当入力でFE・DraSticとも8→7→8。

修正版でもmemからRTCで12秒後に復帰。FEは同一PID、十字キー相当入力でNES→FDS→NES、音量8→7→8、Wi-Fi復帰、USB ADB再接続を確認。
