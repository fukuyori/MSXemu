# SAVESYS実行形式の作成と検証

## Sigma 0.15.10 のライセンス照合（2026-12-31、#4441）

インストール先の `LICENSE`、`THIRD_PARTY_NOTICES.md`、`SDL3-LICENSE.txt` と同梱する3ファイルの SHA256 を照合した。第三者告知は ymfm の BSD-3-Clause 条項が追加され、改行も CRLF から LF に変わったため、原文のまま差し替えた。更新後は3件とも一致した。[照合元の記録](../THIRD_PARTY_NOTICES.md)を参照。今回はライセンス照合のみで、EXE の生成・署名は行っていない。

## Sigma 0.15.2 での生成記録（2026-12-13、#2070〜2074）

以下はアプリ版0.2.0の生成当時の記録。

## 作成

```powershell
.\scripts\build-executable.ps1 -Sigma 'C:\Program Files\FORTH Sigma\sigma.exe'
.\dist\standalone\sigma-msx1.exe --help
```

実際に`dist/standalone/sigma-msx1.exe`を作成した。今回の生成はスクリプトの動作確認として未署名。通常の署名付き生成では`-Sign`と未使用の`-OutputRoot`を指定する。`CODESIGN_CERT`と既存の`sign.ps1`を使用する。署名処理そのものは今回実行していない。

`standalone`が非空なら作成を拒否する。既存の`dist/release`と`dist/installer`は変更していない。実行時には`standalone`フォルダー一式を保管する。ゲームROMは含めない。

## 保存方法

Sigma 0.15.2の`APP-ENTRY!`へ、`START`を呼ぶcolon定義を登録して`SAVESYS`を実行する。`SAVESYS`は次のファイル名トークンを読むため、空白のない一時パスへ生成してから出力先へ移動する。`-OutputRoot`に空白があっても動作する。

`ARG0`は元のargv0で、実行ファイルの絶対パスとは限らない。実行ファイルの場所を推定して作業ディレクトリを変更する方式は使用しない。C-BIOS 0.33の11 ROMをmanifestのサイズ・SHA256で確認して辞書へ組み込み、生成用の`LOAD-CBIOS`をplayerのコンパイル前に定義する。製品のForthソースは書き換えない。ROM・状態ファイルなどの相対パスは呼び出した作業ディレクトリを基準とする。

生成時に使用したSigmaと同じディレクトリの`SDL3.dll`をコピーする。付属ライセンス3ファイルがレビュー済みの原文と一致することも検査する。原文の改行・空白を保持するため、該当3ファイルはGitの改行変換と空白検査の対象外としている。runtimeとSDLの実ファイルSHA256は出力の`build-runtime.json`、全配布ファイルのSHA256は`SHA256SUMS.txt`へ記録する。

生成に使ったSigmaのSHA256:
`2b58c53298f2f2da060fff141864eae88bc8ab60e82701b1edbffc1059ec162c`

今回作成したEXEは7,286,694バイト、SHA256:
`e7c859039008a15d0f41aa7fcff6575bc22e91ef79a0f95e6960434d5b0ad915`

## 検証結果

- EXEの`--help`で版0.2.0と`Usage: sigma-msx1.exe`を確認。
- ソースもfirmwareもない別の作業ディレクトリから起動。PATHをWindowsのSystem32だけにしても起動でき、相対指定した`demo.rom`を読み、相対指定した状態ファイルを保存した。
- MSX1・MSX2・MSX2+と国際版・日本語版の6条件で自作診断ROMを60フレーム実行。元の`Sigma play.fs`の終了状態と全バイト一致。状態サイズは順に132,394／1,265,310／1,273,502バイト。
- ZIP内の同じ診断ROMとMSX2+状態の復元後30フレームでも、ソース実行と終了状態が全バイト一致。
- 画面・音声ありのMSX2+を120フレーム実行。CPU 7,168,323 cycles、音声gap/lostは0/0、late frameとpaint wait failedは0。
- 空白を含む出力先への生成に成功。非空の既存出力先では拒否し、既存EXEのハッシュが変わらないことを確認。
- 最終配布ファイルの全ハッシュが`SHA256SUMS.txt`と一致。今回のEXEの署名状態は`NotSigned`。

実行ログ・状態比較・ハッシュの記録は`build/savesys-validation/`。生成アダプターとログは`build/savesys-*/`。これらと`dist`はGit管理対象外。

## 検証範囲

署名、インストーラー生成、公開、Sigma未導入の別PCでの実行、新EXEでの物理ゲームパッド操作は今回の検証に含めていない。既存の両ポート入力確認の記録は保持するが、このEXEでの実操作確認とは区別する。性能・音声の確認は上記120フレームの条件に限る。
