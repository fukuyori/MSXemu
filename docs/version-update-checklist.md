# バージョン更新時の確認

- `VERSION`：配布・インストーラーの版。
- `src/player.fs`：`USAGE`の版。実際の`--help`でも確認する。
- `docs/README.en.md`：冒頭の版。
- `docs/VALIDATION.md`：対象版・Sigma版・試験範囲。
- 状態形式の変更時は`src/state.fs`の識別子・検査・説明書・試験を同時に更新する。
- firmware更新時は`firmware/cbios/manifest.json`と第三者表示を更新する。

Inno Setupの版はスクリプトが`VERSION`から取得する。
リリースは`build-release.ps1`、署名付きインストーラーは`build-installer.ps1 -Sign`を使う。
Sigma本体は配布物へ含めない。
