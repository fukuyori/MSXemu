# RGB 行再利用の試作（#4468）

[高速化計画](performance-plan.md)の Phase 2 で比較する候補。製品の描画経路は維持し、独立した作業用コピーのみに適用する。

## 再現手順

リポジトリのルートで新しい作業ディレクトリを使う。次の例は機能検査のみを行う。

```powershell
$dest = 'build/rgb4468-check'
New-Item -ItemType Directory $dest -ErrorAction Stop
Copy-Item -Recurse src,vendor,firmware,play.fs,run.ps1,tests,scripts,VERSION,bench $dest
python bench/rgb_trial.py $dest
python -W error bench/test_rgb_trial.py -v
python "$dest/tests/validate.py"
# 両方のルートに build/fixtures の診断入力がある状態で照合する
python bench/perf_oracle.py --root-b $dest --case msx2plus-change --frames 32 --split 13
```

## 判定方法

- [適用スクリプト](../bench/rgb_trial.py)で V2-RGB-LINE と V3-LINE の色番号変換を置き換える。YJK／YAE の直接描画、旧形式の RGB-RESTORE はそのまま。背景とスプライトは毎行処理し、MSK を適用する直前までの RGB を再利用する。
- 物理行ごとに入力512バイト、RGB 2,048バイト、タグ1セルを保持する。タグは無効が0、固定色表が−1、可変色表が正の世代番号。入力全体とタグの両方が一致した場合に限りコピーする。212行と制御変数4セルで計544,448バイト（8バイトセル、辞書の管理領域を除く）。
- PAL-RGB! が色を変更した場合だけ世代を進める。世代上限、V2-RESET、状態復元時の PAL-ALL、レジスター0、1、9、25の値の変更で全行を無効化する。履歴は MSS に保存しない。
- 424行ごとに一致が53行を下回ると、次の1,696行は比較と保存を休み、通常変換だけを行う。その後に424行を再評価する。休止中に内容が変わっても復帰時に全バイトと世代を再照合する。判定区間は212行画面で2枚分とし、初回保存後の一致を観察できるようにした。
- 閾値12.5%と休止期間は動作検査用の仮値。1行の一致による節約を S、不一致の追加費用を C とすると、損益分岐の一致率は C/(S+C) となる。#4585〜#4587 で比較・保存費用と切り替えの遅れを含めて条件を決める。

[単体検査](../bench/test_rgb_trial.py)では最終行の末尾、色表切替、同色再設定、世代周回、MSK 適用前後、初期化、休止と復帰を検査し、毎回の出力を通常変換と照合する。

## 実ゲームの照合手順

[固定した場面](game-replay.md)を製品と試作で連続再生し、中間フレームでは互いの保存状態から再開する。両方から同じローカルデータを参照する。リポジトリのルートから以下の Python コードを実行する。PSG 単独の試作では対象をその作業用コピーに変え、a1、a2 も加える。

```python
import sys
sys.path.insert(0, 'bench')
from game_replay import ROOT, workload
from perf_oracle import compare
for scene in 'b1 b2 b3 c1 c2 c3'.split():
    base, _, source, frames = workload(scene)
    source = source.replace(base+'/', (ROOT/base).as_posix()+'/')
    print(scene, compare(ROOT, ROOT/'build/rgb4468-check', 'sigma', source, frames, timeout=240))
```
