# Sigma MSX1 引き継ぎ

作成日：2026-12-10。対象版：0.1.0。担当はロク、利用者はレモン。
この文書は現在のファイルと本セッションの動作報告をまとめたもの。作成のために試験やビルドを再実行したものではない。

## 1. 現在地と作業範囲

- 作業先は **`D:\home\source\forth\msx1`**。Sigma本体から分離した独立リポジトリ。
- MSX1の初版とマッパー自動判別を実装済み。日英説明書、検証記録、配布スクリプトあり。
- **ディスク対応は、開発負荷を説明した後、レモンが「みおくり」と判断した。現時点の作業対象外。**
- **MSX2・MSX2+対応を進行中（2026-12-11追記）。** 計画・決定事項・段階ごとの状況は[PLAN.md](PLAN.md)の「MSX2／MSX2+拡張計画」、試験結果は[VALIDATION.md](VALIDATION.md)を正とする。以下の本文は2026-12-10時点の内容。
- **2026-12-11、段階4（VDPコマンド）まで完了。次は段階5。** 12コマンド、10論理演算、独立モデルとの1,227ケース比較、転送途中の保存・復元を追加した。自動試験16群が合格。Alesteは論理Space入力でゲーム画面まで進んだ。手元のMetal Gear改造版はC-BIOSロゴの繰り返しが続き、原因未特定。時間・境界動作の近似とセーブ互換は計画・検証記録を参照。
- **段階5追記：横スクロール、YJK／YAE、RGB出力、非ビットマップ画面でのVDPコマンド、無音MSX-MUSICポートを実装・検証。** 自動試験19群、248表示ケース・992RGBライン、全131,072通りのYJK変換、実ウィンドウの217,093項目が合格。R-Type Smooth ScrollもROMのSHA-1を公開DBと照合してASCII16で起動し、ゲーム画面・スクロール設定の変化を確認。TEXT1／TEXT2の横スクロールは対象外。段階5で保留したWAITの構成は、次項のD12で確定した。
- **段階6追記：WAITは標準MSX2+では使わないことをMSX-Datapack本文で確認し、D12で確定。** 種類別のMegaROM上限（ASCII8／Konami 2 MiB、ASCII16 4 MiB）を実装し、最上位バンク、ROM／ZIP、自動判別、全3機種での保存・復元と上限超過拒否を試験した。段階6時点で段階1〜6が完了。継続試験は次項を参照。
- **段階7の入力遅延対策：** MSX2の10分試験で約297 msの遅延と音声欠落が再発した。処理別計測と最小試験により、初回`GAMEPAD-POLL`の約293 msの初期化を確認。音声開始・時間計測より先に初期取得を行うよう修正した。300 msの初期化を与える3機種の回帰試験18項目と自動試験21群が合格し、修正後のMSX2／MSX2+の各10分試験も音声欠落・損失・遅延・描画待ちの失敗0で完走。初期対応の段階1〜7は完了。Metal Gearのロゴ繰り返しなど未解決事項、実操作・実聴の未確認範囲はVALIDATION.mdに残す。
- **Metal Gearの後続調査：** 起動ループはROM自身のBIOS地域・配列ID検査が原因と確認した。未改変の公式日本語版C-BIOSを使う診断で、タイトルと論理Space入力後のゲーム画面に到達。調査時点のD3では日本語構成が対象外だったため、この時点では標準構成を変更しなかった。比較結果と追加時の回帰試験案は[調査記録](metal-gear-boot-investigation.md)を参照。
- **日本語構成の追加：** レモンの指示でD3を更新し、3機種で`--region jp`を追加。国際版は既定のまま。公式Main ROM3件、起動スクリプトの`-Machine`／`-Region`、セーブの地域分離を確認した。自動試験22群、BIOSを通す入力45項目、初回入力初期化の36項目が合格。製品の指定でMetal Gearのタイトル・ゲーム画面へ進み、実ウィンドウ・PCMで600フレーム、音声欠落・損失・遅延・描画待ち失敗0。PCはUS配列の物理位置を維持する。KANA信号は渡るがC-BIOS 0.33のかな文字変換は未対応。[操作と制限](japanese-profile.md)、[現在の検証結果](VALIDATION.md)を参照。
- **Relicsの後続確認：** 国際版・日本語版とも本編が動作。前の「導入画面」という記録を訂正し、左右入力による移動と横スクロール、NPCの表示・解除、途中セーブの同一／別プロセス復元後の全状態一致を確認した。製品コードは変更していない。実ウィンドウ・PCMの初回600フレームでは損失90,347サンプル、追加計測と通常追試では損失0だった。初回の原因は未特定。[検証記録](relics-validation.md)を参照。
- **PCM損失の追加調査：** 通常の製品ループを使うフレーム別計測と、MSX・描画を含まない無音PCM試験を追加した。時計を付けた試験ではエンジン進行量も記録できる。再試験の成功と元の損失の解決を区別し、製品の音声処理は変更していない。実施結果・再現コマンド・未解決事項は[調査記録](audio-loss-investigation.md)を参照。
- この引き継ぎ作成で、エミュレーターの機能変更、コミット、プッシュ、パッケージ作成は行わない。

### Gitと関連リポジトリ

引き継ぎ作成時の確認結果：

| 場所 | 状態 |
|---|---|
| MSX1 | `main`、コミット0件、リモート設定なし。ソース・説明書等はすべて未追跡 |
| Sigma本体 `D:\home\source\zig\forthz` | `main...origin/main`、HEAD `0ec407fa3762beb8415651b8ce812b7c35a71aee`、未追跡の`package-lock.json`あり |
| MSX1へ取り込んだSigmaソース | `5bb81144f57bb46308b95a58703f07b7a648aabd`を基準として固定。現在のSigma作業ツリーと同一とは限らない |

`build/`、`dist/`、`bios/`、`roms/`、`states/`、`*.mss`等は除外設定に入っている。ローカルROMや生ログは、Gitだけでは引き継がれない。ユーザーのROMを勝手にコミット・配布しない。現在のSigma側の変更や未追跡ファイルにも手を加えない。

## 2. 実行と操作

実行にはインストール済みのFORTH Sigmaを使う。検証時はWindowsのFORTH Sigma 0.15.0、実体は`C:\Program Files\FORTH Sigma\sigma.exe`。**Sigmaをアプリに同梱する方式ではない。** Pythonは試験・診断ROM生成専用で、ゲーム実行には使わない。

```powershell
cd D:\home\source\forth\msx1
sigma play.fs --help
sigma play.fs --cart roms/yokosht.rom
sigma play.fs --cart '.\roms\MSXdev26_GleyFighter_v1.0(1).zip'
sigma play.fs --cart '.\roms\1942-msx.zip' --swap-buttons

# マッパーを明示する場合。綴りは --mapper（--mappler ではない）
sigma play.fs --cart game.zip --mapper ascii8

# 別フォルダーからの起動。ファイル引数は呼び出した場所を基準に解決
& D:\home\source\forth\msx1\run.ps1 -Cart D:\games\game.rom
```

| 操作 | 割り当て |
|---|---|
| PC配列 | US配列 |
| CTRL／GRAPH | 左Ctrl／右Ctrl |
| CODE・KANA／STOP／SELECT | Scroll Lock／Pause／End |
| HOME／INS／DEL | Home／Insert／Delete |
| MSX F1〜F5 | PC F1〜F5 |
| Shift＋F1〜F5 | 同じ組み合わせ。またはPC F6〜F10 |
| 状態保存／復元 | F11／F12 |
| 再起動 | 左Ctrl＋F11。RAMも初期化 |
| ボタン1・2の入れ替え | 左Ctrl＋F12。または起動時の`--swap-buttons` |
| 終了 | ウィンドウを閉じる。EscはMSXへ渡す |

ボタン入れ替えは両ゲームパッドへ適用し、方向は変えない。切り替え時に現在の割り当てを2秒表示する。Altには依存しない。フォーカス喪失時に入力を解除する。

初期画面は1024×768。サイズ変更後も4:3を維持し、余白は黒帯、拡大は補間しない。

### 途中セーブ

- 既定は`%LOCALAPPDATA%\SigmaMSX1\states\`。BIOS・ゲーム・マッパーで識別した1件を上書き。
- `--state FILE`で保存先変更。`--load-state FILE`で起動時に復元。
- `--load-state`は以後のF11/F12の対象にもなる。`--state`もあればそちらを優先。
- 同じBIOS・ゲーム・マッパーが必要。ROMは状態ファイルへ埋め込まない。
- 形式は`SIGMSX01`。CPU、RAM、VRAM、VDP、PSG位相、PPI、スロット、バンク、入力線、割り込み予定等を保存する。ホストポインターやPCMハンドルは保存しない。
- 形式・CRC・ROM識別・値の範囲を検査してから適用する。保存は一時ファイル経由。入力ROMを保存先にすることは拒否する。
- ボタン入れ替え設定はホスト側の設定であり、途中状態には含めない。

## 3. 実装とライセンス

対象はMSX1・NTSC、Z80A、主RAM 64 KiB、VRAM 16 KiB。TMS9918Aの4表示モード・スプライト、AYの3音・共有ノイズ・共有エンベロープ、キークリック、PPI、主／副スロット、2つのジョイスティック端子を実装。

通常ROMは8／16／32 KiB、MegaROMは64／128／256／512 KiBのASCII8・ASCII16・Konami（SCCなし）。ZIPには`.rom`または`.mx1`を1つだけ含める。PDF等の付属ファイルが一緒でもROM候補が1つなら読める。**DSK入りZIP、カセット、GZIPは未対応。**

| ファイル | 主な役割 |
|---|---|
| `play.fs`／`src/player.fs` | 起動入口、CLI、ウィンドウ、PCM、実時間制御、ホスト操作 |
| `src/msx.fs` | 語彙と各部品の読み込み、時計の定数 |
| `src/machine.fs` | メモリー、スロット、I/O、PPI、リセット、フレーム実行 |
| `src/vdp.fs`／`src/psg.fs` | 映像、音源、ジョイスティックGPIO |
| `src/input.fs` | USキー行列、ゲームパッド、ホスト予約キー |
| `src/files.fs`／`src/mapper.fs` | ROM／ZIP読み込み、マッパーの推定 |
| `src/state.fs` | ポインターなしの状態保存と検査・復元 |
| `vendor/forth-sigma/` | 取り込んだZ80、メモリーバス、AYのコードとMIT表示 |

Z80は既存の正式コアを取り込み、M1の追加待ちを既定0の設定として加えた。MSXでは1を設定し、フェッチ・HALT・割り込み応答に反映する。Sigma本体のソースはこのMSX開発では変更していない。

同梱ファームウェアは、公式C-BIOS 0.33の国際配列・60 Hz用Main ROMとLogo ROM。版・サイズ・ハッシュは[manifest](../firmware/cbios/manifest.json)に固定。配布スクリプトでも照合する。外部32 KiB Main ROMは`--bios FILE`で指定できるが、オリジナルBIOS／BASICの試験は未実施。

自作・Sigma由来のコードはMIT、C-BIOSはBSD-2-Clauseの表示を保持。openMSXの実装コードは取り込んでいない。詳細は[第三者表示](../THIRD_PARTY_NOTICES.md)と[取り込み元](../vendor/forth-sigma/ORIGIN.md)。

### マッパー自動判別

CLI・`run.ps1`では`auto`が既定。小さいROMは通常ROMとして扱い、大きいROMは書き込み命令の宛先から推定する。根拠が弱い／候補が競合する場合は点数・候補を示して停止。SCCが強く疑われる場合も未対応として停止する。明示指定を優先する。

※判別結果は推測です。データを命令と誤認する可能性があり、全ROMの確定判別ではない。32 KiB以下のバンク切り替えROMや特殊な切り替え方は明示指定が必要。規則・点数・条件は[MAPPER_DETECTION.md](MAPPER_DETECTION.md)を参照する。

## 4. 確認済みの範囲と証拠

### 自動試験

既存の[検証記録](VALIDATION.md)と[10群の結果](automated-results.json)を確認した。引き継ぎ作成時に再実行はしていない。

- 本体・基本I/O等2,075項目、取り込み元Z80の回帰61項目、入力・保存操作・色変換表29項目。
- 全主／副スロットの選択、各ROMサイズ・マッパー、4表示モードの全画素比較、スプライト、AYの全16エンベロープとPCM参照比較。
- 同一／別プロセス復元後の状態一致、不正なファイル・値・別ROMの拒否、失敗時の状態保持。
- 自動判別、ROM／ZIP、明示指定の優先、曖昧な判別・SCC疑いの拒否。

詳細は`build/validation/commands.json`と`results.json`。実ウィンドウ・PCMを開く試験は12項目が合格。これは物理キーや実パッドの操作試験とは異なる。

### 継続試験の版を混同しないこと

- 自作診断ROMで35,954フレーム、エミュレート時間約600.006秒、ホスト実時間約600.150秒。キュー切れ・サンプル損失・100ms超の遅延・最終描画待機失敗は0。測定前後の本体ソースハッシュは一致。
- **この10分測定は、自動判別追加前のソース。追加後に10分再測定したという記録ではない。** ソースハッシュは[soak-result.json](soak-result.json)。
- 初回にはキュー切れと遅延が各1回あった。[初回記録](soak-before-diagnostics.json)も保持。原因は未特定で、色変換表の修正が音声改善の原因だとは断定しない。中断した測定は完走記録に含めていない。

### 実ゲーム

| ソフト | 確認した内容 |
|---|---|
| YOKOSHT | 提供ROMと公開元MSX1版が完全一致。ゲーム開始・描画、論理キー／ジョイスティック入力による右移動、保存からの同一／別プロセス再開の完全一致。実ウィンドウ600フレームも出力異常0 |
| GleyFighter | レモンから起動成功の報告あり。ASCII8。ZIP自動判別・展開ROM自動判別・ZIP明示指定で各600フレームの全状態が一致 |
| 1942 | ローカルROMはASCII8を自動選択。確認したのは1フレームの読み込み試験で、プレイ全般の確認ではない |
| LittleLeaps／PegnanaAdventure／WOT400／The Castle | 通常ROMの自動選択と1フレームの読み込みを確認。全般的な互換性確認ではない |
| `donkeykong.zip` | 引き継ぎ作成時に再確認。中身は`donkeykong.dsk`（368,640バイト）。現在はディスク未対応なので起動対象外 |

YOKOSHTは最初に「GAME OVER / PRESS A TO RESTART」と表示されるが、公開元は`game_over = 1`から開始する。XまたはSpaceが開始・射撃、カーソルが移動、Cがボム（所持時）。画面のAはPCのAキーではなく、ゲームのショットボタン。

YOKOSHTのSHA-256は`fa1b6f24265bc2733b2667e37e54339d804d4cb0f6f96589a8226f512ad28f92`。参照元は[PRJ_YOKO](https://github.com/mazone-ma3/PRJ_YOKO)、コミット`40bdb4bdf54ea63381e40e306584ff4af8383e5a`、`MSX1/BIN/yokosht.rom`。詳細は`build/yokosht/result.json`。

GleyFighterのROMは262,144バイト、SHA-256は`dac524c9b62e30b96d26049093fd34c33c2a1e256b277c81cd4be4faa963fbf6`。詳細は`build/auto-mapper/result.json`。

その後も利用者が`roms/`へファイルを追加している。**一覧にあることは動作確認済みという意味ではない。** 元のROMやZIPを上書き・展開し直す必要もない。

## 5. 未確認事項と再開時の判断

- 実パッド、物理キーの同時押し、音を聴いた評価、ゲームの全ステージや全機能は未確認。内部の行列・入力線やPCMの成功と区別する。
- 原BIOS／BASIC、地域別配列、MSX1全機種の互換性は未確認。
- VDPは走査位置に合わせた背景と走査線単位のスプライト評価。VRAMバス競合や未定義表示モード、属性変更の全タイミング、アナログ信号までの完全再現ではない。
- PPIはMSX標準のモード0。モード1／2のハンドシェークは対象外。
- AYの音量は理想3 dBモデルで、実チップの測定DACではない。
- ASCII8／ASCII16の基板依存ミラー・SRAM、SCC、FM-PAC、カセット、DSK、MSX2以降は未対応。

上の未確認事項はMSX1引き継ぎ時点の記録。現在の開発対象は[PLAN.md](PLAN.md)で確定したMSX2／MSX2+拡張で、初期対応の段階1〜7を完了した。互換性の未解決事項と実機未確認の範囲はVALIDATION.mdを参照。MSX2のROM対応とディスク対応は別に扱い、ディスクは引き続き対象外。

不具合の相談を受けたら、まずROMのサイズ・ZIP内容・マッパー・再現操作・ログで原因を確認する。起動失敗をすべてマッパーの問題と決めつけない。新しい機能は、質問への回答と実装依頼を区別して進める。

## 6. 再現コマンドと配布の状態

以下は再実行用の手順。今回の引き継ぎ作成で実行したものではない。

```powershell
cd D:\home\source\forth\msx1
python tests/validate.py

# 画面と音声を使う
sigma tests/native.fs

# 10分の継続試験。過去の成果物を上書きするため、比較が必要なら先に保持
python bench/soak.py --seconds 600

# 出力なしの診断。ゲームROMは手元のものを指定
sigma play.fs --cart roms/yokosht.rom --headless --frames 600 --save-on-exit build/check.mss
```

初回に自作ROMが必要なら`python tests/generate_fixtures.py`を実行する。`validate.py`も生成する。`native.fs`と`bench/soak.py`は`build/fixtures/demo.rom`を使う。

| 配布関連 | 状態 |
|---|---|
| `scripts/build-release.ps1` | ソース・ファームウェア・説明書を`dist/release/`へ配置し、実際の`--help`とファイルハッシュを確認。自動判別追加後も動作確認済み |
| `scripts/build-installer.ps1` | Inno Setup用。`-Sign`で`CODESIGN_CERT`の証明書名を使用し、インストーラー／アンインストーラーへ署名する処理あり |
| 既存の`dist/installer/sigma-msx1-0.1.0-setup.exe` | **自動判別追加前の署名なしスクリプト確認用成果物。現在のソース一式の配布版と誤認しない** |
| 署名、インストール、アンインストール | 実施していない |

独自のアプリEXEやSigmaランタイムは同梱しない。インストーラーは既存の`sigma.exe`を選ばせ、アプリの作業ディレクトリから起動する。署名対象のアプリEXEはこの構成にはない。

配布物を作る前に現在のファイルとビルド状態を確認する。通常のパッケージ作成は利用者が`-Sign`で行う方針。署名なしの生成はスクリプト動作確認として実施したもの。版変更時は[チェックリスト](version-update-checklist.md)を確認する。

## 利用者との作業上の約束

- 利用者をレモン、担当をロクと呼ぶ。
- コミット・タグ・プッシュは、その依頼で明示された場合のみ。今回は依頼なし。
- 質問にはまず回答し、未承認の仕様を推測で実装しない。必要な質問は通常の会話で一つずつ行い、Queued follow-up inputsは使わない。
- リポジトリ外や外部データへのアクセスは、ユーザー指定の許可条件に従う。このセッションでの許可を、新しいセッションの許可として扱わない。
- 推測と確認済みの結果、実行した試験と未実施の手順を分ける。初回の失敗や未確認事項を消して成功扱いにしない。

関連文書：[操作説明](../README.md)、[確定計画](PLAN.md)、[検証記録](VALIDATION.md)、[自動判別](MAPPER_DETECTION.md)、[English manual](README.en.md)。
