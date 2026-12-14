import argparse
import logging
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile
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
from src.validator import inspect_data


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "sample_sales.csv"
MAPPING_FILE = BASE_DIR / "config" / "default_mapping.yml"
OUTPUT_FILE = BASE_DIR / "outputs" / "report.xlsx"


logger = logging.getLogger(__name__)


def collect_inputs(inputs: list[Path], output: Path) -> list[Path]:
    if output.suffix.lower() != ".xlsx" or output.is_dir():
        raise ValueError("出力先には .xlsx を指定してください")
    files = []
    for source in inputs:
        if source.is_dir():
            paths = sorted(p for p in source.iterdir() if p.is_file()
                           and p.suffix.lower() in {".csv", ".xlsx"}
                           and not p.name.startswith("~$"))
            if not paths:
                raise ValueError(f"{source}: 対象ファイルがありません")
        else:
            paths = [source]
        for path in paths:
            if not path.is_file() or path.suffix.lower() not in {".csv", ".xlsx"}:
                raise ValueError(f"CSV または XLSX を指定してください: {path}")
            if path.resolve() == output.resolve() or (output.exists() and path.samefile(output)):
                raise ValueError("入力ファイルは上書きできません。出力先を別フォルダにしてください")
            if not any(path.samefile(previous) for previous in files):
                files.append(path)
    if not files:
        raise ValueError("入力を選択してください")
    return files


def generate_report(inputs: list[Path], output: Path) -> Path:
    input_files = collect_inputs(inputs, output)
    mapping = load_mapping(MAPPING_FILE)
    frames = []
    sources = []
    for path in input_files:
        logger.info("読み込み: %s", path.name)
        try:
            frame = map_columns(load_files([path]), mapping)
        except (OSError, ValueError, BadZipFile, KeyError) as exc:
            raise ValueError(f"{path.name}: 読み込みに失敗しました ({exc})") from exc
        missing = set(REQUIRED_COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"{path}: 必須列がありません {sorted(missing)}")
        if frame.columns.has_duplicates:
            raise ValueError(f"{path}: 変換後の列名が重複しています")
        frames.append(frame)
        sources.extend((path.name, i) for i in range(2, len(frame) + 2))
    mapped_df = pd.concat(frames, ignore_index=True)
    # 型変換で不正値が欠損値に変わる前に検査する。
    data_check, details = inspect_data(mapped_df, sources)
    normalized_df = normalize_sales_data(mapped_df)

    # 整形済みデータから集計表、Summary用コメントを作成する。
    monthly_summary = aggregate_monthly_sales(normalized_df)
    category_summary = aggregate_category_sales(normalized_df)
    item_summary = aggregate_item_sales(normalized_df)
    summary_metrics = build_summary_metrics(normalized_df)
    comments = generate_summary_comments(summary_metrics, category_summary, item_summary)

    # Excel帳票として、各DataFrameを指定シートへ出力する。
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as handle:
        temp = Path(handle.name)
    try:
        write_report(
            output_path=temp,
            input_files=input_files,
            summary_metrics=summary_metrics,
            comments=comments,
            monthly_summary=monthly_summary,
            category_summary=category_summary,
            item_summary=item_summary,
            data_check=data_check,
            error_details=details,
            raw_data=normalized_df,
        )
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)
    logger.info("生成完了: %s (%d行)", output.name, len(mapped_df))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="売上データをExcel帳票に集計")
    parser.add_argument("inputs", nargs="*", type=Path, help="CSV、XLSXまたはフォルダ")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        report_path = generate_report(args.inputs or [DATA_FILE], args.output)
    except (ValueError, OSError) as exc:
        logger.error("%s", exc)
        parser.exit(2)
    print(f"レポートを生成しました: {report_path}")


if __name__ == "__main__":
    main()
