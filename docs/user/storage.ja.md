# ゲームとセーブ

[English](storage.md) · [ガイドの目次](README.ja.md)

## ゲームを1本追加する

1. 初回起動が終わったら **START → Shutdown** で電源を切り、SD1をPCに接続します。**PLUMOS** はドライブ名です。中に同名のフォルダを作る必要はありません。
2. 例として、ファミコンのROMを `Roms/nes/Sample.nes` にコピーします。`Sample` は実際のファイル名に読み替えます。別のゲーム機の場合は[対応システム](supported-systems.ja.md)でフォルダ名と拡張子を確認します。
3. SDを安全に取り外して本体に戻し、起動します。TOPから **NES → Sample** を選び、`A` で起動します。一覧に出ない場合は **START → UI Settings → Refresh TOP** を実行します。

```text
PLUMOS/
├── Roms/
│   ├── nes/
│   │   └── Sample.nes
│   └── PSP/
│       └── MyGame/
│           └── EBOOT.PBP
├── BIOS/
└── Images/
```

PSPの自作ゲームは付属ファイルも含めてフォルダごとコピーします。上の例は `MyGame` と表示されます。

## SD2を追加する場合

v0.2.5から、2枚目のスロットでは **FAT32とexFAT** が使えます。1ファイルが4 GiB以上のゲームにはexFATを選んでください。v0.2.4以前でSD2を使う場合はFAT32が必要です。SD1の利用者領域は引き続きFAT32です。

1. SD2の先頭パーティションを使います。フォーマットすると中身が消えるので、既存のカードは先にバックアップしてください。
2. SD2の直下に下表の必要なフォルダだけを作り、ファイルをコピーしてPCから安全に取り出します。
3. 本体の電源を切ってからSD2を挿し、起動します。取り外すときも電源を切ってください。

| SD2の直下 | ゲームの読み込み元 | BIOSの読み込み元 |
| --- | --- | --- |
| SD2なし | SD1 | SD1 |
| `Roms` だけ | SD2 | SD1 |
| `BIOS` だけ | SD1 | SD2 |
| `Roms` と `BIOS` | SD2 | SD2 |

**同じ名前のフォルダは合算されません。** SD2に空の `Roms` があるだけでもSD1のゲームが見えなくなります。SD1のデータは残っているので、電源を切ってSD2を外し、再起動して確認できます。SD2から遊ぶ場合も、下表のセーブ・設定や取得した画像はSD1に残ります。

## ゲームとBIOS

BIOSが必要なゲームは、[BIOSファイル名と配置先](bios.ja.md)で保存先とファイル名を確認してください。ディスク作品は `.cue` や `.m3u` が参照するファイルも、フォルダ構成を保ったままコピーします。

| フォルダの例 | ファイルの例 |
| --- | --- |
| `Roms/nes/` | ファミコンの `.nes` |
| `Roms/sfc/` | スーパーファミコンの `.sfc`、`.smc` |
| `Roms/gb/`、`Roms/gba/` | ゲームボーイの `.gb`、ゲームボーイアドバンスの `.gba` |
| `Roms/nds/`、`Roms/psp/` | Nintendo DSの `.nds`、PSPの `.iso`、`.cso` |
| `Roms/psx/` | PlayStationの `.cue`、`.chd`、`.pbp`、`.m3u` |
| `Roms/openbor/`、`Roms/pyxel/` | OpenBORの `.pak`、Pyxelの `.pyxapp` |

システム別のフォルダ名、拡張子、エミュレータは[対応システム一覧](supported-systems.ja.md)を参照してください。

## 一覧と画像

ゲームを追加したら `START` → `UI Settings` → `Refresh TOP` で一覧を更新します。ジャケット画像はWi-Fi接続後に `START` → `Apps` → `Scraping` から取得できます。取得できるかはROMと配信元の画像によって異なり、取得した画像はSD1の `Images/` に保存されます。

## セーブとバックアップ

フロントエンドから起動した場合、以下のパスはSD1の管理領域 `/storage/plumos-rk3566/frontend/` からの相対パスです。SD2からゲームを起動する場合も、表の保存先はSD1です。

**通常セーブ**はゲーム内のセーブ機能で作るデータです。**ステート**はエミュレータがプレイ中の状態を記録したもので、別のコアや版では読み込めない場合があります。移行前にゲーム内でもセーブしてください。

### SD2で別のSD1に移行する（v0.2.4）

1. ゲーム内でセーブしてエミュレータを終了します。v0.2.3にはこのメニューがないため、今のSD1で[システム更新](updates.ja.md)を行い、**INFORMATION → plumOS** が **0.2.4** になったことを確認します。
2. 電源を切ってから空き容量のあるFAT32のSD2を入れて起動し、**START → System Settings → Backup & Restore** を開きます。SD2のゲームはそのまま残ります。

   **Backup** をAで開きます。追加対象はAで **`[ ]`**（対象外）と **`[X]`**（含める）を切り替えます。Bで分岐に戻れます。

3. 通常セーブ、メモリーカード、ステート、お気に入り、履歴、FE表示設定、ゲーム別コア指定は標準で保存します。必要なら **Include** 項目でRAのリマップとコアオプション、SD1の画像・BIOS・ROMを追加します。SD2の同名フォルダの裏にあるSD1のデータも対象です。

   **SD1のBIOSを使っている場合は、バックアップ前に「Include SD1 BIOS」をONにしてください。** 初期値はOFFです。**Verified** は選択したデータの検証結果です。移行元のSD1にないBIOSは追加されません。すでにバックアップを作成した場合は、移行先に[元と同じBIOS](bios.ja.md)を手動でコピーすることもできます。

4. **Backup to SD2** でAを押し、6秒以内にもう一度Aを押します。**VERIFIED** と日時が表示されるまで電源を切らないでください。エラーが出たら元のカードを消去せず、空き容量とカードを確認してください。
5. シャットダウンし、v0.2.4の共通IMGを書き込んだ別のSD1と同じSD2で起動します。初期設定後に **Backup & Restore → Restore** を開き、**Backup** 行で左右を押して復元する日時を選びます。
6. **Restore from SD2** でAを押し、表示された日時を確認して6秒以内にもう一度Aを押します。選んだバックアップの全項目が復元されます。**RESTORED. REBOOT NOW.** が出たら再起動し、同じゲームとコアでセーブを確認します。確認が終わるまで旧SD1は保管してください。

**復元後にゲームやBIOSが見つからない場合**　SD2直下に `Roms` や `BIOS` があると、そのフォルダは空でもSD2側が優先されます。復元先はSD1です。電源を切り、SD2を外して起動するとSD1側を確認できます。

SD2直下の `plumOS-Backup/年月日-時分秒/` はフォルダごと保管してください。分割ファイルは結合不要です。**Restore → Delete Backup** でAを2回押すと、選択した日時のバックアップが削除されます。上書き前のファイルはSD1のFEルートまたはPLUMOS直下の `.before-日時-識別子/old/` に残ります。復元には一時ファイル用の空き容量も必要です。

SHA-256で破損を検査します。自分で作成したバックアップだけを復元してください。OS、Wi-Fi認証情報、機種固有の設定、RAの全体設定、Pyxel・Ports独自の保存先は対象外です。下記の手動コピーも併用してください。

### PCを使って手動で移行する

1. ゲームを終了し、[SFTPまたはADB](network.ja.md)で本体に接続します。PCから見える **PLUMOS** だけを保存しても、下表のセーブは含まれません。
2. 例としてRetroArchなら `/storage/plumos-rk3566/frontend/saves/` と `/storage/plumos-rk3566/frontend/states/` をサブフォルダごとPCへコピーします。ほかのエミュレータでは下表の相対パスを `/storage/plumos-rk3566/frontend/` に続けます。
3. 新しいSDで一度起動してゲームを終了し、既存のセーブを別に退避してから、同じ場所に戻します。まず同じゲーム・同じコアで通常セーブを読み込めるか確かめます。

| エミュレータ | 通常セーブ | セーブステート |
| --- | --- | --- |
| RetroArch（RA） | `saves/` 以下 | `states/` 以下 |
| PicoArch（PICO） | `saves/<システムID>/` の `.sav` | `state/picoarch/<システムID>/.picoarch-<コア名>-<システムID>/` の `.st0`、`.st1` など |
| DraStic（SA、Nintendo DS） | `config/standalone/drastic/work/backup/` の `.dsv` | `config/standalone/drastic/work/savestates/` の `.dss` |
| PCSX-ReARMed（SA、PlayStation） | `config/standalone/pcsx_rearmed/home/.pcsx/memcards/` のメモリーカード（既定は `card1.mcd` と `card2.mcd`） | `config/standalone/pcsx_rearmed/home/.pcsx/sstates/` |
| SwanStation MaliSX2（RA、PlayStation） | `saves/SwanStation-MaliSX2/` 以下のメモリーカード | `states/SwanStation-MaliSX2/` 以下 |
| YabaSanshiro（SA、セガサターン） | `config/standalone/yabasanshiro/home/.yabasanshiro/backup.bin` | 同じ `.yabasanshiro/` にある `.yss` |
| YabaSanshiro-Pirry（SA、セガサターン） | `config/standalone/yabasanshiro-pirry/home/.yabasanshiro/backup.bin` | 同じ `.yabasanshiro/` にある `.yss` |
| OpenBOR（SA） | `config/standalone/openbor/data/Saves/` | 非対応 |
| Mupen64Plus＋GLideN64（SA、N64） | `state/standalone/mupen64plus-gliden64/save/` | 同じ `save/` フォルダ |
| PPSSPP（SA、PSP） | [PPSSPPの保存先](#ppsspp) | [PPSSPPの保存先](#ppsspp) |
| ARMSX2（SA、PS2、試験対応） | `state/standalone/armsx2/ARMSX2/memcards/` の `.ps2` | `state/standalone/armsx2/ARMSX2/sstates/` の `.p2s` |

RetroArchではコアやROMの親フォルダで分けられたサブフォルダも確認してください。セーブやステートへの対応とファイル形式はコアによって異なります。書き込み可能なディスクイメージを使うゲームでは、ディスク自体に変更が保存される場合もあります。

N64の `RA: MUPEN64-MALISX2` は、通常セーブを `saves/N64/Mupen64Plus-Next (MaliSX2)/`、ステートを `states/N64/Mupen64Plus-Next (MaliSX2)/` に保存します。コアを切り替えても、それぞれのセーブは残ります。

`RA: PARALLEL-N64 GLES` と `RA: PARALLEL-N64 VK` は `saves/N64/ParaLLEl N64 (GLideN64)/` と `states/N64/ParaLLEl N64 (GLideN64)/` を共有します。`RA: ARES N64` は `saves/N64/ares N64/Nintendo 64/` と `states/N64/ares N64/` を使います。

PyxelとPortsの保存先はゲームごとに異なります。ホームフォルダに保存するPyxelゲームでは `state/pyxel-home/` を確認してください。PortMasterから起動するPortsでは `state/portmaster/home/` と `state/portmaster/data/upstream/` も確認してください。ゲーム自身がゲームフォルダに保存する場合もあるので、SD2のゲームフォルダもバックアップ対象に含めてください。Pyxelの共通ステート機能はなく、Portsのステートは各移植版の実装によります。

バックアップ前にエミュレータを終了してください。カード全体をバックアップするか、SFTPやADBで該当フォルダをコピーします。PicoArch、PCSX-ReARMed、YabaSanshiroではドットで始まるフォルダも含めてください。ステートを移行する場合は、作成時と同じエミュレータとコアを使ってください。

### Saturn

既定の `SA: YABASANSHIRO-PIRRY` は、自身の `backup.bin` がまだなければ、通常版YabaSanshiroの通常セーブを初回起動時にコピーします。その後の通常セーブは各エミュレータの保存先に書き込まれます。通常版のセーブステートを続ける場合は、ゲーム一覧で `SELECT` を押して `SA: YABASANSHIRO` を選んでください。

### PPSSPP

PSPのゲームは、既定でPPSSPP 2.0のMaliSX2で起動します。ゲーム一覧の `SELECT → CORES` から版と描画方式を選べます。Appsには `PPSSPP 2.0` と `PPSSPP 1.20.4` が別々にあり、それぞれMaliSX2でメインメニューを開けます。ゲームがSD2にある場合も、以下の保存先はSD1です。

| データ | 保存先 |
| --- | --- |
| ゲーム内で保存した通常セーブ。両版で共有 | `/storage/plumos-rk3566/frontend/config/standalone/ppsspp/ppsspp/PSP/SAVEDATA/` |
| PPSSPP 2.0のステート・設定 | `/storage/plumos-rk3566/frontend/state/standalone/ppsspp-2.0/config/ppsspp/PSP/` |
| PPSSPP 1.20.4のステート・設定 | `/storage/plumos-rk3566/frontend/config/standalone/ppsspp/ppsspp/PSP/` |

各版のステートは `PPSSPP_STATE/`、設定とボタン割り当ては `SYSTEM/` にあります。既存の1.20.4のステートから再開するときは1.20.4を選んでください。セーブを移行するときはPPSSPPを終了し、`SAVEDATA/` のゲーム別フォルダを中のファイルごとコピーします。[SFTPとUSB ADBの接続方法](network.ja.md)
