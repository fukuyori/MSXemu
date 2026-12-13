# R06 実行ファイルと証跡の照合

2026-12-13、子タスク2013。サブエージェントtask_2013_runtime_evidenceが既存記録と公開配布物を照合した。ゲーム再試行・実行ファイルのインストールは行っていない。[結果](R06-runtime-results.json)を参照。

元の600フレーム失敗はlost=90,347、gaps/late/paint=0、書込前queue最大8,192。フレーム別の生成・受理・エンジン進行・実出力先の記録がないため、生成過多と消費停滞を区別できない。次の同条件600フレームは損失0だった。

元失敗とR05のSigma SHA256は`db2e05b0526058e00ca244474991af4d70eda48104ceae3f7891b0e61ffb4a5f`、2,578,680バイト。当時の本文は版0.15.0とするが、R05の機械証跡に版表示・インストーラー名・取得元URLはない。現行は表示0.15.2、SHA256 `2b58c53298f2f2da060fff141864eae88bc8ab60e82701b1edbffc1059ec162c`。同一バイナリではなく、公開ソースから実装の同一性を断定しない。

build/dist内のexe6本を実測し、元のSHAに一致するものはなかった。[公式v0.15.0リリース](https://github.com/fukuyori/ForthSigma/releases/tag/v0.15.0)には照会時点でWindows資産がない。近接版の[公式v0.15.1通常Windows ZIP](https://github.com/fukuyori/ForthSigma/releases/download/v0.15.1/sigma-0.15.1-windows-x86_64.zip)をignoredのbuildへ取得し、アーカイブdigestを照合して、内部exeをメモリ上でハッシュ化した。2,580,216バイト、SHA256 `3a123ad24684e67c52f785c4a246cc93606b5c61ea819fbfe82657f283568ebb`で元とは不一致。展開・実行・インストールはしていない。この確認はすべての保管先を探索したという意味ではない。

R05の上限11試行は全診断0だが、元失敗からplayer.fsが変わっており、全ソース同一の比較ではない。今回そのゲーム試行を追加しない。R28のgaps3/lost0も元損失の再現とは扱わない。[R05](relics-audio-r05.md)、[R28分析](soak-analysis-r28.md)を参照。

次に必要なのは、元SHAの実行ファイルまたは当時のインストーラーの保管場所と、損失増加時の要求数・実際のPCM-WRITE受理数/ior・前後queue・ホスト時刻・エンジン進行の時系列。Windows既定出力先をSigma実出力先とは認定しない。現行APIの意図的飽和は[別の最小例](pcm-backpressure-r06.md)として扱い、元の原因特定や解消判定には使わない。

## 21:35以降の追加確認

上記の保管場所待ちは、その後レモンが提示したinstallerから旧db2e05…を発見して解消した。旧/現行の最小API比較と、記録16ソースでの単発診断は[追加記録](recovered-runtime-r06.md)を参照。元損失の原因は未特定のまま。
