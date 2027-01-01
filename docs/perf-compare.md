# 同一版の校正と候補の比較（#4463）

[入力](perf-inputs.md)を用意し、各条件を同一 PC、同じ CPU 割り当てで逐次実行する。出力先は新しいディレクトリにする。

```powershell
python bench/perf_compare.py --case msx1-demo --case msx1-static --output build/aa
python bench/perf_compare.py --case msx1-demo --root-a . --root-b ../candidate --baseline build/aa --output build/ab
```

- 初回は同じ版を A と B にする。候補比較では校正時の A、計時ツール、実行環境、予熱・フレーム数と一致させる。開始 MSS が異なる場合や校正で差の絶対値の90パーセンタイルが2%を超えた場合は比較を中止する。
- 通常走行 AB → 詳細走行 AB → 通常走行 BA → 詳細走行 BA を5回繰り返す。各プロセスの予熱は120、測定は600フレーム。変更には --warmup と --frames を使う。測定を長くしても校正のばらつきが減らない場合は、--replays で指定した数のプロセスを続けて実行し、その合計を1回の測定値とする。校正と比較で同じ回数を使う。詳細走行は時間短縮率に混ぜない。時計や通信エラーは組ごとに1回再試行し、失敗理由と途中までの記録も保存する。
- 各条件の JSON に実行順、生値、計時前後の入力照合結果（不一致はエラー）、[計画](performance-plan.md)の判定指標を記録する。完走を表す complete と安定性を表す stable は別の判定。候補は主対象で primary_ok、他条件で secondary_ok を確認する。同じフレームで B だけが2組以上予算を超えた場合は要調査とする。
- 採用には別途[全フレーム照合](perf-oracle.md)と回帰試験が必要。生ログはローカルに保持する。失敗ログには環境固有の情報が含まれる場合がある。
