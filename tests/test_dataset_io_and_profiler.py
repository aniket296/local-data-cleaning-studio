"""Unit tests for dataset_io.py and profiler_engine.py."""

from __future__ import annotations

from pathlib import Path

from src.core.dataset_io import load_dataset, save_dataset_csv, save_dataset_xlsx
from src.core.profiler_engine import DatasetProfiler, infer_cell_type, try_parse_float
from src.models.dataset_models import AnomalyMethod, DatasetTable


def test_load_semicolon_cp1252_csv(messy_semicolon_csv: Path) -> None:
    table = load_dataset(str(messy_semicolon_csv))
    assert table.headers == ["id", "customer", "email", "order_date", "amount", "region"]
    assert table.row_count == 8
    assert table.rows[2][1] == "Café Müller"


def test_load_tsv_header_dedup_and_ragged_rows(messy_tsv_file: Path) -> None:
    table = load_dataset(str(messy_tsv_file))
    assert table.headers == ["code", "Column_2", "code_2"]
    assert table.row_count == 2
    assert len(table.rows[0]) == 3
    assert table.rows[1] == ["A2", "val2", ""]


def test_load_multi_sheet_xlsx_and_switch(multi_sheet_xlsx: Path) -> None:
    t1 = load_dataset(str(multi_sheet_xlsx))
    assert t1.sheet_name == "Orders"
    assert t1.available_sheets == ["Orders", "Regions"]
    assert t1.row_count == 2
    assert t1.rows[0][2] == "TRUE"

    t2 = load_dataset(str(multi_sheet_xlsx), sheet_name="Regions")
    assert t2.sheet_name == "Regions"
    assert t2.headers == ["code", "name"]
    assert t2.rows[1] == ["EU", "Europe"]


def test_save_and_reload_csv_and_xlsx(tmp_path: Path) -> None:
    headers = ["id", "note", "_validation_errors"]
    rows = [["1", "ok", ""], ["2", "bad", "Required missing"]]

    csv_out = tmp_path / "out.csv"
    save_dataset_csv(headers, rows, str(csv_out))
    reloaded_csv = load_dataset(str(csv_out))
    assert reloaded_csv.headers == headers
    assert reloaded_csv.rows == rows

    xlsx_out = tmp_path / "out.xlsx"
    save_dataset_xlsx(headers, rows, str(xlsx_out), sheet_name="Audit", highlight_error_col="_validation_errors")
    reloaded_xlsx = load_dataset(str(xlsx_out))
    assert reloaded_xlsx.sheet_name == "Audit"
    assert reloaded_xlsx.rows == rows


def test_type_inference_and_float_parsing() -> None:
    assert try_parse_float("$1,250.50") == 1250.50
    assert try_parse_float("(120.00)") == -120.0
    assert try_parse_float("TRUE") is None
    assert try_parse_float("2026-11-01") is None

    assert infer_cell_type("42") == "Integer"
    assert infer_cell_type("$1,250.50") == "Float"
    assert infer_cell_type("alice@acme.com") == "Email"
    assert infer_cell_type("2026-11-01") == "Date"
    assert infer_cell_type("yes") == "Boolean"
    assert infer_cell_type("North America") == "Text"


def test_profiler_iqr_zscore_and_duplicates(
    messy_semicolon_csv: Path, profiler: DatasetProfiler
) -> None:
    table = load_dataset(str(messy_semicolon_csv))

    profiles_iqr, anomalies_iqr, dups = profiler.profile_table(table, anomaly_method=AnomalyMethod.IQR)
    assert dups == 1
    assert len(profiles_iqr) == 6
    amount_prof = next(p for p in profiles_iqr if p.name == "amount")
    assert amount_prof.inferred_type == "Float"
    assert amount_prof.anomaly_count == 1
    assert len(anomalies_iqr) == 1
    assert anomalies_iqr[0].numeric_value == 9500.0
    assert anomalies_iqr[0].method == AnomalyMethod.IQR

    customer_prof = next(p for p in profiles_iqr if p.name == "customer")
    assert customer_prof.whitespace_dirty_count == 2

    _, anomalies_z, _ = profiler.profile_table(
        table, anomaly_method=AnomalyMethod.ZSCORE, zscore_threshold=2.0
    )
    assert len(anomalies_z) == 1
    assert anomalies_z[0].method == AnomalyMethod.ZSCORE
    assert "z =" in anomalies_z[0].score_summary


def test_profiler_mixed_type_detection(profiler: DatasetProfiler) -> None:
    table = DatasetTable(
        source_path="mixed.csv",
        headers=["mixed_col"],
        rows=[["100"], ["200"], ["alice@acme.com"], ["bob@acme.com"]],
    )
    profiles, _, _ = profiler.profile_table(table)
    assert profiles[0].inferred_type == "Mixed"
