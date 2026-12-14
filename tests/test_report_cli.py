import sys

import pandas as pd
import pytest
from openpyxl import load_workbook

import app


def test_combined_report(tmp_path, monkeypatch):
    extra = tmp_path / "追加.xlsx"
    pd.DataFrame([["2026-04-01", "A", "食品", 1, 100, 100, "東京"]],
                 columns="date item category quantity unit_price amount region".split()).to_excel(extra, index=False)
    output = tmp_path / "report.xlsx"
    monkeypatch.setattr(sys, "argv", ["app.py", str(app.DATA_FILE), str(extra), "-o", str(output)])
    monkeypatch.setattr(app, "OUTPUT_FILE", tmp_path / "default.xlsx")
    app.main()
    wb = load_workbook(output)
    assert wb["Summary"]["B2"].value == 62200
    assert wb["Summary"]["B3"].value == 13
    assert [c.value for c in wb["Monthly_Summary"]["B"][1:]] == [24000, 17400, 20700, 100]
    assert len(wb["Summary"]._charts) == 1
    assert wb["Raw_Data"].max_row == 14


def test_protect_input(tmp_path, monkeypatch):
    source = tmp_path / "sales.xlsx"
    pd.DataFrame({"amount": [100]}).to_excel(source, index=False)
    before = source.read_bytes()
    monkeypatch.setattr(sys, "argv", ["app.py", str(source), "-o", str(source)])
    with pytest.raises(SystemExit) as exc:
        app.main()
    assert exc.value.code == 2
    assert source.read_bytes() == before


def test_invalid_values_are_distinct_from_blanks(tmp_path, monkeypatch):
    source = tmp_path / "店舗.csv"
    source.write_text(
        "注文日,商品名,カテゴリ,数量,単価,売上金額,都道府県\n"
        "2026-01-01,A,食品,1,100,100,東京\n"
        "2026/02/01,B,食品,1,200,200,東京\n"
        "不明,C,食品,1,300,300,東京\n"
        "2026-02-02,D,食品,不明,400,不明,東京\n"
        "2026-02-03,E,食品,1,500,,東京\n",
        encoding="cp932",
    )
    output = tmp_path / "report.xlsx"
    monkeypatch.setattr(sys, "argv", ["app.py", str(source), "-o", str(output)])
    app.main()
    wb = load_workbook(output)
    checks = {key: (status, count) for key, status, _, count
              in wb["Data_Check"].iter_rows(min_row=2, values_only=True)}
    for key in ("invalid_date", "invalid_quantity", "invalid_amount"):
        assert checks[key] == ("ERROR", 1)
    assert checks["missing_values"] == ("WARNING", 1)
    assert wb.active.title == "Summary"
    assert wb.active["B2"].value == 600
    assert list(wb["Monthly_Summary"].values)[1:] == [
        ("2026-01", 100, 1), ("2026-02", 200, 1)
    ]


def test_default_report_matches_readme(tmp_path, monkeypatch):
    output = tmp_path / "report.xlsx"
    monkeypatch.setattr(app, "OUTPUT_FILE", output)
    monkeypatch.setattr(sys, "argv", ["app.py"])
    app.main()
    wb = load_workbook(output)
    assert wb.active.title == "Summary"
    assert wb.active["B2"].value == 62100
    assert wb.active["B3"].value == 12
    assert list(wb["Monthly_Summary"].values)[1:] == [
        ("2026-01", 24000, 5),
        ("2026-02", 17400, 4),
        ("2026-03", 20700, 3),
    ]
