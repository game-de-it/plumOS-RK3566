# 操作と音声

[English](operation.md) · [ガイドの目次](README.ja.md)

| 場面 | 操作 |
| --- | --- |
| フロントエンド | 十字キーで移動、`A`で決定・起動、`B`で戻る、`START`でメインメニュー。 |
| フロントエンドでゲームを選択中 | `SELECT`で使用するエミュレータやコアを選択。 |
| Ports・Pyxel | ゲームやアプリごとの操作と終了メニューを使用。 |
| 電源 | 電源ボタンの短押しで電源メニュー。スリープは `Sleep` を選び、電源ボタンの短押しで復帰。カードを外す前は `Shutdown`。 |
| ゲーム中の攻略相談 | 電源を短押し → [Ask Muse](muse.ja.md#プレイ中の画面を見せて攻略相談する)。送信前に画像と質問を確認。Xで音声回答のON／OFF、Bでゲームに復帰。 |
| 音量 | ゲーム中も本体の音量ボタンで調整可能。フロントエンドの `Volume` からも変更できます。 |

## TOPで2048・Mr.Boom・ゲームのないPyxelを隠す

**START → UI Settings → Built-ins On TOP** を `A` で切り替えます。初期設定はONです。

OFFにすると2048とMr.Boomは非表示になり、Pyxelはゲームがあるときだけ表示されます。`Show Empty Systems` がONでも、この3項目には同じ条件が適用されます。Pyxelのゲーム（`.pyxapp` または `.py`）を `Roms/pyxel/` または `Roms/PYXEL/` で追加・削除したら、**START → UI Settings → Refresh TOP** で一覧を更新してください。

`Favorites On TOP` と `Recent On TOP` は個別に切り替えられます。すべての項目が消えて「No systems to show」と表示されても、`START` から設定を開いて表示を戻せます。

## コアを変更する範囲を選ぶ

同じ `SELECT` でも、押す画面で設定の範囲が変わります。

| 変更したい範囲 | 操作 |
| --- | --- |
| そのシステム全体 | TOPで機種にカーソルを合わせて `SELECT` |
| ゲーム1本だけ | ゲーム一覧で対象を選んで `SELECT` |
| このゲームだけTOPの変更が効かない | ゲーム一覧の `SELECT → Default` で `Inherit TOP` を選び、個別指定を解除 |
| TOPの指定を出荷時に戻す | TOPの `SELECT → Default` で `plumOS default` を選択 |

`Cores` は十字キーの左右で変更し、`B` で一覧へ戻ります。既定に戻すときは `Default` の行で `A` を押します。長い名前は少し待つと横に流れます。例えばPSPの1本だけ映像が乱れるときは、ゲーム一覧から `PPSSPP 2.0 OpenGL ES` を選ぶと、他のゲームの設定を変えずに比較できます。変更前にゲーム内でセーブしてください。[通常セーブとステートの違い](storage.ja.md#セーブとバックアップ)

## 機種別のエミュレータメニュー

ゲーム中にエミュレータのメニューを開く既定の操作です。2ボタンの組み合わせは、一方を押したままもう一方を押します。RetroArchの `SELECT＋B` はどちらを先に押しても開きます。

| 機種 | RetroArchのクイックメニュー | PicoArch・PPSSPPなどの対応単体版 | DraStic |
| --- | --- | --- | --- |
| Anbernic RG353M / RG353V / RG503 | `SELECT＋B` または `FN` | `FN` | `FN` |
| Powkiddy RGB20SX / GameMT E5 Plus | `SELECT＋B` または `FN` | `FN` | `FN` |
| Anbernic RG353PS¹ | `SELECT＋B` または `FN` | `FN` | `FN` |
| Anbernic RG ARC-S / RG ARC-D¹ | `SELECT＋B` または `FN` | `FN` | `FN` |
| Powkiddy RGB30 r1 / r2 | `SELECT＋B` | `SELECT＋START` | `SELECT＋START` |
| Powkiddy RK2023 | `SELECT＋B` | `SELECT＋START` | `SELECT＋START` |
| Powkiddy RGB10 Max 3¹ | `SELECT＋B` または `FN` | `FN` | `FN` |
| GKD Bubble | `SELECT＋B` または画面右横の `FN` | 画面右横の `FN` | 画面右横の `FN` |
| GKD mini PLUS | `SELECT＋B` または右側の `FN` | 右側の `FN` | 右側の `FN` |
| Powkiddy RGB20 Pro | `SELECT＋B` | `SELECT＋START` | `SELECT＋START` |

¹ RG353PS、RG ARC-D、RGB10 Max 3は設定上の割り当てです。各ショートカットの実機確認範囲は機種によって異なります。[対応機種と確認範囲](devices.ja.md)

- **PPSSPP**では、2.0と1.20.4の両方で表の操作を使います。MaliSX2とOpenGL ESで共通です。ゲームを開く前にPPSSPP本体を表示するには、フロントエンドの `START → Apps` で起動するバージョンを選びます。
- **YabaSanshiro-Pirry** はRGB30、RK2023、RGB20 Proで `SELECT＋START` を押し、両方を離すとメニューが開きます。押す順番と離す順番は問いません。ゲーム内で一時停止した場合は、メニューを閉じてから `START` で再開してください。
  - ゲームが正常な速度で動作しているか確認できるように、FPS表示の初期値はオンです。現在のPirryでは、メニューで変更したFPS表示とフレームスキップはゲームを終了すると元に戻ります。
  - 自動フレームスキップは、ゲーム別の指定がない場合、RGB20 Proではオン、ほかの機種ではオフです。オンにするとゲームの進行速度を保つために一部の描画を省くことがあります。画面上のFPSが60でも、毎秒60枚表示されるとは限りません。
  - 起動時の設定を変える場合はPirryを終了し、SD1の `/storage/plumos-rk3566/frontend/config/standalone/yabasanshiro-pirry/home/.yabasanshiro/` にあるゲーム別の設定ファイル（例：`Game.cue` なら `Game.config`）のJSONに `"frame skip": true`（自動）または `"frame skip": false`（オフ）を指定します。値に引用符は付けません。項目を削除すると機種の初期値に戻ります。`default.config` の同名項目は参照されません。
  - RGB20 Proではゲームの進行速度と音声を優先し、音声DSPを既定でオフにします。残響効果を使うにはメニューの `Sound Settings → DSP On` を選びます。DSPの手動設定はSDを共有する他機種にも引き継がれます。
- **ARMSX2（PS2）**のポーズメニューは `SELECT＋START` で開きます。FN搭載機では `FN` でも開きます。
- **単体版Mupen64Plus（`SA: MUPEN64PLUS-GLIDEN64`）**では `SELECT＋START` でフロントエンドに戻ります。ゲーム中のエミュレータメニューはありません。

RetroArchの既定では `SELECT＋START` を2回押すとフロントエンドへ戻り、`SELECT＋R` でステート保存、`SELECT＋L` で読み込みます。キー割り当てを変更している場合は、エミュレータのメニューから操作できます。

RG ARC-S・RG ARC-DでRetroArchのN64コア（Mupen64Plus-Next、ParaLLEl N64、ares N64）やドリームキャストのFlycast系を使うと、十字キーが従来の十字キー入力に加えて左アナログスティックを操作します。既存のリマップや明示的なスティックのボタン割り当てがあれば、その設定が優先されます。

RG ARC-S・RG ARC-Dの `SA: MUPEN64PLUS-GLIDEN64` では、十字キーをN64のControl Stickと十字キーに割り当てます。本体の `A`・`B` はN64の `A`・`B`、`X`・`Z`・`Y`・`C` は順にCボタンの上・下・左・右です。`SELECT＋START` でフロントエンドに戻ります。

## DraSticの画面レイアウトを変更して保存する

> v0.2.6の公開版では、設定を変更しても1画面のままになる問題があります。以下は修正版での手順です。

1. Nintendo DSのゲーム中に、[機種別の操作表](#機種別のエミュレータメニュー)の「DraStic」欄にあるボタンでメニューを開きます。
2. **Change Options → Screen orientation** にカーソルを合わせ、十字キーの左右で表示を選びます。

   | 設定値 | 表示 |
   | --- | --- |
   | `vertical` | 上下に2画面を並べます。 |
   | `horizontal` | 左右に2画面を並べます。通常は左がDSの上画面です。 |
   | `single` | 片方の画面を大きく表示します。 |

3. **Change Options** の一番下まで移動し、保存範囲に合わせて次の項目を選びます。
   - **このゲームだけ** — `Exit: save for this game`
   - **全ゲーム共通の初期設定** — `Exit: save for all games`
   - **保存せずに試す** — `Exit without saving`
4. **Return to game** でゲームに戻ります。プレイ中に `R2` を押すと、2画面表示では配置が入れ替わり、1画面表示ではもう一方の画面に切り替わります。

**ゲーム別の設定が共通設定より優先されます。** 特定のゲームだけ共通設定が反映されない場合は、そのゲームを起動し、**Change Options → Delete game-specific config** で個別設定を削除してからゲームを起動し直してください。画面配置以外の個別設定も削除されます。

### DraSticの背景を変更する

背景の変更に対応したビルドでは、2画面表示の余白は標準で黒です。公開版v0.2.6にはこの機能はありません。

1. **横640 × 縦480ピクセルのPNG画像（4 MiB以下）** を用意します。全機種共通で、画面に合わせて画像を回転させる必要はありません。
2. ゲームを終了し、SD1の **PLUMOS** ドライブの `Images` 内に `DraStic` フォルダを作ります。ROMがSD2にあっても背景はSD1に置きます。[SFTP](network.ja.md)では `/storage/user/Images/DraStic/` を開きます。
3. 共通の画像を使う場合は `background.png` という名前で保存し、ゲームを起動します。配置ごとに変える場合は、同じフォルダに次のファイルを置きます。

| ファイル名 | 使われる配置 | 画像の見える部分 |
| --- | --- | --- |
| `vertical.png` | 上下2画面 | 左右各160ピクセル |
| `horizontal.png` | 左右2画面 | 上下各120ピクセル |
| `background.png` | 配置別の画像がない場合の共通背景 | 選んだ配置の余白 |

画像は画面全体に敷かれ、中央はゲーム画面で隠れます。1画面表示では背景は見えません。配置別の画像が読み込めない場合は共通背景を使い、そちらも読み込めなければ黒になります。黒に戻すには、上記の画像をフォルダから移動してゲームを起動し直します。

## RG ARCのPSP・PS2でアナログ操作を使う

RG ARC-S・RG ARC-Dには物理アナログスティックがありません。PPSSPPとARMSX2では、既定の十字キーはゲーム機の十字キーとして動作します。メニューや決定ボタンが効いていても、アナログ入力を使うゲームではキャラクターの移動や車の操舵に反応しないことがあります。

- **PSP（PPSSPP）** — `ゲームの設定 → コントロール → キーマッピング（入力ボタン設定）` を開き、`軸の入れ替え (切り替え)`（`Axis swap (toggle)`）に空いているボタンを割り当てます。ゲーム中に押すと十字キーでアナログスティックを操作でき、もう一度押すと十字キー操作に戻ります。MaliSX2とOpenGL ESの両方で使えます。
- **PS2（ARMSX2）** — `Settings → Controller Settings → Controller Port 1` で、`Left Stick Up`、`Left Stick Down`、`Left Stick Left`、`Left Stick Right` に本体の十字キーの対応する方向を割り当てます。十字キー自体の割り当ては同じ画面で確認できます。

この手順はエミュレータの設定項目を案内するものです。RG ARCでのアナログ必須タイトルの実プレイは未確認です。

## 表示と音声

RG353Mでは `START` を押しながら十字キーの左右で輝度を調整できます。音量は小さい範囲ほど細かく変化します。

### 音声出力

`START` → `System Settings` → `Audio Output` で選択します。ここでのイヤホンは3.5 mm端子に接続する有線イヤホンです。

| 設定 | 出力先 |
|---|---|
| Auto（既定） | OTG端子のUSB DACを優先します。DACが使えないときや抜いたときは、イヤホンが検出されればイヤホン、それ以外は内蔵スピーカーに切り替えます。 |
| Headphone | 有線イヤホン専用です。USB DACには切り替わりません。イヤホンが検出されない間はゲームの音声をミュートします。抜いた直後に再生待ちの音が一瞬聞こえる場合があります。 |
| Speaker + Headphone | スピーカーと有線イヤホンから同じ音を出します。USB DACには切り替わりません。イヤホンを挿してもスピーカーから音が出るため、先に音量を下げてください。 |

| 機種 | 選択できる項目 |
|---|---|
| RG353M、RG353P系、RG353V系、RG503、RG ARC系 | Auto、Headphone、Speaker + Headphone |
| RGB30、RGB10 Max 3、GKD Bubble、GKD mini PLUS | Auto、Headphone |
| RK2023、RGB20 Pro、その他の機種 | Auto |

起動時にイヤホン検出とミキサーの機能を確認し、表のうち利用できる項目だけを表示します。旧設定の `Speaker` と `USB DAC` は `Auto` として扱います。SDを別の機種に移した場合も、その機種で使えない設定は `Auto` になるため、スピーカーから音が出ることがあります。

表示言語は `START` → `System Settings` → `Language` で変更できます。

### RetroArchのシェーダー

1. FEからRetroArchのゲームを起動し、FNまたは `SELECT + B` でQuick Menuを開きます。
2. `Shaders → Load Preset → Libretro` を開きます。`Video Shaders` がOFFならONにします。
3. 例えば `crt → crt-pi` を選び、ゲームに戻ります。次回も使う場合は `Manage Presets` で `Save Game Preset`（ゲームごと）または `Save Core Preset`（コアごと）を選びます。

標準の設定ではOpenGL ESでGLSL（`.glslp`）、MaliSX2 VulkanでSlang（`.slangp`）が開きます。プリセットの選択にダウンロードや設定ファイルの作成は不要です。高負荷なものや、GPUの機能により動作しないものもあります。手動で変更したシェーダーディレクトリは維持します。

#### 任意の起動時設定

SD1の利用者領域で、`Roms` と同じ階層に `Shaders` を作ります。下表のファイルを作り、内容を1行で保存してから、FEで対象システムのゲームをRetroArchで起動します。

| ファイル | 内容 |
| --- | --- |
| `Shaders/gba.txt` | `gba-native-lcd/gba-reflective-v2.slangp` |
| `Shaders/gb.txt` | `mgb-native-lcd/mgb-grain-fade.slangp` |
| `Shaders/sfc.txt` | `crt/crt-pi.slangp` |

`.slangp` はMaliSX2 Vulkan、`.glslp` はOpenGL ESで起動します。同梱のGBA・GBプリセットは、拡張子だけで両経路を切り替えられます。GBA版は固定照明で動作します。追加のCRTプリセットなどは、参照するシェーダーと画像も元のフォルダ構成のままコピーしてください。設定ファイルを削除すると、次回起動からそのシステムの既定の表示に戻ります。

## ゲームの速度と発熱を調整する

TOPでシステムを選ぶか、一覧でゲームを選んで `SELECT` を押します。`CPU governor` の行で左右を押して変更します。

| 設定 | どんなときに使うか |
| --- | --- |
| Ondemand（既定） | 通常はこちらを使います。負荷に合わせて動作周波数が変わります。 |
| Performance | 処理の重い場面を比較するときに使います。ゲーム中だけ、制御できるCPU・GPU・メモリに機種ごとの上限を要求し、終了時に元の設定へ戻します。発熱や消費電力が増えることがあります。 |

温度保護が働くと、Performanceでも速度が下がります。RGB20 Proの標準電圧では、CPU温度が65℃に達すると段階的に制限します。下の低電圧設定は本体全体に効く別の設定です。動作が安定している場合は変更する必要はありません。

## RGB20 ProのCPU低電圧設定

1. `START → System Settings → CPU Undervolt` を開きます。
2. 左右で `OFF`（標準）、`L1`、`L2`、`L3` を選び、Aで保存します。まずは電圧の下げ幅が小さいL1から試してください。
3. 本体を再起動します。`Active` は現在、`Next boot` は次回起動時の設定です。標準に戻す場合もOFFを保存して再起動してください。

低電圧設定はOS全体に適用されます。L1〜L3で起動したときだけ、PerformanceではCPUとGPUに最高クロックを要求し、温度制御をカーネルに任せます。CPUの温度制御開始は70℃のままです。OFFとOndemandでは従来の段階制限が働きます。

**個体によってはフリーズや起動失敗が起こります。** 起動できない場合は電源を切り、PCで起動用SDのブートパーティションを開きます。`plumos-rgb20pro/extlinux.conf` をコピーして `boot/extlinux/extlinux.conf` を置き換えると、次回は標準電圧で起動します。元のファイルは残してください。

## RGB20SXのCPU低電圧設定

`START → System Settings → CPU Undervolt` で左右を押し、`OFF`（標準）、`L1`、`L2`、`L3` から選んでAで保存します。`Active` は現在の設定、`Next boot` は次回起動時の設定です。変更後は本体を再起動してください。

RGB20SXと判定した後、FEの起動前にCPUの電圧設定を適用します。FE、Ondemand、Performance、ゲーム終了後も同じ設定が続きます。RGB30 r1・r2ではこの設定は適用されません。

**個体差によりフリーズや起動失敗が起こり得ます。** まずはL1から試してください。起動できない場合は電源を切り、PCで起動用SDの `KERNEL` と同じ階層に空ファイル `RGB20SX-UV-OFF.TXT` を置いてください。このファイルがある間は標準電圧で起動します。FEでOFFを保存してシャットダウンしてからファイルを削除してください。
