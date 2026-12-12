# パソコンからゲームを転送する

[English](network.md) · [ガイドの目次](README.ja.md)

## Wi-Fiに接続する

1. 本体とPCを同じネットワークに接続します。本体では **START → Network Settings → Connect Wi-Fi** を開き、使うWi-Fiの名前（SSID）を選んでパスワードを入力します。
2. **Network Settings → INFORMATION** に表示された本体のIPv4アドレスを控えます。以下の `<IP>` は山かっこごと、その数字に置き換えます。再起動後に接続できなければ、アドレスを再確認します。
3. **Network Settings → NW Service** で使うサービスを有効にし、`START` を確認します。`STOP` のままなら[トラブル対処](troubleshooting.ja.md)へ進みます。

Wi-Fiが搭載されていない機種では、[カードリーダー](storage.ja.md)か下のUSB ADBを使います。

## PCから接続する

| 方法 | PC側の接続先 | 初期ユーザー名 / パスワード |
| --- | --- | --- |
| SFTP（ファイル転送）・SSH（コマンド操作） | ホスト `<IP>`、ポート `22` | `root` / `plumos` |
| Samba（Windows） | エクスプローラーのアドレス欄に `\\<IP>\SDCARD` | `plumos` / `plumos` |
| Samba（Mac） | Finderの「移動 → サーバへ接続」に `smb://<IP>/SDCARD` | `plumos` / `plumos` |
| FTP | ホスト `<IP>`、ポート `21` | 匿名接続 |

SFTPはSSHを使います。SSHを停止するとSFTPも止まります。初期パスワードは共通で、FTPは匿名アクセスが可能です。信頼できるネットワークで必要なサービスだけを有効にしてください。

### NESのゲームを1本転送する例

- **SFTP** ではFileZillaなどの接続方式を「SFTP」にし、リモート側のパス欄に `/storage/user/Roms/nes/` を入力します。
- **Samba・FTP** では共有先の `Roms/nes/` を開きます。

フォルダがなければ作成し、`Sample.nes` をコピーします。SD2の `Roms` が有効な場合、この操作でSD2に書き込まれます。[SD2の優先順位](storage.ja.md)も確認してください。転送が終わったら **START → UI Settings → Refresh TOP** を実行し、NES一覧を開きます。

## Wi-Fiを使わずにRetroArchのセーブを取り出す

ゲーム内で保存してエミュレータを終了します。PCにAndroid SDK Platform-Toolsの `adb` を用意し、本体で **NW Service → ADB** を有効にします。データ通信対応のUSB端子とケーブルで接続してください。

PCで新しい空のバックアップフォルダを開き、最初に1行目を実行します。対象の本体が1台だけ `device` と表示されたら、残りの2行を実行します。

```sh
adb devices
adb pull /storage/plumos-rk3566/frontend/saves ./saves
adb pull /storage/plumos-rk3566/frontend/states ./states
```

`saves` は通常セーブ、`states` はステートです。PPSSPPやDraSticなどは[別の保存先](storage.ja.md#セーブとバックアップ)を指定してください。USB ADBは管理者権限で操作できるので、使用後はオフにしてください。
