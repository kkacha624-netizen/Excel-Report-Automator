import argparse
from pathlib import Path

import pandas as pd

from src.aggregator import (
    aggregate_category_sales,
    aggregate_item_sales,
    aggregate_monthly_sales,
    build_summary_metrics,
    normalize_sales_data,
)
from src.column_mapper import REQUIRED_COLUMNS, load_mapping, map_columns
from src.comment_generator import generate_summary_comments
from src.loader import load_files
from src.report_writer import write_report
from src.validator import validate_data


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "sample_sales.csv"
MAPPING_FILE = BASE_DIR / "config" / "default_mapping.yml"
OUTPUT_FILE = BASE_DIR / "outputs" / "report.xlsx"


def main() -> None:
    parser = argparse.ArgumentParser(description="売上データをExcel帳票に集計")
    parser.add_argument("inputs", nargs="*", type=Path, help="CSV または XLSX")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()
    input_files = args.inputs or [DATA_FILE]
    if args.output.suffix.lower() != ".xlsx":
        parser.error("出力先には .xlsx を指定してください")
    mapping = load_mapping(MAPPING_FILE)
    frames = []
    for path in input_files:
        if path.resolve() == args.output.resolve() or (
            args.output.exists() and path.exists() and path.samefile(args.output)
        ):
            parser.error("入力ファイルは上書きできません")
        if path.suffix.lower() not in {".csv", ".xlsx"} or not path.is_file():
            parser.error(f"CSV または XLSX ファイルを指定してください: {path}")
        frame = map_columns(load_files([path]), mapping)
        missing = set(REQUIRED_COLUMNS) - set(frame.columns)
        if missing:
            parser.error(f"{path}: 必須列がありません {sorted(missing)}")
        if frame.columns.has_duplicates:
            parser.error(f"{path}: 変換後の列名が重複しています")
        frames.append(frame)
    mapped_df = pd.concat(frames, ignore_index=True)
    # 型変換で不正値が欠損値に変わる前に検査する。
    data_check = validate_data(mapped_df)
    normalized_df = normalize_sales_data(mapped_df)

    # 整形済みデータから集計表、Summary用コメントを作成する。
    monthly_summary = aggregate_monthly_sales(normalized_df)
    category_summary = aggregate_category_sales(normalized_df)
    item_summary = aggregate_item_sales(normalized_df)
    summary_metrics = build_summary_metrics(normalized_df)
    comments = generate_summary_comments(summary_metrics, category_summary, item_summary)

    # Excel帳票として、各DataFrameを指定シートへ出力する。
    report_path = write_report(
        output_path=args.output,
        input_files=input_files,
        summary_metrics=summary_metrics,
        comments=comments,
        monthly_summary=monthly_summary,
        category_summary=category_summary,
        item_summary=item_summary,
        data_check=data_check,
        raw_data=normalized_df,
    )

    print(f"レポートを生成しました: {report_path}")


if __name__ == "__main__":
    main()
