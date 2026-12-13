# バージョン更新時の確認

- `VERSION`：配布・インストーラーの版。
- `src/player.fs`：`USAGE`の版。実際の`--help`でも確認する。
- `README.md`：冒頭の版・対応機種・検証したSigma版・生成手順。
- `docs/README.en.md`：冒頭の版。
- `docs/VALIDATION.md`：対象版・Sigma版・試験範囲。
- `docs/HANDOFF.md`：対象版・現在の到達点・未実施事項。過去の検証時点の版とは区別する。
- `installer/msx1.iss`：版は`VERSION`から取得し、Sigmaの案内が検証環境の表記と整合するか確認する。Sigma本体を同梱しない。
- `scripts/build-release.ps1`／`scripts/build-installer.ps1`：専用の新しい`-OutputRoot`で動作確認し、非空の`release`を上書きせず拒否することを実際に確認する。`-Compiler`のフルパス指定と、生成物の実際の`--help`・版・同梱ファイルを確認し、[配布確認記録](packaging-r29.md)へ結果と未実施事項を残す。
- `scripts/build-executable.ps1`：使用するSigma版と実行ファイルのSHA256、runtimeのライセンス・第三者表示、SDL3の版・ライセンスを確認する。`licenses/ForthSigma-runtime.txt`、`licenses/ForthSigma-runtime-third-party-notices.md`、`licenses/SDL3.txt`と`THIRD_PARTY_NOTICES.md`の出典を合わせて更新する。専用の新しい`-OutputRoot`で`standalone`への生成、非空出力先の拒否、生成したEXEの実際の`--help`・版・起動、組み込むC-BIOSのmanifest、`SDL3.dll`と同梱ファイル・ハッシュを確認する。署名と実機操作は、実施の有無を分けて記録する。
- 状態形式の変更時は`src/state.fs`の識別子・検査・説明書・試験を同時に更新する。
  - 現在はMSX1が`SIGMSX01`、MSX2が`SIGMSX02`、MSX2+が`SIGMSX03`。R25でFMの固定8,192バイトを末尾へ追加。03は固定配置で、旧MSX2+の02を検査・移行した場合はFMをリセットしてCPU時刻へ合わせる。03の破損拒否・旧実ファイル・以前の読み手の拒否・発音中の全状態とPCM一致を維持する。[形式と検証](music-state-r25.md)。段階4でSRCHのBD／BX（各8バイト）を変数表末尾に追加。段階3の`SIGMSX02`は元のCRCと表の件数を検査してから2項目を補い、通常の全項目検査を通す。読み込み互換と破損拒否の試験も維持する。
  - 段階5でRGB画像434,176バイトをブロック表末尾に追加。段階3・4の旧配置は元のCRCと件数を検査後に移行し、旧MSX2+画像は保存済みのインデックス画像とパレットから補う。RGBの未使用上位バイトの検査、途中のモード・パレット変更を含む保存復元試験を維持する。
- firmware更新時は`firmware/cbios/manifest.json`と第三者表示を更新する。
- 地域構成の変更時は`src/msx.fs`／`src/files.fs`／実際の`--help`、`run.ps1`、Main ROM3機種分、manifest・C-BIOSの表示、日英説明書、`tests/regions.py`／`region-input.fs`／`startup.fs`を確認する。地域は実際のBIOSのCRCで保存状態を区別し、現在の状態形式は変更していない。
- 段階6でMegaROMの種類別上限を変更。`src/mapper.fs`、読み込み時の上限検査、`src/state.fs`のバンク範囲、実際の`--help`、日英説明書、`tests/large_roms.py`を合わせて確認する。

Inno Setupの版はスクリプトが`VERSION`から取得する。
ソース配布は`build-release.ps1`、その署名付きインストーラーは`build-installer.ps1 -Sign`を使う。ソース配布にはSigma本体を含めない。
Sigmaの実行環境を組み込む実行形式は`build-executable.ps1`を使い、`-Sign`でアプリEXEへ署名する。C-BIOSはEXEへ組み込み、ゲームパッド用の`SDL3.dll`とライセンス・説明書を同梱する。
通常の署名付き生成と、動作確認用に専用出力先へ作る未署名成果物を区別する。署名・インストール・アンインストール・タグ・リリースは、実施していなければ未実施と記録する。
