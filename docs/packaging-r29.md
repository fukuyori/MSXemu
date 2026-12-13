# R29 0.2.0の版・配布準備

2026-12-13。実行検証中の記録。0.2.0への版・説明更新と配布スクリプトの確認を進めており、この文書の手順だけを実行成功の根拠とはしない。実行結果は確認後に追記する。

## 対象と確認項目

- 現在の検証環境はWindows、FORTH Sigma 0.15.2。実際のプレイヤーと配布一式の`--help`、`VERSION`、日英説明書、インストーラーの案内を照合する。
- `build-release.ps1`と`build-installer.ps1`を、既存成果物と重ならない新しい`-OutputRoot`で確認する。既定出力先は`dist`だが、既存`dist`の0.1.0試験用成果物は今回変更しない。
- 配布一式はForthソース・起動スクリプト・許諾付きC-BIOS等で構成し、Sigma本体、利用者のROM・状態・生成PCMを同梱しない。第三者表示を保持する。
- `OutputRoot`配下の`release`が非空の場合に上書きせず拒否すること、`-Compiler`のフルパス指定、生成したインストーラーの版と同梱内容を実際に確認する。

## 生成手順の区別

通常の署名付き生成例。未使用の出力先を指定する。実署名は今回未実施。

```powershell
.\scripts\build-installer.ps1 -Sign -OutputRoot .\build\release-0.2.0-signed -Compiler 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

`CODESIGN_CERT`に設定した証明書名を使い、インストーラーとアンインストーラーを署名する。独自のアプリEXEはなく、別途インストールしたSigmaでForthソースを実行する。ソース配布一式のみなら`build-release.ps1 -Sign -OutputRoot .\build\release-0.2.0-sources`を使う。

次はスクリプト動作確認用の未署名生成例。通常の署名付き配布物と区別する。

```powershell
.\scripts\build-installer.ps1 -OutputRoot .\build\r29-script-check -Compiler 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

インストーラースクリプトは内部で配布一式も生成する。先に`build-release.ps1`で作った非空の`release`を再利用せず、別の未使用出力先を指定する。`-Compiler`はPATH上の名前でも指定できる。

## 実行結果と残る制限

実行結果は未確認。この段階ではR29を完了としない。署名・インストール・アンインストール・タグ・リリースは未実施。

回帰・性能の根拠は[R27](final-regression-r27.md)と[R28](soak-r28.md)。R28では初回MSX2+試行のキュー切れ3回・遅延1回を残し、専用再試験と区別する。原因未特定の扱いは[追加分析](soak-analysis-r28.md)を参照。配布の確認を、実チップ較正・全ゲーム保証・R06の元Relics損失原因の解決へ置き換えない。
