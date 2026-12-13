# Sigma MSX1 0.2.0

FORTH Sigmaで動かすMSX1と、試験対応のMSX2／MSX2+のエミュレーターです。WindowsとUS配列の物理キーを対象とします。MSX1はNTSC・RAM 64 KiB・VRAM 16 KiB、MSX2／MSX2+はNTSC／PALに対応します。Sigma本体とは独立したリポジトリです。

FORTH Sigma 0.15.2で最終検証しています。ソースからの起動にはSigmaを別途インストールしてください。`SAVESYS`で生成する実行形式はSigmaの実行環境を組み込み、Sigmaをインストールせずに起動できます。

## 起動

C-BIOS 0.33の国際版・日本語版Main ROM（MSX1・MSX2・MSX2+）と共通のLogo／Sub／MSX-MUSIC ROMを同梱しています。既定は国際版です。ゲームROMは各自で用意してください。

生成済みの実行形式は`standalone`フォルダー内の`sigma-msx1.exe`で起動します。C-BIOSはEXEに組み込まれています。ゲームパッド用の`SDL3.dll`とライセンス・説明書を含め、フォルダー一式を保管してください。引数はソースからの起動と共通です。

```powershell
.\dist\standalone\sigma-msx1.exe --cart D:\games\game.rom
.\dist\standalone\sigma-msx1.exe --help
```

ソースからはプロジェクトのルートで実行します。

```powershell
sigma play.fs --cart D:\games\game.rom
sigma play.fs --cart D:\games\game.zip --mapper ascii8
sigma play.fs --cart D:\games\game.rom --swap-buttons
sigma play.fs --machine msx2 --region jp --cart D:\games\metal-gear.rom --mapper konami
sigma play.fs --help
```

通常ROMは8／16／32 KiB、MegaROMは64 KiBから2のべき乗のサイズに対応します。上限はASCII8／Konami（SCCなし）が2 MiB、ASCII16が4 MiBです。ZIPには`.rom`または`.mx1`を1つだけ入れます。

マッパーは既定で自動判別（`--mapper auto`）します。8／16／32 KiBは通常ROMとして扱い、それより大きいROMはバンク切り替え先への書き込み命令からASCII8／ASCII16／Konami（SCCなし）を推定します。ZIP内のROMにも同じ処理を行い、選んだ種類を起動時に表示します。

```powershell
sigma play.fs --cart '.\roms\MSXdev26_GleyFighter_v1.0(1).zip'
# 自動判別を使わず、種類を指定する場合
sigma play.fs --cart game.zip --mapper ascii8
```

※自動判別の結果は推測です。データ領域を命令と誤認する可能性もあり、全ROMの種類を確定できるものではありません。根拠が少ない、候補の差が小さい、SCCなど未対応の種類が疑われる場合は、根拠の点数と候補を表示して終了します。必要に応じて`--mapper normal`／`ascii8`／`ascii16`／`konami`を指定してください。明示指定は自動判別より優先します。32 KiB以下のバンク切り替えROMも明示指定が必要です。

別のフォルダーからは起動スクリプトを使えます。ファイル引数は呼び出した場所を基準に解決します。

```powershell
& D:\home\source\forth\msx1\run.ps1 -Cart D:\games\game.rom
# SigmaがPATHにない場合
.\run.ps1 -Sigma 'C:\Program Files\FORTH Sigma\sigma.exe' -Cart D:\games\game.rom
```

自作の診断ROMも生成できます。Pythonが必要なのは生成・試験時だけです。

```powershell
python tests/generate_fixtures.py
sigma play.fs --cart build/fixtures/demo.rom
```

診断ROMは横縞を描き、PSGの音を鳴らします。キー行列の読み取りと割り込み処理も行います。市販ゲームの互換性確認とは区別しています。

`--region international`（既定）／`--region jp`で同梱BIOSを選べます。起動スクリプトでは`-Machine msx2 -Region jp`のように指定します。`--region jp`と外部`--bios`は併用できません。

PC側はUS配列のままです。日本語版では記号キーを日本語BIOSが解釈するため、たとえばPCの`[`は`@`、`=`は`^`になります。Scroll LockはKANA信号を送りますが、同梱C-BIOS 0.33のかな文字変換は未対応です。対応表と試験範囲は[日本語構成](docs/japanese-profile.md)を参照してください。

## 操作

| 操作 | PCのキー |
|---|---|
| 英数字・記号・カーソル | US配列の対応キー |
| CTRL／GRAPH | 左Ctrl／右Ctrl |
| CODE・KANA／STOP／SELECT | Scroll Lock／Pause／End |
| HOME／INS／DEL | Home／Insert／Delete |
| MSX F1〜F5 | F1〜F5 |
| Shift＋F1〜F5 | 同じ組み合わせ。またはPCのF6〜F10 |
| 途中セーブ／復元 | F11／F12 |
| 本体の再起動 | 左Ctrl＋F11（RAMも初期化） |
| ボタン1・2の入れ替え | 左Ctrl＋F12 |
| 終了 | ウィンドウを閉じる |

EscはMSXへ渡します。Altは使いません。フォーカスを失うと入力を解除します。
ゲームパッド1・2は端子1・2に対応します。標準マッピングとraw入力、十字・POV・スティックに対応します。rawのボタン番号は機器によって異なるため実機確認が必要です。ボタン入れ替えは両パッドに適用し、切り替え時に画面へ2秒間表示します。

初期画面は1024×768。サイズ変更後も4:3を保ち、余白は黒帯、拡大は補間しない方式です。

## 途中セーブ

既定は`%LOCALAPPDATA%\SigmaMSX1\states\`です。BIOS・ゲーム・マッパーで識別したファイルに1件保存し、次のF11で上書きします。ゲーム内のセーブ機能とは別です。

F11保存・F12復元の間はゲームと音声を一時停止し、処理後に再開します。保存先の同期にかかる待ち時間は残ります。状態ファイルの保存・読み込みや検査に失敗した場合も、元のゲーム状態で再開します。音声の診断件数は保存・復元で消去しません。

```powershell
sigma play.fs --cart D:\games\game.rom --state D:\saves\game.mss
sigma play.fs --cart D:\games\game.rom --load-state D:\saves\game.mss
```

再開時にも同じBIOS・ゲーム・マッパーが必要です。状態ファイルにROMは含めません。`--load-state`を指定すると以後のF11／F12もそのファイルを使います。`--state`も指定した場合はそちらを保存先にします。パッドの入れ替え設定はホスト側の設定なので保存しません。

CPU、RAM、VRAM、映像回路、音源の位相、PPI、スロット、マッパー、入力線、割り込み予定を保存します。別ROM・破損・形式違いは実行中の状態を変更する前に拒否します。一時ファイル経由で置き換えます。現在はMSX1が`SIGMSX01`、MSX2が`SIGMSX02`、MSX2+がFM履歴も含む`SIGMSX03`です。旧MSX2+の02はFMをリセットして読み込みます。以前の実行環境は03を読み込めません。[移行と検査](docs/music-state-r25.md)を参照してください。

## 外部BIOSと対応範囲

```powershell
sigma play.fs --bios D:\bios\MSX.ROM --basic
sigma play.fs --bios D:\bios\MSX.ROM --cart D:\games\game.rom
```

外部BIOSは32 KiBのMain ROMです。外部の原BIOS・BASICは未確認です。BASICの確認はオリジナルROMが用意できてから行います。同梱C-BIOS構成でのROM起動を、オリジナルBASICの確認とは扱いません。

MSX2／MSX2+にも試験的に対応しています（`--machine msx2`／`msx2+`）。現在はC-BIOSの起動、SCREEN 0〜8（80桁表示を含む）、スプライトモード1・2、VDPコマンド12種類と10種類の論理演算、512 KiBのメモリーマッパー、RTC、途中セーブ（MSX2は`SIGMSX02`、MSX2+は`SIGMSX03`）まで動きます。MSX2+ではSCREEN 10〜12のYJK／YAE、グラフィック画面の横スクロール、文字画面でのVDPコマンドにも対応しています。MSX2／MSX2+とも、RGB出力でラインごとのパレット・表示モードの色を保持します。MSX2+のMSX-MUSICはForthで発音し、48 kHzでPSGへ混合します。[R24の対応範囲](docs/music-r24.md)を参照してください。`SIGMSX03`はFM発音中の履歴も保存します。旧MSX2+の`SIGMSX02`読込時はFMを無音から再開します。インターレース、R#18の表示位置調整、TEXT1／TEXT2の横スクロールは対象に含めません。WTEは標準MSX2+の構成に合わせ、値を保持してもCPU待ちは発生させません。`--bios`はMSX1だけで使えます。進み具合は[計画](docs/PLAN.md)を参照してください。

VDPコマンドの時間は転送量からの見積もりです。CPU転送以外は開始時にまとめて処理するため、VRAMへの書き込み途中の表示は再現しません。CPU転送中の位置、SRCHの結果、RGB画像も途中セーブへ保存します。PAL対応前・段階3・4の`SIGMSX02`は検査後に読み込み、不足する状態を補います。旧状態の現在位置はNTSCとして復元し、その後の境界からR#9の指定に従います。旧セーブの書き込み途中は、終了または解除まで従来方式を保ち、その後に共有ラッチへ切り替えます。移行中も保存できます。[パレットと移行の詳細](docs/palette-r12.md)を参照してください。新しいセーブは旧実行環境では読めません。実機未確認の境界動作や色の丸め方は[計画](docs/PLAN.md)に記載しています。

```powershell
sigma play.fs --machine msx2 --cart D:\games\game.rom
sigma play.fs --machine msx2+ --cart D:\games\game.rom --mapper ascii16
```

MSX2／MSX2+では、開始・復元後の音声補充を約66.7 ms分としています（MSX1は従来の50 ms分）。以前より音声出力の遅れが約16.7 ms増えます。[承認した方針と検証結果](docs/palette-r12.md)を参照してください。

GRAPHIC6／7と他の画面の切替では、二つの64 KiB VRAMバンクの番地対応を反映します。旧セーブの論理番地順は維持します。VR／HRはCPU読出し時刻で判定し、描画は走査線単位です。[確認した境界と残る近似](docs/vdp-r14.md)を参照してください。

VDPコマンドは、LINEの丸め、画面端・上下端、CPU転送とSTOPの状態を比較しています。非CPUコマンドの途中の画像と処理時間には近似が残ります。[コマンドの確認結果と制限](docs/commands-r15.md)を参照してください。

MSX2／MSX2+はR#9に従うNTSC／PALの切り替えに対応しています。BIOSの地域指定とは独立しており、MSX1はNTSC固定です。[切り替え・旧セーブの移行と制限](docs/pal-r31.md)を参照してください。ディスク、カセット、SCC、FM-PAC、SRAM付きカートリッジ、機種固有機能は対象外です。VDPは表示モードと走査位置を再現しますが、アナログ信号や全ての未定義動作までは再現しません。

MSX2系のTEXT1/TEXT2は512ドット出力のx=18〜497に表示します。点滅はR#13書込みで数え直し、物理フィールド境界で計時します。旧途中セーブは次のR#13書込みまで旧計時を維持します。新方式の途中セーブはR15以前の実行版では読めません。[検証と制限](docs/display-r16.md)を参照してください。

MSX2系のスプライトは、CCの色合成をグループ内で扱い、前面に隠れたIC=0同士の衝突も検出します。衝突座標と状態解除、表示上限、GRAPHIC5の色0、GRAPHIC7の黒0は[検証と制限](docs/sprites-r17.md)を参照してください。

YJK／YAEの全色・混在表示と、定義されたスクロール端は独立したV9958で再評価しました。左端の不定画素、モード間の相対開始位置、VR=0時のDRAM折返しの制限は[R18の記録](docs/v9958-r18.md)を参照してください。

RTCの未使用ビットをマスクし、RESETレジスターによるアラーム設定の消去に対応しています。時刻は進まず、電池ファイルへ保存しません。途中セーブにはRTCを含みます。[初期化・マッパー読み戻しと制限](docs/peripherals-r19.md)を参照してください。


## 試験・配布

```powershell
python tests/validate.py
sigma tests/native.fs
sigma tests/v9958-native.fs
sigma tests/startup.fs
sigma tests/state-pause.fs
python bench/soak.py --seconds 600
python bench/soak.py --machine msx2 --seconds 600
python bench/soak.py --machine msx2+ --seconds 600
```

ウィンドウ試験と継続試験は画面・音声を使います。`--headless --frames N`は出力せず指定フレームで終了します。`--mute`は音声出力のみ停止、`--save-on-exit FILE`は診断用の終了時保存です。

保存・復元を繰り返す診断は`sigma bench/state-cycles.fs --help`で引数を確認できます。[試験条件と結果](docs/state-pause-fix.md)を参照してください。論理入力による試験で、物理キー・実パッドの操作確認とは別です。

継続試験は機種別の自作診断ROMを使い、MSX2では512×212のGRAPHIC6、MSX2+ではYJK／YAEと2ページ横スクロール、両方でAYの3音を動かします。`--output DIR`で記録先を変えられます。終了時のフレーム数、音声欠落・損失、100 msを超える遅延、描画待ちの失敗、実行ソースとROMのハッシュを記録し、基準に合わなければ失敗を返します。実際に音を聴く試験とは別です。

ソース配布物はForthソースと起動スクリプトの一式です。既存のインストーラーではインストール済みの`sigma.exe`を選びます。`build-installer.ps1 -Sign`は`CODESIGN_CERT`の証明書名を使ってインストーラーとアンインストーラーへ署名します。このソース配布形式にはアプリ実行ファイルを含めません。

`scripts/build-executable.ps1`は`SAVESYS`でアプリ実行ファイルを生成します。生成時にはフル版のSigmaと、その隣の`SDL3.dll`が必要です。`-Sigma`には使用する実行ファイルを指定します。`-Sign`を付けると`CODESIGN_CERT`の証明書名を使って生成したアプリEXEへ署名します。

```powershell
.\scripts\build-executable.ps1 -Sigma 'C:\Program Files\FORTH Sigma\sigma.exe' -Sign -OutputRoot .\build\executable-0.2.0-signed
```

出力は`-OutputRoot`の下の`standalone`です。既定の出力先は`dist\standalone`で、非空なら上書きせず失敗します。`sigma-msx1.exe`、`SDL3.dll`、ライセンス、日英説明書、組み込んだC-BIOSの`firmware-manifest.json`、`SHA256SUMS.txt`を出力します。外部のC-BIOSファイルやゲームROMは含めません。ソース配布用の`build-release.ps1`と`build-installer.ps1`は従来の形式を生成します。

通常の署名付き生成は、未使用の出力先を指定して行います。次は生成手順の例であり、署名・公開の実施結果ではありません。

```powershell
.\scripts\build-installer.ps1 -Sign -OutputRoot .\build\release-0.2.0-signed -Compiler 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

ソース配布一式だけを用意する場合は、`build-release.ps1 -Sign -OutputRoot .\build\release-0.2.0-sources`を使います。`-OutputRoot`の既定値は`dist`で、その下の`release`が非空なら上書きせず失敗します。インストーラー生成も内部で配布一式を作るため、既に生成した出力先を再利用せず、新しい出力先を指定してください。`-Compiler`にはPATH上の名前または実行ファイルのフルパスを指定できます。

スクリプトの動作確認では、専用の未使用出力先で`-Sign`を付けずに生成します。これは通常の署名付き配布物と区別します。ソース配布形式の過去の確認結果は[R29の配布確認記録](docs/packaging-r29.md)を参照してください。上の署名付き実行形式のコマンドは生成手順の例であり、署名・公開の実施結果ではありません。

- [English manual](docs/README.en.md)
- [確定した計画](docs/PLAN.md)
- [今後の作業計画（全31項目）](docs/ROADMAP.md)
- [引き継ぎ](docs/HANDOFF.md)
- [試験結果と未確認事項](docs/VALIDATION.md)
- [自動判別の規則と限界](docs/MAPPER_DETECTION.md)
- [版変更のチェックリスト](docs/version-update-checklist.md)
- [第三者のライセンス](THIRD_PARTY_NOTICES.md)

自作コードはMITです。`firmware/cbios/`のC-BIOS ROMはBSD-2-Clauseで、表示は[licenses/C-BIOS.txt](licenses/C-BIOS.txt)に収録しています。流用コードは各ライセンスに従います。オリジナルBIOS・BASIC・ゲームROMは配布物に含めません。
