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
