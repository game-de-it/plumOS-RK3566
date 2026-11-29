# RG353MでのARMSX2とMaliSX2

2026年11月29日（JST）。ARMSX2 2.9.7-14-gc727c2d13cのARM64 SDL版をDockerで取り込んだ。元のアーカイブはSHA-256を照合し、デバッグ情報を取り除いた実行ファイルのSHA-256は `4a36e7021eee60ddce50326ef58229f06bb915268eb528a7a06b46d314b17bb8`。フロントエンドをARM64向けにビルドし、SYSTEMへの組み込み直前の段階で200件の起動経路と各コンポーネントのチェックサムを照合した。[公式SDL版](https://github.com/ARMSX2/ARMSX2/releases/tag/nightly-20261128)

MaliSX2 0.6.1とVulkanローダーは既存のPPSSPP用ファイルを参照する。ARMSX2が `VK_KHR_display` で描画先を取得する際、DebianのGBMではDRIドライバーが見つからなかった。ARMSX2のプロセス内でRK3566のベンダーGBMを使うとVulkanDirectのスワップチェーンを作成できた。4.19.172では既存の表示同期ライブラリーも読み込む。描画解像度は1×。この試験のCPUガバナーは `ondemand`。

SDを焼き直さず、v0.2.1のRG353MへADBで適用した。通常のフロントエンドのPlayStation 2一覧から『デスクリムゾンOX』を起動した。日本版BIOSが認識され、実行したディスクのシリアルは `SLPM-62401`。Mali-G52とMaliSX2の読み込み、640×480のVulkanDirect描画、SDLからALSA経由の内蔵スピーカーPCMが `RUNNING` であることを確認した。FN、SELECT＋STARTのそれぞれでARMSX2のメニューを開き、十字キーでカーソルが移動し、ゲームを閉じるとフロントエンドに戻った。既定のメモリーカード2枚が作成された。初回はゲームのELFが動くまで約18秒、キャッシュ作成後の再起動では約4秒だった。

この試験ではゲーム内の起動直後の表示と操作を確認した。プレイ中の速度、聴感での音質、ほかのタイトル・機種は未確認。公式SDL版のメニューでは日本語のゲーム名の一部が欠ける。公式SDLアーカイブには追加パッチ用の `patches.zip` が含まれておらず、ゲーム起動時に対応する警告がログに残る。

## MTVUの既定値と実機比較

従来のplumOS用初期INIでは設定バージョンを先に指定していたため、ARMSX2の初回設定で4コア機に適用される `vuThread` が書かれず、実行ログは `mtvu=0` だった。RK3566の共通設定でMTVUを有効にし、VU1の処理を別スレッドに移す。既存INIには `vuThread` の指定がない場合にだけ追記する。[Linuxの初回設定](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/pcsx2/VMManager.cpp#L4986-L5010) · [Androidの既定値](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/platforms/android/app/src/main/java/com/armsx2/config/Settings.kt#L117-L125)

RG353Mで『デスクリムゾンOX』の保存済みステートをコピーし、各試行を同じ場面から開始した。内部解像度は1×、MaliSX2 Vulkan、CPUガバナーは `ondemand`、メモリクロック下限は324 MHz。数値は、先頭の約30秒をARMSX2の `PerfLog` が集計したもの。

| 設定 | fps | 計測終了時のEE / VU / GPU負荷 |
| --- | ---: | --- |
| 従来、2試行 | 22.9、22.5 | 100% / 0% / 25〜29% |
| MTVU、2試行 | 36.9、36.6 | 100% / 59〜60% / 26〜27% |
| MTVUとGS描画の並列化 | 35.7 | 100% / 61% / 32% |
| MTVUとIOPスレッドの指定 | 35.7 | 100% / 61% / 26% |

採用した設定はMTVU。平均は22.7 fpsから36.75 fpsに上がった。EEスレッドは引き続き1コアを使い切っている。計測用プロセスではタイムアウトで終了を要求した際にシグナル終了のエラーが出た。各試行の計測値はその前に記録されている。元のセーブステートと計測用コピーは前後でSHA-256が一致した。

修正版をADBで適用した後、フロントエンドの通常経路で `mtvu=1`、640×480のVulkan描画、内蔵スピーカー向けPCMの稼働を確認した。ゲーム内メニューから元のステートを読み込み、実行が再開した。上流はMTVUを使ったステートの安定性について警告を出す。初期設定の生成と、既存INIに明示した `vuThread = false` の保持も確認した。Dockerで200件の起動経路とチェックサム照合を通過した。[ステート処理の警告](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/pcsx2/SaveState.cpp#L185-L192)

## メモリクロックの下限とスレッド配置

MTVUを有効にした状態で、同じステートから約30秒ずつ、各条件を2回計測した。CPUは `ondemand`、メモリは `dmc_ondemand`、内部解像度は1×。ユーザーのステートは計測前後でSHA-256が一致した。

| 条件 | ARMSX2のfps（2試行） | 平均 |
| --- | ---: | ---: |
| 従来の設定、メモリ下限324 MHz | 36.9、36.5 | 36.7 |
| EE、VU1、GSのスレッドを各CPUに固定、メモリ下限324 MHz | 34.9、34.9 | 34.9 |
| メモリクロックの下限を780 MHzへ引き上げ | 39.8、40.6 | 40.2 |

メモリ下限の変更による改善は約10%。計測終了時のEEスレッド使用率は100%、GPUは25〜28%だった。ARMSX2の共通ランチャーに、このセッション中の下限を設定する処理を追加した。ボードが公開する周波数のうち780 MHz以下かつ現在の上限以下で最も高い値を選ぶ。既存のFlycast 2021ランチャーとロックと復元記録を共有し、同時に下限を書き換えない。新規ビルドのFlycast 2021経路も同じ処理を使う。[Flycast 2021の計測](2026-11-29-rg353m-flycast2021-memory-clock.md)

SDを焼き直さずRG353Mへ適用し、通常のフロントエンド経路で起動中は780 MHz、ARMSX2メニューでゲームを閉じてフロントエンドへ戻ると324 MHzであることを確認した。モックでは上限の適用、同時起動、異常終了後に残った記録からの復旧、別の処理が変更した下限の保持、DMCがない機種での起動を確認した。Dockerでは既存のFlycast 2021ランチャーからの再梱包と、共有処理を使う新しいランチャーの組み込みで、それぞれ200件の起動経路とチェックサムの検証を通過した。

## 同じRG353MのAndroid側

Android 11の純正環境で、ARMSX2 `2.9.5-nightly.20261120.1d1c26d8a2` を実行した。『デスクリムゾンOX』は同じ `SLPM-62401`、CRC `26875047`。ゲーム内のセーブ1を読み込むと、plumOS側で計測したステートと同じ壁の崩落場面が表示された。Androidのステートは独自の保存ファイルで、比較用コピーのSHA-256は `a7c80be43280f21dc44af29586efd884f1299e574f4e327bb96ee8beda5b8ef1`。実機の元ファイルは計測前後で一致した。

前回の `PerfLog` 出力の約0.7秒後にポーズし、Androidのステートを読み込んでから約30秒の実行を計測した。先頭にポーズ直前の約0.7秒を含む集計で、Androidは **49.8 fps**、EE 97%、GS 64%、VU 68%。目標の59.94 Hzに対して約83%。ほかの区間では40.1〜59.9 fpsを記録した。plumOS側の崩落場面は平均40.2 fpsで、エミュレータの版・設定・ドライバー・クロックが異なる。[Android版の計測実装](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2/pcsx2/PerformanceMetrics.cpp#L449-L471)

Androidの共通設定はAutoTuneがON、`DynamicEECycleRate` がOFF。このタイトルの上書きには `DynamicEECycleRate = true` が保存されていた。実行ログでは、設定上の `EECycleRate = 0` に対し、負荷に応じて実効値が `0`、`-1`、`-2` と切り替わった。49.8 fpsの集計区間では `0` と `-1` の切り替えを確認した。描画は内部解像度1×のVulkan、純正Mali-G52ドライバー、MTVUはON。CPUは `performance` で1.8 GHz、メモリは `performance` で1056 MHzだった。[ARMSX2の自動調整の説明](https://github.com/ARMSX2/ARMSX2/releases)

### AndroidでAutoTuneと動的EEクロックをOFFにした比較

共通のAutoTuneと `SLPM-62401` の動的EEクロックを一時的にOFFにした。Android版は起動時にSharedPreferencesから実行用INIを再生成するため、退避した内部設定を使って両方の値をそろえた。実行用INIで両方がOFF、EEサイクルレートとスキップがともに0であることを確認した。実行ログにも動的EEが無効と出力され、計測中の実効EEレート切り替えは0件だった。[Android版の設定の読み込み](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2/platforms/android/app/src/main/java/com/armsx2/config/ConfigStore.kt#L59-L69)

前回と同じAndroidのステートを2回読み込み、各回の冒頭約30秒を計測した。`PerfLog` の集計には読み込み前の実行を各約0.8秒、約1.2秒含む。結果は **49.5、49.3 fps、平均49.4 fps**。前回の両方ONの結果は49.8 fps、plumOSは平均40.2 fpsで、両方OFFでも9.2 fps（約23%）の差が残った。AndroidのCPUは1.8 GHz、メモリは1056 MHzだった。試験後に内部設定と外部の設定ファイルを元のバイト列へ戻し、ステートのSHA-256が一致することを確認した。

## Androidのステートでのメモリクロック比較

RG353MをplumOSで起動し、Androidで採取した上記のステートを、同じSHA-256のまま計測用プロファイルで読み込んだ。ARMSX2 SDLとMaliSX2を使い、1×解像度とMTVUを維持した。ステートを読み込んだ約1秒後にSTARTを入力してゲーム内のポーズを解除した。事前試行で、崩落直後から敵の攻撃まで画面が進むことを内蔵画面のキャプチャで確認した。

事前試行の後、780 → 1056 → 1056 → 780 MHzの順で計測した。各試行の最初の `PerfLog` は、ポーズ解除前の約1秒を含む約30秒の集計。メモリガバナーは `dmc_ondemand`、CPUガバナーは `ondemand`。1秒ごとの採取点では、メモリは各試行の設定値、CPUは全試行で1.992 GHzだった。

| メモリ下限 | 1回目 | 2回目 | 平均 |
| --- | ---: | ---: | ---: |
| 780 MHz | 39.9 fps | 39.9 fps | 39.9 fps |
| 1056 MHz | 42.5 fps | 41.7 fps | 42.1 fps |

1056 MHzで **2.2 fps（5.5%）** 向上した。各試行の `PerfLog` 出力時のEE使用率は100%、GPU使用率は26%だった。AutoTuneと動的EEクロックをOFFにしたAndroidの49.4 fpsとの差は7.3 fps。Android側はCPUガバナー、CPU実クロック、エミュレータとVulkanドライバーの版、計測窓の開始条件が異なる。

計測後、メモリ下限はアイドル時の324 MHzに戻り、フロントエンドが再表示された。既存のARMSX2設定、ユーザーのステート、Androidのステートの作業用コピーが計測前後で同じSHA-256であることを確認した。通常のARMSX2ランチャーの780 MHz設定は維持した。

## 1056 MHzの共通ランチャーとAndroidとの差の切り分け

ARMSX2の共通ランチャーを1056 MHzに変更した。機種や現在の上限が1056 MHzに対応しない場合は、共有処理がその範囲内で最も高い対応周波数を選ぶ。RG353MへADBで適用し、通常のスタンドアロン起動経路で起動中は1056 MHz、ゲーム内メニューから終了すると元の324 MHzに復元され、復元記録も消えることを確認した。CPUガバナーは起動前・起動中・終了後とも `ondemand`。Dockerで再梱包処理を通し、200件のFE起動経路とランチャーのチェックサムを照合した。共有処理のモックでは上限、同時起動、復元記録からの復旧も確認した。

Androidの同じステートを使い、メモリを1056 MHz、CPUを `ondemand` として最初の約30秒を再計測した。CPUクロックは1秒ごとの観測点で1.992 GHzだった。Androidの前回計測時には、CPUは1.8 GHz、GPUは800 MHzだった。

| plumOSの試験条件 | FPS |
| --- | ---: |
| 通常のMaliSX2 VulkanとSDL ALSA（GPUは主に600 MHz） | 42.0、41.6 |
| GPUを800 MHzに固定 | 42.1、42.3 |
| 音声出力をNullに変更 | 42.1 |
| 描画をNullに変更 | 44.9 |
| EE・VU・GSを別々のCPUコアに固定 | 41.4、41.6 |
| VUのAOTコンパイルとプログラムキャッシュを無効化 | 42.9、42.3 |

GPUを800 MHzに固定するとGPU使用率は26〜28%から19〜20%に下がり、FPSの差は0.4にとどまった。音声出力の変更も測定のばらつきに収まった。Null描画では約3 fps上がり、EEスレッドの使用率は100%だった。この試行は画面描画全体を省くため、Vulkanのどの処理が寄与したかは区別できない。Null描画の試行だけは計測後の終了時にシグナル11で終了した。

Linux側でスレッドをコアごとに固定してもFPSは上がらなかった。Androidの実行ログでは4コアすべてを許可する `Performance Cores` モードが使われていた。Linux側でVUのAOTコンパイルとキャッシュを切ると平均0.8 fpsの差にとどまり、VU使用率は61〜63%から76〜79%に上がった。いずれも計測用プロファイルで試した。

Androidは純正MaliのAndroid Surfaceで `MAILBOX`、plumOSはMaliSX2のVulkan Direct Displayで `FIFO` を使用した。描画経路の差は確認できたが、表示モードだけの影響は未計測。Android版の夜間ビルドはNDK 29でプロファイル誘導最適化（PGO）を適用し、Linux SDL配布版はClang 17でリンク時最適化（LTO）を使用する。両版のソース差分にはARM64のEE/VU再コンパイラとVulkanバックエンドの変更もある。Androidと同じリビジョンのLinux SDL配布物は取得時に404となり、版とビルド条件は揃えて比較できなかった。 [Vulkanの表示方式](https://docs.vulkan.org/refpages/latest/refpages/source/VkPresentModeKHR.html) [Android版のビルド](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2a7db715c674a2831176b13a256f868/.github/workflows/nightly.yml#L278-L318) [Linux SDL版のビルド](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/.github/workflows/linux_build_sdl.yml#L105-L125) [ARM64のEE/VU同期の変更例](https://github.com/ARMSX2/ARMSX2/commit/422500e619e8261703b4abd46ae1f0ab93f62673)

試験後にGPU下限は200 MHz、メモリ下限は324 MHzへ戻り、フロントエンドが起動した。両方の計測で見比べたステートと既存のINIは、前後のSHA-256が一致した。

## Androidと同じリビジョンでのLinux SDL版PGO比較

Androidで計測した `1d1c26d8a2a7db715c674a2831176b13a256f868` のソースから、Linux AArch64 SDL版をDockerでビルドした。両方ともDebian 12、Clang 19.1.7、`Release`（`-O3`）、ThinLTO、4 KiBページ、SDL 3.2.26、共通の依存ライブラリと同じリビジョンのリソースを使用した。PGOありには、Androidのnightlyビルドが参照する同じコミットの `platforms/android/pgo/armsx2.profdata`（SHA-256 `c6ad983b23293b2daa8dd15636c3d749bdf8b51e7e599b2c7ec0b3d7c3836627`）を `-fprofile-use` でコンパイルとリンクに適用した。 [上流のLinux SDLビルド](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2a7db715c674a2831176b13a256f868/.github/workflows/linux_build_sdl.yml) [Androidのプロファイル指定](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2a7db715c674a2831176b13a256f868/platforms/android/tools/ci-nightly-dualcore.sh#L44-L67)

コンパイル後のLLVM IRで、ARM64のEE再コンパイラの36関数、microVUの75関数などに非ゼロのプロファイルカウントを確認した。対照ビルドの同じオブジェクトにはカウントがなかった。Clangが制御フローのハッシュ不一致として破棄したカウンターもあるため、この測定が示すのはAndroidで採取したプロファイルをLinuxビルドに適用した効果。

両方の実行ファイルで `--version` が `1d1c26d8a2` を返し、PGO関連の引数とビルドディレクトリを除いた807件のコンパイルコマンド、および動的依存ライブラリが一致した。実行ファイルのSHA-256はPGOなしが `a84644085b5efeb32a04995e10424b45075f02a9f2243ff438f99a977e616a44`、PGOありが `d7d7152d2ca8f1a124ab9581429850b10e9f20141d62b9da8bb7e28eda3d65ef`。

SDを書き直さず、RG353Mの `/run` に各ビルドを配置した。両方で同じMaliSX2のVulkan Direct Display、640×480出力、内部解像度1×、MTVU、SDL ALSAを使った。『デスクリムゾンOX』の同じAndroidステートを使用し、事前試行の後にPGOなし → あり → あり → なし → なし → ありの順で計測した。ステート読み込み後の最初の `PerfLog`（読み込みから約30.2〜30.4秒）を採用した。予備試行でゲーム内ポーズが残ったため、本計測では各試行2枚のフレームを採取し、ポーズ解除と画面の進行を確認した。

| Linux SDLの条件 | 1回目 | 2回目 | 3回目 | 平均 |
| --- | ---: | ---: | ---: | ---: |
| PGOなし | 44.3 fps | 45.1 fps | 44.0 fps | 44.47 fps |
| PGOあり | 47.7 fps | 46.9 fps | 46.8 fps | 47.13 fps |

同一リビジョンのLinux SDL版で、Androidのプロファイルを使ったPGOにより平均約2.7 fps（6.0%）向上した。前回のAndroid計測値49.4 fpsとの間には約2.3 fpsの差が残った。CPUガバナーは全測定点で `ondemand`、CPUクロックは1.992 GHz、メモリの実クロックは1056 MHzだった。GPUは162測定点のうち161点で600 MHzだった。

試験はすべて通常終了し、メモリ下限が324 MHzに復元され、フロントエンドへ戻ることを確認した。計測前後でステートと既存のINIのSHA-256は一致した。

## PGO版を共通ビルドへ採用

共通DockerレシピはARMSX2 `1d1c26d8a2a7db715c674a2831176b13a256f868` のソースから、上記のAndroid由来PGOプロファイルでLinux ARM64 SDL版をビルドする。ソース、PGOプロファイル、追加の依存ソースはSHA-256を照合する。Dockerで新規生成した実行ファイルのSHA-256は `53ca80cb8fde714b44a7407972770ed23f2bed0fac9f0812adabf6710ca24eab`。同じリビジョンのリソースと専用ディレクトリ内の `libpcap` を組み込み、SYSTEMの再梱包処理で200件のFEプロファイルとコンポーネントのチェックサムを検証した。

SDを書き直さず、Dockerの成果物をADBでRG353Mへ適用した。通常のFEのPS2一覧から起動し、実行中のバイナリのSHA-256がDocker成果物と一致すること、MaliSX2がロードされ640×480で描画されること、内蔵音声のALSA PCMポインタが進むことを各タイトルで確認した。CPUガバナーは `ondemand`、起動中のメモリ下限は1056 MHzだった。

| タイトル | 実機で確認した操作 |
| --- | --- |
| コラムス（SLPM-62425） | エンドレスモードでゲームを開始してピースを操作し、スコアが変わることを確認。FNでARMSX2メニューを開き、ゲームを閉じた。 |
| バーチャレーシング フラットアウト（SLPM-62443） | 使用したディスクイメージのセレクターでNTSCを選択。アーケードのBig Forestでマシンが加速し、走行画面が進むことを確認。SELECT＋STARTでARMSX2メニューを開き、ゲームを閉じた。 |

両方とも終了後にメモリ下限が324 MHzへ戻り、FEのPS2一覧に復帰した。既存の『デスクリムゾンOX』のステートは前後で同じSHA-256。テスト用の両タイトルは実機のFEが参照している `/storage/user/Roms/ps2` に置いた。

## RG353MのPS2コントローラー割り当て

本体の印字とSDL・DualShock 2の割り当てを照合した。ゲーム内のフェイスボタンは、位置を揃えて **A→○、B→×、X→△、Y→□** に変更した。ARMSX2のメニューはAで決定、Bで戻る。起動時は、Pad 1のフェイスボタン4項目がすべて従来の初期値と一致する場合に限り、新しい割り当てへ移行する。初期値からの移行、再実行、カスタム割り当て、Pad 2の保持を確認した。

RG353Mのスティックは `ABS_X`、`ABS_Y`、`ABS_RX`、`ABS_RY` の4軸をSDLの軸0〜3に公開する。ARMSX2の右スティックを横の軸2・縦の軸3へ修正し、実機のSDL 3.2.26で有効なマッピングを確認した。FEから『バーチャレーシング フラットアウト』を起動し、ARMSX2の入力表示でフェイスボタン4個、十字キー、L1/L2/R1/R2、L3/R3、SELECT/STARTの入力を確認した。利用者も実機でマッピングが正しいことを確認した。Dockerで200件のFEプロファイルと、更新したランチャー・初期INIのチェックサムを照合した。

## PS2設定画面の文字サイズ

ARMSX2の全画面メニューで、小画面に合わせて項目名と設定値の文字を拡大した。RG353Mの640×480では項目名・設定値が11pxから15px、説明と下部の操作案内が7pxから10pxになる。項目の高さと選択ダイアログは拡大後の行高を使い、説明文は設定値を除いた幅で折り返す。設定画面上部のタブは小画面で間隔を詰め、ページ名の幅を確保する。 [上流の全画面メニュー](https://github.com/ARMSX2/ARMSX2/blob/1d1c26d8a2a7db715c674a2831176b13a256f868/pcsx2/ImGui/ImGuiFullscreen.cpp)

共通Dockerレシピにパッチを追加した。RG353MにSDの書き直しなしでADBから適用し、通常のFE経路で『バーチャレーシング フラットアウト』を起動した。設定のInterfaceとGraphics、長い説明の折り返し、下方向のスクロール、Graphics APIの5つの選択肢と下部の操作案内を確認した。ポーズメニューは拡大後も全項目が表示された。

設定タブの右寄せに、隣接するボタン間の実際の間隔を反映した。修正前は右端のGPU Driversアイコンの描画が640px幅の最終列に達していた。修正後は選択時も非選択時もアイコン全体が `x=615–624` に描画され、右に15pxの余白がある。十字キーでGPU Driversを開き、Graphicsへ切り替えられることも確認した。

実機で動作したARMSX2のSHA-256は `f86ef767da42f3afbf6d3ac6c249562c502aae14236fa576dad3c3b88f1acd7c`。Dockerで同じ実行ファイルを収録する際の200件のFEプロファイルとコンポーネントのチェックサムを検証した。実機の既存ステートは試験前後で同じSHA-256だった。表示確認に使用した機種はRG353M。
