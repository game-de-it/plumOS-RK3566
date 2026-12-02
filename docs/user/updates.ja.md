# 更新

[English](updates.md) · [ガイドの目次](README.ja.md)

## v0.2.1からv0.2.2へのランタイム更新

`START` → `System Settings` → `Information` で、現在のランタイムが `0.2.1` であることを確認します。署名の検証には出荷時の公開鍵を使います。[v0.2.2リリース](https://github.com/game-de-it/plumOS-RK3566/releases/tag/v0.2.2)

1. `plumos-rk3566-runtime-0.2.2.tar.gz` を入手し、添付のSHA-256と照合します。
2. 圧縮したまま、WindowsやMacでTF1の **PLUMOS** ボリュームの `updates/` にコピーします。フォルダがなければ作成し、コピー後はカードを取り出す操作をしてから抜いてください。

   ```text
   PLUMOS/
   └── updates/
       └── plumos-rk3566-runtime-0.2.2.tar.gz
   ```

3. 本体で `START` → `System Settings` → `System Update` を選び、適用と自動再起動が完了するまで待ちます。再起動後、`Information` でランタイムが `0.2.2` になったことを確認します。

この更新はフロントエンドとエミュレータに適用され、ベースOSは更新前の版のままです。RG-ARCの起動対応、起動画面、起動時のネットワーク処理の変更を使うにはv0.2.2の共通SDイメージが必要です。[インストール](install.ja.md)

## その他のバージョンから更新

- **v0.2.0** は、まず公開版のv0.2.1更新ファイルを適用してから、上の手順でv0.2.2へ更新します。[v0.2.1リリース](https://github.com/game-de-it/plumOS-RK3566/releases/tag/v0.2.1)
- **v0.1.x** は、セーブと設定をバックアップしてv0.2.2の共通SDイメージを書き込みます。[セーブと設定の保存先](storage.ja.md) · [インストール](install.ja.md)
- **v0.2.2** からは、この更新ファイルの適用は不要です。
