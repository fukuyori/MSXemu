# 高速化試験の入力（#4461）

[比較計画](performance-plan.md) の Phase 1 で使う。リポジトリのルートで自作の診断 ROM を生成し、Sigma で入力を検査する。生成先は作業コピーの `build/fixtures/`。既存の同名ファイルを上書きするため専用の作業コピーを使う。

```powershell
python tests/generate_fixtures.py
python bench/test_perf_inputs.py
```

[perf_inputs.py](../bench/perf_inputs.py) の `CASES` は機種名 `msx1`、`msx2`、`msx2plus` と次の接尾辞を組み合わせた12件。`setup("msx2-static")` などで得た Forth ソースを各プロセスの先頭で実行すると、MSX 語彙で `PERF-FRAME ( -- )` を呼べる。起動時は国際版 C-BIOS と機種別の自作 ROM を選ぶ。途中から再開する場合は同じ初期化の後で MSS を読み込む。

| 接尾辞 | 映像 | PSG と FM | CPU |
|---|---|---|---|
| `-demo` | 自作 ROM の通常起動。上位機種は G6 または YJK／YAE | ROM の設定に従う | C-BIOS から実行 |
| `-static` | NTSC 192行の静止画 | A・B は持続音、消音中の C を含め全周期が2以上 | 割り込み禁止で HALT |
| `-zero` | `-static` と同一 | 消音中の C の周期だけを96から0（実効1）に変更 | 同上 |
| `-change` | 毎フレーム全行が変化。上位機種は PAL 212行で色表も変更 | Z80 で R0 を連続更新。MSX2+ は YM2413 も発音 | RAM の自作ループ |

MSX1 は全件 NTSC 192行。合成入力の画面は MSX1 が GRAPHIC 1、上位機種が GRAPHIC 4。`-change` は VFRAMES でパターンや色を決め、フレーム先頭の入力変更も計時に含む。RAM 上のループは INC A、OUT (A1h),A、JP C000h を繰り返す。CPU と描画と音源を併用する負荷なので、処理時間の差を単一の機能に帰属させない。

`lines` と `video` は設定が落ち着いた後の表示条件を表す。特に `-demo` の上位機種は起動直後から212行で動くわけではない。`-change` の PAL 設定も最初の垂直同期で反映される。遅延判定にはそのフレームの実際の走査線数を使う。

[入力テスト](../bench/test_perf_inputs.py) は全件で2・3フレーム目の進行、PCM 生成と同一プロセスでの保存復元後の MSS 一致を検査する。合成入力では全行の変化または静止、PSG 周期、色表、FM 出力も照合する。速度やゲーム全体の評価は別に行う。
