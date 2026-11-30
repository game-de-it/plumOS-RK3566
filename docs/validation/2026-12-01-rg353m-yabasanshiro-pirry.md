# RG353MのYabaSanshiro-Pirry起動経路

2026年12月1日（JST）。Saturnのコア選択に `SA: YABASANSHIRO-PIRRY` を追加した。既存のSaturn用プロファイルとシステム既定を維持し、今回の『Burning Rangers (JP)』だけをFEのコア設定からPirryに指定した。既存のSDでADBから配備し、SD2の `Roms/saturn/Burning Rangers (JP)/` にCUEと照合済みのIMGを置いた。

実機のFEから標準操作で起動した。プロセス引数に `-nf -r 3 -a`、対象CUE、`saturn_bios.bin` を確認した。内蔵画面にPirryのFPS表示が出て、内蔵スピーカー向けPCMが `RUNNING` になった。FNでPirry 1.6.3のメニューを開閉できた。

| 実機状態 | CPUガバナー | メモリ下限 |
| --- | --- | ---: |
| 起動前 | `ondemand` | 324 MHz |
| FEからPirry起動中 | `ondemand` | 1056 MHz |
| ゲームを終了しFEに復帰 | `ondemand` | 324 MHz |

メモリ下限にはFlycast 2021とARMSX2で使う共通処理を利用した。保存先は `config/standalone/yabasanshiro-pirry/home/.yabasanshiro/`。Dockerのエミュレータ一式と既存SYSTEMへの組み込み経路にも追加した。 [対応するソース](https://github.com/pirrypirrypirry/yabasanshiro-pirry/tree/b50948b36ebe3f89e938a4bc05e2e9ff27a11565)

Dockerで固定リビジョンのAArch64ビルドとSYSTEMの再梱包を実行した。配布ランタイム検証で206のFEプロファイルとパッケージの照合が通り、生成したSYSTEMをSHA-256で照合した。実機の初回配備には同じソース・ビルド条件で事前に計測済みのバイナリを使用した。

## 炎の表示と救出シーン

初回プレイの10秒区間36件で、DRMのフリップ完了は46.79〜60.08回/秒、中央値は59.98回/秒だった。ALSAのXRUNは0件。DRMの回数には同じ絵の再提示も含まれるため、ゲーム内の描画更新は内蔵画面のキャプチャで比較した。

実機プレイで炎の欠落と、救出時に音声だけ流れて画面が止まる症状が報告された。ステートを退避し、FEの同じ起動経路から同じステートを比較した。未修正版では通路の炎が欠け、修正版では同じ位置に炎が表示された。どちらも待機中は画面が変化し続け、音声PCMの書き込み位置も進んだ。退避したステートと実機のスロット0はSHA-256が一致した。

Pirryでは描画スレッド以外からのVDP1フレームバッファ読み出しに、描画結果を含まないCPU側のバッファを返していた。既存のplumOS向けYabaSanshiroの読み戻し処理を参照し、GLESコンテキストを持つ描画スレッドで読み戻し、同じ描画結果を複数回読む場合は保存済みのピクセルを再利用するようにした。この変更はPirryの共通処理に適用した。

修正版をDockerビルドに組み込み、実機試験版と再ビルド版のARM64実行コードが一致することを確認した。修正版を含むSYSTEMも配布ランタイム検証とSHA-256照合を通過した。救出シーンそのものは再試験待ち。救出時の画面停止が解消したかは未確認。
