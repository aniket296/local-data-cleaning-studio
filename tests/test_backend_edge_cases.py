"""Deep-coverage backend edge-case tests for I/O, profiling, validation, and cleaning."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import openpyxl
import pytest

from src.core.cleaning_engine import (
    ReversibleCleaningEngine,
    clean_numeric_string,
    normalize_date_to_iso,
)
from src.core.dataset_io import load_dataset
from src.core.profiler_engine import DatasetProfiler, try_parse_float
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import (
    AnomalyMethod,
    DatasetTable,
    ImputeStrategy,
    RuleType,
    ValidationRule,
)


# ---------------------------------------------------------------------------
# 1.1 CSV / XLSX I/O & Profiler Edge Cases
# ---------------------------------------------------------------------------
def test_empty_and_header_only_csv(tmp_path: Path) -> None:
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    t_empty = load_dataset(str(empty_csv))
    assert t_empty.row_count == 0
    assert t_empty.col_count == 0

    header_only = tmp_path / "headers_only.csv"
    header_only.write_text("id,name,amount\n", encoding="utf-8")
    t_hdr = load_dataset(str(header_only))
    assert t_hdr.headers == ["id", "name", "amount"]
    assert t_hdr.row_count == 0


@pytest.mark.parametrize("delim", [";", "\t", "|"])
def test_delimiter_sniffing_variants(tmp_path: Path, delim: str) -> None:
    p = tmp_path / f"sample_{ord(delim)}.csv"
    lines = [
        delim.join(["id", "name", "city"]),
        delim.join(["1", "Alice", "Boston"]),
        delim.join(["2", "Bob", "Berlin"]),
    ]
    p.write_text("\n".join(lines), encoding="utf-8")
    t = load_dataset(str(p))
    assert t.headers == ["id", "name", "city"]
    assert t.row_count == 2
    assert t.rows[1] == ["2", "Bob", "Berlin"]


def test_cp1252_encoding_and_ragged_rows_and_duplicate_headers(tmp_path: Path) -> None:
    p = tmp_path / "cp1252_ragged.csv"
    raw_lines = [
        "id;;id",
        "1;José García;€450,00;EXTRA_CELL",
        "2;Ana",
    ]
    p.write_bytes("\n".join(raw_lines).encode("cp1252"))

    t = load_dataset(str(p))
    assert t.headers == ["id", "Column_2", "id_2"]
    assert t.row_count == 2
    assert t.rows[0] == ["1", "José García", "€450,00"]
    assert t.rows[1] == ["2", "Ana", ""]


def test_multi_sheet_xlsx_types_and_handle_release(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "typed_sheets.xlsx"
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Primary"
    ws1.append(["id", "dt", "val", "empty"])
    ws1.append([1, date(2026, 12, 28), 123.45, None])

    ws2 = wb.create_sheet("Secondary")
    ws2.append(["k", "v"])
    ws2.append(["A", "Alpha"])
    wb.save(str(xlsx_path))
    wb.close()

    t1 = load_dataset(str(xlsx_path), sheet_name="Primary")
    assert t1.sheet_name == "Primary"
    assert t1.available_sheets == ["Primary", "Secondary"]
    assert t1.rows[0] == ["1", "2026-12-28", "123.45", ""]

    t2 = load_dataset(str(xlsx_path), sheet_name="Secondary")
    assert t2.sheet_name == "Secondary"
    assert t2.rows == [["A", "Alpha"]]

    # Verify Windows file handle is released immediately after load_dataset()
    xlsx_path.unlink()
    assert not xlsx_path.exists()


def test_profiler_all_null_and_constant_columns(profiler: DatasetProfiler) -> None:
    table = DatasetTable(
        source_path="edge.csv",
        headers=["all_null", "constant_num"],
        rows=[
            ["", "42"],
            ["   ", "42"],
            ["", "42"],
            ["", "42"],
            ["", "42"],
        ],
    )
    profiles, anomalies, dups = profiler.profile_table(table, anomaly_method=AnomalyMethod.IQR)
    assert dups == 3
    assert len(anomalies) == 0
    assert profiles[0].inferred_type == "Empty"
    assert profiles[0].null_pct == 100.0
    assert profiles[0].anomaly_count == 0
    assert profiles[1].std_val == 0.0
    assert profiles[1].anomaly_count == 0

    _, anomalies_z, _ = profiler.profile_table(table, anomaly_method=AnomalyMethod.ZSCORE)
    assert len(anomalies_z) == 0


def test_try_parse_float_boundaries() -> None:
    assert try_parse_float("$1,250.50") == 1250.50
    assert try_parse_float("(300.00)") == -300.0
    assert try_parse_float("₹ 4,500") == 4500.0
    assert try_parse_float("True") is None
    assert try_parse_float("2026-12-28") is None
    assert try_parse_float("ID-100") is None


def test_profiler_iqr_and_zscore_exact_coordinates(profiler: DatasetProfiler) -> None:
    rows = [[str(i), str(100 + (i % 5))] for i in range(18)]
    rows.append(["18", "10000"])  # row_index 18
    rows.append(["19", "-5000"])  # row_index 19
    table = DatasetTable(source_path="anom.csv", headers=["id", "metric"], rows=rows)

    _, anoms_iqr, _ = profiler.profile_table(table, anomaly_method=AnomalyMethod.IQR)
    coords_iqr = {(a.row_index, a.col_name) for a in anoms_iqr}
    assert coords_iqr == {(18, "metric"), (19, "metric")}

    _, anoms_z, _ = profiler.profile_table(
        table, anomaly_method=AnomalyMethod.ZSCORE, zscore_threshold=2.0
    )
    coords_z = {(a.row_index, a.col_name) for a in anoms_z}
    assert coords_z == {(18, "metric"), (19, "metric")}


# ---------------------------------------------------------------------------
# 1.2 No-Code Validation Engine & Schema Profile Edge Cases
# ---------------------------------------------------------------------------
def test_validation_open_ended_numeric_and_dates_and_broken_regex(
    validator: ValidationEngine, tmp_path: Path
) -> None:
    table = DatasetTable(
        source_path="val.csv",
        headers=["key", "score", "dt", "tag", "code"],
        rows=[
            ["K1", "50", "2026-12-28", "  Gold  ", "AB12"],
            ["K1", "-10", "2026-02-30", "Silver", "A"],
            ["K2", "150", "2026-13-01", "InvalidTag", "ABCDEFG"],
            ["K3", "not_a_num", "12/28/2026", "Gold", "XY99"],
            ["K4", "", "", "", ""],
        ],
    )
    rules = [
        ValidationRule("r_min_only", "score", RuleType.NUMERIC_RANGE, param_a="0", param_b=""),
        ValidationRule("r_max_only", "score", RuleType.NUMERIC_RANGE, param_a="", param_b="100"),
        ValidationRule("r_date", "dt", RuleType.DATE_ISO),
        ValidationRule("r_uniq", "key", RuleType.UNIQUE),
        ValidationRule("r_allow", "tag", RuleType.ALLOWED_VALUES, param_a="Gold, Silver"),
        ValidationRule("r_len", "code", RuleType.LENGTH_RANGE, param_a="2", param_b="5"),
        ValidationRule("r_bad_rx", "code", RuleType.REGEX, param_a="[unclosed"),
        ValidationRule("r_disabled", "key", RuleType.REGEX, param_a="^NEVER_MATCH$", enabled=False),
    ]

    report = validator.validate(table, rules)
    # Row 4 has all empty optional fields -> clean
    assert 4 in report.clean_row_indices
    # Row 1: duplicate key, score < 0, impossible date 2026-02-30, code len < 2
    assert (1, "key") in report.cell_issues
    assert (1, "score") in report.cell_issues
    assert (1, "dt") in report.cell_issues
    assert (1, "code") in report.cell_issues
    # Row 2: score > 100, impossible month 13, disallowed tag, code len > 5
    assert (2, "score") in report.cell_issues
    assert (2, "dt") in report.cell_issues
    assert (2, "tag") in report.cell_issues
    assert (2, "code") in report.cell_issues
    # Row 3: non-numeric score, non-ISO date
    assert (3, "score") in report.cell_issues
    assert (3, "dt") in report.cell_issues
    # Broken regex reported cleanly without crashing
    assert any("Invalid regex" in i.message for i in report.cell_issues.get((0, "code"), []))
    # Disabled rule produced zero errors
    all_rule_ids = {i.rule_id for issues in report.row_errors.values() for i in issues}
    assert "r_disabled" not in all_rule_ids

    # Schema save/load round-trip fidelity
    schema_path = tmp_path / "profile.json"
    validator.save_schema(rules, str(schema_path))
    reloaded = validator.load_schema(str(schema_path))
    assert reloaded == rules


# ---------------------------------------------------------------------------
# 1.3 Reversible Batch Cleaning Pipeline & Bounded Undo/Redo Edge Cases
# ---------------------------------------------------------------------------
def test_cleaning_transform_edge_cases(cleaner: ReversibleCleaningEngine) -> None:
    assert normalize_date_to_iso("11/15/2026") == "2026-11-15"
    assert normalize_date_to_iso("2026/11/18") == "2026-11-18"
    assert normalize_date_to_iso("15-11-2026") == "2026-11-15"
    assert normalize_date_to_iso("Nov 20, 2026") == "2026-11-20"
    assert normalize_date_to_iso("TBD") is None

    assert clean_numeric_string("$1,450.00") == "1450.00"
    assert clean_numeric_string("(120.50)") == "-120.50"
    assert clean_numeric_string("€ 99.95") == "99.95"
    assert clean_numeric_string("N/A") is None

    table = DatasetTable(
        source_path="clean.csv",
        headers=["id", "dt", "amt", "notes"],
        rows=[
            ["1", "11/15/2026", "$1,450.00", "alpha"],
            ["2", "TBD", "(120.50)", ""],
            ["1", "15-11-2026", "€ 99.95", "alpha"],
            ["3", "Nov 20, 2026", "N/A", "beta"],
        ],
    )

    t1, _ = cleaner.normalize_dates(table, "dt")
    assert t1.rows[0][1] == "2026-11-15"
    assert t1.rows[1][1] == "TBD"  # Unparseable preserved
    assert t1.rows[2][1] == "2026-11-15"

    t2, _ = cleaner.clean_currency_numbers(t1, "amt")
    assert t2.rows[0][2] == "1450.00"
    assert t2.rows[1][2] == "-120.50"
    assert t2.rows[2][2] == "99.95"
    assert t2.rows[3][2] == "N/A"  # Non-numeric preserved

    # Impute MEAN on an all-text column must be a clean no-op without StatisticsError
    t3, act_noop = cleaner.impute_missing(t2, "notes", ImputeStrategy.MEAN)
    assert t3.rows[1][3] == ""
    assert act_noop.rows_affected == 0
    assert act_noop.cells_modified == 0

    # Impute MODE on notes fills missing cell with "alpha"
    t4, act_mode = cleaner.impute_missing(t3, "notes", ImputeStrategy.MODE)
    assert t4.rows[1][3] == "alpha"
    assert act_mode.rows_affected == 1

    # Single key_column deduplication preserves first-seen order
    t5, act_dedupe = cleaner.deduplicate_rows(t4, key_column="id")
    assert [r[0] for r in t5.rows] == ["1", "2", "3"]
    assert act_dedupe.rows_affected == 1

    # Drop invalid rows
    t6, act_drop = cleaner.drop_invalid_rows(t5, [1])
    assert [r[0] for r in t6.rows] == ["1", "3"]
    assert t6.row_count == 2
    assert act_drop.rows_affected == 1


def test_bounded_undo_depth_and_redo_branch_clear() -> None:
    engine = ReversibleCleaningEngine(max_undo_depth=3)
    table = DatasetTable(source_path="u.csv", headers=["v"], rows=[["  a  "]])

    t = table
    for idx in range(5):
        t, _ = engine.impute_missing(t, "v", ImputeStrategy.CONSTANT, f"x{idx}")

    # Only 3 undo steps should be retained
    undo_count = 0
    while engine.can_undo:
        prev = engine.undo(t)
        assert prev is not None
        t = prev
        undo_count += 1
    assert undo_count == 3

    # Redo twice, then apply new transform -> redo stack must clear
    t = engine.redo(t)  # type: ignore[assignment]
    assert t is not None and engine.can_redo
    t, _ = engine.trim_whitespace(t)
    assert not engine.can_redo
