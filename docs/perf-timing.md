# Phase 1　計時手順（#4460）

[比較計画](performance-plan.md)の1試行を [measure](../bench/perf_timing.py) が担当する。比較条件ごとに通常走行と詳細走行を別プロセスで順に実行する。

```python
from perf_timing import measure  # bench をモジュール検索先に含める

normal = measure(root, sigma, setup, warmup=120, frames=600)
trace = measure(root, sigma, setup, warmup=120, frames=600, detail=True)
```

- `root` は対象のリポジトリ、`sigma` は実行ファイルの絶対パスか PATH 上のコマンド名。`setup` は MSX を初期化し、MSX 語彙を有効にして `PERF-FRAME ( -- )` を定義する Forth ソース。標準出力は同期用に空け、1回で VFRAMES を1増やす。
- `setup` と[計時用の定義](../bench/perf-timing.fs)を結合し、対象の build 配下の一時ファイルで起動する。戻り値には起動コマンド（実行ファイル名と一時ファイルの相対パス）、生成ソースの SHA256、予熱数・計時数・詳細走行の有無を残す。一時ファイルは終了時に削除する。
- 予熱後の `PT-READY` を待ち、空試行の往復時間 `empty_ns` を記録する。続けて Python の `time.perf_counter_ns()` で開始合図の送信直前から `PT-DONE` の受信直後までを測る。`elapsed_ns` は通信費を含む生値。空試行の値は差し引かない。通常走行では計時中に各フレームの時計を読まない。
- 詳細走行では Sigma の UTIME で各フレームの開始・終了を記録し、結果は完了通知後に出力する。`frame_us` は各フレームの所要時間、`wall_us` は最初の開始から最後の終了まで。詳細走行の合計は通常走行の代替として使わない。
- `budget_us` は各フレームの予算。フレーム先頭の仮想時刻 `VSTART − VLINE × LINE-TICKS` の差分を CPU-HZ で割り、マイクロ秒に換算する。同期時に PAL／NTSC が切り替わる場合にも、そのフレームが実際に通過した走査線数を使う。
- UTIME が逆行した場合、所要時間が0の場合、または `wall_us` と外部の単調時計の差が 5 ms と計時区間の1%の両方を超えた場合、試行はエラーになる。この差には通信遅延や OS の待ちも含まれる。小さな時計補正をすべて検出できる保証はない。呼び出し元でエラー理由を記録し、比較する組を再測定する。

単体テストは `python -m unittest discover -s bench -p test_perf_timing.py -v` で実行する。Sigma が PATH にあれば、擬似フレームによる同期・異常終了のテストも実行する。
