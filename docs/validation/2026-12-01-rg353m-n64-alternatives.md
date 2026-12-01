# RG353MでのN64コアと描画方式の比較

ParaLLEl N64の同じARM64コアから、`RA: PARALLEL-N64 VK` と `RA: PARALLEL-N64 GLES` を追加した。両経路の初期設定はGLideN64とHLE RSP。コアオプションでGlide64とRiceにも切り替えられる。独立したN64実装には `RA: ARES N64` を追加した。aresはVulkanのParaLLEl-RDPを使い、通常セーブとステートはParaLLEl N64から分離する。

## 計測方法

RG353M、内蔵640×480画面、N64既定の `performance`、4コアオンライン、DMC下限324 MHz。ParaLLEl N64は同一ビルドとHLE RSPを使い、320×240の設定で比較した。aresはSD画質。画面更新は約8秒間の `drm_vblank_event_delivered` から求め、PCMは1秒ごとに8回観測した。画面更新はN64の内部フレーム数とは異なる。XRUN欄は観測回数で、音切れの総数や聴感を示さない。

### マリオテニス64

エキシビション、マリオ対ルイージ、ハードコート。ParaLLEl N64のGLideN64でコート入場時のステートを保存し、同じファイルを別の描画設定でもロードした。aresはメニュー操作で同じ対戦条件まで進めた。

| コアと描画方式 | 画面更新/秒 | PCMのXRUN | 描画 |
| --- | ---: | ---: | --- |
| ParaLLEl N64 / GLideN64 Vulkan | 18.96 | 0/8 | 選手・コート・対戦表示を確認 |
| ParaLLEl N64 / GLideN64 OpenGL ES | 15.00 | 1/8 | 選手と対戦表示を確認。キャプチャ下端に乱れが出る場合あり |
| ParaLLEl N64 / Glide64 Vulkan | — | 2/8 | 起動直後は表示されたが、`QueuePresent` 失敗とスワップチェーン再生成を2試行で再現 |
| ParaLLEl N64 / Rice Vulkan | 18.91 | 2/8 | 対戦表示で斜めの黒帯をキャプチャ |
| ares N64 / ParaLLEl-RDP Vulkan | 8.61 | 2/8 | 同じ対戦のコート入場まで確認 |

GLideN64 OpenGL ESの初回試行ではMaliのシェーダーコンパイラーが動作し、表示が出る前に投入した入力は処理されなかった。画面が出た後に再度ステートをロードして計測した。aresはVulkanのゼロコピー経路を使用した。画面の一部はDRMバッファの読み取り結果で、内蔵画面の目視確認や全場面でのテクスチャ検証は含まない。

### マリオゴルフ64

キノピオトーナメントの1番ホールを使った。Vulkanで作ったティーショット前のステートをOpenGL ESへ引き継いだ。両方でコースとプレイヤーの描画を確認した。

| 描画方式 | 画面更新/秒 | PCMのXRUN |
| --- | ---: | ---: |
| GLideN64 Vulkan | 29.69 | 0/8 |
| GLideN64 OpenGL ES | 22.03 | 1/8 |

### マリオカート64

フロントエンドで両方の起動経路を選び、ルイージサーキットの50ccのレース開始前に作成した同じステートをロードした。両方でアクセルを8秒間保持した。画面にカート、路面、看板が表示され、収録区間の終点ではVulkan側のレースが先に進んでいた。

| 描画方式 | 画面更新/秒 | PCMのXRUN |
| --- | ---: | ---: |
| GLideN64 Vulkan | 37.02 | 1/8 |
| GLideN64 OpenGL ES | 21.62 | 0/8 |

## ビルド

ParaLLEl N64は上流 `7baf0f5ceb592682c945d2212eb76faf8d6dd681`。ares N64 libretroは `920026ea1117bea52b0f6d616ebe28f9d79d7260`。Dockerで両コアをビルドし、共通SYSTEMの205件の起動経路と9コンポーネントの検査を通した。ParaLLEl N64のGLESとVulkan経路のコアもバイト単位で一致した。

共通SYSTEMから取り出したビルドをADBでRG353Mへ適用した。新しいParaLLEl N64の2経路は、フロントエンドから起動したときも、試験時と同じ320×240のレンダリング解像度を使う。ARES N64をフロントエンドから開き、ROM読み込みとMali-G52でのVulkanのゼロコピー経路をログで確認した。利用者のマリオゴルフ64のMupen64Plus-Next MaliSX2のステートをSHA-256で照合し、作業前後の一致を確認した。

標準の再起動後にフロントエンドとADBの復帰を確認した。3経路は共通のコア一覧から選べる。試験時に設定したROM別の起動経路は解除した。

## Bubble実機との照合

GKD Geek（RK3566）でプレイ中の『Mario Kart 64 [V1.0]』を読み取り専用のSSHで確認した。ROMのMD5は `bf964ceca78a13a82055ebda80b95cca` で、RG353MのROCKNIX設定との比較に使った日本版と一致した。Bubbleは `parallel_n64_libretro.so` のGlide64で、RSPは個別指定が見つからず、このROMに対するコア既定はHLE。起動ログはCPU動的リコンパイラー、ベンダーのMali-G52 OpenGL ES、KMS、コア報告の320×240、パネルの640×480・60 Hzを示した。ALSAは同期、遅延設定64 ms、48 kHz出力。CPUは4コア、`performance` で1.992 GHz。約5秒間のGPU負荷6点は200 MHzで20〜30％だった。利用者の報告ではレース中は概ね30 fps。ゲーム内部のフレーム数は今回のSSHでは独立計測していない。 [Bubbleのコアソース](https://github.com/libretro/parallel-n64/blob/1b57f9199b1f8a4510f7f89f14afa9cabf9b3bdd/libretro/libretro.c#L271-L299)

Bubbleの `video_threaded=true` は設定ファイルの値。RetroArchのスレッド描画ラッパーは、コアが今回のようにハードウェア描画コンテキストを要求したときは適用されない。 [RetroArchの条件](https://github.com/libretro/RetroArch/blob/v1.22.2/gfx/video_driver.h#L80-L81)

RG353Mの `MUPEN64-MALISX2` はParaLLEl-RSPとParaLLEl-RDPでより低いレベルのN64処理を再現する。1倍解像度でも、試験時のMaliSX2では `VK_EXT_external_memory_host` がなく、RDRAMをVulkanに直接インポートできずにステージングを使う。同期RDPは `SyncFull` でGPU完了も待つ。各要因の性能差は同一コア・同一場面で個別に計測していない。 [RG353Mの実測](2026-12-01-rg353m-n64-malisx2.md) · [RDRAMの代替経路](https://github.com/libretro/mupen64plus-libretro-nx/blob/98c1b0d877542b01314b3b04272282ba223b65b3/mupen64plus-video-paraLLEl/parallel-rdp/parallel-rdp/rdp_renderer.cpp#L543-L575) · [同期RDP](https://github.com/libretro/mupen64plus-libretro-nx/blob/98c1b0d877542b01314b3b04272282ba223b65b3/mupen64plus-video-paraLLEl/rdp.cpp#L100-L108)

RG353Mの `PARALLEL-N64 VK` はHLE RSPとGLideN64を使う。GLideN64はBubbleのGlide64とは別のレンダラーで、RG353Mの設定ではフレームバッファ再現とRDRAMへの読み戻しが有効。同じRG353M、同一コアのGLideN64で既に行った比較では、Vulkanは37.02回/秒、OpenGL ESは21.62回/秒のDRM提示だった。これらの提示回数と、GKD Geekで利用者が見たゲーム中の約30 fpsは測定対象が異なる。

## Glide64でのマリオカート64再比較

RG353Mで日本版のルイージサーキット、50 cc、1周目のスタート付近を比較した。同一のParaLLEl N64コア、同一のRetroArch実行ファイル、Glide64、HLE RSP、320×240、VSync有効、同期ALSA・64 msを使用した。コアの精度は既定の `veryhigh`。N64既定のCPU `performance`、4コアオンライン、DMC下限324 MHz。走行中の同じステートを両方で自動ロードし、約12秒間アクセルを保持した。

| 描画方式 | レース映像の変化/秒 | DRM提示/秒 | ALSAのXRUN |
| --- | ---: | ---: | ---: |
| Glide64 / OpenGL ES | 21.25（1秒ごとに20〜24） | 42.48 | 151回 / 12.12秒 |
| Glide64 / MaliSX2 Vulkan | 走行を継続できず計測不能 | 12.14秒間に1回 | 終了前に4回 |

映像の変化は内蔵パネルへ送られるDRMバッファを約165回/秒で読み取り、HUDを避けたコース部分の画素ハッシュの変化を数えた。OpenGL ESでは変化の間隔の中央値が48.23 ms、95パーセンタイルが54.73 ms。取得した画像ではカート・路面・柵・アイテムボックスを確認した。DRMの提示回数には同じゲーム画面の再提示も含まれる。 [コアの描画処理](https://github.com/libretro/parallel-n64/blob/7baf0f5ceb592682c945d2212eb76faf8d6dd681/libretro/libretro.c#L1182-L1224)

OpenGL ESの前後の画面でレース時計は3.53秒から13.22秒へ進んだ。実時間に対して約8割の進行で、利用者から音程が低いとの報告があった。音程は周波数として未測定。ALSAのバッファ不足はカーネルのXRUNイベントで確認した。別の予備試行でも画面のハッシュを採取せずに12秒で107回のXRUNを記録した。

MaliSX2 Vulkanも同じステートのロード成功を記録した。GPUが `DATA_INVALID_FAULT (0x58)` を記録し、計測区間に23回の `QueuePresent` 失敗とスワップチェーン再作成が発生した。その後、RetroArchがセグメンテーションフォルトで終了した。タイトル画面から入る予備試行でも同種のGPUフォルトと提示失敗を再現した。

試験用の通常セーブ、ステート、コアオプションは実機の `/run` に分離した。試験後にフロントエンドを起動し、CPUガバナーが作業前の `ondemand` に復帰したことを確認した。
