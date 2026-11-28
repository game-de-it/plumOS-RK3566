# RG353MのFlycast Vulkan試験

2026年11月28日（JST）。Dreamcastの選択肢に `RA: flycast_malisx2` を追加した。既定の `retroarch:flycast_xtreme` は維持した。同じソースで比較するため、比較対象には `retroarch:flycast` を使った。比較した両経路のFlycastソースは `2ff10303554f9ab310bd4a71252d4b2519a6b523`。Vulkan版はRetroArch 1.22.2の `khr_display` を使い、実行時にPPSSPP同梱のMaliSX2 0.6.1とVulkanローダーを参照する。

DockerのARM64ビルドでVulkan対応RetroArchとFlycastコアを生成した。両バイナリをv0.2.1と同じ構成のSYSTEMに入れ、197件の起動経路、Apps、9コンポーネントの検査を通過した。試験用SYSTEMのSHA-256は `6361ae50bb51d6a86aecc787315dacf427d38a71f67ad7532df84e26c3ebf853`。

## 実機での起動と描画

RG353MのストレージにSYSTEMを転送し、SHA-256を照合したうえで1回限りの試験起動を選択した。試験SYSTEMでフロントエンドが起動し、稼働状態が `healthy` になった。SDとブート領域の再書き込みは不要だった。

SD2の『Crazy Taxi（日本版）』を同じフロントエンドのランチャーから両経路で起動した。Vulkan版は実機のMali-G52をVulkan 1.1.368として認識し、FlycastのVulkanレンダラーと640×480のスワップチェーンを初期化した。内蔵DSI画面のフレームバッファを取得し、タイトルと文字が描画されていることを確認した。内蔵スピーカー側は両経路でALSAのハードウェアポインタが進んだ。

## 『Crazy Taxi』の走行中

利用者が各経路で同じモードを操作し、各15秒の内蔵DSI画面のフレーム提示を比較した。CPUガバナーは両方とも `ondemand` で、CPU 0–3がオンライン。提示FPSはDRMイベントから算出した。

| 経路 | 提示FPS | 提示間隔の95パーセンタイル | 実際のプレイでの報告 |
| --- | ---: | ---: | --- |
| RA: flycast（OpenGL ES） | 22.39 | 66.64 ms | 音程が低い |
| RA: flycast_malisx2（Vulkan） | 53.52 | 33.36 ms | スロー、音程低下、テクスチャの点滅 |

Vulkan版の走行画面を内蔵パネルのフレームバッファから取得できた。動作速度と描画に問題が残っているため、MaliSX2経路は比較用とし、配布版の既定は維持する。
