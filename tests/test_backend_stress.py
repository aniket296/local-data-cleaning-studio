"""High-volume 10,000-row x 15-column backend stress & performance benchmark."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import time

from src.core.cleaning_engine import ReversibleCleaningEngine
from src.core.dataset_io import load_dataset
from src.core.profiler_engine import DatasetProfiler
from src.core.report_exporter import (
    ERROR_AUDIT_COLUMN,
    export_clean_and_quarantine,
    export_column_profiles_csv,
    export_quality_audit_json,
)
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import (
    AnomalyMethod,
    AuditSummary,
    DatasetTable,
    RuleType,
    ValidationRule,
)


def _build_10k_stress_table() -> DatasetTable:
    headers = [
        "record_id",
        "customer_name",
        "email",
        "order_date",
        "amount",
        "region",
        "status",
        "sku",
        "quantity",
        "discount_pct",
        "channel",
        "rep_code",
        "country",
        "currency",
        "notes",
    ]
    regions = ("North America", "Europe", "Asia Pacific", "Latin America")
    statuses = ("Completed", "Pending", "Refunded")

    rows: list[list[str]] = []
    # 9,600 base rows + 400 exact duplicates = 10,000 rows
    for i in range(9600):
        rec_id = f"REC-{i + 1:05d}"
        name = f"  Customer {i + 1}  " if (i % 7 == 0) else f"Customer {i + 1}"
        email = f"user{i + 1}@enterprise.com"
        dt = "2026-11-15"
        amt = f"${100 + (i % 900)}.50" if (i % 5 == 0) else f"{100 + (i % 900)}.50"
        region = regions[i % 4]
        status = statuses[i % 3]
        sku = f"SKU-{1000 + (i % 500)}"
        qty = str(1 + (i % 10))
        disc = str(i % 15)

        # Inject 250 statistical outliers in amount
        if i < 250:
            amt = "95000.00"

        # Inject 1,200 rule-violating rows (rows 250..1449)
        if 250 <= i < 650:
            email = "bad-email-format"
        elif 650 <= i < 1050:
            dt = "11/15/2026"
        elif 1050 <= i < 1450:
            region = "Antarctica"

        rows.append(
            [
                rec_id,
                name,
                email,
                dt,
                amt,
                region,
                status,
                sku,
                qty,
                disc,
                "Direct",
                f"REP-{i % 50:02d}",
                "US",
                "USD",
                "ok",
            ]
        )

    # Append 400 exact duplicate rows (from clean tail)
    for j in range(400):
        rows.append(list(rows[5000 + j]))

    return DatasetTable(source_path="stress_10k.csv", sheet_name="Stress10K", headers=headers, rows=rows)


def test_10k_row_full_pipeline_stress_benchmark(tmp_path: Path) -> None:
    table = _build_10k_stress_table()
    assert table.row_count == 10000
    assert table.col_count == 15

    profiler = DatasetProfiler()
    validator = ValidationEngine()
    cleaner = ReversibleCleaningEngine(max_undo_depth=10)

    rules = [
        ValidationRule("r1", "record_id", RuleType.REQUIRED),
        ValidationRule("r2", "record_id", RuleType.UNIQUE),
        ValidationRule("r3", "email", RuleType.EMAIL),
        ValidationRule("r4", "order_date", RuleType.DATE_ISO),
        ValidationRule("r5", "amount", RuleType.NUMERIC_RANGE, "0", "100000"),
        ValidationRule("r6", "region", RuleType.ALLOWED_VALUES, "North America, Europe, Asia Pacific, Latin America"),
        ValidationRule("r7", "sku", RuleType.REGEX, r"^SKU-\d{4}$"),
        ValidationRule("r8", "rep_code", RuleType.LENGTH_RANGE, "4", "10"),
    ]

    t0 = time.perf_counter()

    # 1. Profile + IQR anomalies
    profiles, anomalies, duplicates = profiler.profile_table(table, anomaly_method=AnomalyMethod.IQR)
    assert duplicates == 400
    assert len(anomalies) >= 250

    # 2. Validate 8 rules
    report_before = validator.validate(table, rules)
    assert report_before.invalid_count == 1600  # 1,200 rule errors + 400 duplicate keys

    # 3. Clean: trim whitespace + deduplicate
    t_trim, _ = cleaner.trim_whitespace(table)
    t_clean, act_dedupe = cleaner.deduplicate_rows(t_trim)
    assert act_dedupe.rows_affected == 400
    assert t_clean.row_count == 9600

    # 4. Re-profile & re-validate
    profiles_after, anomalies_after, dups_after = profiler.profile_table(t_clean)
    report_after = validator.validate(t_clean, rules)
    assert dups_after == 0
    assert report_after.invalid_count == 1200
    assert report_after.clean_count == 8400

    # 5. Export Clean + Quarantine (CSV & XLSX)
    clean_csv = tmp_path / "clean_10k.csv"
    quar_csv = tmp_path / "quar_10k.csv"
    res_csv = export_clean_and_quarantine(t_clean, report_after, str(clean_csv), str(quar_csv))
    assert res_csv["clean_exported"] + res_csv["quarantine_exported"] == t_clean.row_count

    clean_xlsx = tmp_path / "clean_10k.xlsx"
    quar_xlsx = tmp_path / "quar_10k.xlsx"
    res_xlsx = export_clean_and_quarantine(t_clean, report_after, str(clean_xlsx), str(quar_xlsx))
    assert res_xlsx["clean_exported"] + res_xlsx["quarantine_exported"] == t_clean.row_count

    # 6. Export Audit JSON & Profiles CSV
    summary = AuditSummary(
        source_path=t_clean.source_path,
        sheet_name=t_clean.sheet_name,
        total_rows=t_clean.row_count,
        total_columns=t_clean.col_count,
        quality_score_pct=report_after.quality_score_pct,
        clean_rows=report_after.clean_count,
        invalid_rows=report_after.invalid_count,
        total_cell_errors=report_after.total_cell_errors,
        total_anomalies=len(anomalies_after),
        duplicate_rows=dups_after,
        column_profiles=profiles_after,
        anomalies=anomalies_after,
        cleaning_history=cleaner.history,
    )
    audit_json = tmp_path / "audit_10k.json"
    profiles_csv = tmp_path / "profiles_10k.csv"
    export_quality_audit_json(summary, rules, str(audit_json))
    export_column_profiles_csv(profiles_after, str(profiles_csv))

    elapsed = time.perf_counter() - t0
    assert elapsed < 4.5, f"10k-row stress pipeline took {elapsed:.2f}s (budget < 4.5s)"

    # Verify exported artifacts parse back cleanly
    q_csv_tbl = load_dataset(str(quar_csv))
    assert q_csv_tbl.headers[-1] == ERROR_AUDIT_COLUMN
    assert q_csv_tbl.row_count == 1200
    assert all(r[-1].strip() != "" for r in q_csv_tbl.rows)

    q_xlsx_tbl = load_dataset(str(quar_xlsx))
    assert ERROR_AUDIT_COLUMN in q_xlsx_tbl.headers
    assert q_xlsx_tbl.row_count == 1200

    parsed_audit = json.loads(audit_json.read_text(encoding="utf-8"))
    assert parsed_audit["total_rows"] == 9600
    assert parsed_audit["total_anomalies"] == len(anomalies_after)

    with profiles_csv.open("r", encoding="utf-8-sig") as f:
        prof_rows = list(csv.DictReader(f))
    assert len(prof_rows) == 15
