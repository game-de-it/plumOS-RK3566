# RG353MでのmelonDS VulkanとDraSticの比較

melonDSのVulkan Compute試作版を `6e1fec9189f7eff3ab6cdab298e31924d3d5fe00` に固定した。Vulkan専用のコアビルドからOpenGLソースを外し、ARM64 JITを有効にしてDockerでビルドした。試験用のSDL3 KMSDRMフロントエンドは、melonDSのVulkan 3D・ソフトウェア3Dのどちらでも同じ表示処理とALSA経路を使う。DraSticは既存のr2.5.0.4とOpenGL ES表示ランナーを使用した。 [melonDS Vulkan Computeのソースと上流試験](https://github.com/melonDS-emu/melonDS/pull/2770)

RG353MでVulkan 3Dを選ぶと、実プロセスのマップにMaliSX2 0.6.1の `libvulkan_malisx2.so` が現れた。コアは `Mali-G52 (API 1.1.368)` を選択し、メニューで254ポリゴン・835スパンを含むDSの3DフレームをVulkanに投入した。タイムアタックのスタート地点では、車体、コース、背景、HUDの表示をキャプチャで確認した。走行時のmelonDSの液晶キャプチャには横方向のずれも写った。ソフトウェア3D経路のキャプチャでも同じ種類のずれが出ており、画面採取と実表示の差は未切り分け。 [MaliSX2 0.6.1](https://github.com/bmdhacks/malisx2/releases/tag/v0.6.1)

同じ日本版『マリオカートDS』で、タイムアタックのエイトクロスサーキットをマリオ・Bダッシュで使用した。スタートラインの手前から同じ実時間のアクセル・右入力を送り、各約10秒を計測した。エミュレーション速度の差で到達位置は変わる。内部解像度1倍、フレームスキップなし。CPUは4コアオンライン・`ondemand`、GPUは `simple_ondemand`、メモリ下限324 MHz。PCMは内蔵スピーカー向け。

| 経路 | 区間 | DRM更新/秒 | 最大画面更新間隔 | 物理ALSA XRUN |
| --- | ---: | ---: | ---: | ---: |
| DraStic + OpenGL ES表示 | 10.194秒 | 59.55 | 33.37 ms | 0 |
| melonDSソフトウェア3D | 10.135秒 | 17.66 | 66.75 ms | 89 |
| melonDS MaliSX2 Vulkan 3D | 10.165秒 | 12.69 | 116.69 ms | 64 |

melonDSのコア計測はソフトウェア3Dが17.70 fps・平均49.41 ms/フレーム、MaliSX2 Vulkan 3Dが12.32 fps・平均72.96 ms/フレーム。このfpsはアプリ側で独立に数え、処理時間の平均は `RunFrame()` の呼び出しに限った。DraSticの物理PCMは全11標本で `RUNNING`。melonDSの2経路もPCM出力は生成したが、いずれも再生が継続せず、表にはカーネルで採取したXRUNを載せた。この音声計測には試験フロントエンドの出力処理も含まれる。

MaliSX2 Vulkan 3DのGPU使用率は7〜43%で、200〜800 MHzが観測された。試作レンダラーはフレームをGPUへ投入した後にフェンスを待ち、読み戻した画像をCPU側の2D合成に渡す。実測はコア全体のフレーム処理時間。シェーダー実行と同期・読み戻しの個別時間は未計測。今回の場面では、通常のDraSticが最も安定した。

試験バイナリのSHA-256は `4fc72c0e3b889a4494cd11ad9069ca01c5d0e178f5ec36e0750ccd788996fe8f`。ROMとセーブは専用ディレクトリのコピーを使用した。試験後は通常のフロントエンドの動作と試験プロセス終了を確認した。

## 採用構成

共通イメージのNintendo DSには、DraStic単体版とARM64のOpenGL ES表示ランナーを採用する。共通ビルドの `SYSTEM` を展開して、通常のフロントエンド経路が `standalone:drastic` であり、同梱設定の `frameskip_type` が `0`（無効）であることを確認した。
