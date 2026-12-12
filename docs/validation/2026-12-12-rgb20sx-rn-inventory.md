# RGB20SXのplumOS-RN実機調査

2026年12月12日、起動中のPowkiddy RGB20SXにSSHで接続して読み取り専用で採取。SDと実機設定は変更していない。

## 共通SDでの機種判定

SARADCチャネル1は64回の読み取りで377〜383。共通SPLではRGB30の基準383（差が15未満）に入り、RGB20 Proの基準245には入らない。I²C0の0x40にはFAN53555があり、カーネルログはOption 8、Rev 1。RGB30 r2と同じ組み合わせなので、ADCだけでRGB20SX専用の起動経路を追加するとRGB30も巻き込む。現行U-Bootは0x40のレジスター0x03が0x88ならRGB30 r2用DTBを選ぶ。この判定自体は本機の共通SD起動時に要確認。

RN配布のRGB30とRGB20SXのDTBをソートして比較した。機種名と互換名を除く主な差はCPUレギュレーター（RGB30用は0x1c、RGB20SX用は0x40）と、RGB20SXに追加されたSARADCチャネル0のMODEキー。既存の共通SDのRGB30 r2用DTBはこのキーをF12として定義する。まず既存経路のまま起動を試し、入力イベントを実測してから追加の判定が必要か判断する。物理FNの有無や結線はDTBだけで判断しない。

## RNの実測値

| 項目 | 内容 |
|---|---|
| OS | plumOS-RN 20241121、Linux 6.11.4 aarch64、U-Boot 2024.10。PID 1はsystemd |
| ブート | TF1のp1が /flash、p2が /storage。extlinuxは /KERNEL と /rk3566-powkiddy-rgb20sx.dtb を明示指定 |
| 表示 | DSI 720×720、DRM表示値61 Hz（37 MHz、水平総数814、垂直総数749）。powkiddy,rgb30-panel、panel-sitronix-st7703。バックライト上限255 |
| 入力 | rocknix-singleadc-joypad、ABS_X/Y/RX/RYは各−1800〜1800、fuzzとflatは32。音量はgpio-keys-vol。MODEとjoypadの両方がBTN_MODEを定義 |
| 音声 | HDMIとrk817ext。Playback MuxはHP、選択肢はHPとSPK。rk-headsetのextconは見つからず |
| 無線・USB | RTL8723DS（024C:D723）。USBデバイスコントローラーはfcc00000.usb、採取時は未接続 |
| 性能 | CPUは4コアオンライン、最大1.8 GHz、GPU最大800 MHz。受動冷却の最初のしきい値はCPU 83℃、GPU 80℃。mem_sleepはdeep |
| 未確認 | 共通SDの起動、実ボタン、スティックの方向、音声、SD2、ADB、スリープ復帰 |

RGB20 ProのRN保存分とKERNEL、カーネル設定、Mali・joypad・無線・USB関連7モジュールのSHA-256が一致。TF1先頭16 MiBの差は先頭1,196バイト以内の20バイトだけで、DDR初期化・SPL・U-Boot FITの領域は一致した。配布DTBのSHA-256は `2ac688833f9c7365a6903d0970dc50044d6e501d5146326bfa97dc1ed5f605f9`。SD先頭領域と実行中FDTなどの実機データはローカルにのみ保管した。
