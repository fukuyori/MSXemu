# 日本語版C-BIOSの選択

2026-12-11。国際版を既定のまま残し、日本語版C-BIOS 0.33のMain ROMを3機種で選べるようにした。Metal Gearの地域ID検査については[調査記録](metal-gear-boot-investigation.md)を参照。

```powershell
sigma play.fs --machine msx2 --region jp --cart D:\games\metal-gear.rom --mapper konami
.\run.ps1 -Machine msx2 -Region jp -Cart D:\games\metal-gear.rom -Mapper konami
```

`--region international`が既定。`jp`は日本語版を選ぶ。MSX1／MSX2／MSX2+の各Main ROMは公式配布ZIPの未改変ファイルで、Logo／Sub／MSX-MUSICは従来と共通。配布ZIPと各ROMのサイズ・SHA-256・SHA-1を`firmware/cbios/manifest.json`に記録し、BSD-2-Clauseの表示を保持する。BIOSのIDだけを書き換える処理は使わない。

このオプションは同梱BIOSの選択用。`--region jp`と外部`--bios`は併用できない。外部BIOSは従来どおりMSX1だけで使用できる。

## キーの対応

PC側はUS配列の物理キー位置を維持する。文字キーとカーソル・Space・機能キーの位置は従来と同じ。記号は日本語BIOSの行列に従って解釈されるため、PCの印字どおりにならないものがある。

| US PCキー | 日本語MSXのキー | Shift時 |
|---|---|---|
| `-` | `-` | `=` |
| `=` | `^` | `~` |
| バックスラッシュ | 円記号（文字コード5Ch） | 縦棒 |
| `[` | `@` | バッククォート |
| `]` | `[` | `{` |
| `;` | `;` | `+` |
| アポストロフィ | `:` | `*` |
| バッククォート | `]` | `}` |

数字のShift側も日本語配列になる。たとえばShift＋2は二重引用符、Shift＋6は`&`、Shift＋7はアポストロフィ。日本語MSXの専用アンダースコアキー（行2・bit5）は、現在のUS PC配列には割り当てていない。

Scroll LockはCODE／KANA、右CtrlはGRAPH、左CtrlはCTRL、左右ShiftはSHIFTの信号を渡す。**同梱C-BIOS 0.33は通常・Shiftの文字変換だけを使い、KANA／GRAPH用の変換表をまだ使用していない。かな文字への切り替えは動作しない。** これは公式配布内の`src/main.asm`のキー処理と、実際の入力試験で確認した。KANAのキー行列信号と、文字変換の対応状況は分けて記録する。

参照：C-BIOS 0.33公式配布の`src/scancodes_jp.asm`／`src/scancodes_us.asm`、[MSXのキー行列](https://map.grauw.nl/articles/keymatrix.php)。物理キー・実パッドを操作した試験ではない。

## 途中セーブ

地域の選択を保存状態の新しい項目には加えていない。既存のBIOS識別CRCがMain ROMの違いを含むため、国際版と日本語版の既定保存先は別になり、異なるBIOSの状態は読み込み時に拒否する。`SIGMSX01`／`SIGMSX02`の形式は変えていない。

復元時も、保存時と同じ機種・地域・ゲーム・マッパーを指定する。

```powershell
sigma play.fs --machine msx2 --region jp --cart D:\games\metal-gear.rom --mapper konami --load-state D:\states\metal-gear.mss
```

## 検証方法

`tests/regions.py`は、Z80でBIOSの002Bh〜002Dhを読み、ゲストRAMへ報告する自作カートリッジを使う。3機種・2地域のCLI起動、既定と明示的な国際版の同一性、保存復元後の全状態の一致、地域が異なる状態の拒否と拒否時の状態保持、既定保存先の分離を確認する。

`run.ps1`は別フォルダーから、機種・地域・相対パス・日本語版の保存状態を渡して確認する。引数の不足、不正な地域名、外部BIOSとの併用、実際の`--help`も試験する。

`tests/region-input.fs`はキーのスキャン信号を与え、実際のC-BIOSの割り込み処理を通してキー入力バッファーの文字を読む。3機種の日本語版と国際版の比較を含む45項目。`tests/startup.fs`の初回300 msの入力初期化を与える試験も、3機種・2地域の36項目へ拡張した。

実ゲームは手元のMetal Gear改造版に限って確認する。起動ループの調査で使用したID書き換えや独自のBIOSロード処理を使わず、製品の`--region jp`から起動し、タイトルと論理Space入力後のゲーム画面を確認する。全ステージ、実入力、音を聴いた評価は未確認。現在の試験結果は[検証記録](VALIDATION.md)と[結果JSON](japanese-profile-results.json)にまとめる。
