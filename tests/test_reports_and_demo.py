"""Unit tests for demo_seeder.py and report_exporter.py."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from src.core.dataset_io import load_dataset
from src.core.demo_seeder import seed_messy_demo_workspace
from src.core.profiler_engine import DatasetProfiler
from src.core.report_exporter import (
    ERROR_AUDIT_COLUMN,
    export_clean_and_quarantine,
    export_column_profiles_csv,
    export_quality_audit_json,
)
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import AuditSummary


def test_seed_messy_demo_workspace(
    tmp_path: Path, profiler: DatasetProfiler, validator: ValidationEngine
) -> None:
    info = seed_messy_demo_workspace(str(tmp_path))
    assert info["row_count"] == 30
    assert Path(str(info["xlsx_path"])).exists()
    assert Path(str(info["csv_path"])).exists()
    assert Path(str(info["schema_path"])).exists()

    table = load_dataset(str(info["xlsx_path"]))
    assert table.sheet_name == "Q4_Orders"
    assert table.available_sheets == ["Q4_Orders", "Region_Lookup"]
    assert table.row_count == 30

    rules = validator.load_schema(str(info["schema_path"]))
    report = validator.validate(table, rules)
    profiles, anomalies, duplicates = profiler.profile_table(table)

    assert duplicates == 2
    assert len(anomalies) >= 2
    assert report.invalid_count > 0
    assert report.clean_count > 0
    assert len(profiles) == len(table.headers)


def test_export_clean_and_quarantine_csv_and_xlsx(
    tmp_path: Path, validator: ValidationEngine
) -> None:
    info = seed_messy_demo_workspace(str(tmp_path / "demo"))
    table = load_dataset(str(info["csv_path"]))
    rules = validator.load_schema(str(info["schema_path"]))
    report = validator.validate(table, rules)

    clean_csv = tmp_path / "clean.csv"
    quar_csv = tmp_path / "quarantine.csv"
    counts_csv = export_clean_and_quarantine(table, report, str(clean_csv), str(quar_csv))
    assert counts_csv["clean_exported"] == report.clean_count
    assert counts_csv["quarantine_exported"] == report.invalid_count

    q_csv_table = load_dataset(str(quar_csv))
    assert q_csv_table.headers[-1] == ERROR_AUDIT_COLUMN
    assert all(row[-1].strip() != "" for row in q_csv_table.rows)

    clean_xlsx = tmp_path / "clean.xlsx"
    quar_xlsx = tmp_path / "quarantine.xlsx"
    counts_xlsx = export_clean_and_quarantine(table, report, str(clean_xlsx), str(quar_xlsx))
    assert counts_xlsx["clean_exported"] == report.clean_count
    assert counts_xlsx["quarantine_exported"] == report.invalid_count

    q_xlsx_table = load_dataset(str(quar_xlsx))
    assert q_xlsx_table.sheet_name == "QuarantineRows"
    assert ERROR_AUDIT_COLUMN in q_xlsx_table.headers


def test_export_quality_audit_json_and_profiles_csv(
    tmp_path: Path, profiler: DatasetProfiler, validator: ValidationEngine
) -> None:
    info = seed_messy_demo_workspace(str(tmp_path / "demo"))
    table = load_dataset(str(info["xlsx_path"]))
    rules = validator.load_schema(str(info["schema_path"]))
    report = validator.validate(table, rules)
    profiles, anomalies, duplicates = profiler.profile_table(table)

    summary = AuditSummary(
        source_path=table.source_path,
        sheet_name=table.sheet_name,
        total_rows=table.row_count,
        total_columns=table.col_count,
        quality_score_pct=report.quality_score_pct,
        clean_rows=report.clean_count,
        invalid_rows=report.invalid_count,
        total_cell_errors=report.total_cell_errors,
        total_anomalies=len(anomalies),
        duplicate_rows=duplicates,
        column_profiles=profiles,
        anomalies=anomalies,
        cleaning_history=[],
    )

    audit_json = tmp_path / "audit.json"
    export_quality_audit_json(summary, rules, str(audit_json))
    parsed = json.loads(audit_json.read_text(encoding="utf-8"))
    assert parsed["total_rows"] == 30
    assert parsed["duplicate_rows"] == 2
    assert len(parsed["validation_rules"]) == len(rules)
    assert len(parsed["column_profiles"]) == table.col_count

    profiles_csv = tmp_path / "profiles.csv"
    export_column_profiles_csv(profiles, str(profiles_csv))
    with profiles_csv.open("r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == table.col_count
    assert rows[0]["name"] == "order_id"
