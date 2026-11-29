# RG353MでのARMSX2とMaliSX2

2026年11月29日（JST）。ARMSX2 2.9.7-14-gc727c2d13cのARM64 SDL版をDockerで取り込んだ。元のアーカイブはSHA-256を照合し、デバッグ情報を取り除いた実行ファイルのSHA-256は `4a36e7021eee60ddce50326ef58229f06bb915268eb528a7a06b46d314b17bb8`。フロントエンドをARM64向けにビルドし、SYSTEMへの組み込み直前の段階で200件の起動経路と各コンポーネントのチェックサムを照合した。[公式SDL版](https://github.com/ARMSX2/ARMSX2/releases/tag/nightly-20261128)

MaliSX2 0.6.1とVulkanローダーは既存のPPSSPP用ファイルを参照する。ARMSX2が `VK_KHR_display` で描画先を取得する際、DebianのGBMではDRIドライバーが見つからなかった。ARMSX2のプロセス内でRK3566のベンダーGBMを使うとVulkanDirectのスワップチェーンを作成できた。4.19.172では既存の表示同期ライブラリーも読み込む。描画解像度は1×。この試験のCPUガバナーは `ondemand`。

SDを焼き直さず、v0.2.1のRG353MへADBで適用した。通常のフロントエンドのPlayStation 2一覧から『デスクリムゾンOX』を起動した。日本版BIOSが認識され、実行したディスクのシリアルは `SLPM-62401`。Mali-G52とMaliSX2の読み込み、640×480のVulkanDirect描画、SDLからALSA経由の内蔵スピーカーPCMが `RUNNING` であることを確認した。FN、SELECT＋STARTのそれぞれでARMSX2のメニューを開き、十字キーでカーソルが移動し、ゲームを閉じるとフロントエンドに戻った。既定のメモリーカード2枚が作成された。初回はゲームのELFが動くまで約18秒、キャッシュ作成後の再起動では約4秒だった。

この試験ではゲーム内の起動直後の表示と操作を確認した。プレイ中の速度、聴感での音質、ほかのタイトル・機種は未確認。公式SDL版のメニューでは日本語のゲーム名の一部が欠ける。公式SDLアーカイブには追加パッチ用の `patches.zip` が含まれておらず、ゲーム起動時に対応する警告がログに残る。

## MTVUの既定値と実機比較

従来のplumOS用初期INIでは設定バージョンを先に指定していたため、ARMSX2の初回設定で4コア機に適用される `vuThread` が書かれず、実行ログは `mtvu=0` だった。RK3566の共通設定でMTVUを有効にし、VU1の処理を別スレッドに移す。既存INIには `vuThread` の指定がない場合にだけ追記する。[Linuxの初回設定](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/pcsx2/VMManager.cpp#L4986-L5010) · [Androidの既定値](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/platforms/android/app/src/main/java/com/armsx2/config/Settings.kt#L117-L125)

RG353Mで『デスクリムゾンOX』の保存済みステートをコピーし、各試行を同じ場面から開始した。内部解像度は1×、MaliSX2 Vulkan、CPUガバナーは `ondemand`、メモリクロック下限は324 MHz。数値は、先頭の約30秒をARMSX2の `PerfLog` が集計したもの。

| 設定 | fps | 計測終了時のEE / VU / GPU負荷 |
| --- | ---: | --- |
| 従来、2試行 | 22.9、22.5 | 100% / 0% / 25〜29% |
| MTVU、2試行 | 36.9、36.6 | 100% / 59〜60% / 26〜27% |
| MTVUとGS描画の並列化 | 35.7 | 100% / 61% / 32% |
| MTVUとIOPスレッドの指定 | 35.7 | 100% / 61% / 26% |

採用した設定はMTVU。平均は22.7 fpsから36.75 fpsに上がった。EEスレッドは引き続き1コアを使い切っている。計測用プロセスではタイムアウトで終了を要求した際にシグナル終了のエラーが出た。各試行の計測値はその前に記録されている。元のセーブステートと計測用コピーは前後でSHA-256が一致した。

修正版をADBで適用した後、フロントエンドの通常経路で `mtvu=1`、640×480のVulkan描画、内蔵スピーカー向けPCMの稼働を確認した。ゲーム内メニューから元のステートを読み込み、実行が再開した。上流はMTVUを使ったステートの安定性について警告を出す。初期設定の生成と、既存INIに明示した `vuThread = false` の保持も確認した。Dockerで200件の起動経路とチェックサム照合を通過した。[ステート処理の警告](https://github.com/ARMSX2/ARMSX2/blob/c727c2d13c973a8144cf5abfb553b060d0c90d01/pcsx2/SaveState.cpp#L185-L192)
