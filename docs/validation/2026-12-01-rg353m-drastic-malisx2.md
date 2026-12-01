# RG353MでのDraSticとMaliSX2の表示試験

配布版DraStic r2.5.0.4の本体はARM32で、SDL2のNDSドライバーを介して描画済みの32ビットピクセルを共有メモリ `NDS_SHM` に送る。plumOSは別プロセスのARM64ランナーで画面の配置・拡大・合成・表示を処理する。現行ランナーの実機ログはARMのMali-G52向けOpenGL ESを示した。MaliSX2のLinux版はARM64のVulkan ICDなので、DraStic本体と表示ランナーを分けたまま、ランナーの表示処理に利用できる。 [DraSticのビルド入力](../../prototype/emulators/prepare-bubble-source.sh) · [MaliSX2 0.6.1](https://github.com/bmdhacks/malisx2/releases/tag/v0.6.1)

DockerでSDL3のKMSDRM/Vulkanと、既存の共有メモリから画面を受け取る試験ランナーをARM64向けにビルドした。SDL3はARMSX2で固定している `c727c2d13c973a8144cf5abfb553b060d0c90d01` の内蔵ソースを使用した。DraStic本体・入力処理・ALSA・ROMは両経路で共通。MaliSX2 0.6.1とplumOSのLinux 4.19.172向けKMS互換ライブラリを使い、`renderer=vulkan` と実プロセスにロードされた `libvulkan_malisx2.so` を確認した。

一時ディレクトリで実機の通常ランチャーを使い、『New スーパーマリオブラザーズ』のWORLD 1で同じステートを読み込んだ。RG353Mの内蔵画面でゲームとDraSticメニューの表示、実行中の内蔵スピーカーPCMの進行、試験終了後の通常FE復帰を確認した。フレームスキップ無効、CPUは4コアオンライン・`ondemand`、GPUは `simple_ondemand`。

| 表示経路 | 計測区間 | DRM更新/秒 | 最大更新間隔 | 25 ms超 | ALSA XRUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| 現行のOpenGL ES | 10.23秒 | 59.62 | 33.34 ms | 4 | 1 |
| MaliSX2 Vulkan | 10.19秒 | 59.95 | 16.83 ms | 0 | 0 |

どちらもPCMの11標本すべてが `RUNNING`。表示ランナーのCPU時間は毎秒43.3から21.8 ticksに下がり、GPU使用率の中央値は14%から24%に上がった。GPUは両方の観測区間で200 MHzだった。この表は1場面・各1回の表示計測で、音声の評価はPCMとXRUNによる。DSのCPU・3D描画エミュレーションは従来どおりDraStic本体で行うため、試験結果が示す改善の範囲は、二画面の合成と液晶への表示。高負荷場面、各画面レイアウト、他機種での効果は未計測。

試験のROM・設定・ステートは専用ディレクトリを使い、終了後は現行経路に戻した。
