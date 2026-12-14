# Excel Report Automator

日本語の売上CSVとExcelをまとめて、月別売上グラフ付きの帳票を生成するPython CLIです。
店舗ごとに「注文日」「購入日」などの列名が異なる場合も、ファイル単位で列名を統一してから集計します。

[生成済みのExcel帳票をダウンロード](docs/sample-report.xlsx?raw=true) ｜ [入力CSVを見る](data/sample_sales.csv)

## サンプルの集計結果

同梱の [売上CSV](data/sample_sales.csv) を引数なしで集計すると、**12件・総売上62,100円**になります。

| 期間 | 売上 | 件数 |
|---|---:|---:|
| 2026年1月 | 24,000円 | 5 |
| 2026年2月 | 17,400円 | 4 |
| 2026年3月 | 20,700円 | 3 |

帳票を開くと最初に `Summary` が表示されます。月別の変動をグラフで確認し、商品別の内訳や入力データの問題を各シートで調べられます。

## 設計のポイント

- **列名の違いを吸収**　各ファイルの列名を統一してから必須列を検査します。別の店舗のデータで不足列が隠れるのを防ぎます。
- **空欄と入力ミスを区別**　型変換前に日付・数量・売上金額を検査します。たとえば「不明」と書かれた金額は、空欄と別に数えます。
- **集計対象を明確化**　日付が不明でも金額が読める行は総売上に含めます。月別集計からは除くため、月別の合計と総売上が一致しない場合があります。

## 主な機能

- CSV / Excelファイルの読み込み
- 複数ファイルの一括結合
- 日本語列名の自動判定と標準列名への変換
- 欠損値、不正日付、不正数値、重複行、マイナス売上、異常値のチェック
- 月別、カテゴリ別、商品別の売上集計
- Summaryコメントのルールベース自動生成
- openpyxlによるExcelレポート出力

## Windowsで試す

Python 3.12 で動作確認しています。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

標準出力先は `outputs/report.xlsx` です。複数ファイルの集計と保存先の指定もできます。

```powershell
python app.py data/sample_sales.csv data/sample_sales2.xlsx -o outputs/combined.xlsx
```

- CSVはUTF-8またはCP932、XLSXは先頭シートを読み込みます。Excelの入力規則は引き継ぎません。
- 各ファイルに注文日・商品名・カテゴリ・数量・単価・売上金額・都道府県が必要です。[列名の別名一覧](config/default_mapping.yml)を編集できます。
- 入力と同じファイルへの出力は拒否します。ほかの既存の出力ファイルは上書きします。
- 重複行は自動削除しません。件数は金額が数値として読み取れた行の数です。集計値を利用する前に `Data_Check` を確認してください。

## 出力シート

- `README`: ツール説明、生成日時、入力ファイル情報
- `Summary`: 基本指標と自動生成コメント
- `Monthly_Summary`: 月別売上集計
- `Category_Summary`: カテゴリ別売上集計
- `Item_Summary`: 商品別売上ランキング
- `Data_Check`: データチェック結果
- `Raw_Data`: 標準列名に整形した元データ

## テスト

```powershell
python -m pytest -q
```

[GitHub Actions](.github/workflows/report-tests.yml) でプッシュ時とプルリクエスト時にテストを実行します。列名変換・入力検査・集計に加え、CSVとXLSXから生成した帳票を再度開き、月別金額、件数、グラフの有無を検証します。

## フォルダ一括処理とログ

`python app.py data -o outputs/combined.xlsx 2> report.log` で直下のCSV・XLSXを名前順に処理します。サブフォルダとExcelの一時ファイル（~$）は対象外です。同じファイルを複数回指定しても一度だけ読み込みます。出力先は入力フォルダの外を推奨します。

読み込みと生成結果は標準エラー出力に記録します。入力や保存に失敗した場合は終了コード2を返し、保存が完了するまで既存の帳票を保持します。
