"""Reversible batch data cleaning pipeline with bounded Undo/Redo stack."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import re
import statistics
from typing import Optional

from src.core.profiler_engine import try_parse_float
from src.models.dataset_models import (
    CaseMode,
    CleaningAction,
    DatasetTable,
    ImputeStrategy,
)

_MULTI_SPACE_RE = re.compile(r"\s+")
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%Y-%m-%d %H:%M:%S",
)
_CURRENCY_SYMBOLS = ("$", "₹", "€", "£")


def normalize_date_to_iso(raw: str) -> Optional[str]:
    """Parse common real-world date strings into strict ISO YYYY-MM-DD."""
    text = raw.strip()
    if not text:
        return None
    for fmt in _DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.date().isoformat()
        except ValueError:
            continue
    return None


def clean_numeric_string(raw: str) -> Optional[str]:
    """Convert currency/comma/accounting-negative strings into clean decimal strings.

    Examples:
        "$1,250.50" -> "1250.50"
        "₹ 4,500"   -> "4500"
        "(250.00)"  -> "-250.00"
    """
    text = raw.strip()
    if not text:
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    for sym in _CURRENCY_SYMBOLS:
        text = text.replace(sym, "")

    text = text.replace(",", "").replace(" ", "").strip()
    if not text:
        return None

    parsed = try_parse_float(text)
    if parsed is None:
        return None

    if text.startswith("+"):
        text = text[1:]

    if negative:
        if text.startswith("-"):
            return text
        return f"-{text}"

    # Preserve decimal precision if present, otherwise clean integer form
    if "." in text:
        return text
    if float(parsed).is_integer():
        return str(int(parsed))
    return f"{parsed:g}"


class ReversibleCleaningEngine:
    """Executes non-destructive batch transforms with bounded Undo/Redo snapshots."""

    def __init__(self, max_undo_depth: int = 25) -> None:
        self._max_undo_depth = max(1, max_undo_depth)
        self._undo_stack: list[tuple[DatasetTable, list[CleaningAction]]] = []
        self._redo_stack: list[tuple[DatasetTable, list[CleaningAction]]] = []
        self._history: list[CleaningAction] = []
        self._next_action_id = 1

    @property
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    @property
    def history(self) -> list[CleaningAction]:
        return list(self._history)

    def reset(self) -> None:
        """Clear undo/redo stacks and history (e.g. when loading a new dataset)."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._history.clear()
        self._next_action_id = 1

    def _push_undo(self, table: DatasetTable) -> None:
        self._undo_stack.append((table.clone(), list(self._history)))
        if len(self._undo_stack) > self._max_undo_depth:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _make_action(
        self,
        operation: str,
        target_column: str,
        details: str,
        rows_affected: int,
        cells_modified: int,
    ) -> CleaningAction:
        action = CleaningAction(
            action_id=self._next_action_id,
            timestamp=datetime.now().strftime("%H:%M:%S"),
            operation=operation,
            target_column=target_column,
            details=details,
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        self._next_action_id += 1
        self._history.append(action)
        return action

    def _resolve_col_index(self, table: DatasetTable, column: str) -> int:
        if column not in table.headers:
            raise ValueError(f"Column not found in dataset: {column!r}")
        return table.headers.index(column)

    def trim_whitespace(
        self, table: DatasetTable, column: Optional[str] = None
    ) -> tuple[DatasetTable, CleaningAction]:
        """Trim leading/trailing whitespace and collapse repeated internal spaces."""
        self._push_undo(table)
        updated = table.clone()

        if column and column != "(All Columns)":
            col_indices = [self._resolve_col_index(updated, column)]
            target_label = column
        else:
            col_indices = list(range(updated.col_count))
            target_label = "(All Columns)"

        rows_affected = 0
        cells_modified = 0
        for row in updated.rows:
            row_changed = False
            for c_idx in col_indices:
                original = row[c_idx]
                cleaned = _MULTI_SPACE_RE.sub(" ", original.strip())
                if cleaned != original:
                    row[c_idx] = cleaned
                    cells_modified += 1
                    row_changed = True
            if row_changed:
                rows_affected += 1

        action = self._make_action(
            operation="Trim Whitespace",
            target_column=target_label,
            details=f"Trimmed edges & collapsed internal spaces across {target_label}",
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        return updated, action

    def standardize_case(
        self, table: DatasetTable, column: str, mode: CaseMode
    ) -> tuple[DatasetTable, CleaningAction]:
        """Standardize text casing in a target column."""
        col_idx = self._resolve_col_index(table, column)
        self._push_undo(table)
        updated = table.clone()

        rows_affected = 0
        cells_modified = 0
        for row in updated.rows:
            original = row[col_idx]
            if not original.strip():
                continue
            if mode == CaseMode.UPPER:
                new_val = original.upper()
            elif mode == CaseMode.LOWER:
                new_val = original.lower()
            else:
                new_val = original.title()
            if new_val != original:
                row[col_idx] = new_val
                rows_affected += 1
                cells_modified += 1

        action = self._make_action(
            operation="Standardize Case",
            target_column=column,
            details=f"Converted to {mode.value}",
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        return updated, action

    def normalize_dates(
        self, table: DatasetTable, column: str
    ) -> tuple[DatasetTable, CleaningAction]:
        """Normalize mixed date formats in `column` to ISO YYYY-MM-DD."""
        col_idx = self._resolve_col_index(table, column)
        self._push_undo(table)
        updated = table.clone()

        rows_affected = 0
        cells_modified = 0
        for row in updated.rows:
            original = row[col_idx]
            if not original.strip():
                continue
            iso = normalize_date_to_iso(original)
            if iso is not None and iso != original:
                row[col_idx] = iso
                rows_affected += 1
                cells_modified += 1

        action = self._make_action(
            operation="Normalize Dates",
            target_column=column,
            details="Converted recognized dates to ISO YYYY-MM-DD",
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        return updated, action

    def clean_currency_numbers(
        self, table: DatasetTable, column: str
    ) -> tuple[DatasetTable, CleaningAction]:
        """Strip currency symbols, commas, and accounting parentheses to clean numeric strings."""
        col_idx = self._resolve_col_index(table, column)
        self._push_undo(table)
        updated = table.clone()

        rows_affected = 0
        cells_modified = 0
        for row in updated.rows:
            original = row[col_idx]
            if not original.strip():
                continue
            cleaned = clean_numeric_string(original)
            if cleaned is not None and cleaned != original:
                row[col_idx] = cleaned
                rows_affected += 1
                cells_modified += 1

        action = self._make_action(
            operation="Clean Currency/Numbers",
            target_column=column,
            details="Stripped currency symbols, commas, and accounting parentheses",
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        return updated, action

    def deduplicate_rows(
        self, table: DatasetTable, key_column: Optional[str] = None
    ) -> tuple[DatasetTable, CleaningAction]:
        """Remove duplicate rows (by full row or by a specific key column), keeping first occurrence."""
        self._push_undo(table)
        updated = table.clone()

        use_key = bool(key_column and key_column != "(All Columns)")
        key_idx = self._resolve_col_index(updated, key_column) if use_key and key_column else None
        target_label = key_column if (use_key and key_column) else "(All Columns)"

        seen: set[object] = set()
        kept_rows: list[list[str]] = []
        removed = 0

        for row in updated.rows:
            if key_idx is not None:
                key_val = row[key_idx].strip()
                # Preserve empty keys without collapsing them as duplicates
                if key_val == "":
                    kept_rows.append(row)
                    continue
                marker: object = key_val
            else:
                marker = tuple(row)

            if marker in seen:
                removed += 1
            else:
                seen.add(marker)
                kept_rows.append(row)

        updated.rows = kept_rows
        action = self._make_action(
            operation="Deduplicate Rows",
            target_column=target_label,
            details=f"Removed {removed} duplicate row(s) using {target_label}",
            rows_affected=removed,
            cells_modified=removed * updated.col_count,
        )
        return updated, action

    def impute_missing(
        self,
        table: DatasetTable,
        column: str,
        strategy: ImputeStrategy,
        constant_val: str = "",
    ) -> tuple[DatasetTable, CleaningAction]:
        """Impute empty/whitespace cells in `column` using Constant, Mean, Median, or Mode."""
        col_idx = self._resolve_col_index(table, column)
        self._push_undo(table)
        updated = table.clone()

        non_empty = [row[col_idx].strip() for row in updated.rows if row[col_idx].strip() != ""]
        fill_value: Optional[str] = constant_val

        if strategy == ImputeStrategy.CONSTANT:
            fill_value = constant_val
        elif strategy in (ImputeStrategy.MEAN, ImputeStrategy.MEDIAN):
            nums = [v for v in (try_parse_float(s) for s in non_empty) if v is not None]
            if not nums:
                fill_value = None
            elif strategy == ImputeStrategy.MEAN:
                fill_value = f"{statistics.mean(nums):.2f}"
            else:
                fill_value = f"{statistics.median(nums):.2f}"
        elif strategy == ImputeStrategy.MODE:
            if non_empty:
                fill_value = Counter(non_empty).most_common(1)[0][0]
            else:
                fill_value = None

        rows_affected = 0
        cells_modified = 0
        if fill_value is not None:
            for row in updated.rows:
                if row[col_idx].strip() == "" and row[col_idx] != fill_value:
                    row[col_idx] = fill_value
                    rows_affected += 1
                    cells_modified += 1

        detail_str = (
            f"Strategy={strategy.value}, fill='{fill_value}'"
            if fill_value is not None
            else f"Strategy={strategy.value}, no eligible values (no-op)"
        )
        action = self._make_action(
            operation="Impute Missing",
            target_column=column,
            details=detail_str,
            rows_affected=rows_affected,
            cells_modified=cells_modified,
        )
        return updated, action

    def drop_invalid_rows(
        self, table: DatasetTable, invalid_row_indices: list[int]
    ) -> tuple[DatasetTable, CleaningAction]:
        """Drop all rows whose 0-based indices appear in `invalid_row_indices`."""
        self._push_undo(table)
        updated = table.clone()
        drop_set = set(invalid_row_indices)

        kept_rows = [row for idx, row in enumerate(updated.rows) if idx not in drop_set]
        removed = len(updated.rows) - len(kept_rows)
        updated.rows = kept_rows

        action = self._make_action(
            operation="Drop Invalid Rows",
            target_column="(All Columns)",
            details=f"Dropped {removed} row(s) failing active validation rules",
            rows_affected=removed,
            cells_modified=removed * updated.col_count,
        )
        return updated, action

    def undo(self, current_table: DatasetTable) -> Optional[DatasetTable]:
        """Restore the previous dataset snapshot and cleaning history."""
        if not self._undo_stack:
            return None
        self._redo_stack.append((current_table.clone(), list(self._history)))
        prev_table, prev_history = self._undo_stack.pop()
        self._history = prev_history
        return prev_table.clone()

    def redo(self, current_table: DatasetTable) -> Optional[DatasetTable]:
        """Re-apply the most recently undone dataset snapshot and cleaning history."""
        if not self._redo_stack:
            return None
        self._undo_stack.append((current_table.clone(), list(self._history)))
        next_table, next_history = self._redo_stack.pop()
        self._history = next_history
        return next_table.clone()
