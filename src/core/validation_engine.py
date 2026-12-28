"""No-code visual validation engine and JSON schema profile manager."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
from typing import Optional

from src.core.profiler_engine import try_parse_float
from src.models.dataset_models import (
    CellIssue,
    DatasetTable,
    RuleType,
    ValidationReport,
    ValidationRule,
)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_optional_float(raw: str) -> Optional[float]:
    text = raw.strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_optional_int(raw: str) -> Optional[int]:
    text = raw.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


class ValidationEngine:
    """Evaluates plain-English ValidationRules against a DatasetTable."""

    def validate(self, table: DatasetTable, rules: list[ValidationRule]) -> ValidationReport:
        """Run all enabled rules and return a cell-indexed ValidationReport."""
        row_errors: dict[int, list[CellIssue]] = {}
        cell_issues: dict[tuple[int, str], list[CellIssue]] = {}
        header_index = {h: idx for idx, h in enumerate(table.headers)}

        def _record(issue: CellIssue) -> None:
            row_errors.setdefault(issue.row_index, []).append(issue)
            cell_issues.setdefault((issue.row_index, issue.col_name), []).append(issue)

        for rule in rules:
            if not rule.enabled:
                continue
            col_idx = header_index.get(rule.column)
            if col_idx is None:
                continue

            if rule.rule_type == RuleType.REQUIRED:
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    if raw.strip() == "":
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Required value is missing.",
                            )
                        )

            elif rule.rule_type == RuleType.NUMERIC_RANGE:
                min_bound = _parse_optional_float(rule.param_a)
                max_bound = _parse_optional_float(rule.param_b)
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    num = try_parse_float(stripped)
                    if num is None:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] '{raw}' is not a valid number.",
                            )
                        )
                        continue
                    if min_bound is not None and num < min_bound:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Value {num:g} is below minimum {min_bound:g}.",
                            )
                        )
                    elif max_bound is not None and num > max_bound:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Value {num:g} exceeds maximum {max_bound:g}.",
                            )
                        )

            elif rule.rule_type == RuleType.EMAIL:
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    if not _EMAIL_RE.match(stripped):
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] '{raw}' is not a valid email address.",
                            )
                        )

            elif rule.rule_type == RuleType.DATE_ISO:
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    valid = False
                    if _ISO_DATE_RE.match(stripped):
                        try:
                            date.fromisoformat(stripped)
                            valid = True
                        except ValueError:
                            valid = False
                    if not valid:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] '{raw}' is not a valid ISO date (YYYY-MM-DD).",
                            )
                        )

            elif rule.rule_type == RuleType.ALLOWED_VALUES:
                allowed = {tok.strip() for tok in rule.param_a.split(",") if tok.strip()}
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    if stripped not in allowed:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=(
                                    f"[{rule.column}] '{raw}' not in allowed values "
                                    f"({', '.join(sorted(allowed))})."
                                ),
                            )
                        )

            elif rule.rule_type == RuleType.UNIQUE:
                seen: set[str] = set()
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    if stripped in seen:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Duplicate value '{raw}' violates Unique Key.",
                            )
                        )
                    else:
                        seen.add(stripped)

            elif rule.rule_type == RuleType.REGEX:
                pattern_str = rule.param_a.strip()
                try:
                    compiled = re.compile(pattern_str)
                except re.error as exc:
                    if table.rows:
                        _record(
                            CellIssue(
                                row_index=0,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=pattern_str,
                                message=f"[{rule.column}] Invalid regex pattern '{pattern_str}': {exc}",
                            )
                        )
                    continue

                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    stripped = raw.strip()
                    if stripped == "":
                        continue
                    if not compiled.search(stripped):
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] '{raw}' does not match regex '{pattern_str}'.",
                            )
                        )

            elif rule.rule_type == RuleType.LENGTH_RANGE:
                min_len = _parse_optional_int(rule.param_a)
                max_len = _parse_optional_int(rule.param_b)
                for r_idx, row in enumerate(table.rows):
                    raw = row[col_idx] if col_idx < len(row) else ""
                    if raw == "":
                        continue
                    length = len(raw)
                    if min_len is not None and length < min_len:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Length {length} is below minimum {min_len}.",
                            )
                        )
                    elif max_len is not None and length > max_len:
                        _record(
                            CellIssue(
                                row_index=r_idx,
                                col_name=rule.column,
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                raw_value=raw,
                                message=f"[{rule.column}] Length {length} exceeds maximum {max_len}.",
                            )
                        )

        clean_indices: list[int] = []
        invalid_indices: list[int] = []
        for r_idx in range(table.row_count):
            if r_idx in row_errors:
                invalid_indices.append(r_idx)
            else:
                clean_indices.append(r_idx)

        return ValidationReport(
            total_rows=table.row_count,
            clean_row_indices=clean_indices,
            invalid_row_indices=invalid_indices,
            row_errors=row_errors,
            cell_issues=cell_issues,
        )

    def save_schema(self, rules: list[ValidationRule], json_path: str) -> None:
        """Serialize a list of ValidationRules to a reusable JSON Schema Profile."""
        path = Path(json_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": "1.0",
            "rule_count": len(rules),
            "rules": [r.to_dict() for r in rules],
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def load_schema(self, json_path: str) -> list[ValidationRule]:
        """Load ValidationRules from a saved JSON Schema Profile."""
        path = Path(json_path)
        data = json.loads(path.read_text(encoding="utf-8"))
        raw_rules = data.get("rules", data) if isinstance(data, dict) else data
        if not isinstance(raw_rules, list):
            raise ValueError("Invalid schema JSON: expected a list of rules.")
        return [ValidationRule.from_dict(item) for item in raw_rules]
