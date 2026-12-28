"""Unit tests for validation_engine.py and cleaning_engine.py."""

from __future__ import annotations

from pathlib import Path

from src.core.cleaning_engine import (
    ReversibleCleaningEngine,
    clean_numeric_string,
    normalize_date_to_iso,
)
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import (
    CaseMode,
    DatasetTable,
    ImputeStrategy,
    RuleType,
    ValidationRule,
)


def test_all_eight_validation_rule_types(
    sample_table: DatasetTable, validator: ValidationEngine
) -> None:
    rules = [
        ValidationRule("r_req", "id", RuleType.REQUIRED),
        ValidationRule("r_uniq", "id", RuleType.UNIQUE),
        ValidationRule("r_email", "email", RuleType.EMAIL),
        ValidationRule("r_date", "order_date", RuleType.DATE_ISO),
        ValidationRule("r_num", "amount", RuleType.NUMERIC_RANGE, param_a="0", param_b="2000"),
        ValidationRule("r_allow", "region", RuleType.ALLOWED_VALUES, param_a="North America, Europe, Asia Pacific"),
        ValidationRule("r_regex", "code", RuleType.REGEX, param_a=r"^[A-Z]{2}-\d{2}$"),
        ValidationRule("r_len", "code", RuleType.LENGTH_RANGE, param_a="4", param_b="6"),
    ]

    report = validator.validate(sample_table, rules)
    assert report.total_rows == 5
    # Every row in sample_table violates at least one rule
    assert report.invalid_count == 5
    assert report.clean_count == 0
    assert report.quality_score_pct == 0.0

    # Verify specific cell-level errors
    assert any(i.rule_type == RuleType.REQUIRED for i in report.cell_issues[(3, "id")])
    assert any(i.rule_type == RuleType.UNIQUE for i in report.cell_issues[(2, "id")])
    assert any(i.rule_type == RuleType.EMAIL for i in report.cell_issues[(1, "email")])
    assert any(i.rule_type == RuleType.DATE_ISO for i in report.cell_issues[(0, "order_date")])
    assert any(i.rule_type == RuleType.NUMERIC_RANGE for i in report.cell_issues[(1, "amount")])
    assert any(i.rule_type == RuleType.ALLOWED_VALUES for i in report.cell_issues[(4, "region")])
    assert any(i.rule_type == RuleType.REGEX for i in report.cell_issues[(3, "code")])
    assert any(i.rule_type == RuleType.LENGTH_RANGE for i in report.cell_issues[(3, "code")])


def test_schema_save_and_load_roundtrip(tmp_path: Path, validator: ValidationEngine) -> None:
    rules = [
        ValidationRule("r1", "id", RuleType.REQUIRED),
        ValidationRule("r2", "amount", RuleType.NUMERIC_RANGE, "10", "5000", enabled=False),
    ]
    schema_file = tmp_path / "schema.json"
    validator.save_schema(rules, str(schema_file))
    loaded = validator.load_schema(str(schema_file))
    assert loaded == rules


def test_date_and_currency_helpers() -> None:
    assert normalize_date_to_iso("11/15/2026") == "2026-11-15"
    assert normalize_date_to_iso("Nov 20, 2026") == "2026-11-20"
    assert normalize_date_to_iso("2026/11/18") == "2026-11-18"
    assert normalize_date_to_iso("not-a-date") is None

    assert clean_numeric_string("$1,250.50") == "1250.50"
    assert clean_numeric_string("₹ 4,500") == "4500"
    assert clean_numeric_string("(250.00)") == "-250.00"
    assert clean_numeric_string("abc") is None


def test_all_seven_cleaning_transforms_and_undo_redo(
    sample_table: DatasetTable, cleaner: ReversibleCleaningEngine
) -> None:
    assert not cleaner.can_undo
    assert not cleaner.can_redo

    # 1. Trim whitespace
    t1, act1 = cleaner.trim_whitespace(sample_table)
    assert t1.rows[0][1] == "alice smith"
    assert act1.cells_modified >= 2
    assert cleaner.can_undo

    # 2. Standardize case
    t2, act2 = cleaner.standardize_case(t1, "region", CaseMode.TITLE)
    assert t2.rows[0][5] == "North America"
    assert t2.rows[1][5] == "Europe"
    assert act2.rows_affected >= 2

    # 3. Normalize dates
    t3, act3 = cleaner.normalize_dates(t2, "order_date")
    assert t3.rows[0][3] == "2026-11-15"
    assert t3.rows[3][3] == "2026-11-20"
    assert act3.rows_affected == 3

    # 4. Clean currency numbers
    t4, act4 = cleaner.clean_currency_numbers(t3, "amount")
    assert t4.rows[0][4] == "1250.50"
    assert t4.rows[1][4] == "-250.00"
    assert act4.rows_affected == 3

    # 5. Deduplicate rows
    t5, act5 = cleaner.deduplicate_rows(t4)
    assert t5.row_count == 4
    assert act5.rows_affected == 1

    # 6. Impute missing (Median on amount, Constant on id)
    t6, act6 = cleaner.impute_missing(t5, "amount", ImputeStrategy.MEDIAN)
    assert t6.rows[2][4] == "500.00"
    assert act6.rows_affected == 1

    t7, _ = cleaner.impute_missing(t6, "id", ImputeStrategy.CONSTANT, constant_val="103")
    assert t7.rows[2][0] == "103"

    # 7. Drop invalid rows
    t8, act8 = cleaner.drop_invalid_rows(t7, [1, 3])
    assert t8.row_count == 2
    assert act8.rows_affected == 2

    # Multi-step Undo & Redo
    u1 = cleaner.undo(t8)
    assert u1 is not None and u1.row_count == 4
    assert cleaner.can_redo

    u2 = cleaner.undo(u1)
    assert u2 is not None and u2.rows[2][0] == ""

    r1 = cleaner.redo(u2)
    assert r1 is not None and r1.rows[2][0] == "103"

    r2 = cleaner.redo(r1)
    assert r2 is not None and r2.row_count == 2
    assert not cleaner.can_redo
