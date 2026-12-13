# R29 0.2.0の版・配布準備

2026-12-13。0.2.0への版・説明更新と配布スクリプトの実行確認を完了した。採取した結果は[R29-results.json](R29-results.json)を参照する。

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

21呼出しを実行し、正常系と予定した非0終了の拒否系を確認した。署名・インストール・アンインストール・タグ・リリースは未実施。

回帰・性能の根拠は[R27](final-regression-r27.md)と[R28](soak-r28.md)。R28では初回MSX2+試行のキュー切れ3回・遅延1回を残し、専用再試験と区別する。原因未特定の扱いは[追加分析](soak-analysis-r28.md)を参照。配布の確認を、実チップ較正・全ゲーム保証・R06の元Relics損失原因の解決へ置き換えない。


| 実行した確認 | 結果 |
|---|---|
| 版表示 | source、別の作業フォルダーからのrun.ps1、配布用コピーのhelpは0.2.0 |
| 2つの新規出力 | 各133ファイルのSHA256とsourceの内容が全一致、2組のSHA256SUMSも一致 |
| 同梱 | 明示inventoryとC-BIOS manifestの全ファイル・ライセンスを確認。Sigma.exe、ゲーム、MSS、PCM/WAV、ZIPは含めない |
| 非空出力 | sentinel入りと成功済み出力の再利用をともに拒否し、全ファイルhash集合は不変 |
| 機種・地域 | 3機種×国際/JPのsourceと配布用コピーを各60フレーム実行、6組の終了状態全体が一致、01/02/03も確認 |
| コンパイル | 空白を含むOutputRootとCompilerフルパスでInno Setup 6.7.3の生成に成功 |
| 確認用installer | ProductVersion 0.2.0、2,427,104バイト。PE証明書領域は0で未署名。インストール・公開はしていない |
| 署名前提 | 子プロセスでCODESIGN_CERTを未設定にして-Signを実行、生成前に拒否。実署名・署名済みuninstaller検証ではない |
| 既存成果物 | 旧dist全ファイルのhash集合は検証前後で不変 |

R29の製品ForthソースはR28の採用試験時と、player.fsの版表示1行を除いて同じ。DSPや状態形式を変更していないため、R27/R28の根拠と、今回のhelp・配布用コピーの実行確認を分けて記録する。確認用成果物は最終結果文書を追記する前のスナップショットであり、通常の署名配布版として使用しない。
