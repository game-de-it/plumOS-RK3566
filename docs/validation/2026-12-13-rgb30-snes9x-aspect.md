# RGB30でのSnes9xのアスペクト比変更と保存

v0.2.4、RGB30（720×720）、SD2のSuper Mario World。FEの一覧を再走査し、ゲームのSELECT → CORESでRA: SNES9Xを指定。既定のsnes9x2005とは別のコア。シェーダーOFF、Threaded Video有効。ADBで本体の入力イベントを送り、実画面とRetroArchのログを照合した。

- SELECT＋B → Core Options → Preferred Aspect Ratioで4:3からUncorrectedへ変更し、Quick MenuのResumeを選択。4:3に戻して再変更する操作をさらに2往復。5回とも同じプロセスで再開。256×224のSET_GEOMETRYは1.143と1.333の間で切り替わった。
- Overrides → Save Game Overridesでは「Nothing to save. Overrides not saved.」。この時点でSnes9xの設定ファイルは未作成。通常終了時にSnes9x.optへuncorrectedが保存され、FEから再起動すると1.143で開始した。
- コア設定を4:3に戻して通常終了。再起動後、Uncorrectedに変え、Core Options → Manage Core Options → Save Game Optionsを選択。再開前にSuperMarioWorld.optにuncorrectedが書き込まれた。SELECT＋Bで再開し、通常終了後にFEから再起動。コア設定は4:3のまま、ゲーム別ファイルが読み込まれ1.143で開始した。
- RG-ARC-Sでも同じゲームとコアで再開とゲーム別保存を確認。報告者のROM、既存設定、異常終了時のログは未取得。今回の条件ではクラッシュと通常終了後の設定消失は再現せず。異常終了時の未保存は可能性にとどまる。

## 利用者からの続報（2026年12月13日）

報告者から、RGB30で `RA: SNES9X` のアスペクト比を `Uncorrected` に変更してゲームを再開すると落ちる症状は、別のSDカードに交換したところ解消したとの連絡があった。本件は解決済みとし、OS側の変更は行っていない。元のSDカードで問題が起きた原因は特定できていない。
