# Issue #2 — SaturnのSEGAロゴ後の黒画面（2026-12-15）

『Dead or Alive』日本版では、v0.2.3でサブCPUのSH-2の同期を制限した変更が黒画面の再現条件になった。v0.2.4でも、この条件だけを元に戻した比較用ビルドはSEGAロゴを通過した。配布設定は変更していない。

[Issue #2](https://github.com/game-de-it/plumOS-RK3566/issues/2) はRG-ARC-Dでの3本の回帰報告。SEGAロゴ後の黒画面を具体的に説明しているのはRadiant Silvergunについて。[開発元の計測表](https://github.com/pirrypirrypirry/yabasanshiro-pirry-release/blob/v1.6.4_dArkOS/tested-games-fps-vdp1.md) はR36S、dArkOS、PIRRY 1.6.4で、Dead or Aliveの版も今回と異なる。

## 配布物の比較

v0.2.2とv0.2.3の圧縮IMGと更新パッケージを保存済みのSHA-256で照合した。各版とも、IMGのSYSTEM内と更新パッケージ内でPIRRY実行ファイルはバイト単位で一致した。

| 版 | 実行ファイルのSHA-256 |
| --- | --- |
| v0.2.2 | a99614917b9d2fbaa3141419d3ee1f2406f057bcec77f96d93f3ac0d962f9cce |
| v0.2.3 | 1daa82a2577f720cba7ed200d196148a532585a340ce11ae995d6917a16d1ea3 |
| v0.2.4（SYSTEMから抽出） | 41f61e6b2d368dbfcc5b4cc1bf1a1525865fd4a7191d4c8ca846239347f3d671 |

- v0.2.2とv0.2.3のランチャーは同一（SHA-256 `3138e46f69c91b0f996dc9d46cad805909a9247ca9c876af636b249ce3746f8f`）。FEのSaturn定義、ARC用SDL、Maliライブラリ、キーマップ、DMC設定スクリプトも一致。
- 引数は両版とも `-nf -r 3 -a -i "$rom"`。BIOSディレクトリの `saturn_bios.bin`、`sega_101.bin`、`mpr-17933.bin`、`saturn/mpr-17933.bin` の順で最初に見つかったものを `-b` で渡す。v0.2.4でもARCは同じ引数。
- 元ソースは[1.6.3のb50948b](https://github.com/pirrypirrypirry/yabasanshiro-pirry/commit/b50948b36ebe3f89e938a4bc05e2e9ff27a11565)。v0.2.3のビルドで追加されたのは `pirry-sh2-input-capture.patch` と `pirry-cdda-track-type.patch`。3版とも再ビルドして配布物とELFセクションを照合し、差は `.note.gnu.build-id` のみだった。

## 同一ディスクとBIOSでの比較

- Dead or Alive 日本版 T-3603G V1.001、CloneCD。IMGのSHA-256は `48d103c1c2ac29c1c6c6e745a3f7929dd07a420afc7a1ae69008ddf6633955a3`。同じCCD・IMG・SUBを読み取り専用で使用。
- `saturn_bios.bin`（SHA-256 `ae4058627bb5db9be6d8d83c6be95a4aa981acc8a89042e517e73317886c8bc2`）を明示。毎回新しいHOMEで、既存のバックアップRAMやステートを使わず、配布版の初期設定と同じ引数で直接起動。
- Linux ARM64 Docker、SDL offscreen、Mesaソフトウェア描画、音声はdummy。MesaでARMのフレームバッファフェッチ拡張が使えないため、全条件で同一の試験用ライブラリを読み込み、シェーダーを送る時点でARM拡張の読み出しをEXT拡張のinoutに置換した。配布バイナリは変更していない。実機の速度や音質の比較には使えない。
- SDLの画面交換直前に90回ごとに縮小画像を採取。上端のFPS表示を除外して画面の変化を調べた。

| 比較条件 | SEGAロゴの後 |
| --- | --- |
| v0.2.2 配布版 | 読み込み、TECMO、TrueMotion、ムービーへ進行 |
| v0.2.3 配布版 | 黒画面。別の起動でも再現 |
| v0.2.2 ＋ CD-DA変更のみ | TECMO、TrueMotionへ進行 |
| v0.2.2 ＋ SH-2変更のみ | 黒画面 |
| v0.2.4 配布版 | 黒画面 |
| v0.2.4 からSH-2変更を両方除外 | TECMO、TrueMotionへ進行 |
| v0.2.4 からメイン側の同期制限のみ除外 | 黒画面 |
| v0.2.4 からサブ側の同期制限のみ除外 | TECMO、TrueMotionへ進行 |

全条件で画面交換1,530回まで確認。配布版v0.2.2とv0.2.3は別途3,600回まで比較した。v0.2.3では990～3,600回の全採取画像で、上端を除いた領域にRGBいずれかが20を超える画素がなかった。画面交換自体は続いた。

## 変更候補と未確認事項

[SH-2パッチ](../../prototype/emulators/pirry-sh2-input-capture.patch)の `SSH2InputCaptureWriteWord` では、入力キャプチャ割り込みをマスクしている間、サブCPUをその場で追いつかせる処理も抑止している。比較用ビルドではこの同期条件から `SSH2->onchip.TIER & 0x80` の判定だけを除いた。割り込み送信条件、再入防止、メイン側、CD-DA、描画修正は維持した。ボタン入力の設定とは別の処理。

RG-ARC-D実機、報告者のディスク・BIOS、Radiant Silvergun、Cotton 2は未確認。正式採用の前に元のSH-2変更で検証したFighting Vipersと、CD-DA変更で検証したバーチャロンも再確認する。
