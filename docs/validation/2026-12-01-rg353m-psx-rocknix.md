# RG353MのPS1描画経路とROCKNIXの設定

ROCKNIXの `next` を `1f458414f03e0ae6ce946c742f1580d1421c93b8` に固定した。RK3566の既定は `pcsx_rearmed32`。`retroarch32` で起動し、動的リコンパイラーを有効、フレームスキップとNEON高解像度を無効にする。設定上のPS1 CPUクロックは57%で、これはエミュレートするPS1側の値。CD-DA音声とXAデコードは有効。64ビットのPCSX ReARMed、DuckStation単体版、SwanStationも選べる。 [RK3566のコア一覧](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/documentation/PER_DEVICE_DOCUMENTATION/RK3566/SUPPORTED_EMULATORS_AND_CORES.md#L121) · [コア設定](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/libretro/retroarch/sources/RK3566/retroarch-core-options.cfg#L63) · [起動処理](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/rocknix/sources/scripts/runemu.sh#L224)

DuckStation単体版はARM64 AppImageの `0.1-12870`。RK3566が参照する `InputPlumber` の設定はソフトウェア描画、内部解像度1倍、スレッド描画あり、PGXPなし、CPU動的リコンパイラーと `FastmemMode=MMap`。起動スクリプトは利用者の指定に応じてOpenGLとVulkanを選ぶ。ROCKNIXはWayland/Swayを使うため、plumOS上のRetroArch KMS直接表示とは表示経路が異なる。 [パッケージ](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/standalone/duckstation-sa/package.mk#L4) · [設定](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/standalone/duckstation-sa/config/InputPlumber/settings.ini#L37) · [描画方式の選択](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/standalone/duckstation-sa/scripts/start_duckstation.sh#L90) · [RK3566の設定](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/devices/RK3566/options#L40)

ROCKNIXのRK3566向けRetroArch設定では `video_threaded=true`、`video_vsync=true`。音声は `alsathread`、32 ms。以下の描画経路の比較は音声を同期ALSA・64 msに揃えた。 [RetroArch設定](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/libretro/retroarch/sources/RK3566/retroarch.cfg)

## RG353Mでの切り分け

plumOSの既存RetroArch Vulkanを使用した。CPUは `ondemand`、GPUは `simple_ondemand`、メモリ下限は324 MHz。解像度1倍でPGXPを無効にし、『鉄拳3』日本版の第1ラウンド開始付近のステートを読み込んだ。DuckStation旧Libretro版とSwanStationでは同じステートをロードした。Beetle PSX HWでは対戦開始演出の別ステートを使用した。画面を停止せず約10秒間の `retro_run` とALSA XRUNを記録した。DuckStationとSwanStationが報告した基準は59.82 Hz。SwanStationはROCKNIXと同じ `631f0fb31b809e0f889d7c551fe695788e39c1d3` をDockerでビルドした。 [SwanStationのパッケージ](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/emulators/libretro/swanstation-lr/package.mk#L4)

| コア | ソフトウェア描画 fps / XRUN | ベンダーOpenGL ES fps / XRUN | MaliSX2 Vulkan fps / XRUN |
| --- | ---: | ---: | ---: |
| DuckStation旧Libretro版 | 43.35 / 70 | 30.81 / 86 | 47.59 / 34 |
| SwanStation | 32.91 / 185 | 32.53 / 174 | 58.58 / 4 |
| Beetle PSX HW | 30.86 / 199 | — | 11.90 / 111 |

ソフトウェア描画でも不足が続き、旧DuckStationではGPU使用率が5～9%に下がる一方、メインスレッドがCPU 1コアの約81%を使用した。旧DuckStationのVulkanはメインスレッド約87%、GPU使用率31～50%。SwanStationのVulkanではCPU時間が多い2スレッドがそれぞれ約100%と81%、GPU使用率は22～45%だった。1倍ではコアのCPU処理と描画方式の組み合わせが性能を左右した。この計測でCPUエミュレーションとCPU側の描画・同期待ちの内訳までは区別できない。先行試験の旧DuckStation 4倍ではGPU 800 MHz・使用率99%を全サンプルで記録し、描画負荷が上限に達した。

Beetle PSX HWのVulkan再試験では最大約2.1秒の間隔が発生した。先行試験の同ステートでは29.50 fpsだった。長い停止の内訳は特定していない。Beetleのソフトウェア描画でも約31 fpsで、GPU使用率は2～4%だった。 [先行試験](2026-12-01-rg353m-psx-malisx2.md)

## スレッド描画と追加試験

ソフトウェア描画のGL/KMS提示をRetroArchの別スレッドに移すと、旧DuckStationは43.35 → 51.41 fps、SwanStationは32.91 → 37.20 fps。描画結果を提示する際の待ちが速度に影響することを確認した。

『鉄拳3』の別の対戦で、plumOSの64ビットPCSX ReARMedにROCKNIXのコア設定を読み込ませた。plumOSの既定経路と同じスレッド付きplain DRMで59.62 fps、ALSA XRUN 0回、非無音のPCMを確認した。ROCKNIXの32ビットバイナリの比較ではない。

SwanStationのMaliSX2では、`FastmemMode=MMap` と96 msの音声バッファを同時に試した。各区間は約10秒で、音声データ供給を確認した。音楽や効果音の聴感評価は行っていない。

| 場面 | 1倍 fps / XRUN | 2倍＋PGXP fps / XRUN |
| --- | ---: | ---: |
| 『鉄拳3』第1ラウンド開始 | 58.53 / 2 | 45.54 / 18 |
| 『チョロQワンダフォー！』最初の街 | 59.64 / 0 | 57.41 / 0 |
| 『RUNABOUT 2』ステージ1の走行開始 | 59.58 / 0 | — |

PCSX ReARMedは速度と音声を優先する既定候補。SwanStationのMaliSX2はネイティブ解像度で実用候補になる場面があり、共通の2倍設定には速度の余裕が足りない。過去にはRG353MでplumOS同梱のSwanStation系コアが『Pac-Man World』を59.34 fpsで描画し、PCM供給を確認した実績がある。今回計測した旧Libretro版の結果からROCKNIXの現行DuckStation単体版の速度を推定することはできない。試験後は既存のフロントエンドが動作していることを確認した。 [先行するSwanStationの実機記録](2026-11-22-rg353m-emulator-fixes.md#swanstationの再起動直後の失敗)

## 採用後のRG353M確認

PlayStationの既定は `RA: pcsx_rearmed`。共通ビルドに `RA: SWANSTATION-MALISX2` を追加した。初回はVulkan、内部解像度1倍、PGXP無効、MMap fastmem、同期ALSA 96 msで起動する。設定はこの経路専用の `state/retroarch/psx/swanstation_malisx2.opt` に保存する。ゲーム別設定は設けていない。

DockerでSwanStationをソースからビルドし、再梱包したSYSTEMのパッケージ検証で208経路を確認した。SYSTEMのSHA-256は `6e7f20081d4c93f92bf1363642cf04dd3d77368352141fc810fda37dd875f83d`。既存のPlayStationプロファイルと他システムのカタログに差分がないことを確認した。

SYSTEMから取り出したファイルを一時オーバーレイに置き、RG353Mで製品版と同じFEのランチャーからSD2の『RUNABOUT 2』を起動した。内蔵画面の640×480で走行シーンを取得し、ステート読み込みと保存、メモリーカード生成、終了後の通常FE復帰を確認した。約10.07秒でDRMの表示完了604回（59.98 Hz）、ALSA XRUN 0回、内蔵スピーカーのPCMポインターは全サンプルで進行した。ここでの表示回数はDRMの提示回数。音声はPCMとXRUNを計測した。

CPUは4コアオンラインで `ondemand`、GPUは `simple_ondemand`、メモリ下限324 MHz。起動前・実行中・終了後で同じ値だった。セーブは `saves/SwanStation-MaliSX2/PSX/RUNABOUT-2.srm`、ステートは `states/SwanStation-MaliSX2/PSX/RUNABOUT-2.state` に生成された。既存のFEコア選択とRetroArch共有設定のSHA-256は試験前後で一致した。
