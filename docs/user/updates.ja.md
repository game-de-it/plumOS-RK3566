# SDを書き直さずに更新する

[English](updates.md) · [ガイドの目次](README.ja.md)

## 自分のカードで使える方法を選ぶ

**START → System Settings → INFORMATION** を開きます。**plumOS** はゲームを選ぶ画面やエミュレータの版、**Base OS** はSDに書き込んだ起動システムの版です。更新ファイルは **plumOS** の数字で選びます。

| やりたいこと・現在の状態 | 使う方法 |
| --- | --- |
| Online Update がある機種でインターネットを利用できる | 下の **Online Update** で次の版を確認します。 |
| Wi-Fiがない、または Online Update が表示されない | **System Update** でSD1の更新ファイルを使います。 |
| 今の機種でセーブを引き継ぎ、新しい共通IMGへ移行したい | 起動できる旧SD1を先に更新し、[SD2へバックアップ](storage.ja.md#セーブとバックアップ)します。新しいSD1で起動し、同じSD2から復元します。 |
| 以前のカードが起動しない機種で使いたい、新しい機種判定や起動処理も使いたい | 予備SDに[共通IMGを書き込む](install.ja.md)。更新ファイルでは起動領域、カーネル、機種ごとのハードウェア設定は変わりません。 |
| `0.2.0` 〜 `0.2.2` を使用中 | 現在の版の次から `0.2.0 → 0.2.1 → 0.2.2 → 0.2.3 → 0.2.4` の順に更新します。各版の再起動後に表示を確認してから次へ進みます。 |
| `0.1.x` を使用中 | [バックアップ](storage.ja.md#セーブとバックアップ)後に共通IMGから新規インストール |

## インターネットから更新する（Online Update）

公開版v0.2.7までのメニューにはこの機能がありません。初回は **System Update** で対応版まで順番に更新するか、対応版の共通IMGで起動してください。どちらの更新方法でも同じ版の上書きや旧版への変更はできません。

1. ゲームを保存して終了し、重要なデータをバックアップします。電源を確保し、Wi-Fiと本体の日時を確認します。
2. **START → System Settings → Online Update** を選びます。GitHubの正式リリースを確認し、現在の版、更新先、ダウンロード容量を表示します。**Up to date** なら更新は不要です。
3. 最初は **Back** が選択されています。Bで戻れば更新しません。更新する場合は **Download and restart** を選び、Aで決定します。
4. ダウンロード後にSHA-256、署名、更新元の版を確認して自動再起動します。FEに戻るまで電源を切らず、SDを抜かないでください。**INFORMATION** の **plumOS** を確認します。複数の版を進める場合は1版ずつ繰り返します。

通信エラーなら接続と日時、容量不足ならSD1の空きを確認して再試行してください。検証に失敗した場合は適用されません。[リリースの手順](https://github.com/game-de-it/plumOS-RK3566/releases)も確認してください。オンライン取得分はSD1の `updates/.online/` に分けて保存されます。手動更新用のファイルは従来どおり `updates/` 直下に置いてください。

## SD1から更新する（System Update）

以下はv0.2.3からv0.2.4へ更新する例です。他の版では、更新先のリリースに記載されたファイル名に読み替えてください。

1. ゲーム内でセーブし、エミュレータを終了します。更新前に大事なデータを保護する場合は、[手動でPCにコピー](storage.ja.md#セーブとバックアップ)します。SD2へのバックアップ機能はv0.2.4に更新した後で使えます。
2. [GitHub Releases](https://github.com/game-de-it/plumOS-RK3566/releases) の **v0.2.4 → Assets** から、`plumos-rk3566-runtime-0.2.4.tar.gz` と末尾に `.sha256` が付いたファイルを同じフォルダに保存します。**展開も名前変更もしません。**
3. PCの保存先で次のコマンドを実行します。Windowsでは `Hash` の64桁が `.sha256` の先頭64桁と一致することを確認します。英字の大小は問いません。macOS・Linuxでは `OK` を確認します。不一致ならコピーせず再取得します。

| OS | コマンド |
| --- | --- |
| Windows (PowerShell) | `Get-FileHash .\plumos-rk3566-runtime-0.2.4.tar.gz -Algorithm SHA256` |
| macOS | `shasum -a 256 -c plumos-rk3566-runtime-0.2.4.tar.gz.sha256` |
| Linux | `sha256sum -c plumos-rk3566-runtime-0.2.4.tar.gz.sha256` |

4. **START → Shutdown** で電源を切り、SD1をPCに接続します。ドライブ **PLUMOS** を開き、`Roms` と同じ階層に `updates` を作ります。既にあれば開き、今回の **`.tar.gz` だけ**を置きます。古い更新ファイルはPCに移します。

```text
PLUMOS/
├── Roms/
├── BIOS/
└── updates/
    └── plumos-rk3566-runtime-0.2.4.tar.gz
```

[ネットワーク経由](network.ja.md)ならSFTPで `/storage/user/updates/` に転送できます。転送完了まで更新を始めないでください。

5. カードリーダーを使った場合は安全に取り外し、SD1に戻して起動します。**START → System Settings → System Update** を選びます。標準の更新機能が署名を検証します。鍵を追加する操作は不要です。
6. 自動再起動でFEに戻るまで電源を切らずに待ち、**INFORMATION** を開き直します。

> v0.2.3からの更新では、自動再起動後、最初の署名確認中は画面が暗くなることがあります。そのまま待つと **PLUMOS SYSTEM UPDATE** が表示されます。確認（VERIFYING）、展開（UNPACKING）、準備（PREPARING）、適用（INSTALLING）、完了処理（FINISHING）の順に進みます。割合は工程ごとのファイル数が基準です。大きなファイルの処理中は0%のままでも下の点が動きます。FEに戻るまで電源を切らず、SDカードも抜かないでください。

**成功例**　v0.2.3のIMGから更新した場合、**plumOS は 0.2.4、Base OS は 0.2.3** と表示されます。古いIMGから順に更新した場合も、Base OSには最初のIMGの版が残ります。

更新が見つからない、再起動後に以前の版に戻る場合は[トラブル対処](troubleshooting.ja.md)を確認してください。
