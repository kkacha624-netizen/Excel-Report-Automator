import pandas as pd

from src.column_mapper import REQUIRED_COLUMNS


def inspect_data(df, sources, high_amount_threshold=1_000_000):
    """Use the same failed rows for both counts and source references."""
    checks, details = [], []
    missing = [c for c in REQUIRED_COLUMNS if c not in df]
    checks.append(("required_columns", "ERROR" if missing else "OK",
                   "不足列: " + ", ".join(missing) if missing else "必須列あり", len(missing)))

    def record(key, severity, reason, column, mask):
        positions = mask.fillna(False).to_numpy(dtype=bool).nonzero()[0]
        checks.append((key, severity if len(positions) else "OK", reason, len(positions)))
        if sources is not None:
            for i in positions:
                value = df[column].iat[i] if column else ""
                details.append((*sources[i], column or "行全体", value, reason, severity))

    if "date" in df:
        dates = pd.to_datetime(df["date"], format="mixed", errors="coerce")
        record("invalid_date", "ERROR", "不正な日付", "date", dates.isna() & df.date.notna())

    for col, label in [("amount", "売上金額"), ("quantity", "数量"), ("unit_price", "単価")]:
        if col not in df:
            continue
        numbers = pd.to_numeric(df[col], errors="coerce")
        record("invalid_" + col, "ERROR", label + "が数値以外", col,
               numbers.isna() & df[col].notna())
        record("negative_" + col, "WARNING", label + "が負の値", col, numbers < 0)
        if col == "amount":
            record("large_amount", "WARNING", f"{high_amount_threshold:,.0f}円超",
                   col, numbers > high_amount_threshold)

    blanks = df[[c for c in REQUIRED_COLUMNS if c in df]].isna()
    count = int(blanks.sum().sum())
    checks.append(("missing_values", "WARNING" if count else "OK", "必須項目の空欄", count))
    if sources is not None:
        for i, j in zip(*blanks.to_numpy().nonzero()):
            details.append((*sources[i], blanks.columns[j], "", "必須項目の空欄", "WARNING"))
    record("duplicated_rows", "WARNING", "重複行", None, df.duplicated())

    return (
        pd.DataFrame(checks, columns=["check_name", "status", "message", "count"]),
        pd.DataFrame(details, columns=["ファイル", "行番号", "項目", "入力値", "原因", "判定"]),
    )


def validate_data(df: pd.DataFrame, high_amount_threshold: float = 1_000_000) -> pd.DataFrame:
    return inspect_data(df, None, high_amount_threshold)[0]
