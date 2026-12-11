# GKD BubbleとRG353Mでの共通SD起動

2026年12月11日（JST）。共通試験イメージのraw SHA-256は `9902ab6881c9e8ca0028faa84fd7a02e988984cdb1513df36ebbfc4ebc6946d6`。

GKD純正SPL用のFITを1 MiB、JELOS系SPL用のFITを8 MiBに配置した。共通試験IMGとv0.2.3のJELOS側のDDR初期化、SPL、FIT、リソース領域、カーネル、DTB、extlinux設定の内容が一致した。GKD側は純正カーネル、DMCを有効にしたGKD用DTBと共通GPT構成用のinitramfsを使う。[Dockerビルド](../developer/build.ja.md)

| 機種 | 実機で確認した起動経路 | Performance中の実測上限 |
| --- | --- | --- |
| GKD Bubble | GKD純正U-Bootとカーネル `4.19.193-g5a07852a55cf-dirty` で起動し、FEとUSB ADBを確認 | CPU 1,992 MHz、GPU 800 MHz、DMC 1,560 MHz |
| RG353M | 同じSDを差し替え、JELOS側のカーネル `4.19.172` とplumOSのinitで起動し、USB ADBを確認 | CPU 1,992 MHz、GPU 800 MHz、DMC 1,056 MHz |

GKD Bubbleで作成したp5を両機種で `/storage/user` にマウントした。同じGPTパーティション識別子を照合し、読み書きを確認した。両機種で共通のPerformance起動処理を使い、終了後にCPUの `ondemand` とGPU・DMCの元の周波数下限が復元された。オフライン検査ではフロントエンドの全98システムでOndemandが既定だった。
