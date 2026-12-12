# フロントエンドとエミュレータの変更

[English](frontend-emulators.md) · [ガイドの目次](README.ja.md)

- カタログやランチャーの変更は通常のビルド経路に入れ、フロントエンドから起動して確認します。フロントエンドとエミュレータのDRMの引き渡しを維持し、実行ファイル、マニフェスト、チェックサムをそろえます。[ランタイム検証スクリプト](../../prototype/emulators/verify-release-runtime.py)
- 共通のRetroArchパッチでは、ゲーム入力の抑制前にSELECT＋Bを判定し、内蔵のFNイベントも拾います。PicoArchと対応する単体版のランチャーは、RGB30、RK2023、RGB20 ProでSELECT＋STARTをFNイベントに変換します。DraSticでは独自のSDL入力処理で本体のメニューを開きます。対象機種の一覧は共通で、SYSTEMの新規組み立てと再梱包の両方に適用されます。入力を変更したらRetroArchの両方の押し順と通常操作を確認します。[RetroArchのパッチ](../../prototype/emulators/retroarch-select-b-menu.patch) · [単体版のメニュー設定](../../prototype/emulators/configure-standalone-menu-chords.py)
