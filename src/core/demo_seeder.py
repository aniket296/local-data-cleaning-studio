"""One-click messy CRM/Sales demo workspace seeder."""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.core.dataset_io import save_dataset_csv
from src.core.validation_engine import ValidationEngine
from src.models.dataset_models import RuleType, ValidationRule

DEMO_HEADERS = [
    "order_id",
    "customer_id",
    "customer_name",
    "email",
    "region",
    "order_date",
    "amount",
    "status",
]


def _build_messy_crm_rows() -> list[list[str]]:
    """Return 30 realistic messy CRM/Sales rows showcasing hygiene issues & outliers."""
    return [
        ["ORD-1001", "CUST-001", "  Alice Johnson  ", "alice.johnson@acme.com", "North America", "2026-11-01", "$1,450.00", "Completed"],
        ["ORD-1002", "CUST-002", "Bob Martinez", "bob.at.invalid", "north america", "11/15/2026", "$620.00", "Completed"],
        ["ORD-1003", "CUST-003", "Clara   Chen", "clara.chen@globex.io", "EUROPE", "2026/11/18", "$890.50", "Pending"],
        ["ORD-1004", "", "David Kim", "david.kim@initech.com", "Asia Pacific", "Nov 20, 2026", "$1,120.00", "Completed"],
        ["ORD-1005", "CUST-005", "Elena Petrova", "elena.p@umbrella.org", "Europe", "2026-11-05", "(120.00)", "Refunded"],
        ["ORD-1006", "CUST-006", "  Frank O'Connor ", "frank.oconnor@wayne.com", "North America", "2026-11-06", "$48,500.00", "Completed"],
        ["ORD-1007", "CUST-007", "Grace Hopper", "grace.h@navytech.gov", "North America", "2026-11-07", "$540.00", "Completed"],
        ["ORD-1008", "CUST-008", "Henry Ford", "henry.ford@motors.com", "EUROPE", "2026-11-08", "$780.25", "Completed"],
        ["ORD-1009", "CUST-009", "Irene Adler", "irene.adler@bakerst.uk", "Europe", "2026-11-09", "$1,290.00", "Pending"],
        ["ORD-1010", "CUST-010", "Jack Sparrow", "jack@blackpearl.sea", "Latin America", "2026-11-10", "$310.00", "Completed"],
        ["ORD-1011", "CUST-011", "Karen Gillan", "karen.g@studio.co", "Europe", "2026-11-11", "$960.00", "Completed"],
        ["ORD-1012", "CUST-012", "Liam Patel", "liam.patel@indus.in", "Asia Pacific", "11/12/2026", "$1,050.00", "Completed"],
        ["ORD-1013", "CUST-013", "Mia Wong", "mia.wong@pacific.sg", "Asia Pacific", "2026-11-13", "$425.75", "Completed"],
        ["ORD-1014", "CUST-014", "Noah Brooks", "noah.brooks@northstar.us", "North America", "2026-11-14", "$1,680.00", "Completed"],
        ["ORD-1015", "", "Olivia Grant", "olivia.grant@apex.com", "North America", "2026-11-15", "$730.00", "Pending"],
        ["ORD-1016", "CUST-016", "Paul Atreides", "paul@arrakis.org", "Europe", "2026-11-16", "$1,150.00", "Completed"],
        ["ORD-1017", "CUST-017", "Quinn Rivers", "quinn.invalid.email", "North America", "2026-11-17", "$295.00", "Cancelled"],
        ["ORD-1018", "CUST-018", "Rachel Green", "rachel.green@central.com", "North America", "2026-11-18", "$840.00", "Completed"],
        ["ORD-1019", "CUST-019", "Samir Rao", "samir.rao@deccan.in", "Asia Pacific", "2026-11-19", "$1,320.00", "Completed"],
        ["ORD-1020", "CUST-020", "Tina Fey", "tina.fey@rockefeller.com", "North America", "2026-11-20", "$52,900.00", "Completed"],
        ["ORD-1021", "CUST-021", "Uma Thurman", "uma@miramax.io", "Europe", "2026-11-21", "$615.00", "Completed"],
        ["ORD-1022", "CUST-022", "Victor Hugo", "victor.hugo@paris.fr", "Europe", "2026-11-22", "$1,410.00", "Completed"],
        ["ORD-1023", "CUST-023", "Wendy Darling", "wendy@neverland.co", "North America", "2026-11-23", "$390.00", "Pending"],
        ["ORD-1024", "CUST-024", "Xavier Woods", "xavier.w@arena.net", "North America", "2026-11-24", "$1,180.00", "Completed"],
        ["ORD-1025", "CUST-025", "Yara Shahidi", "yara.s@horizon.org", "Latin America", "2026-11-25", "$945.00", "Completed"],
        ["ORD-1026", "CUST-026", "Zane Grey", "zane.grey@west.com", "North America", "2026-11-26", "$510.00", "Completed"],
        ["ORD-1027", "CUST-027", "Aarav Mehta", "aarav.mehta@techcorp.in", "Asia Pacific", "2026-11-27", "$1,520.00", "Completed"],
        ["ORD-1028", "CUST-028", "Bella Swan", "bella@forks.us", "North America", "2026-11-28", "$675.00", "UnknownStatus"],
        # Exact duplicate of ORD-1007 and ORD-1014
        ["ORD-1007", "CUST-007", "Grace Hopper", "grace.h@navytech.gov", "North America", "2026-11-07", "$540.00", "Completed"],
        ["ORD-1014", "CUST-014", "Noah Brooks", "noah.brooks@northstar.us", "North America", "2026-11-14", "$1,680.00", "Completed"],
    ]


def _build_region_lookup_rows() -> tuple[list[str], list[list[str]]]:
    headers = ["region_code", "region_name", "currency", "tax_rate_pct"]
    rows = [
        ["NA", "North America", "USD", "8.25"],
        ["EU", "Europe", "EUR", "20.00"],
        ["APAC", "Asia Pacific", "USD", "10.00"],
        ["LATAM", "Latin America", "USD", "12.00"],
    ]
    return headers, rows


def _build_demo_schema_rules() -> list[ValidationRule]:
    return [
        ValidationRule(
            rule_id="rule_order_unique",
            column="order_id",
            rule_type=RuleType.UNIQUE,
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_customer_required",
            column="customer_id",
            rule_type=RuleType.REQUIRED,
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_email_format",
            column="email",
            rule_type=RuleType.EMAIL,
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_date_iso",
            column="order_date",
            rule_type=RuleType.DATE_ISO,
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_amount_positive",
            column="amount",
            rule_type=RuleType.NUMERIC_RANGE,
            param_a="0",
            param_b="100000",
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_region_allowed",
            column="region",
            rule_type=RuleType.ALLOWED_VALUES,
            param_a="North America, Europe, Asia Pacific, Latin America",
            enabled=True,
        ),
        ValidationRule(
            rule_id="rule_status_allowed",
            column="status",
            rule_type=RuleType.ALLOWED_VALUES,
            param_a="Completed, Pending, Refunded, Cancelled",
            enabled=True,
        ),
    ]


def _write_demo_workbook(xlsx_path: Path, orders_rows: list[list[str]]) -> None:
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="162033", end_color="162033", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="F8FAFC")

    ws_orders = wb.active
    ws_orders.title = "Q4_Orders"
    ws_orders.append(list(DEMO_HEADERS))
    for col_idx in range(1, len(DEMO_HEADERS) + 1):
        cell = ws_orders.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")
    for row in orders_rows:
        ws_orders.append(list(row))
    ws_orders.freeze_panes = "A2"
    for col_i, h in enumerate(DEMO_HEADERS, start=1):
        max_len = max([len(h)] + [len(r[col_i - 1]) for r in orders_rows])
        ws_orders.column_dimensions[get_column_letter(col_i)].width = min(45, max(12, max_len + 3))

    ws_regions = wb.create_sheet(title="Region_Lookup")
    reg_headers, reg_rows = _build_region_lookup_rows()
    ws_regions.append(reg_headers)
    for col_idx in range(1, len(reg_headers) + 1):
        cell = ws_regions.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
    for row in reg_rows:
        ws_regions.append(row)
    ws_regions.freeze_panes = "A2"
    for col_i, h in enumerate(reg_headers, start=1):
        ws_regions.column_dimensions[get_column_letter(col_i)].width = max(14, len(h) + 5)

    wb.save(str(xlsx_path))
    wb.close()


def seed_messy_demo_workspace(base_dir: str) -> dict[str, object]:
    """Generate messy CRM/Sales `.xlsx`, `.csv`, and reusable `.json` schema in `base_dir`."""
    out_dir = Path(base_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    orders_rows = _build_messy_crm_rows()
    xlsx_path = out_dir / "messy_crm_sales.xlsx"
    csv_path = out_dir / "messy_crm_sales.csv"
    schema_path = out_dir / "crm_orders_schema.json"

    _write_demo_workbook(xlsx_path, orders_rows)
    save_dataset_csv(DEMO_HEADERS, orders_rows, str(csv_path))

    engine = ValidationEngine()
    engine.save_schema(_build_demo_schema_rules(), str(schema_path))

    return {
        "xlsx_path": str(xlsx_path),
        "csv_path": str(csv_path),
        "schema_path": str(schema_path),
        "row_count": len(orders_rows),
    }
