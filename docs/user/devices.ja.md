# 対応機種

[English](devices.md) · [ガイドの目次](README.ja.md)

共通SDイメージは起動時に本体を判定します。RGB30のr1とr2にも同じイメージを使います。[機種別のエミュレータメニューの開き方](operation.ja.md#機種別のエミュレータメニュー)

## v0.2.4で新たに対応した5機種

- GKD Bubble
- GKD mini PLUS
- Powkiddy RGB20 Pro
- Powkiddy RGB20SX
- GameMT E5 Plus

**この5機種では、v0.2.4の共通SDイメージをSD1に書き込んでください。** 旧版のSDをSystem Updateで更新しても、起動領域やカーネルは変わりません。

[SDの作成手順](install.ja.md) · [旧SDからの移行](updates.ja.md)

## 対応機種一覧と確認範囲

[共通SDの起動試験](../validation/2026-12-12-gkd-mini-plus-common-probe.md)では11機種・12台でFEを確認しました。RG353M、RG353V、E5 Plusは内蔵Androidを残したまま起動できました。表には以前の版での動作確認と利用者からの報告も含みます。

| 機種 | 実機での確認範囲 |
| --- | --- |
| GKD mini PLUS | 共通SDでFEとUSB ADB、他の本体で作成したゲーム領域の引き継ぎ。メニューは右側のFN。 |
| Powkiddy RGB20 Pro | 共通SDでFE、左右スティック、音量ボタン。FNの代わりにボタンの組み合わせを使用。 |
| Powkiddy RGB20SX | 共通SDでFE、Wi-Fi、左右スティック、FN、音量調整。RGB30と同じSDを使用可能。 |
| GameMT E5 Plus | 共通SDでFE、画面の向き、音声、USB DAC、スリープ復帰。USB ADBはOTG端子で確認。 |
| Anbernic RG353M | 起動、フロントエンド、SD2、Wi-Fi、USB ADB、代表的なエミュレータ・音声・スリープ |
| GKD Bubble | 共通IMGからの起動、フロントエンド、USB ADB、初回の利用者領域作成、Performanceでの上限到達と終了後の復元。[共通IMGの実機検証](../validation/2026-12-11-gkd-bubble-common-boot.md) |
| Anbernic RG353V | 起動、SD2、USB ADB、USB接続中の電源投入、代表的なエミュレータ・Apps・音声・スリープ |
| Anbernic RG353PS | 利用者から実機での動作報告あり。 |
| Anbernic RG ARC-S | 共通IMGからの起動、内蔵画面の向き、6ボタン、SD2、2.4 GHz Wi-Fi、SSH、代表的なエミュレータ・Apps・スリープを確認。 |
| Anbernic RG ARC-D | 利用者から実機での動作報告あり。内蔵Androidを残した状態での起動可否は未確認。 |
| Anbernic RG503 | 起動、960×544表示、SD2、別ケーブルでのUSB ADB、代表的なエミュレータ・Apps・音声・スリープ |
| Powkiddy RGB30 r1 / r2 | 両方で起動、基板の自動判定、フロントエンド、ADB。SD2・エミュレータ・音声の詳しい試験はr2で実施。 |
| Powkiddy RK2023 | 起動、640×480表示、SD2、USB ADB、代表的なエミュレータ・Apps、スリープ、USB DACから内蔵スピーカーへの切り替え。試験機ではWi-Fiハードウェアが検出されていない。 |
| Powkiddy RGB10 Max 3 | 利用者から実機での動作報告あり。画面の向き、音声出力、シャットダウンの修正は先行版で確認済み。内蔵Wi-Fiの接続も利用者が実機で確認済み。 |

RGB10 Max 3、RG ARC-D、RG353PSは利用者からの動作報告に基づく対応機種です。今回のv0.2.4共通IMGの実機試験には、この3機種は含まれていません。

RG353PとRG353VSは実機起動の確認待ちです。RG353P用の機種定義はイメージに収録されています。[機種ごとの検証記録](../boot-and-device-support.md)
