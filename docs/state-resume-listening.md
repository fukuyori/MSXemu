# R09 保存・復元の異常系と実聴

2026-12-13。自動確認とレモンによる実聴を完了。自動試験の実施日は2026-12-12、基点は`61f9740`。[結果とSHA-256](R09-results.json)を参照。

## 今回実行した確認

`HOST-PCM-OPEN`を既定では`PCM-OPEN`へ委譲し、試験だけがエラーを返せるようにした。音声開始時、保存後・復元後・リセット後の再開時にエラー-37を注入する。3機種×2地域で294項目合格。例外の伝播、PCMとウィンドウの後始末、診断累計の保持、保存ファイルの再読込と機種状態を確認した。物理デバイスの取り外しや実ドライバーの障害を起こした試験ではない。

既存の300 ms待ち回帰420項目と起動36項目も今回の呼び出し変更を含めて再実行し合格。過去の`build/validation`の証跡を上書きせず、状態待ち試験の保存先だけを`build/r09`へ変更したコピーを実行した。

R-TypeのMSX2+国際版、ASCII16、R03終了状態から120フレームを音声あり／ヘッドレス各1回実行。保存・復元各1回、音声ありの診断はすべて0、終了状態は全バイト一致。これは短い回帰確認であり、実聴や10分試験ではない。入力・BIOS・実行ファイル・製品ソースの証跡は`build/r09/rtype-{native,headless}/result.json`に保持した。

試験準備中の失敗ログも`build/r09`に保持している。ゼロフレーム直後の状態はサンプル時刻0で現在の検査に拒否された。また同一プロセスでCONFIGUREを繰り返す試験ではBIOS-PATH#を消さないとMain ROMのみの指定として扱われ、保存時のBIOS識別と一致しなかった。完成した回帰は1フレーム後の有効な状態を作り、反復構成前にその引数を初期化している。製品の状態検査・BIOSロード処理は変更していない。ゼロフレーム保存の扱いは状態形式の再評価時にも確認が必要。

再実行はPowerShellで、既存の診断ROM`build/fixtures/demo.rom`を用意して行う。

```powershell
New-Item -ItemType Directory -Force build/r09 | Out-Null
sigma tests/state-resume-failure.fs
```

## 実聴の再実行手順

次の専用保存先で起動する。元のR03状態は上書きしない。通常の再生環境で音が聞こえることを確認し、F11で保存、少し移動してF12で復元する。数回繰り返し、再開後の無音、ノイズ、音の遅れが残るかを確認する。同期保存中の一時的な音切れは残る仕様であり、音の連続を保証しない。終了はウィンドウを閉じる。

```powershell
sigma play.fs --machine msx2+ --mapper ascii16 --cart 'D:\home\source\forth\msxroms\R-Type - IREM (1988) [Smooth Scroll by Saeba Ryo].zip' --load-state build/r03/rtype/end.mss --state build/r09/listening-state.mss
```

## 2026-12-13 実聴結果

レモンが上記コマンドで実行し、保存・復元後の実聴について「問題無し」と報告した。提示された実行ログは次のとおり。保存1回・復元2回が成功している。

```text
STATE-PAUSE us=48135 error=0
MSX: saved build/r09/listening-state.mss
STATE-PAUSE us=4570 error=0
MSX: state restored
STATE-PAUSE us=4583 error=0
MSX: state restored
Frames: 905 CPU cycles: 257641381 Audio gaps/lost: 0 0 Late frames: 0
Audio queued min/max: 480 2876 Paint wait failed: 0
```

R09は自動異常系確認と今回の実聴をもって完了とする。音声デバイス再開失敗の確認範囲はエラー注入であり、物理デバイス取り外し・実ドライバー障害は未実施。実デバイス障害時の動作保証や長時間試験の合格には置き換えない。同期保存中の一時的な音切れは引き続き制限として残る。
