# RetroArchのシェーダー選択

全機種共通のランチャーを変更。従来は利用者がSD1にシステム別のテキストを用意した場合にだけ、そのフォルダを指定していた。標準のゲーム起動では設定先にGame Gear用のファイルしかなかった。

- Dockerで固定リビジョンのLibretro公式アーカイブをSHA-256照合後に展開。GLSL 623件、Slang 2,663件のプリセットと依存ファイルを収録。212件の起動プロファイル、Apps、9コンポーネントの検査に合格。
- 書き込み可能な `config/shaders`（GL）と `config/shaders-slang`（Vulkan）から `Libretro` で各ライブラリに移動。GB・GBAのLCDも同じ階層から選べる。利用者の独自ディレクトリは維持する。旧来の `Shaders/*.txt` による起動時選択も残した。
- `sh prototype/emulators/test-retroarch-shader-browser.sh` でGL→Vulkan→GL、ユーザーフォルダ、自分で指定したディレクトリの維持を確認。

## E5 Plus実機

共通SDの既存設定を退避後、SYSTEMだけを更新。SHA-256は `b123dc40d63043ef61eb65bfc439e9d5f34057f4eafbc026ec66932c2b1e08a7`。再起動後にFEから起動し、FN相当の入力でQuick Menuを操作。テキスト指定・オンライン更新なし。

| ゲーム | コア | 結果 |
| --- | --- | --- |
| Aretha | Gambatte | Load Preset → Libretro → crt → crt-pi.glslp。適用ログ、1パス、ゲーム画面とPCM再生を確認 |
| Crazy Taxi | Flycast 2021 MaliSX2 | 同じ手順でcrt-pi.slangpのコンパイル、適用、1パス、走査線とPCM再生を確認 |
| Arethaを再起動 | Gambatte | 保存していないCRT-Piは残らず0パス。mgb-native-lcdからmgb-grain-fade.glslpを適用し2パスを確認 |

3回とも終了コード0。テスト用プリセットは保存せず、FEのGB一覧へ復帰。boot-systemのactive、healthy、defaultが一致。全プリセットの動作・性能は未検証。Flycast 2021起動時にシェーダー選択前から `flycast2021_cpu_mode - Invalid value` のログがあり、今回はコア設定を変更していない。
