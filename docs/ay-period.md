# PSG の周期共有（#4471）

## 試作の理由

2026-12-31 の #4584 で、従来版と [実効周期1の一括処理](ay-batch.md) を交互に各10組測った。各組の処理時間の短縮率の中央値を示す。負の値は処理時間の増加を表す。装置出力は含めない。生データはローカルの `build/psg4584/` に保存した。

| 診断条件 | MSX1 | MSX2 | MSX2+ |
|---|---:|---:|---:|
| 周期0 | 37.18% | 31.74% | 28.85% |
| 持続音 | −0.42% | 0.16% | −0.34% |
| 頻繁な書き換え（MSX2+ は FM 混合） | −0.89% | −1.37% | −0.95% |

[実ゲーム](game-replay.md)では a2 が14.56%、b1 が21.27%、b2 が0.60%、c2 が10.51%、c3 が7.66%短縮した。b2 の差は同一版同士のばらつきより小さい。a1（16.83%）、b3（−0.91%）、c1（0.02%）は同一版同士の短縮率の絶対値の90パーセンタイルが2%を超えたため参考値とする。

全音程が周期2以上の持続音では、一括処理で進め幅は変わらない。[予備測定](performance-plan.md)では120フレームで ZX-STEP-LIMIT を133,277回呼ぶ。各回で上限判定とカウンター更新が3チャンネル分ずつ同じ周期を求めるため、計799,662回の周期計算が残る。ここをレジスター書き込み時の再計算と3セルの読み出しに置き換える。書き換えの多い入力では新たな負担が生じる。回数だけから短縮率は決められないため、#4588 で単独、#4589 で併用の効果を測る。

## 適用と復元

[適用スクリプト](../bench/ay_period.py)はリポジトリの build 下の独立したコピーに限定する。併用時は一括処理を先に適用する。既存ディレクトリを使い回さず、ルートから以下を実行する。

```powershell
foreach ($name in 'period-trial','both-trial') {
    $dest = "build/$name"
    New-Item -ItemType Directory $dest -ErrorAction Stop
    Copy-Item -Recurse src,vendor,firmware,play.fs,run.ps1,tests,scripts,VERSION,bench $dest
    if ($name -eq 'both-trial') { python bench/ay_batch.py $dest }
    python bench/ay_period.py $dest
}
python -W error bench/test_ay_period.py -v
```

- ZX-CALC-PERIOD に従来の計算式を移し、ZX-TONE-PERIOD は保存した値を返す。周期0は1に丸める。
- 従来どおり DEVICES-TO から PSG-TO を呼び、書き込み時刻まで進める。ZX-REG-STORE でマスク後の R0〜R5 を書いた直後に該当チャンネルだけ再計算する。位相やカウンターは変更しない。PSG-STORE の直接書き込みは R14、R15 に限られる。
- ZX-RESET で初期化直後に全チャンネルを再計算し、ST-APPLY では保存ブロックの転送直後に再構築する。レジスターを直接書き換える検査では再計算が必要。MSS に派生値を加えず、R1、R3、R5 の上位4ビットは計算時のみ無視する。
- [単体検査](../bench/test_ay_period.py)は各チャンネルの0〜4095、各書き込み直後の一致、リセット、上位ビット付きの保存・復元と再保存のバイト一致を単独・併用で検査する。
