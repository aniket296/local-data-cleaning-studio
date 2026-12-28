"""Smart CSV/TSV and multi-sheet Excel (.xlsx) I/O engine."""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.models.dataset_models import DatasetTable

SUPPORTED_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
CANDIDATE_DELIMITERS = ",;\t|"


def _normalize_headers(raw_headers: list[str]) -> list[str]:
    """Deduplicate blank or repeated headers cleanly (Column_1, Col_2, ...)."""
    seen: dict[str, int] = {}
    normalized: list[str] = []
    for idx, raw in enumerate(raw_headers, start=1):
        base = str(raw).strip() if raw is not None else ""
        if not base:
            base = f"Column_{idx}"
        count = seen.get(base, 0)
        if count == 0:
            seen[base] = 1
            normalized.append(base)
        else:
            suffix = count + 1
            candidate = f"{base}_{suffix}"
            while candidate in seen:
                suffix += 1
                candidate = f"{base}_{suffix}"
            seen[base] = suffix
            seen[candidate] = 1
            normalized.append(candidate)
    return normalized


def _normalize_row(row: list[str], col_count: int) -> list[str]:
    """Pad short rows with empty strings or truncate overly wide rows."""
    if len(row) < col_count:
        return row + [""] * (col_count - len(row))
    if len(row) > col_count:
        return row[:col_count]
    return row


def _cell_to_str(value: Any) -> str:
    """Convert an openpyxl cell value cleanly to a string."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        if value.hour == 0 and value.minute == 0 and value.second == 0 and value.microsecond == 0:
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def _sniff_delimiter(sample: str, default: str = ",") -> str:
    """Detect CSV delimiter from the first 4 KB sample, defaulting safely to `,`."""
    if not sample.strip():
        return default
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS)
        if dialect.delimiter in CANDIDATE_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass

    # Fallback heuristic on first non-empty line
    first_line = next((line for line in sample.splitlines() if line.strip()), "")
    best_delim = default
    best_count = first_line.count(default)
    for delim in CANDIDATE_DELIMITERS:
        cnt = first_line.count(delim)
        if cnt > best_count:
            best_count = cnt
            best_delim = delim
    return best_delim


def _read_text_with_fallback(path: Path) -> str:
    """Read text file trying utf-8-sig, utf-8, cp1252, and latin-1 in order."""
    last_err: Optional[Exception] = None
    for enc in SUPPORTED_ENCODINGS:
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError as exc:
            last_err = exc
    raise UnicodeDecodeError(
        "utf-8",
        b"",
        0,
        1,
        f"Unable to decode {path.name} with supported encodings: {last_err}",
    )


def _load_csv_dataset(path: Path) -> DatasetTable:
    text = _read_text_with_fallback(path)
    default_delim = "\t" if path.suffix.lower() == ".tsv" else ","
    delimiter = _sniff_delimiter(text[:4096], default=default_delim)

    lines = text.splitlines()
    reader = csv.reader(lines, delimiter=delimiter)
    all_rows = [list(r) for r in reader]

    if not all_rows:
        return DatasetTable(
            source_path=str(path),
            sheet_name=path.stem,
            available_sheets=[path.stem],
            headers=[],
            rows=[],
        )

    headers = _normalize_headers(all_rows[0])
    col_count = len(headers)
    data_rows = [_normalize_row([str(c) for c in row], col_count) for row in all_rows[1:]]

    return DatasetTable(
        source_path=str(path),
        sheet_name=path.stem,
        available_sheets=[path.stem],
        headers=headers,
        rows=data_rows,
    )


def _load_xlsx_dataset(path: Path, sheet_name: Optional[str] = None) -> DatasetTable:
    wb = openpyxl.load_workbook(filename=str(path), read_only=True, data_only=True)
    try:
        sheetnames = list(wb.sheetnames)
        if not sheetnames:
            return DatasetTable(
                source_path=str(path),
                sheet_name="Sheet1",
                available_sheets=["Sheet1"],
                headers=[],
                rows=[],
            )

        selected_sheet = sheet_name if (sheet_name and sheet_name in sheetnames) else sheetnames[0]
        ws = wb[selected_sheet]

        raw_rows: list[list[str]] = []
        for row_tuple in ws.iter_rows(values_only=True):
            str_row = [_cell_to_str(cell) for cell in row_tuple]
            raw_rows.append(str_row)

        # Trim trailing completely empty rows
        while raw_rows and all(cell == "" for cell in raw_rows[-1]):
            raw_rows.pop()

        if not raw_rows:
            return DatasetTable(
                source_path=str(path),
                sheet_name=selected_sheet,
                available_sheets=sheetnames,
                headers=[],
                rows=[],
            )

        headers = _normalize_headers(raw_rows[0])
        col_count = len(headers)
        data_rows = [_normalize_row(row, col_count) for row in raw_rows[1:]]

        return DatasetTable(
            source_path=str(path),
            sheet_name=selected_sheet,
            available_sheets=sheetnames,
            headers=headers,
            rows=data_rows,
        )
    finally:
        wb.close()


def load_dataset(file_path: str, sheet_name: Optional[str] = None) -> DatasetTable:
    """Load a `.csv`, `.tsv`, or `.xlsx` file into a normalized DatasetTable."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    ext = path.suffix.lower()
    if ext in (".csv", ".tsv", ".txt"):
        return _load_csv_dataset(path)
    if ext == ".xlsx":
        return _load_xlsx_dataset(path, sheet_name=sheet_name)

    raise ValueError(f"Unsupported dataset file format: {ext!r}. Expected .csv, .tsv, or .xlsx.")


def save_dataset_csv(headers: list[str], rows: list[list[str]], csv_path: str) -> None:
    """Write headers and rows to a UTF-8-SIG CSV file."""
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(_normalize_row([str(c) for c in row], len(headers)))


def save_dataset_xlsx(
    headers: list[str],
    rows: list[list[str]],
    xlsx_path: str,
    sheet_name: str = "CleanedData",
    highlight_error_col: Optional[str] = None,
) -> None:
    """Write a styled `.xlsx` workbook with bold header, frozen A2 pane, and auto-fit widths."""
    path = Path(xlsx_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    col_count = len(headers)
    norm_rows = [_normalize_row([str(c) for c in row], col_count) for row in rows]

    # Pre-calculate column widths (sampled up to 500 rows for high-volume speed)
    col_widths = [max(10, len(str(h)) + 3) for h in headers]
    for row in norm_rows[:500]:
        for col_i, val in enumerate(row):
            val_len = min(55, len(val) + 3)
            if val_len > col_widths[col_i]:
                col_widths[col_i] = val_len

    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet(title=(sheet_name or "CleanedData")[:31])
    ws.freeze_panes = "A2"

    for col_i, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_i)].width = min(55, max(10, width))

    header_fill = PatternFill(start_color="162033", end_color="162033", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="F8FAFC")
    header_align = Alignment(horizontal="left", vertical="center")
    rose_fill = PatternFill(start_color="FFE4E6", end_color="FFE4E6", fill_type="solid")
    error_font = Font(name="Calibri", size=10, color="9F1239")

    header_cells = []
    for h in headers:
        cell = WriteOnlyCell(ws, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align
        header_cells.append(cell)
    ws.append(header_cells)

    error_col_idx: Optional[int] = None
    if highlight_error_col and highlight_error_col in headers:
        error_col_idx = headers.index(highlight_error_col)

    for norm_row in norm_rows:
        highlight_row = (
            error_col_idx is not None
            and error_col_idx < col_count
            and bool(norm_row[error_col_idx].strip())
        )
        if highlight_row:
            styled_cells = []
            for col_i, val in enumerate(norm_row):
                c = WriteOnlyCell(ws, value=val)
                c.fill = rose_fill
                if col_i == error_col_idx:
                    c.font = error_font
                styled_cells.append(c)
            ws.append(styled_cells)
        else:
            ws.append(norm_row)

    wb.save(str(path))
    wb.close()
