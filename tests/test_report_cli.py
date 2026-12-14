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
    assert len(wb["Summary"]._charts) == 2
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
    assert [row[:3] for row in list(wb["Monthly_Summary"].values)[1:]] == [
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
    monthly = wb["Monthly_Summary"]
    assert monthly["D2"].value is None
    assert monthly["E3"].value == -6600
    assert monthly["F3"].value == pytest.approx(-0.275)
    assert "%" in monthly["F3"].number_format
    assert [row[:3] for row in list(wb["Monthly_Summary"].values)[1:]] == [
        ("2026-01", 24000, 5),
        ("2026-02", 17400, 4),
        ("2026-03", 20700, 3),
    ]


def test_directory_and_duplicate_paths(tmp_path, caplog):
    folder = tmp_path / "inputs"
    folder.mkdir()
    source = folder / "sales.CSV"
    source.write_bytes(app.DATA_FILE.read_bytes())
    (folder / "~$lock.xlsx").touch()
    (folder / "notes.txt").touch()
    caplog.set_level("INFO")
    result = app.generate_report([folder, source], tmp_path / "out.xlsx")
    assert load_workbook(result).active["B3"].value == 12
    assert "生成完了" in caplog.text


def test_failed_save_keeps_previous_output(tmp_path, monkeypatch):
    def fail(**kwargs):
        raise PermissionError("locked")

    output = tmp_path / "report.xlsx"
    output.write_bytes(b"old")
    monkeypatch.setattr(app, "write_report", fail)
    with pytest.raises(PermissionError):
        app.generate_report([app.DATA_FILE], output)
    assert output.read_bytes() == b"old"
    assert not list(tmp_path.glob("*.tmp"))


def test_bad_workbook_and_empty_folder(tmp_path):
    output = tmp_path / "report.xlsx"
    with pytest.raises(ValueError, match="対象ファイル"):
        app.generate_report([tmp_path], output)
    (tmp_path / "bad.xlsx").write_bytes(b"bad")
    with pytest.raises(ValueError, match="bad.xlsx"):
        app.generate_report([tmp_path], output)


def test_details_preserve_source_and_literal_text(tmp_path):
    source = tmp_path / "bad.csv"
    source.write_text(
        "date,item,category,quantity,unit_price,amount,region\n"
        "2026-01-01,A,B,1,10,10,東京\n"
        "不明,=1+1,B,-3,10,=1+2,東京\n", encoding="utf-8")
    wb = load_workbook(app.generate_report([app.DATA_FILE, source], tmp_path / "out.xlsx"))
    rows = list(wb["Error_Details"].values)[1:]
    assert {r[:4] for r in rows} == {
        ("bad.csv", 3, "date", "不明"), ("bad.csv", 3, "amount", "=1+2"),
        ("bad.csv", 3, "quantity", -3)}
    assert sum(r[-1] for r in list(wb["Data_Check"].values)[1:]) == len(rows)
    assert wb["Raw_Data"]["B15"].data_type == "s"
    assert wb["Error_Details"]["D3"].data_type == "s"


def test_ranking_is_limited_to_ten(tmp_path):
    source = tmp_path / "sales.csv"
    source.write_text("date,item,category,quantity,unit_price,amount,region\n" +
                      "".join(f"2026-01-01,A{i},B,1,{i},{i},C\n" for i in range(12)))
    wb = load_workbook(app.generate_report([source], tmp_path / "result.xlsx"))
    assert wb["Item_Summary"]["A2"].value == "A11"
    assert wb["Item_Summary"].max_row == 13
    assert wb.active._charts[1].series[0].val.numRef.f.endswith("$B$2:$B$11")
