# Sigma MSXemu 引き継ぎ

更新日：2026-12-13。対象版：0.1.0。担当：ロク、利用者：レモン。
作業先：`D:\home\source\forth\msx1`。Sigma本体とは独立したリポジトリ。

## 現在の状態

MSX1に加え、MSX2／MSX2+の初期対応（段階1〜7）を完了している。現在は[今後の作業計画](ROADMAP.md)の全31項目を進める段階。PAL対応（R31）ではR#9による切り替えと旧セーブの移行を実装した。R01〜R05・R08〜R11・R13・R31は完了済み。R02でこの文書を整理し、R03で[診断の再実行手順](diagnostics.md)を追加した。

R02の文書整理では製品・試験コードや過去の結果JSONを変更していない。下記の22群などの合格数とゲーム確認は既存記録の要約。R03で追加・実行した診断と既存状態の再生成は[再実行手順](diagnostics.md)に分けて記録しており、製品の全試験を再実行した結果ではない。

| 対象 | 現在の対応範囲 | 根拠・詳細 |
|---|---|---|
| MSX1 | NTSC、Z80A、RAM 64 KiB、VRAM 16 KiB、TMS9918A、AY、PPI、主／副スロット | [確定計画](PLAN.md)、[検証記録](VALIDATION.md) |
| MSX2 | マッパーRAM 512 KiB、VRAM 128 KiB、Sub ROM、RTC、V9938、SCREEN 0〜8、スプライトモード2、12種類のVDPコマンド | [確定計画](PLAN.md)の拡張段階2〜4 |
| MSX2+ | V9958、YJK／YAE、グラフィック画面の横スクロール、非ビットマップ画面のVDPコマンド、ラインごとのRGB出力 | 同・拡張段階5。MSX2の出力色の履歴にはA16の制限あり |
| 地域 | 国際版が既定。3機種で公式C-BIOS 0.33の日本語版を選べる | [日本語構成](japanese-profile.md)。PCはUS物理配列、KANA信号とかな文字変換の未対応を区別 |
| ROM | 通常8／16／32 KiB、ASCII8／Konami（SCCなし）最大2 MiB、ASCII16最大4 MiB、ROMまたはROM1件入りZIP | [操作説明](../README.md)、[自動判別と限界](MAPPER_DETECTION.md)。自動判別は推測 |
| 保存・復元 | MSX1は`SIGMSX01`、MSX2／MSX2+は`SIGMSX02`。旧段階の02は検査後に移行。同じBIOS・ROM・マッパーが必要 | [操作説明](../README.md)、`src/state.fs`。`SIGMSX03`はFM追加に向けた未実装の計画 |
| 音声 | PSGとキークリック。MSX2+のMSX-MUSICはROM・I/Oの受け付けのみで無音 | FM発音はR21〜R26の未実装項目 |

WTEは標準MSX2+の構成に合わせて値のみ保持し、CPU待ちは加えない（D12）。VDPコマンドの所要時間は見積もりで、CPU転送以外は開始時にまとめてVRAMを更新する。走査線単位の描画であり、VRAMバス単位の完全再現ではない。推測・近似A1〜A26は[確定計画](PLAN.md)、再評価先は[作業計画](ROADMAP.md)の対応表を参照する。

## 検証済みの範囲と未解決事項

保存・復元の前後でPCMを閉じて再開し、実行時計を設定し直す対策を実施済み。状態I/Oまたは検査の失敗後も元の状態で再開し、音声診断の累計を保持する。同期保存自体の停止は残る。音声デバイス再開失敗時にプレイを継続できるとの保証ではない。

- 自動試験22群、300 msの状態I/O待ちを与える回帰420項目、初回入力取得の回帰36項目が合格。[対策と条件](state-pause-fix.md)、[R01での既存成果物照合](reviews/R01-quick-state-review.md)を参照。
- R-TypeとRelicsは各3,600フレーム、保存・復元各30回で実時間の診断0、比較用ヘッドレスとの状態全体一致。停止は最大約214 ms。[結果](state-cycles-results.json)を参照。
- Metal Gearは日本語構成でタイトル・ゲーム画面へ到達。起動ループはROMのBIOS地域・配列ID検査によるものと確認済み。[調査](metal-gear-boot-investigation.md)、[日本語構成の検証](japanese-profile.md)を参照。
- Relicsは国際版・日本語版で本編、左右移動・横スクロール・NPC表示解除、同一／別プロセス復元を確認。[検証](relics-validation.md)を参照。
- Aleste・Jailbreakは実時間1,800フレーム、保存復元、連続／同一・別プロセスの状態・生成PCM一致を確認。[検証と操作条件](aleste-jailbreak-validation.md)を参照。

| 未解決・未確認 | 次の項目 |
|---|---|
| Relicsの初回90,347サンプル損失。追試成功でも原因未特定のまま | [R05で上限内の再現試行](relics-audio-r05.md)を完了。R06は再現条件待ち |
| Jailbreakの複数の終了表示の正しさ | R07 |
| Alesteの開始直後30フレームでは画像に反応が出ない条件 | [R08でゲーム内状態とカウンター待ちを特定](aleste-start-input.md)。製品修正なし |
| 音声の実デバイス取り外し・ドライバー障害 | R09はエラー注入294項目とレモンの実聴確認で完了。実デバイス障害は未実施。[結果と制限](state-resume-listening.md) |
| バッククォート入力でログが出ない問題 | R10は[確認結果と未解決問題](keyboard-check.md)を注記し、レモンの指示で完了。R11は[両ポートの実入力とUSB機器情報](gamepad-check.md)を記録して完了 |
| VDP・周辺の推測や近似、実チップとの一致 | R12〜R19 |
| 対象5ゲームの追加操作・画面遷移 | R20 |
| 保存・復元対策後の最終版10分試験 | R28。初期対応版の各10分合格とは別 |

R13でFH270項目を含む全23群を別ワークツリーで再実行して合格した。音声あり／ヘッドレス各600フレーム・保存復元各5回も診断0、終了状態一致。[修正結果と残る近似](line-irq-r13.md)を参照。

R31でPAL／NTSC切り替えと旧02移行を実装し、別ワークツリーで全24群が合格した。MSX2／MSX2+それぞれ音声あり・ヘッドレス600フレーム、保存復元各5回で診断0、終了状態1,265,310バイト全一致。追加のPAL CPU割り込み試験も両機種で合格。[仕様・結果と制限](pal-r31.md)を参照。

論理入力・内部画素・生成PCMの一致を、物理操作・実聴・実機比較の合格へ置き換えない。各ゲームの全ステージ・全機能は未確認。

## 次の作業とGit確認時点

2026-12-12、R02着手時に`git status --short --branch`と最新コミットを確認。`main`、HEADは`8bfb08fc66221e6ced20fff37f652c07df924300`、作業木はクリーンで、ローカルの追跡参照`origin/main`との差はなかった。この確認は当時の参照に対するもので、後の作業状態やリモートを常に示すものではない。R02のコミット・プッシュ後の結果はtqueのR02備考へ記録する。

1. R07：openMSXとの表示差を確認したが、原因と修正は未確定。[調査経過](jailbreak-investigation.md)を保持。レモンの指示で次はR07／R13を優先し、[FH・表示切り替えの再調査](line-irq-r13.md)を開始。R13のFH修正・全23群の検証を完了。R31でROMのPAL要求に対応し、素材ページは比較先とともに0/210となった。NTSC強制条件での表示差と他の終了条件はR07に残る。[R31の仕様と検証](pal-r31.md)を参照。R09は[自動確認とレモンの実聴確認で完了](state-resume-listening.md)。実デバイス取り外し・ドライバー障害は未実施。R05は上限内で未再現として区切り、R06は再現条件待ち・未完了。R04の証跡取得・照合は[診断手順](diagnostics.md)を参照。
2. 続けて未解決調査・実操作、互換性、FM、最終検証・配布準備の順。各完了条件は[作業計画](ROADMAP.md)と現在のtqueタイトル・備考・親を照合する。

各タスクの終了時は、検証・記録・差分レビュー・関係する変更のコミット・通常プッシュ・リモート一致確認を行い、tque備考へ記録して完了にする。[作業ルール](../AGENTS.md)を参照。タグ・リリースは個別の依頼に従う。

## 起動・再実行・配布

FORTH Sigma 0.15.0で確認した記録がある。Sigmaは別途インストールし、実行環境をアプリに同梱しない。実行部分はForth、Pythonは試験・診断ROM生成用。次は再実行用の手順であり、今回この整理で実行した試験ではない。

```powershell
sigma play.fs --help
sigma play.fs --machine msx2 --region jp --cart '手元のゲーム.rom' --mapper konami
python tests/validate.py
sigma tests/startup.fs
sigma tests/state-pause.fs
sigma bench/state-cycles.fs --help
python bench/soak.py --help
```

キー一覧、`run.ps1`の引数、4:3表示、保存先と地域別配列は[操作説明](../README.md)を参照。F11保存／F12復元、左Ctrl＋F11再起動、左Ctrl＋F12ボタン交換。EscはMSXへ渡す。フォーカス喪失時は入力を解除する。

`build/`、`dist/`、`bios/`、`roms/`、`states/`、状態ファイル等はGit管理外。ROM・状態・生成PCM・生ログはクローンだけではそろわない。利用者の素材を上書き・コミット・配布しない。過去の成果物を上書きせず別の出力先を使う。

リリース用は`scripts/build-release.ps1`、Inno Setup用は`scripts/build-installer.ps1`。通常のパッケージ作成は個別の依頼に従い、署名時は`-Sign`と`CODESIGN_CERT`を使用する。過去の署名なし成果物は動作確認用で、現在の配布版とは扱わない。署名・インストール・アンインストールの過去記録は未実施。今回の最終版配布確認も未実施（R29）。版変更時は[一覧](version-update-checklist.md)を使う。

PAL対応は2026-12-13の追加指示で[作業計画R31](ROADMAP.md)へ登録。MSX2／MSX2+を対象に、方式切り替え・音声・保存復元・Jailbreakを確認する。現在は未実装。

## 対象外と過去の記録

ディスクはレモンの「みおくり」を維持する。カセット、SCC、FM-PAC、SRAM、漢字ROM、V9990、turboR、インターレース、追加VRAM、特殊マッパーは現行範囲外。RTCの時刻進行・電池保持、TEXT1／TEXT2の横スクロール、R#18の表示位置調整は今回追加しない。原BIOS／BASICは正当に利用できるROMが用意された時に確認する。

自作・Sigma由来コードのMIT、C-BIOSのBSD-2-Clause表示を保持する。他のエミュレーターの実装を無断で取り込まない。[第三者表示](../THIRD_PARTY_NOTICES.md)、[取り込み元](../vendor/forth-sigma/ORIGIN.md)を参照。

整理前の本文は[2026-12-10〜11の引き継ぎ記録](HANDOFF-history-2026-12-11.md)へそのまま保存した。古いGit状態、「次は段階5」「MSX2以降は未対応」、過去の失敗、当時のコミット方針は当時の記録として読む。現在の確定仕様は[PLAN.md](PLAN.md)、実施結果は[VALIDATION.md](VALIDATION.md)、残作業は[ROADMAP.md](ROADMAP.md)を参照する。
