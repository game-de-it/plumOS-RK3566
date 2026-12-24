# BIOSファイル名と配置先

[English](bios.md) · [ガイドの目次](README.ja.md)

以下のパスは、SD1の **PLUMOS** ボリューム、またはSD2のルートからの相対パスです。SD2に `BIOS/` があると、そのフォルダがSD1側より優先されます。両方のカードを使う場合は、使うBIOSを有効な方へまとめてください。表のファイル名とサブフォルダは大文字・小文字も合わせ、ゲームや機種に対応するBIOSを用意してください。[SDカードの構成](storage.ja.md)

## BIOSが必要か調べる

1. ゲーム一覧で `SELECT` を押し、`Cores` の名前を確認します。同じゲーム機でも、コアによって必要なファイルが違います。
2. 下表で機種とコアを探します。たとえばPS2のARMSX2はBIOSが必須です。PSPのPPSSPPで通常のゲームを起動する場合は不要です。
3. 表の `BIOS/` は `Roms/` と同じ階層です。例として `BIOS/ps2/scph39000.bin` は、SFTPでは `/storage/user/BIOS/ps2/scph39000.bin` です。ファイル名だけを合わせても、別機種のBIOSは使えません。コピーしたらゲームを起動し直してください。

## セガサターン

**YabaSanshiro-Pirryと旧YabaSanshiroの単体版**は、次の順で最初に見つかったBIOSを使います。日本版のBIOSなら `BIOS/sega_101.bin`、北米・欧州版なら `BIOS/mpr-17933.bin` で配置できます。

1. `BIOS/saturn_bios.bin`
2. `BIOS/sega_101.bin`
3. `BIOS/mpr-17933.bin`
4. `BIOS/saturn/mpr-17933.bin`

**復元したステートを開くと背景しか出ない場合**は、ゲームを終了し、保存時と同じBIOSが上記の順で選ばれるか確認してください。『グランディア』では、外部BIOSがなくても一覧にステートと画像が表示されましたが、戦闘を再開するには元の環境に合わせて `BIOS/saturn_bios.bin` を配置し、FEから起動し直す必要がありました。確認中は元のステートを上書きしないでください。

`saturn_bios.bin` は最優先の名前です。別の実機BIOSを選びたい場合は、先に見つかるファイルを `BIOS/` の外へ移してください。

- **RetroArch Yabanjin** は実機BIOSが必要です。日本版は `BIOS/sega_101.bin`、北米・欧州版は `BIOS/mpr-17933.bin` を優先し、該当ファイルがない場合は `BIOS/saturn_bios.bin`、次にもう一方の地域のBIOSを探します。
- **RetroArchのYabaSanshiro**は、上の1〜3を同じ順で検索します。BIOSは必要です。
- **RetroArchのBeetle Saturn**は、ゲームの地域に応じて `BIOS/sega_101.bin`（日本）または `BIOS/mpr-17933.bin`（北米・欧州）を使います。『KOF '95』と『ウルトラマン 光の巨人伝説』には、それぞれ別途 `BIOS/mpr-18811-mx.ic1` と `BIOS/mpr-19367-mx.ic1` が必要です。[Beetle SaturnのBIOS情報](https://docs.libretro.com/library/beetle_saturn/#bios)

## 家庭用・携帯機・アーケード

| システム・エミュレータ | ファイル名と配置先 | 用途 |
| --- | --- | --- |
| PlayStation · PCSX-ReARMed、SwanStation | `BIOS/scph5500.bin`（日本）、`BIOS/scph5501.bin`（北米）、`BIOS/scph5502.bin`（欧州）、`BIOS/psxonpsp660.bin` | 実機BIOSを使う場合。SwanStationでは `BIOS/ps1_rom.bin` も認識します。 |
| PlayStation 2 · ARMSX2 | `BIOS/ps2/` にPS2から吸い出したBIOS。例 `BIOS/ps2/scph39000.bin` | 必須。ファイル名は固定されません。BIOSの内容で認識します。 |
| ファミコンディスクシステム · FCEUmm、Nestopia | `BIOS/disksys.rom` | ディスクシステムに必要。 |
| Game Boy・Game Boy Color | Gambatte・mGBAなどは `BIOS/gb_bios.bin`、`BIOS/gbc_bios.bin`。Gearboyは `BIOS/dmg_boot.bin`、`BIOS/cgb_boot.bin`。 | 実機の起動ROMを使う場合。 |
| Game Boy Advance · gpSP、mGBAなど | `BIOS/gba_bios.bin` | 実機BIOSを使うときの認識名。必要性はコアによって異なります。 |
| Mega-CD / Sega CD · Genesis Plus GX、PicoDrive | `BIOS/bios_CD_J.bin`（日本）、`BIOS/bios_CD_U.bin`（北米）、`BIOS/bios_CD_E.bin`（欧州） | CDゲームの地域に対応するファイルを用意します。 |
| PCエンジン CD-ROM² · Beetle PCE FAST | `BIOS/syscard3.pce`。旧カードは `BIOS/syscard2.pce`、`BIOS/syscard1.pce`。Game Express用は `BIOS/gexpress.pce`。 | CDゲームに必要。通常はSystem Card 3を使います。 |
| PC-FX · Beetle PC-FX | `BIOS/pcfx.rom` | 必須。 |
| ドリームキャスト · Flycast系 | `BIOS/dc/dc_boot.bin` | 実機BIOSを使う場合。NAOMI・AtomiswaveのBIOSセットは同じフォルダに `naomi.zip`、`naomi2.zip`、`awbios.zip` などを配置します。[FlycastのBIOS情報](https://docs.libretro.com/library/flycast/#bios) |
| Neo Geo（カートリッジ、FBNeo） | `BIOS/fbneo/neogeo.zip` | 使用するROMセットに合うZIPを展開せずに置きます。 |
| Neo Geo CD · NeoCD | `BIOS/neocd/` に `neocd_f.rom`、`neocd_t.rom`、`neocd_z.rom` など | 本体種別に合うBIOSを用意します。認識できるダンプは上流の一覧を参照してください。[NeoCDのBIOS情報](https://github.com/libretro/neocd_libretro#bios-files) |
| 3DO · Opera | `BIOS/panafz1.bin`、`BIOS/panafz10.bin`、`BIOS/panafz1j.bin`、`BIOS/goldstar.bin` など | 対応BIOSから1つを用意します。[OperaのBIOS情報](https://docs.libretro.com/library/opera/#bios) |
| Atari Lynx · Beetle Lynx、Handy | `BIOS/lynxboot.img` | Beetle Lynxで必要。 |
| Atari 5200 · Atari800、A5200 | `BIOS/5200.rom` | Atari 5200のBIOS。 |
| Odyssey² / Videopac · O2EM | `BIOS/o2rom.bin`、`BIOS/c52.bin`、`BIOS/g7400.bin`、`BIOS/jopac.bin` | 選択した本体に合うファイルを使います。 |
| Intellivision · FreeIntv | `BIOS/exec.bin` と `BIOS/grom.bin` | 両方必要。 |
| Channel F · FreeChaF | `BIOS/sl31253.bin`、`BIOS/sl31254.bin`、`BIOS/sl90025.bin` | 本体BIOS。 |

Nintendo DSの既定のDraSticには起動用ファイルが同梱されています。PSPのPPSSPPには、利用者が配置する本体BIOSは不要です。

## コンピューター・その他

| システム・コア | ファイル名と配置先 |
| --- | --- |
| MSX · fMSX | 選択した世代に応じて `BIOS/MSX.ROM`、`BIOS/MSX2.ROM` と `BIOS/MSX2EXT.ROM`、または `BIOS/MSX2P.ROM` と `BIOS/MSX2PEXT.ROM`。 |
| MSX・ColecoVision · blueMSX | 既定では配布版の内蔵データを使います。別の機種データを使う場合は `BIOS/Databases/` と `BIOS/Machines/` を元の構成のまま配置します。 |
| PC-88 · QUASI88 | `BIOS/quasi88/` に `n88.rom`、`n88_0.rom`〜`n88_3.rom`。ディスク用は `disk.rom`、PC-8000用は `n88n.rom`。[QUASI88のBIOS情報](https://docs.libretro.com/library/quasi88/#bios) |
| PC-98 · Neko Project II Kai | `BIOS/np2kai/` に `bios.rom`、`itf.rom`、`sound.rom`、フォントの `font.bmp` または `FONT.ROM`。[NP2kaiのBIOS情報](https://docs.libretro.com/library/neko_project_ii_kai/#bios) |
| PC-98 · Neko Project II（nekop2） | 同じ `BIOS/np2kai/` の `bios.rom` とフォント（`font.bmp` または `FONT.ROM`）。 |
| X68000 · PX68k | `BIOS/keropi/iplrom.dat` と `BIOS/keropi/cgrom.dat`。X68030のIPL名は `iplrom30.dat`。 |
| Amiga · PUAE系、UAE4ARM | 機種に合ったKickstartを `BIOS/` に配置します。例 `kick34005.A500`、`kick40068.A1200`。CD32は `kick40060.CD32` と `kick40060.CD32.ext`。[PUAEのBIOS情報](https://docs.libretro.com/library/puae/#bios) |
| Atari ST · Hatari | `BIOS/tos.img`。 |
| Atari 8-bit · Atari800 | 選択した機種に応じて `BIOS/ATARIOSA.ROM`、`BIOS/ATARIOSB.ROM`、`BIOS/ATARIXL.ROM` など。BASICは `BIOS/ATARIBAS.ROM`。 |
| Sharp X1 · X Millennium | `BIOS/xmil/IPLROM.X1`（X1）、`BIOS/xmil/IPLROM.X1T`（X1 turbo）。 |
| Elektronika BK · bk | `BIOS/bk/` に機種用のROM。例 `B11M_BOS.ROM`、`B11M_EXT.ROM`、`MONIT10.ROM`。 |
| Pokémon Mini · PokeMini | 実機BIOSの名前は `BIOS/bios.min`。 |
| Palm OS · Mu | 機種に合わせて `BIOS/palmos40-en-m500.rom`、`BIOS/palmos41-en-m515.rom`、`BIOS/palmos52-en-t3.rom`、`BIOS/palmos60-en-t3.rom` など。 |

上記はv0.2.2の起動スクリプトとコア情報で確認した名前です。特定タイトル向けの補助データや機種別の追加ファームウェアは、選択したコアの案内を参照してください。[LibretroのBIOS資料](https://docs.libretro.com/library/bios/)
