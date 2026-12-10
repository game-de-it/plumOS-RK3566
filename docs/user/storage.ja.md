# ゲームとセーブ

[English](storage.md) · [ガイドの目次](README.ja.md)

## ゲームとBIOS

ゲームROMと、必要な場合は対応するBIOSを用意してください。SD1の **PLUMOS** ボリュームまたはFAT32のSD2で、ルートの `Roms/<機種別フォルダ>/` にROMを、`BIOS/` にBIOSを置きます。SD2にROMまたはBIOS用フォルダがある場合は、対応するSD1側のフォルダより優先されます。エミュレータごとの認識名は[BIOSファイル名と配置先](bios.ja.md)を参照してください。ディスク作品の `.cue` や `.m3u` が参照するファイルは一緒に置きます。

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
