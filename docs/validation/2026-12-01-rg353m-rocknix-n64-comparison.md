# RG353MでのROCKNIX N64設定とMaliSX2の比較

2026年12月1日（JST）。ROCKNIXの `next` ブランチを `e1ccfe503e722df800d8d5cc47280d4f9916739b` に固定した。指定されているMupen64Plus-Next `f275caf4b2bfa1e6d1c51636746ea793f3d80320` のアーカイブをSHA-256で照合し、ROCKNIXのパッチとAArch64・GLES3のビルド指定を適用してDockerでビルドした。RG353M上のplumOSのRetroArchで、そのコアとRK3566用の `mupen64plus-*` 設定を試験セッションに読み込んだ。 [ROCKNIXのパッケージ定義](https://github.com/ROCKNIX/distribution/blob/e1ccfe503e722df800d8d5cc47280d4f9916739b/projects/ROCKNIX/packages/emulators/libretro/mupen64plus-nx-lr/package.mk) · [RK3566のコア設定](https://github.com/ROCKNIX/distribution/blob/e1ccfe503e722df800d8d5cc47280d4f9916739b/projects/ROCKNIX/packages/emulators/libretro/retroarch/sources/RK3566/retroarch-core-options.cfg)

| 条件 | ROCKNIXのコア設定 | plumOSのMaliSX2 |
| --- | --- | --- |
| コア | Mupen64Plus-Next | ParaLLEl N64 `7baf0f5` |
| 描画 | GLideN64、OpenGL ES 3 | GLideN64、MaliSX2 Vulkan |
| RSP | HLE | HLE |
| 描画設定 | ROCKNIX既定のフレームバッファ再現、ネイティブ解像度係数1、スレッド描画 | 320×240、フレームバッファ再現あり |

実行環境は両方ともRG353M上のplumOS。640×480の内蔵画面、4コアオンライン、`performance`、DMC下限324 MHz、内蔵スピーカー向けの同期ALSA・64 msを共通にした。ROCKNIXのコアとコア設定を移し、plumOSのカーネル、Maliドライバー、KMSと音声経路で測った。

約12秒の実測窓からDRMへの画面提示回数を集計した。音声はLinuxの `__snd_pcm_xrun` を同じ窓で数えた。前回の1秒ごとのPCM状態の観測では、同じ窓内の短いXRUNを取りこぼす。テニスのMaliSX2の初回サンプルはスクリーンショットとスロー切替のボタンが重複したため除外し、元の対戦開始ステートをロードして測り直した。

| タイトル・場面 | ROCKNIX設定の提示fps | MaliSX2の提示fps | ROCKNIX設定のXRUN | MaliSX2のXRUN |
| --- | ---: | ---: | ---: | ---: |
| マリオテニス64、マリオ対ルイージ、ハードコートの対戦開始 | 17.25 | 19.31 | 105 | 133 |
| マリオゴルフ64、プラム、キノピオトーナメント1番ホールのティー | 29.63 | 29.63 | 0 | 25 |
| マリオカート64、マリオ、50cc、ルイージサーキットの発走 | 47.97 | 39.81 | 0 | 28 |

テニスでは両方で選手、ラケット、観客席、対戦表示を確認した。ゴルフでは両方の静止キャプチャでコース、樹木、プレイヤー、クラブ、表示類を確認した。コアごとに同じコースを選んだため、ゴルフの風向やティーからの残距離には違いがある。

カートではコアごとのステートをルイージサーキットの開始演出からロードしてアクセルを12秒間保持した。計測区間にはカウントダウンと発走直後が含まれ、キャプチャ時のレース時計はROCKNIX設定が3.86秒、MaliSX2が4.30秒だった。両方でカート、路面、看板、コースマップを確認した。3場面の比較で明確なテクスチャ欠けを確認できなかった。

観測したXRUNは内蔵スピーカーにつながるPCMの供給不足で、実音の聴取による判定は未実施。試験用設定とステートを `/run` に置いてフロントエンドを復帰させた。ゴルフとカートの既存ステートのSHA-256は作業前後で一致した。
