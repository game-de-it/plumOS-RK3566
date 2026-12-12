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

## E5 Plus専用の予備SD試験

共通SYSTEMのビルド時に `PLUMOS_E5PLUS_BOOT` に採取ディレクトリを指定し、
4.19.219+用8733bs.koとカーネル内蔵initが確認するモジュールパスを追加。
元のinitramfsのmount-storage.shとpost-sysroot.sh呼び出し、switch_root先から
plumOS initへのリンクを確認した。FEとロゴは縦長DSIに限りfbcon=rotate:1に
合わせて時計回りに90度回転させた。エミュレータ描画は未検証。

```sh
prototype/build-e5plus-trial-sd.sh "$PLUMOS_E5PLUS_BOOT" "$SYSTEM" "$SPLASH_DIR" plumOS-RK3566-E5Plus-trial.img
```

- GPTは共通初回セットアップ用に再作成。LBA 34〜32767は採取元と一致。p1はuboot、p2はtrust。
- p3のKERNEL・DTBは採取元、SYSTEMはビルド結果と一致。extlinuxはbootとdiskのUUIDのみ共通値に置換。
- p4は32 MiBのext4。p3・p4のUUID、p4のPARTUUID、初期化スクリプトの実行属性を確認。
  初回にp4を4 GiBに拡張してp5を作成し、再起動後にユーザー領域を準備する設計。
- sfdisk、fsck.vfat、e2fsck、gzip展開比較、SHA-256照合に合格。
  DockerでFE 212プロファイル、Appsと同梱9コンポーネント、機種別Wi-Fi分岐を確認。
- この段階では実機での起動、p5作成、回転方向、左右スティック、Wi-Fi、USB ADBは未確認。
  CPU電圧・周波数の変更なし。ブートローダーの機種自動選択はまだ組み込んでいない。

| ファイル | SHA-256 |
|---|---|
| SYSTEM | `1c2727438208495624c440c77671846175b1c3d58e971f9d6c54f1f58676df8b` |
| IMG | `a75709500f5656810071642bc260a5846027e6e0f49c3a927cf1094b6aa46c94` |
| IMG.gz | `aff54087d2c717b408744ef62b2cd369c39948e0ab85e896cc751915a76d32e4` |

## 予備SDでの初回起動とUSB接続

- GameMT E5 Plus、Linux 4.19.219+、plumOS 0.2.3。PID 1の呼び出し名はsystemdだが、実体は ../plumos-353m/init へのリンク。FE起動を確認。
- mmcblk0p3は /flash、p4は /storage（ext4、3.7 GiB）、p5は /storage/user（FAT、110.4 GiB）。初期化完了マーカーはv1。
- 8733bsがロードされ、wlan0経由でSSH接続成功。DSI-1は720×1280p61。USB ADBから表示中のFEのフレームバッファを取得できた。
- 最初の接続ではadbdとFunctionFSが動作していたが、PHYはDCP、UDCはnot attached。Mac側のつなぎ直しでもDCPのまま。本体のOTG端子に変更するとSDP、USB=1、UDC configured / high-speedとなった。MacでUSB ADBのrootシェルを開き、SSHとの起動ID一致を確認。再起動をまたぐ再接続は未確認。
- CPUは4コアオンライン。今回のarmclkの観測値は1416 MHz。cpufreq-dtは引き続き初期化待ち。以前の816 MHzは固定上限とは判断できない。
