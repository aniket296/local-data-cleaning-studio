"""Clean + Quarantine split exporters and Data Quality Audit JSON/CSV reporters."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Optional

from src.core.dataset_io import save_dataset_csv, save_dataset_xlsx
from src.models.dataset_models import (
    AuditSummary,
    ColumnProfile,
    DatasetTable,
    ValidationReport,
    ValidationRule,
)

ERROR_AUDIT_COLUMN = "_validation_errors"


def _write_table_by_extension(
    headers: list[str],
    rows: list[list[str]],
    out_path: str,
    sheet_name: str,
    highlight_error_col: Optional[str] = None,
) -> None:
    ext = Path(out_path).suffix.lower()
    if ext == ".xlsx":
        save_dataset_xlsx(
            headers=headers,
            rows=rows,
            xlsx_path=out_path,
            sheet_name=sheet_name,
            highlight_error_col=highlight_error_col,
        )
    else:
        save_dataset_csv(headers=headers, rows=rows, csv_path=out_path)


def export_clean_and_quarantine(
    table: DatasetTable,
    report: ValidationReport,
    clean_path: str,
    quarantine_path: Optional[str] = None,
) -> dict[str, int]:
    """Split clean rows and rejected rows into separate CSV or styled XLSX exports.

    Quarantined rows include an appended `_validation_errors` column detailing every
    failed validation rule for that row.
    """
    clean_rows = [list(table.rows[idx]) for idx in report.clean_row_indices if idx < table.row_count]
    _write_table_by_extension(
        headers=list(table.headers),
        rows=clean_rows,
        out_path=clean_path,
        sheet_name="CleanedData",
    )

    quarantine_exported = 0
    if quarantine_path:
        q_headers = list(table.headers) + [ERROR_AUDIT_COLUMN]
        q_rows: list[list[str]] = []
        for idx in report.invalid_row_indices:
            if idx >= table.row_count:
                continue
            issues = report.row_errors.get(idx, [])
            joined_msgs = " | ".join(issue.message for issue in issues)
            q_rows.append(list(table.rows[idx]) + [joined_msgs])

        _write_table_by_extension(
            headers=q_headers,
            rows=q_rows,
            out_path=quarantine_path,
            sheet_name="QuarantineRows",
            highlight_error_col=ERROR_AUDIT_COLUMN,
        )
        quarantine_exported = len(q_rows)

    return {
        "clean_exported": len(clean_rows),
        "quarantine_exported": quarantine_exported,
    }


def export_quality_audit_json(
    summary: AuditSummary,
    rules: list[ValidationRule],
    json_path: str,
) -> None:
    """Export a complete structured Data Quality Audit JSON report."""
    path = Path(json_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = summary.to_dict()
    payload["validation_rules"] = [rule.to_dict() for rule in rules]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def export_column_profiles_csv(profiles: list[ColumnProfile], csv_path: str) -> None:
    """Export per-column quality and statistical metrics as a UTF-8-SIG CSV."""
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "col_index",
        "name",
        "inferred_type",
        "total_rows",
        "non_null_count",
        "null_count",
        "null_pct",
        "completeness_pct",
        "distinct_count",
        "whitespace_dirty_count",
        "min_val",
        "q1_val",
        "median_val",
        "mean_val",
        "q3_val",
        "max_val",
        "std_val",
        "anomaly_count",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for profile in profiles:
            row_dict = profile.to_dict()
            writer.writerow({k: ("" if row_dict.get(k) is None else row_dict.get(k)) for k in fieldnames})
