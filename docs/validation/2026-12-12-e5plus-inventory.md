# GameMT E5 Plus 移植前の実機調査

plumOS-E5Pで起動中の1台をSSHから読み取り専用で確認。RK3566共通SDでの起動は未試験。

| 対象 | 確認結果 |
|---|---|
| 起動 | JELOS 20240313-MOD、RK3566-BSP-X55、Linux 4.19.219+、systemd。SDの先頭16 MiBにU-Boot 2017.09-g97c6582を確認。実際に実行された初段の所在は未確定。 |
| SD | mmcblk0のp3は16 MiBから始まるFATの /flash、p4はext4の /storage。p5も既存。内蔵mmcblk2は別媒体。 |
| 起動設定 | /extlinux/extlinux.conf が /KERNEL と /rk3566-evb2-lp4x-v10-linux.dtb を指定。boot・diskのUUIDと fbcon=rotate:1 は実行時引数と一致。 |
| 液晶 | DSI-1、720×1280、DRM表示は61 Hz、パネルのrotationは270。横持ちの論理解像度は1280×720。FEと各描画経路で回転方向を要確認。 |
| 入力 | singleadc-joypad、retrogame_joypad。左右スティック用のABS_X/Y/Z/RZは各±1800。BTN_MODE、左右押し込み、振動対応を報告。音量はadc-keys。物理配置と方向は未検証。 |
| 音声 | RK817 codecとHDMI。Playback PathはSPK、HPとSPK_HPも列挙。出音と同時出力は未試験。 |
| 通信 | SDIO 024C:B733、8733bs.koでWi-Fi接続。DWC3 UDCは確認時未接続。USB ADBは未試験。 |
| クロック | CPU 0〜3オンライン。GPUの列挙上限は800 MHz、DMCは780 MHz。CPUは複数回の観測で816 MHz。負荷時の上限は未確認。 |

## CPU周波数制御の懸念

CPUFREQ_DT、ARM_ROCKCHIP_CPUFREQ、REGULATOR_FAN53555は組み込み済み。
稼働中のDTBはcpu-supplyにTCS452x（I2C 0-001c、vdd_cpu）を指定する。
デバイスは列挙されるがドライバーの紐付けがなく、vdd_cpuも登録されず、
cpufreq-dtがdevices_deferredに残り、policy0は存在しない。
実装チップの種類とプローブ失敗理由は未確定。電圧を変更せず、起動直後のログを優先して確認する。

## 保存範囲と次の試験

SDの先頭16 MiB、KERNEL、配布DTB、8733bs.koは実機とローカルのSHA-256を照合。
稼働中のFDT、カーネル設定、extlinux設定もローカル保存。生データはGitに含めない。
まずE5Pのカーネル・DTB・モジュールを組で維持し、予備SDで共通ユーザーランドを確認する。
共通ブートへの統合にはU-Boot時点で既存機種と区別できる判定が必要。
Linux起動後のモデル名やスティック用ADC値だけを起動判定に使わない。
