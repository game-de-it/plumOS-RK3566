# GameMT E5 Plus のCPU制御とN64音声

[表示・入力の試験](2026-12-12-e5plus-panel.md) に続き、同じ試験SDをADBで更新した。eMMCとカーネルは変更していない。

## 基板の確認と復旧

- 元のDTBはCPU電源にTCS452x（0x1c）を指定。実機で再度読み取り、0x1cは応答なし、0x40のレジスタ3は0x88。起動後にFAN53555 Option 8 Rev 1と検出された。CPU電源の登録後にcpufreqのpolicy0が生成された。
- この個体のSDだけで、既存の試験ビルドオプション `PLUMOS_E5PLUS_CPU_REGULATOR=fan53555` が生成する `e5plus-fan53555.dtb` を選択した。電源チップの記述、制約範囲と参照先だけを変更。動作点の電圧表および温度制御の75/85/115℃は保持。未確認の基板に固定適用しない。
- 純正DTBを残し、元のextlinux.confは同じディレクトリのextlinux.stockにも保存した。このSDで元に戻すときは電源を切り、PCから起動領域の `extlinux/extlinux.stock` を `extlinux/extlinux.conf` にコピーする。
- 4コア、既定Ondemand、408〜1992 MHz。PerformanceでCPU 1992、GPU 800、メモリ780 MHzを観測。終了後にOndemand、GPU下限200、メモリ下限324 MHzに復帰。

## マリオカート64の比較

FEと同じランチャーを使用。Mupen64Plus-Next＋MaliSX2の起動約17秒後から4秒間、約50 msごとにALSAの再生状態を取得した。XRUN列は状態を観測した標本数で、音切れの回数ではない。起動時のシェーダーコンパイル等により進行度は変動する。レース中の速度、音程、聴感は未評価。

| CPU制御 | ALSA | XRUN / 標本数 | trigger_timeの種類 |
|---|---|---:|---:|
| 純正DTB、1416 MHz観測 | alsa | 13 / 78 | 60 |
| FAN53555、Ondemand | alsa | 18 / 77 | 62 |
| FAN53555、Performance | alsa | 12 / 78 | 57 |
| FAN53555、Ondemand | alsathread 試行 | 0 / 77 | 1 |

最大クロックでもXRUNが残った。既存のParaLLEl N64と同様にMupen64Plus-Next＋MaliSX2でのみ追加の音声設定を一時構成へ書く。全機種共通のコア単位の変更で、共有設定と既定コアは維持。旧設定、未設定、適用済みの3パターンから同一の起動スクリプトになることを確認した。

OpenBORとMupen64Plus＋GLideN64単体も正立を確認し、各4秒でXRUN観測なし。OpenBORではタイトルからFNでメニュー表示を確認した。GLideN64単体はFN後もゲーム画面だった。
GLideN64単体にはゲーム内メニューがないため、これは[操作ガイド](../user/operation.ja.md)どおりの挙動。

## Dockerで再構成したSYSTEM

SHA-256 は `e19b58c248e42cf5e3ac2f98d99e9004e75b13171c872a5a61acad4d20beb999`。
212プロファイル、表示対象Apps、9コンポーネントの検査と、E5 Plus向けの表示・入力対応の検査を通過。ADB転送後に端末上で照合し、試験起動後のactive・healthyを確認してからdefaultに保存した。旧SYSTEMは残した。

| 同じ起動操作、Ondemand | 最初の4秒 XRUN / 標本数 | 続く30秒 XRUN / 標本数 | 最高温度 |
|---|---:|---:|---:|
| Mupen64Plus-Next＋MaliSX2 | 0 / 77 | 0 / 577 | 66.25℃ |
| ParaLLEl N64（既定） | 0 / 76 | 0 / 574 | 57.78℃ |

どちらも実行時の追加設定でalsathreadを確認し、全標本でRUNNING、各観測窓のtrigger_timeは1種類。FN相当入力で正立したクイックメニューを確認。短い音の欠落や音程の変化はALSA状態だけでは判断できない。AAやレンダリング解像度、ゲームごとの設定は変更していない。

最終構成でmem（s2idle）からRTCで12秒後に復帰。FEは同一PID、wlan0はup、USB ADB再接続、Ondemand維持、音量キー相当の入力で8→7→8を確認。
