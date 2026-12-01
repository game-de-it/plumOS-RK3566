# RG-ARC-Sの実機検証

## SD2と入力

差し替えたSD2は `/dev/mmcblk2p1` として認識された。実機の `mountinfo` で、SD2の `/roms` が `/storage/user/Roms` に読み書き可能な状態で割り当てられていることを確認した。試験用のFC、GB、GBA、メガドライブ、DSのROMは、このSD2のシステム別ディレクトリ内に配置した。

本体の印字順に6ボタンを押して、evdevの押下と解放を採取した。

| 本体 | A | B | C | X | Y | Z |
| --- | --- | --- | --- | --- | --- | --- |
| evdevコード | 305 | 304 | 318 | 307 | 308 | 317 |

起動時にカーソルが勝手に移動するとの報告を受け、無操作でevdevを採取した。十字キーの押下はなく、4本のアナログ軸は `1786, 1786, -1787, -1800` を返した。RG-ARCにはアナログスティックがないが、BSPと既存カーネルの組み合わせでは、内蔵パッドが実在しないADC軸も登録する。既存BSPドライバーはAMUX数が0の構成でGPIOボタンまで登録しなくなるため、RG-ARCのDTBだけで、軸の全範囲を覆うfuzzを指定した。GPIOボタンと入力機器IDを維持する。 [BSPドライバー](https://github.com/RetroGFX/rk356x-kernel/blob/3e709e40909016fdf4394d56544ab86a3bd5603d/drivers/input/joystick/singleadcjoy.c) · [Linuxの入力フィルター](https://github.com/torvalds/linux/blob/v4.19/drivers/input/input.c)

既存のTF1でRockchip resourceとFAT上のRG-ARC DTBを更新した。更新前に両方をバックアップし、他機種を含む既存resourceエントリとRG-ARC DTBのSHA-1を照合した。逆コンパイル後の差分は `button-adc-fuzz = 8192` の1項目。電源投入後、実際に選ばれたDTBにその値があり、4軸がすべて0、押下中のキーが0件、15秒間の入力イベントが0件だった。利用者も、電源投入後にカーソルが勝手に移動しないことを確認した。

## スリープと無線

利用者は `mem` スリープから復帰できたことを確認した。DTB修正後に20秒のRTCタイマーを使って再試験し、`PM: suspend entry (s2idle)` と `PM: suspend exit`、同じFEのPIDとboot ID、USB ADBの復帰を確認した。復帰後もアナログ4軸は0、押下中のキーが0件、15秒間の入力イベントが0件だった。

内蔵無線はRTL8821CS。SSIDの一覧表示、利用者によるパスワード入力、5 GHzでの接続、DHCP、Macとのpingを確認した。電源を入れ直した後は一時的に `ASSOC-REJECT status_code=1` が続いた。後から無線が `COMPLETED` になった時点でもIPv4アドレスは未取得だった。通常のWi-Fi有効化処理をもう一度呼ぶと、同じ保存済み設定でDHCPが通り、Macからも疎通した。

起動時に一度目の待ち時間を過ぎた場合は、その後の接続完了を待ってDHCPを再実行する処理をRG-ARC向けに追加した。

## エミュレータのビルド

内蔵DSIが縦長のモードを返す場合に、RetroArchのソフトウェアDRMとKMS GLES、SDL2 KMS GLES、PicoArch、DraStic、PPSSPPのVulkan直描画でRG-ARCの向きを扱う。メガドライブのGenesis Plus GXはRG-ARC専用のRetroArchリマップで6ボタンパッドを既定にする。YabaSanshiroとPirryも本体の印字に合わせ、既存のユーザー編集済みキーマップを保持する。

上記をDockerでビルドした。SYSTEMの検査で208件のFEプロファイルとコンポーネントのチェックサムを照合し、生成したシェルスクリプトの構文を確認した。キーマップはRG-ARCの既定値を生成し、別機種に移した際に従来の既定値へ戻ることと、編集済みファイルを保持することを確認した。

## 描画経路ごとの実機試験

SD2のROMを通常のFE経路と同じコマンドで起動し、内蔵DSIのDRMバッファーを取得した。PCMの `hw_ptr` と `appl_ptr` は内蔵スピーカーのカードで計測した。音声出力の連続性をサンプル間で調べるための検査で、聴感による音飛び判定や各タイトルの完走試験は含まない。

| 経路 | 試験タイトル | 画面と音声 |
| --- | --- | --- |
| RetroArchソフトウェアDRM | Binary Land、Bare Knuckle | 正しい向き。PCM進行。Genesis Plus GXはARC専用の6ボタンリマップを読み込んだ |
| PicoArch | Mario Kart Advance | 正しい向き。PCM進行 |
| PCSX-ReARMed単体版 | RUNABOUT-2 | 正しい向き。起動付近でPCMのXRUNと復帰を観測 |
| PPSSPP | Mario Fusion | Vulkan・OpenGL ES両方で正しい向きとアスペクト比。PCM進行 |
| Flycast 2021 | Crazy Taxi | OpenGL ES・MaliSX2両方で正しい向き。PCM進行 |
| YabaSanshiro-Pirry | Burning Rangers | 正しい向き。PCM進行 |
| DraStic | マリオカートDS | 正しい向き。PCM進行 |
| Mupen64Plus GLideN64単体版 | マリオカート64 | 正しい向き。PCM進行 |
| ARMSX2 | デスクリムゾンOX+ | 保存済み場面の向きとPCM進行を確認。試験でTERMを送った後にSDL音声終了処理でSIGSEGV |
| OpenBOR | Crisis Evil 1 | 正しい向き。PCM進行 |
| Pyxel | Dungeon Antiqua | 正しい向き。PCM進行 |

初回のGLES起動では、回転用に採取していたJELOSの `librga.so.2` が `GLIBC_2.38` を要求し、plumOSのランタイムでロードできなかった。JELOSと同じRGA2のソースをDockerでplumOSのランタイムに合わせて再ビルドして解消した。RetroArch VulkanとARMSX2では、RG-ARCの縦長の直描画サーフェスを維持して出力を時計回りに90度回転する。HDMIの横長モードはこの処理の対象外。 [JELOSのRGA2ソース](https://github.com/JustEnoughLinuxOS/linux-rga/tree/df26244eb0c3991df319d4276ab80e8c0bf91f64)

ARMSX2のVulkanログは、論理画面640×480、スワップチェーン画像480×640、描画回転90度を記録。試験用にARMSX2の終了時にSDLデバイスを停止してから音声ストリームを破棄する変更も試したが、TERM後のSIGSEGVは残ったため採用しなかった。

## 再起動

通常の再起動後に本体が戻らず、利用者による電源ボタン長押しが必要だった。内蔵RK817の `not-save-power-en` は1、電源レールの保存レジスターは `0x7f/0x00` だった。RGB30で対処した条件と一致した。該当する2バイトを `0x00/0x00` にして再起動したところ、電源ボタンなしで起動し、FE・USB ADB・SD2が戻った。同じ処理をRG-ARCの再起動と電源オフ時に適用するようplumOS initに反映した。

組み込み版SYSTEM `c92e37f9d09eb90ad4fd05cfe8725f5a44b167f7777f16aea314533a594c2769` を、SDを焼き直さずに転送し、標準の再起動処理を実行した。電源ボタンを押さずに別のboot IDで起動し、直前の正常終了、FE、USB ADB、保存済みWi-Fiへの自動接続、SD2の `roms` を確認した。SD2の試験用ROMをライブラリーに登録し、実機の既定SYSTEMに設定した。筐体はRG-ARC-Sの1台で確認した。
