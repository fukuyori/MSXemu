# 診断を再実行する

2026-12-12。R03。プロジェクトルートから実行する。FORTH Sigma 0.15.0、Python、正当に利用できるゲームROM／ZIPが必要。Pythonは入力列の検査・Forth診断の生成・起動・ログ判定を担当し、エミュレーターはSigmaで実行する。

## 共通ランナー

`python bench/run_diagnostic.py --help`で実際の引数を確認する。必須指定は診断種類、`--cart FILE`、`--machine TYPE`、`--mapper TYPE`、`--frames N`、`--output DIR`。地域は`--region international`が既定で、`jp`を明示できる。`--sigma FILE`で実行ファイルを変更する。`--load-state FILE`で開始状態を指定し、省略時は電源投入から始める。

出力先は**存在しないディレクトリ**を指定する。既存の記録は上書きしない。`run.log`、コマンド・要求フレーム・判定を含む`result.json`、音声診断以外では終了状態`end.mss`を記録する。音声診断は、最後の時計・キュー観測へ同期保存の待ちを混ぜないため終了時保存を行わない。復元を含む場合、実行数とゲストのフレーム番号は異なる。

| 種類 | 動作と追加指定 |
|---|---|
| `replay` | `--sequence FILE`必須。JSONの論理入力をヘッドレスで実行。入力列のフレーム合計と`--frames`が一致する必要がある。生成Forth、入力列のコピー、生成PCMを保存。画面・実音声出力は使わない |
| `player` | 製品`play.fs`をそのまま起動。通常はウィンドウ・PCMあり。`--headless`で出力なし。通常のホスト入力・フォーカスを使う |
| `cycles` | 既存の`bench/state-cycles.fs`を使用。論理Space保持、120実行ごとの30でF11、60でF12。120〜36,000、120の倍数。`quick.mss`は出力先内。`--headless`で同じ要求列を出力なしで比較できる |
| `audio` | 既存の`bench/audio-trace.fs`を使用。実ウィンドウ・PCM必須。最大36,000フレーム。`--engine-clock`で無音のホストvoice 9からエンジン進行量も観測。通常のホスト入力を使う |

実時間計測は1本ずつ実行し、重い別試験を並行させない。ヘッドレス側の診断0は音声の正常動作や実聴の証拠にしない。元の診断の引数は`sigma bench/state-cycles.fs --help`、`sigma bench/audio-trace.fs --help`でも確認できる。

## 5ゲームを電源投入から再現する

開始手順は過去の`build/stage4`、`build/stage5`、`build/metal-gear`、`build/relics`、`build/aleste-jailbreak`の自作診断から抽出した。ROM・保存状態・PCM・ゲーム由来画像はGitへ追加しない。対象ROMの識別情報は[Metal Gear](metal-gear-boot-results.json)、[Relics](relics-results.json)、[Aleste／Jailbreak](aleste-jailbreak-results.json)、[R-Type](rtype-results.json)の結果JSONを参照する。別の改造版や配布版にも通るとは保証しない。

| 入力列（`bench/sequences/`） | 機種／地域／マッパー | 実行数 | 対応する過去の状態 |
|---|---|---:|---|
| `metal-gear-start.json` | msx2／jp／konami | 3,630 | `build/metal-gear/product-jp-playing.mss` |
| `aleste-start.json` | msx2／international／ascii16 | 7,900 | `build/aleste-jailbreak/aleste-ready.mss` |
| `jailbreak-start.json` | msx2／international／konami | 2,130 | `build/aleste-jailbreak/jailbreak-playing.mss` |
| `relics-start.json` | msx2／jp／ascii8 | 6,990 | `build/relics/playing.mss` |
| `rtype-start.json` | msx2+／international／ascii16 | 3,960 | `build/stage5/rtype-playing.mss` |

ROMの場所は各自のものへ置き換える。出力先は実行ごとに新しくする。

```powershell
python bench/run_diagnostic.py replay --cart '手元のRelics.zip' --machine msx2 --region jp --mapper ascii8 --frames 6990 --sequence bench/sequences/relics-start.json --output build/repro-relics-start
python bench/run_diagnostic.py audio --cart '手元のRelics.zip' --machine msx2 --region jp --mapper ascii8 --frames 600 --load-state build/repro-relics-start/end.mss --engine-clock --output build/repro-relics-audio
python bench/run_diagnostic.py cycles --cart '手元のRelics.zip' --machine msx2 --region jp --mapper ascii8 --frames 3600 --load-state build/repro-relics-start/end.mss --output build/repro-relics-cycles
```

同じ条件のヘッドレス比較は別の出力先へ`cycles --headless`で実行し、`end.mss`と`quick.mss`をそれぞれバイト単位で比較する。`player`は通常のホスト入力、`cycles`は論理Space保持なので、この2種類の状態を一致条件にしない。

## 任意の論理入力

JSONはステップのリスト。各ステップは正の整数`frames`、省略可能な0〜255の整数`row8`・`joy1`・`joy2`。各マスクの既定値は255（解除）。ステップ間で入力を引き継がず指定値を設定し、その他のキー行は解除する。保存状態内の入力も最初に解除する。

`row8`はMSX行列の行8のactive-low値。Space=254、上=223、下=191、左=239、右=127。複合入力は対象ビットを同時に下げる。ゲームが全入力解除を待つ場合は解除ステップを明示する。ジョイスティックは`JOYS`の論理線であり、物理パッドの確認ではない。

```json
[{"frames": 30, "row8": 254}, {"frames": 60}]
```

任意の状態からこの入力列を再生する場合は`--load-state`を付け、`--frames 90`を指定する。フレーム数を変えて入力列を暗黙に切り捨てることはしない。無入力60フレームは`neutral-60.json`を使える。

## 失敗・未完走の扱い

- 引数不足、入力なし、不正マスク、入力列とフレーム数の不一致、既存出力先は起動前に非ゼロ終了する。
- Sigmaの非ゼロ終了、要求より短い完走、終了状態なし、音声・描画診断の非ゼロは`status: failed`で非ゼロ終了する。
- タイムアウト・割り込みは`status: incomplete`。途中ログを保持し、完走へ含めない。タイムアウトは`--timeout 秒`で変更できる。
- `cycles`は保存・復元回数と全フレーム行を検査する。`audio`は既存の会計解析器で全フレーム・累計の非減少・最終行と要約の一致を検査する。
- `replay`の合格は入力列を指定数実行し状態を保存できたこと。到達画面の正しさ、物理操作、実チップとの互換性は別に確認する。

`python -m unittest discover -s bench -p test_*.py`で、会計解析と、欠けた行・途中終了・異常カウンターの拒否を検査できる。ROM・機器は不要。

## R03での実行結果

5本とも電源投入から再生し、表に示した過去の保存状態と全バイト一致した。開始用の過去の状態ファイルなしで再生成できる。Metal Gearでは、生成した開始状態を読み込む60フレームの再生も実行し、製品のヘッドレス実行と終了状態が一致した。

共通ランナーの実行検査11件（引数不足、合計不一致、不正な周期、タイムアウト、不正ROM、通常の実時間／ヘッドレス、周期診断の実時間／ヘッドレス、音声時計付き診断、既存出力先拒否）と解析器の8試験を確認した。通常と周期診断ではそれぞれ実時間／ヘッドレスの全終了状態が一致した。製品全体の22群などを再実行した結果ではない。

最初の周期診断は7フレーム目で音声キュー切れ1回が発生し、ランナーが失敗として記録した。別出力先の追試では0だったが、原因特定・解消とは扱わない。初回ログと追試を保持した。ローカルの検証ドライバーは既存出力先拒否の日本語エラーをUTF-8で読む際に失敗したため、ログの復号処理を直し、その拒否だけを再確認した。ランナー本体の非ゼロ終了は確認できている。[結果とログの所在](R03-results.json)を参照。

## R04：実行結果と対象ソースの対応

共通ランナーは開始・終了の両方で、製品・取り込み元・診断コード、同梱BIOSとmanifest、Sigma実行ファイル、ROM／ZIP、開始状態、入力列、実行するForthのサイズ・SHA-256を記録する。ZIP内のROM名と展開後のサイズ・SHA-256も記録する。GitのHEADと作業木の状態、実行コマンド、UTC時刻、OS・CPUも結果へ含める。実行中に入力・コードが変われば合格にしない。ログ・生成物にもサイズとハッシュを付ける。

```powershell
python bench/evidence.py build/repro-relics-audio/result.json
```

これはファイル照合であり、新たな実行ではない。`recorded_status: failed`と`errors: []`は「失敗記録のファイルが一致する」ことで、試験合格を意味しない。元のファイルを後から変更・移動・削除した場合や、ソースの改行コードが変わった場合も不一致として報告する。過去の版を検証する場合はその版のファイルと元の素材・成果物を用意する。ローカル素材は配布しない。

R04では既存4結果JSONの成果物171件、C-BIOSのmanifest全11ファイル、新規3実行の証跡140件を照合した。新規実行は無入力再生60フレーム、ZIP・開始状態付き再生60フレーム、実ウィンドウ・エンジン時計付き音声120フレーム。解析・証跡の9試験も合格した。過去の22群等を新規実行には数えない。[結果](R04-results.json)にはコマンドと開始・終了ハッシュを残した。実行時HEADはR03コミットで、R04の診断変更は作業木にあったことも記録している。完了時のコミットはtqueのR04備考を参照する。

R03で共通ランナーが追加していた音声診断の終了時保存は、最後の時計・キュー観測へ同期I/Oの時間を加えていた。R04で音声診断のみ終了時保存を外し、製品ループと音声生成・送信・待機は変えていない。変更前の記録とR03のキュー切れ初回・追試は保持し、成功結果で上書きしていない。元のRelicsの損失の原因を特定した変更ではない。


## R13：FHと状態復元の回帰

`tests/line-irq.fs`はMSX2／MSX2+のグラフィック・テキスト各モードでFHの境界、CPU割り込み、保存復元を270項目確認する。単独実行には生成済みの`build/fixtures/demo.rom`が必要。作業ルートのPowerShellで次を実行する。

```powershell
New-Item -ItemType Directory -Force build/r13-fix | Out-Null
sigma tests/line-irq.fs
```

全体を再実行する場合は、新規の作業コピーで`python tests/validate.py`を実行する。検証はこのFH試験を含む23群で、診断ROMも生成する。既存の`build/validation`を過去の証跡として保持している作業コピーでは上書きしない。[今回の修正・結果](line-irq-r13.md)と[証跡](R13-fix-results.json)を参照。
