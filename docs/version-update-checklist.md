# バージョン更新時の確認

- `VERSION`：配布・インストーラーの版。
- `src/player.fs`：`USAGE`の版。実際の`--help`でも確認する。
- `docs/README.en.md`：冒頭の版。
- `docs/VALIDATION.md`：対象版・Sigma版・試験範囲。
- 状態形式の変更時は`src/state.fs`の識別子・検査・説明書・試験を同時に更新する。
  - 現在はMSX1が`SIGMSX01`、MSX2が`SIGMSX02`、MSX2+が`SIGMSX03`。R25でFMの固定8,192バイトを末尾へ追加。03は固定配置で、旧MSX2+の02を検査・移行した場合はFMをリセットしてCPU時刻へ合わせる。03の破損拒否・旧実ファイル・以前の読み手の拒否・発音中の全状態とPCM一致を維持する。[形式と検証](music-state-r25.md)。段階4でSRCHのBD／BX（各8バイト）を変数表末尾に追加。段階3の`SIGMSX02`は元のCRCと表の件数を検査してから2項目を補い、通常の全項目検査を通す。読み込み互換と破損拒否の試験も維持する。
  - 段階5でRGB画像434,176バイトをブロック表末尾に追加。段階3・4の旧配置は元のCRCと件数を検査後に移行し、旧MSX2+画像は保存済みのインデックス画像とパレットから補う。RGBの未使用上位バイトの検査、途中のモード・パレット変更を含む保存復元試験を維持する。
- firmware更新時は`firmware/cbios/manifest.json`と第三者表示を更新する。
- 地域構成の変更時は`src/msx.fs`／`src/files.fs`／実際の`--help`、`run.ps1`、Main ROM3機種分、manifest・C-BIOSの表示、日英説明書、`tests/regions.py`／`region-input.fs`／`startup.fs`を確認する。地域は実際のBIOSのCRCで保存状態を区別し、現在の状態形式は変更していない。
- 段階6でMegaROMの種類別上限を変更。`src/mapper.fs`、読み込み時の上限検査、`src/state.fs`のバンク範囲、実際の`--help`、日英説明書、`tests/large_roms.py`を合わせて確認する。

Inno Setupの版はスクリプトが`VERSION`から取得する。
リリースは`build-release.ps1`、署名付きインストーラーは`build-installer.ps1 -Sign`を使う。
Sigma本体は配布物へ含めない。
