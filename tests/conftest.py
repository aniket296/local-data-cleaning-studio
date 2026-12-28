"""Shared pytest fixtures for Local CSV/Excel Data Cleaning & Validation Studio."""

from __future__ import annotations

from pathlib import Path
import openpyxl
import pytest

from src.core.cleaning_engine import ReversibleCleaningEngine
from src.core.profiler_engine import DatasetProfiler
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import DatasetTable


@pytest.fixture
def profiler() -> DatasetProfiler:
    return DatasetProfiler()


@pytest.fixture
def validator() -> ValidationEngine:
    return ValidationEngine()


@pytest.fixture
def cleaner() -> ReversibleCleaningEngine:
    return ReversibleCleaningEngine(max_undo_depth=10)


@pytest.fixture
def messy_semicolon_csv(tmp_path: Path) -> Path:
    """Create a semicolon-delimited cp1252 CSV with currency, whitespace, duplicates, and an outlier."""
    csv_path = tmp_path / "messy_semi.csv"
    lines = [
        "id;customer;email;order_date;amount;region",
        "1;  Alice  ;alice@example.com;2026-11-01;$100.00;North America",
        "2;Bob;bob@example.com;11/02/2026;$105.00;Europe",
        "3;Café Müller;cafe@example.de;2026-11-03;$110.00;Europe",
        "4;Diana;diana@example.com;2026-11-04;$108.00;North America",
        "5;Evan;evan@example.com;2026-11-05;$102.00;Asia Pacific",
        "6;Fiona;fiona@example.com;2026-11-06;$109.00;Europe",
        "7;George;george@example.com;2026-11-07;$9,500.00;North America",
        "1;  Alice  ;alice@example.com;2026-11-01;$100.00;North America",
    ]
    csv_path.write_bytes("\n".join(lines).encode("cp1252"))
    return csv_path


@pytest.fixture
def messy_tsv_file(tmp_path: Path) -> Path:
    """Create a tab-delimited file with duplicate and blank headers plus ragged rows."""
    tsv_path = tmp_path / "ragged.tsv"
    content = "code\t\tcode\nA1\tval1\tX1\tEXTRA\nA2\tval2\n"
    tsv_path.write_text(content, encoding="utf-8")
    return tsv_path


@pytest.fixture
def multi_sheet_xlsx(tmp_path: Path) -> Path:
    """Create a 2-sheet Excel workbook."""
    xlsx_path = tmp_path / "workbook.xlsx"
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Orders"
    ws1.append(["order_id", "amount", "active"])
    ws1.append(["O1", 250.5, True])
    ws1.append(["O2", 310.0, False])

    ws2 = wb.create_sheet(title="Regions")
    ws2.append(["code", "name"])
    ws2.append(["NA", "North America"])
    ws2.append(["EU", "Europe"])
    wb.save(str(xlsx_path))
    wb.close()
    return xlsx_path


@pytest.fixture
def sample_table() -> DatasetTable:
    """Return an in-memory DatasetTable for validation and cleaning tests."""
    return DatasetTable(
        source_path="memory.csv",
        sheet_name="Sheet1",
        headers=["id", "name", "email", "order_date", "amount", "region", "code"],
        rows=[
            ["101", "  alice   smith ", "alice@acme.com", "11/15/2026", "$1,250.50", "north america", "AB-12"],
            ["102", "bob jones", "invalid-email", "2026-11-16", "(250.00)", "EUROPE", "CD-34"],
            ["101", "  alice   smith ", "alice@acme.com", "11/15/2026", "$1,250.50", "north america", "AB-12"],
            ["", "carol", "carol@acme.com", "Nov 20, 2026", "", "Asia Pacific", "X"],
            ["104", "dave", "dave@acme.com", "2026-11-22", "500", "Unknown", "EF-56"],
        ],
    )
