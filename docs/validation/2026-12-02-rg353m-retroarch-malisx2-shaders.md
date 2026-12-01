# RG353MでのRetroArch CRT・LCDシェーダー比較

GBA Native LCDの `gba-reflective-v2`（6パス）とMGB Native LCDの `mgb-grain-fade`（2パス）をSlangへ移植した。GBAの色補正LUTと前フレームからの残像、MGBの前フレームとフィードバックを使う残像・動き検出を維持した。GBAの照明は上流の標準RetroArch向け構成と同じ固定照明。比較用の元のGLSL版、軽量なCRT-PiのSlang版、各ライセンスと出典も共通 `SYSTEM` に同梱した。 [GBA Native LCD](https://github.com/game-de-it/gba-native-lcd/tree/c56538df085dafd76b9e2a164ebe08f4d1c46c1b) · [MGB Native LCD](https://github.com/game-de-it/mgb-native-lcd/tree/ef2950f731aebb36f9aa5c17d9225e7d418a144c) · [Libretro Slangシェーダー](https://github.com/libretro/slang-shaders/tree/5abc83746610d90cced73d6fbe66538a2335fee1)

## 計測条件

RG353Mの内蔵画面（640×480、60 Hz）、CPU 4コア・`ondemand`、GPU `simple_ondemand`、VSync有効。既存のRetroArch Vulkanバイナリで、KMSのOpenGL ESとMaliSX2のVulkanを切り替えた。フレームスキップなし。『マリオカートアドバンス』（mGBA）、『スーパーマリオランド』（Gambatte）、『F-ZERO』（Snes9x）をそれぞれ同じROMから起動し、ロード後の同一手順で各約10秒を計測した。試験区間は自動で進む起動後の映像。GPU使用率はdevfreqの約250 ms間隔の標本平均と最高観測クロック。FPSは同じ内蔵画面のDRM更新イベントから取得し、コアの実行回数も別に確認した。音声の途切れの指標には内蔵スピーカー経路のカーネルALSA XRUNを用いた。

## 指定のLCDシェーダー

| システム | 描画・プリセット | 画面FPS | 最大間隔 | GPU平均 / 最高クロック | XRUN |
| --- | --- | ---: | ---: | ---: | ---: |
| GBA | GLES・無効 | 59.97 | 16.77 ms | 7.5% / 200 MHz | 0 |
| GBA | GLES・GBA Native LCD | 58.18 | 50.08 ms | 35.0% / 800 MHz | 9 |
| GBA | MaliSX2・無効 | 59.96 | 33.42 ms | 11.2% / 200 MHz | 2 |
| GBA | MaliSX2・GBA Native LCD | 59.59 | 33.37 ms | 40.7% / 800 MHz | 3 |
| GB | GLES・無効 | 59.97 | 16.75 ms | 6.3% / 200 MHz | 0 |
| GB | GLES・MGB Native LCD | 59.52 | 33.44 ms | 34.0% / 800 MHz | 2 |
| GB | MaliSX2・無効 | 60.05 | 16.77 ms | 9.5% / 200 MHz | 0 |
| GB | MaliSX2・MGB Native LCD | 59.64 | 33.37 ms | 37.6% / 800 MHz | 1 |

GBA Native LCDはMaliSX2で1.41 fps改善し、最大間隔は50.08 msから33.37 msに短縮した。MGB Native LCDは両経路で約59.6 fps。この測定でMaliSX2のGPU使用率は両方ともGLESより上がった。どちらのLCDシェーダーでも最大間隔は2リフレッシュ分になり、XRUNが残った。起動中の表示を採取し、GBAのサブピクセルとGBの粒状感・縁の影が両経路で出ることを確認した。

## CRTシェーダー

| MaliSX2のプリセット | パス | 画面FPS | 最大間隔 | GPU平均 / 最高クロック | XRUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| 無効 | — | 59.55 | 33.35 ms | 12.1% / 200 MHz | 1 |
| CRT-Pi | 1 | 60.01 | 16.85 ms | 31.2% / 600 MHz | 0 |
| CRT-Royale | 12 | 30.03 | 33.43 ms | 99.1% / 800 MHz | 309 |
| CRT-Royale Fake Bloom | 9 | 30.83 | 50.12 ms | 90.6% / 800 MHz | 229 |
| CRT-Guest-Advanced-Fast | 9 | 22.66 | 83.28 ms | 100% / 800 MHz | 233 |
| CRT-Guest-Advanced-NTSC | 19 | 11.50 | 100.14 ms | 100% / 800 MHz | 117 |

SFCのGLES・シェーダー無効は60.00 fps、最大16.82 ms、GPU平均7.1%（最高200 MHz）、XRUN 0回。CRT-RoyaleのGLES版はsRGBの中間フレームバッファを作成できず、`GL_INVALID_ENUM` で終了した。MaliSX2版は描画できたが、180コアフレームを越えるまで約36秒かかった。CRT-Piは同じ指標で約4.4秒。600 MHzで60 fpsと連続したPCMを維持できたCRT-Piを同梱した。追加のCRTプリセットは利用者領域から選択できる。 [GLSL比較元](https://github.com/libretro/glsl-shaders/tree/a35069864b4bf30f8c8e740d57206543fb7e745e) · [設定方法](../user/operation.ja.md#retroarchのcrtlcdシェーダー)

## 組み込みの確認

Dockerで共通 `SYSTEM` を生成し、FEの208プロファイルと同梱のシェーダー・出典・ライセンス29ファイルのSHA-256を検証した。実機では、その `SYSTEM` から取り出したランチャーとプリセットを使用し、SDの書き直しなしで通常と同じランチャー引数から起動した。gpSPはGBA Native LCDのSlangとGLSL、GambatteはMGB Native LCDのSlangで起動した。Snes9x 2005は同梱と利用者領域の両方からCRT-Piを選択して起動した。各経路でシェーダーのロードとALSAへの接続をログで確認した。
