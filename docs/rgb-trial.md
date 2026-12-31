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

## 部分スクロールの機能検査（#4634）

両機種の診断用 ROM を build/fixtures に用意し、ルートで `python -W error bench/rgb_partial.py` を実行する。[検査スクリプト](../bench/rgb_partial.py)は一時コピーに試作を適用する。速度は測らない。

- 基本入力は NTSC の GRAPHIC 4、212行。上端の固定領域を8フレームずつ64行、8行、64行に変え、残りを毎フレーム1行上に送る。24フレームの周期を2回繰り返す。#4635 では `partial('msx2')` と `partial('msx2plus')` が返す計数処理のない入力を使う。
- 境界検査では上端64行を固定する。スプライトを境界に重ね、64行を描いた直後にパレットを更新する。MSX2+ では4フレームごとに MSK を切り替える。境界の上下でスプライトの色と左端のマスクを検査する。
- 各入力で48フレームの PCM（76,900バイト）と各フレームの MSS（色番号・RGB を含む）を比較する。11フレーム目の保存状態を従来版と試作版で相互に復元し、連続実行とも照合する。

基本入力の行数は別走行で計数した。両機種とも全10,176行のうち、直前の同じ位置と一致した行は2,112行（20.75%）、実際に再利用した行は1,648行（16.19%）。初回は履歴がなく、休止中も直前の画素との一致は独立に数える。

1周期目は11〜18フレーム目、2周期目は35〜42フレーム目に再利用を休止した（合計3,392行）。固定領域が64行に戻った後も2フレーム休止し、再開直後は保存済みの画素と一致する8行だけを再利用した。その次のフレームから64行を再利用した。再利用できなかった464行の内訳は休止中352行、再開直後112行。
