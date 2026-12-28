"""Strongly-typed domain models for Local CSV/Excel Data Cleaning & Validation Studio."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class RuleType(Enum):
    """Supported no-code column validation rule types."""

    REQUIRED = "Required (Non-Null)"
    NUMERIC_RANGE = "Numeric Range"
    EMAIL = "Email Format"
    DATE_ISO = "Date (ISO YYYY-MM-DD)"
    ALLOWED_VALUES = "Allowed Values List"
    UNIQUE = "Unique Key"
    REGEX = "Regex Pattern"
    LENGTH_RANGE = "Text Length Range"

    @classmethod
    def from_value(cls, raw: str) -> "RuleType":
        """Resolve a RuleType from either its display value or enum member name."""
        for member in cls:
            if member.value == raw or member.name == raw:
                return member
        raise ValueError(f"Unknown RuleType: {raw!r}")


class AnomalyMethod(Enum):
    """Statistical outlier detection strategies."""

    IQR = "IQR"
    ZSCORE = "Z-Score"


class ImputeStrategy(Enum):
    """Missing-value imputation strategies."""

    CONSTANT = "Constant"
    MEAN = "Mean"
    MEDIAN = "Median"
    MODE = "Mode"


class CaseMode(Enum):
    """String casing standardization modes."""

    UPPER = "UPPER"
    LOWER = "lower"
    TITLE = "Title Case"


@dataclass
class DatasetTable:
    """In-memory normalized tabular dataset representation."""

    source_path: str
    sheet_name: str = "Sheet1"
    available_sheets: list[str] = field(default_factory=lambda: ["Sheet1"])
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)

    @property
    def row_count(self) -> int:
        return len(self.rows)

    @property
    def col_count(self) -> int:
        return len(self.headers)

    def clone(self) -> "DatasetTable":
        """Return a deep copy of the table suitable for undo/redo snapshots."""
        return DatasetTable(
            source_path=self.source_path,
            sheet_name=self.sheet_name,
            available_sheets=list(self.available_sheets),
            headers=list(self.headers),
            rows=[list(row) for row in self.rows],
        )


@dataclass
class ColumnProfile:
    """Automated per-column quality and statistical profile."""

    col_index: int
    name: str
    total_rows: int
    non_null_count: int
    null_count: int
    null_pct: float
    distinct_count: int
    inferred_type: str
    whitespace_dirty_count: int = 0
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    mean_val: Optional[float] = None
    median_val: Optional[float] = None
    q1_val: Optional[float] = None
    q3_val: Optional[float] = None
    std_val: Optional[float] = None
    anomaly_count: int = 0

    @property
    def completeness_pct(self) -> float:
        if self.total_rows <= 0:
            return 100.0
        return round((self.non_null_count / self.total_rows) * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "col_index": self.col_index,
            "name": self.name,
            "total_rows": self.total_rows,
            "non_null_count": self.non_null_count,
            "null_count": self.null_count,
            "null_pct": round(self.null_pct, 2),
            "completeness_pct": self.completeness_pct,
            "distinct_count": self.distinct_count,
            "inferred_type": self.inferred_type,
            "whitespace_dirty_count": self.whitespace_dirty_count,
            "min_val": self.min_val,
            "max_val": self.max_val,
            "mean_val": self.mean_val,
            "median_val": self.median_val,
            "q1_val": self.q1_val,
            "q3_val": self.q3_val,
            "std_val": self.std_val,
            "anomaly_count": self.anomaly_count,
        }


@dataclass
class AnomalyPoint:
    """Flagged statistical outlier cell."""

    row_index: int
    col_name: str
    raw_value: str
    numeric_value: float
    method: AnomalyMethod
    score_summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_index": self.row_index,
            "col_name": self.col_name,
            "raw_value": self.raw_value,
            "numeric_value": self.numeric_value,
            "method": self.method.value,
            "score_summary": self.score_summary,
        }


@dataclass
class ValidationRule:
    """No-code column validation rule definition."""

    rule_id: str
    column: str
    rule_type: RuleType
    param_a: str = ""
    param_b: str = ""
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "column": self.column,
            "rule_type": self.rule_type.name,
            "rule_type_label": self.rule_type.value,
            "param_a": self.param_a,
            "param_b": self.param_b,
            "enabled": self.enabled,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ValidationRule":
        raw_type = data.get("rule_type") or data.get("rule_type_label") or ""
        return cls(
            rule_id=str(data["rule_id"]),
            column=str(data["column"]),
            rule_type=RuleType.from_value(str(raw_type)),
            param_a=str(data.get("param_a", "")),
            param_b=str(data.get("param_b", "")),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass
class CellIssue:
    """Individual cell-level validation failure."""

    row_index: int
    col_name: str
    rule_id: str
    rule_type: RuleType
    raw_value: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_index": self.row_index,
            "col_name": self.col_name,
            "rule_id": self.rule_id,
            "rule_type": self.rule_type.value,
            "raw_value": self.raw_value,
            "message": self.message,
        }


@dataclass
class ValidationReport:
    """Aggregated validation results across an entire DatasetTable."""

    total_rows: int
    clean_row_indices: list[int] = field(default_factory=list)
    invalid_row_indices: list[int] = field(default_factory=list)
    row_errors: dict[int, list[CellIssue]] = field(default_factory=dict)
    cell_issues: dict[tuple[int, str], list[CellIssue]] = field(default_factory=dict)

    @property
    def clean_count(self) -> int:
        return len(self.clean_row_indices)

    @property
    def invalid_count(self) -> int:
        return len(self.invalid_row_indices)

    @property
    def total_cell_errors(self) -> int:
        return sum(len(issues) for issues in self.row_errors.values())

    @property
    def quality_score_pct(self) -> float:
        if self.total_rows <= 0:
            return 100.0
        return round((self.clean_count / self.total_rows) * 100.0, 2)


@dataclass
class CleaningAction:
    """Itemized record of a reversible cleaning transform."""

    action_id: int
    timestamp: str
    operation: str
    target_column: str
    details: str
    rows_affected: int
    cells_modified: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "timestamp": self.timestamp,
            "operation": self.operation,
            "target_column": self.target_column,
            "details": self.details,
            "rows_affected": self.rows_affected,
            "cells_modified": self.cells_modified,
        }


@dataclass
class AuditSummary:
    """Complete dataset quality snapshot for JSON audit reporting."""

    source_path: str
    sheet_name: str
    total_rows: int
    total_columns: int
    quality_score_pct: float
    clean_rows: int
    invalid_rows: int
    total_cell_errors: int
    total_anomalies: int
    duplicate_rows: int
    column_profiles: list[ColumnProfile] = field(default_factory=list)
    anomalies: list[AnomalyPoint] = field(default_factory=list)
    cleaning_history: list[CleaningAction] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": self.source_path,
            "sheet_name": self.sheet_name,
            "total_rows": self.total_rows,
            "total_columns": self.total_columns,
            "quality_score_pct": round(self.quality_score_pct, 2),
            "clean_rows": self.clean_rows,
            "invalid_rows": self.invalid_rows,
            "total_cell_errors": self.total_cell_errors,
            "total_anomalies": self.total_anomalies,
            "duplicate_rows": self.duplicate_rows,
            "column_profiles": [p.to_dict() for p in self.column_profiles],
            "anomalies": [a.to_dict() for a in self.anomalies],
            "cleaning_history": [c.to_dict() for c in self.cleaning_history],
        }
