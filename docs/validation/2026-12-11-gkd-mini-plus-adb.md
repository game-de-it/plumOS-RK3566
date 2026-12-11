# GKD mini PLUSのUSB ADB

2026年12月11日（JST）。GKD mini PLUS純正ブートローダーとカーネルで共通GPT・SYSTEMを起動する試験SDを使用した。

初期状態ではUSBの給電は検出されていた。カーネルのDTBではDWC3 OTGが有効だったが、対応モジュールが読み込まれておらず、USBデバイスコントローラー（UDC）が生成されなかった。GKD Bubble向けモジュールは、同じカーネルリリース文字列でも `module_layout` のCRCが異なるため、mini PLUSのカーネルが拒否した。

mini PLUS向けplumOS-GKD v0.3のSYSTEMから、mini PLUSのABIに一致する `udc-core`、`dwc3`、`dwc3-of-simple`、`libcomposite`、`usb_f_fs` を取り出した。通常のモジュール検証を通して読み込むと、MacがUSB機器として認識し、標準のplumOS ADBが `fcc00000.dwc3` にバインドされた。[plumOS-GKD v0.3](https://github.com/game-de-it/plumOS-GKD/releases/tag/plumOS_GKD_v0.3)

専用試験SDのinitramfsに組み込み、SDを書き直さずに再起動した。起動前後のboot IDを照合し、再起動後にUSBが `configured`、ADBシェル・ファイル転送・読戻しが成功することを確認した。保存済みWi-Fiへの接続、SSH、フロントエンドの準備完了、p5の読み書き可能なマウントも確認した。

実機に適用したinitramfsのSHA-256は `a4502186c02622b885e5a4a22605690ceeb87a93a434ee784e296a1bac8c4774`。共通配布IMGへの組み込みは、この専用試験SDでの検証とは別に行う。[initramfsへの組み込みスクリプト](../../prototype/stage-gkd-mini-plus-adb.sh)
