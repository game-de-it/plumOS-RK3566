# RG353MでのYmirとYabaSanshiro-Pirryの比較

『Burning Rangers』日本版のオープニングで、YabaSanshiro-Pirryは2回とも60 fps。Ymirは約24 fpsで音声バッファが繰り返し空になった。既定はPirryを維持する。

## 実行条件

- v0.2.4のRG353M。SD2用の更新を適用し、SD1にある同一のCUE・IMGと日本版サターンBIOSを使用。内蔵画面640×480、60 Hz。CPUはOndemand、両方とも起動中だけDMC下限1056 MHz。終了後は324 MHzに復帰した。
- [Ymir 0.4.3の取得リビジョン](https://github.com/ymir-emu/Ymir/tree/5729fa0eca35ebda42a36d1f48dbd29dd0fef9cb) のymir-coreをARM64向けにビルド。専用のlibretroアダプターでRetroArch VulkanのKHR_displayへ出力。実行中のマッピングにlibvulkan_malisx2.so、ログにMali-G52とMaliSX2を確認。映像生成は[上流のソフトウェアVDP](https://github.com/ymir-emu/Ymir/blob/5729fa0eca35ebda42a36d1f48dbd29dd0fef9cb/libs/ymir-core/include/ymir/hw/vdp/vdp.hpp) を使用。VDP1・VDP2・SCSPのスレッドを有効化。フレームスキップなし。VSync有効、Threaded Video無効、シェーダー無効。
- 比較対象は配布版のPirry単体GLES。設定とバックアップRAMの書き込み先を一時領域に切り替えて起動。画面のFPS表示でも59～60、skip=0を確認。どちらも計測のために直接起動した。FEに新しいコアは登録していない。

## 計測結果

オープニング前半の赤い背景の字幕付近から戦闘服のカットまで。画面で開始位置を合わせ、それぞれ840回のDRM表示更新を比較した。2回目は画面を取得せず、Ymirは同じフレーム番号（2143～2982）、Pirryは音声開始時刻から同じ経過時間で切り出した。両者の開始点は近似。同じステートの再生や完全なフレーム一致ではない。

| 経路 | 実時間 | 表示更新/秒 | 表示間隔の95パーセンタイル | ALSA XRUN | GPU負荷平均 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pirry 1回目 | 14.00秒 | 60.00 | 16.7 ms | 0 | 14.4% |
| Pirry 2回目 | 14.00秒 | 60.00 | 16.7 ms | 0 | 14.4% |
| Ymir 1回目 | 34.61秒 | 24.27 | 50.0 ms | 101 | 1.6% |
| Ymir 2回目 | 34.82秒 | 24.12 | 50.0 ms | 102 | 1.5% |

表示更新はカーネルのdrm_vblank_event_delivered（crtc=1）を集計。ムービー素材の固有フレーム数とは異なる。XRUNは同じ時間範囲の__snd_pcm_xrun呼び出し数で、聴感上の音切れ回数は未確認。GPUはdevfreqの負荷を約1秒ごとに取得した。

YmirのRunFrameは平均38.6～38.8 ms。60 Hzの約16.7 msを単独で超え、両試行とも約14.04秒分の音声を作るのに約35秒かかった。今回の律速はVulkan出力より前にある。SH-2、VDP、SCSPの個別内訳は未計測。チュートリアル、炎、救出シーンの比較は未実施。

## 再現用ビルド

リポジトリ直下で次を実行する。

~~~sh
bash prototype/emulators/ymir/build.sh output/ymir-bench
~~~

Dockerで生成したymir_malisx2_libretro.soと同じ場所にrun.shを置き、RG353Mで画面を解放した状態で、引数にゲームの絶対パスを指定する。実行中の一時ディレクトリにymir.logを出力する。ymir-bench行の順はフレーム番号、開始時刻とRunFrame所要時間（マイクロ秒）、ステレオサンプル数、解像度、映像更新の有無。

この試作はNTSC・1人用。内蔵バックアップRAMはメモリ上のみで、セーブの永続化とステートには非対応。通常プレイ用の配布物には含めない。上流Ymirは[GPLv3](https://github.com/ymir-emu/Ymir/blob/5729fa0eca35ebda42a36d1f48dbd29dd0fef9cb/LICENSE)。
