# システム構成

[English](architecture.md) · [ガイドの目次](README.ja.md)

v0.2.4では、起動する本体に合わせてカーネルとデバイスツリー（DTB）を選び、各経路から同じ `/flash/SYSTEM` のplumOS initへ合流します。機種によってLinuxのデバイス番号が異なるため、実機調査では `/proc/mounts` の `/flash` からSD1を特定します。

| 起動データの位置 | 用途 |
| --- | --- |
| 1 MiB | GKD Bubbleの純正FIT。`boot.scr` からDMCを有効化したDTBを使用 |
| 4 MiB | RGB20 ProのRN FIT。SDのSPLがADC値で選択 |
| 6 MiB | GPTの `uboot` 開始位置。JELOS由来のFITからRG353Mなどの機種判定へ。E5 Plusでは専用カーネルとDTBを選択 |
| 8 MiB | GKD mini PLUSの純正FIT。純正U-Bootの機種情報で `boot.scr` が専用経路を選択 |

p1には2つのFITが共存します。p1全体を単一のFITで更新しないでください。[共通SD試験記録](../validation/2026-12-12-gkd-mini-plus-common-probe.md) · [JELOSのソース](../jelos-20240206-source.md)

| 領域 | 役割 |
| --- | --- |
| TF1 p1・p2 | U-Boot FITと機種判定用リソース |
| TF1 p3、`/flash` | ブートファイルと出荷時の `SYSTEM` |
| TF1 p4、`/storage` | 書き込み可能なext4。ランタイム、設定、セーブ、ログ、試験用SYSTEMを保存。 |
| TF1 p5、`/storage/user` | 初回起動時に作成するFAT32の `PLUMOS` ボリューム |
| TF2、`/run/media/sd2` | 任意のROM・BIOS用メディア。選択されたDTBの `mmc2` エイリアスでコントローラーを特定。 |
| `/usr/lib/plumos-353m/frontend` | SYSTEMに格納した出荷時ランタイム。読み取り専用の下層。 |
| `/storage/plumos-rk3566/frontend` | 書き込み可能で永続化される上層を重ねたランタイム |

内部パスの `plumos-353m` は互換性のため維持しています。選択された実機は `/proc/device-tree/model` で確認します。initramfsが呼び出す `/usr/lib/systemd/systemd` はplumOS initへのシンボリックリンクです。稼働中のinitは `/dev/plumos-native-init` または `/proc/1/exe` で確認できます。[ランタイムとストレージの記録](../rk3566-runtime.md)
