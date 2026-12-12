# RG ARC-S の音声出力と共通SDの選択肢

RG ARC-SのRK817では、イヤホン未接続、Playback PathがHP_NO_MICでも、PCM開始時にspk-ctlがloからhiへ変化した。イヤホンとスピーカーアンプが同じアナログ出力を使うため、Speaker単独を廃止した。旧SpeakerとUSB DAC、移動先で使えない選択はAutoとして読む。

DockerでFE、ARM64・armhfルーターとSYSTEMを生成し、212プロファイルと9コンポーネントを検査。ADBで試験起動、FE起動確認後に既定化。SYSTEM SHA-256 は `383944181ef0547e82db3794ab09dca6348e1bea8ab2931b1333bd17ce3aaf2b`。

## イヤホン未接続での実機測定

音量14、48 kHz・16 bitステレオの同じ1秒の信号をplumos_outputで再生。測定時だけaplayの物理側PCM書き込みを観測した。値は符号付き16 bitサンプルの絶対値の最大で、音圧ではない。

| SYSTEM | FE | Playback Path | ピーク |
|---|---|---|---:|
| 変更前 | Headphone | HP_NO_MIC | 11 |
| 変更後 | Headphone | HP_NO_MIC | 0 |
| 変更後 | Speaker + Headphone | SPK_HP | 11 |
| 変更後 | Auto | SPK | 11 |
| 変更後 | Headphoneに戻す | HP_NO_MIC | 0 |

FEで3項目が循環することと、active・healthy・defaultの一致を確認。機種別選択肢、USB優先、イヤホン検出の有無と音量、旧設定は `prototype/emulators/test-audio-menu.sh` で模擬試験した。

## Headphoneでの実機聴取

RG ARC-SのFEからSD2のGB『Aretha (Japan)』をRetroArchのGambatteで起動。Headphone、音量14/20でPCMがRUNNINGの状態から、利用者がゲーム中に有線イヤホンを抜き差しした。接続時はイヤホンから音が出て、抜くとスピーカーに切り替わらず無音になることを確認した。抜去直後の残音の長さは未計測。この聴取結果はHeadphoneのみを対象とする。

## 同時出力と正式採用

RG ARC-Sで利用者が `Speaker + Headphone` を選び、内蔵スピーカーと有線イヤホンから同時に音が出ることを確認した。

実装 `75f7ab3` の[機種別の音声出力設定](../user/operation.ja.md#音声出力)を正式採用した。既定は `Auto`。起動時に機種、イヤホン検出、ミキサーの対応状況に応じて `Headphone` と `Speaker + Headphone` を表示する。今回の聴取確認はRG ARC-Sで実施した。
