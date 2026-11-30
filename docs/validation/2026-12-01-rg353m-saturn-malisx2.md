# RG353Mでのセガサターン描画経路の比較

2026年12月1日（JST）。RG353M上のplumOSで『Burning Rangers』日本版（GS-9174、V1.003）のオープニングと「Training space 01」を比較した。指定されたCloneCDイメージのDisc 1を使い、同じIMGを参照するCUEをCCD記載のトラック位置から作成した。ゲームデータ、設定、ステートは試験用ディレクトリで扱った。IMGのSHA-256は `15161c7df513deaf85c4ba4f3b4240383daf65c84d93537c014e75067f3fa0e4`。

- 現行のRetroArch版YabaSanshiroをGLES 3で起動した。plumOSで配布済みのコアを使用した。
- Vulkan対応のYabaSanshiro libretro forkをコミット `04583088f445011c96f831a0150d64876a0f4bc7` に固定した。AArch64 Debian Dockerで `make FORCE_GLES=1 HAVE_VULKAN=0` と `make FORCE_GLES=1 HAVE_VULKAN=1` をビルドした。Vulkan版のshadercはDebianの分割静的アーカイブをリンクし、`ldd -r` で未解決シンボルがないことを確認した。既存のKMS経路とMaliSX2 ICDを使い、実機のプロセスマップで `libvulkan_malisx2.so` のロードを確認した。 [YabaSanshiro libretro fork](https://github.com/gfhhhg/lr-yabasanshiro/tree/04583088f445011c96f831a0150d64876a0f4bc7)
- YabaSanshiro-Pirry 1.6.3はROCKNIXが指定する `b50948b36ebe3f89e938a4bc05e2e9ff27a11565` を使った。Debian DockerでCortex-A55向けにビルドし、AArch64 dynarecとGLESを有効にした。ROCKNIXのlibpngとCMakeの修正を取り込み、適用対象の変わっていたSDL音声ファイルのPOSIXマクロの変更は省いた。描画とPCMにはplumOSの通常のMali GLESとKMSDRM SDLを使用した。 [ROCKNIXのパッケージ定義](https://github.com/ROCKNIX/distribution/blob/e1ccfe503e722df800d8d5cc47280d4f9916739b/projects/ROCKNIX/packages/emulators/standalone/yabasanshiro-pirry-sa/package.mk) · [YabaSanshiro-Pirryのソース](https://github.com/pirrypirrypirry/yabasanshiro-pirry/tree/b50948b36ebe3f89e938a4bc05e2e9ff27a11565)

内蔵640×480・60 Hzを使った。CPUは4コアオンライン、`ondemand`。通常のDMC下限は324 MHz。ネイティブ解像度、フレームスキップ無効、内蔵スピーカーを指定した。RetroArchは同期ALSA・64 ms、単体版はSDLのALSA経路を使用した。各区間でDRMのフレーム提示とカーネルの `__snd_pcm_xrun` を数えた。提示fpsには映像やゲームが同一フレームを繰り返す場合も含まれる。音声の再生ポインターを確認した。聴感による判定は未実施。

Vulkan版のムービーでは上下の縁に映像が引き伸ばされる描画差を確認した。同じカットのGLES単体版には黒帯がある。チュートリアルではVulkanでも3Dの室内と人物を描画できた。

| 経路 | オープニングの提示fps | Training space 01の提示fps | XRUN（オープニング / 訓練） |
| --- | ---: | ---: | ---: |
| 現行 RetroArch YabaSanshiro GLES | 23.88 | 19.69 | 0 / 0 |
| YabaSanshiro fork GLES | 28.81 | 17.89 | 0 / 0 |
| YabaSanshiro fork MaliSX2 Vulkan | 29.54 | 17.36 | 0 / 1 |
| YabaSanshiro-Pirry GLES単体版 | 58.27 | 50.03 | 0 / 0 |

各窓は約12秒。オープニングは同じムービーの区間で、コアごとの進行速度に差がある。訓練はショウを選び、最初の訓練室で案内が始まる付近を測った。区間のゲーム内フレームは経路間で完全には一致しない。Vulkanの訓練値は初回起動時の詳細ログありで、オープニングは毎フレームの情報ログを抑えた再計測値。詳細ログありの最初のオープニングも29.40 fpsだった。

## Pirryのメモリクロック比較

SH-2 dynarec、レンダラー、フレームスキップ、CPUガバナーを揃え、DMC下限を一時的に1056 MHzにして計測した。試験区間中にDMCの実クロックが1056 MHzにあることを確認した。

| Pirryの測定区間 | 下限324 MHz | 下限1056 MHz | 1056 MHz時のXRUN |
| --- | ---: | ---: | ---: |
| オープニングムービー | 58.27 fps | 60.00 fps | 0 |
| ショウの最初の訓練室、導入 | 50.03 fps | 59.67 fps | 0 |

1056 MHz時の画面提示間隔は、両区間とも95パーセンタイルが16.7 ms。画面のエミュレーション速度表示も59〜60/60、`skip=0` だった。60 Hz相当のエミュレーションと画面提示を確認した範囲はこれらの区間。ムービーの映像素材やVDP1の3D描画そのものの更新頻度は、それぞれタイトルの実装に従う。

同じカメラ操作待ち画面で、下限を324 → 1056 → 324 MHzと切り替えると、45.02 → 59.67 → 44.12 fps。各12秒間のXRUNは0回で、提示間隔の95パーセンタイルは33.4 → 16.7 → 33.4 msだった。操作待ちの条件を揃えても改善を再現した。1056 MHzでR相当と方向キーも送り、カメラが動く12秒間は59.59 fps、XRUN 0回、提示間隔の95パーセンタイル16.7 msだった。

SD2の試験素材は `/run/media/sd2/.plumos-saturn-comparison/` に保管した。生ログと画面キャプチャはローカルの `output/saturn-malisx2/` に保存。

試験終了後にDMC下限324 MHzへの復帰と、通常フロントエンドの再開を実機で確認した。
