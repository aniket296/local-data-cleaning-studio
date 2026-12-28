"""Automated Tkinter/TTK frontend component, canvas chart, and 4-tab workspace tests."""

from __future__ import annotations

import gc
import time
import tkinter as tk
from typing import Any

from src.core.profiler_engine import DatasetProfiler
from src.core.validation_engine import ValidationEngine
from src.gui.components.kpi_strip import KpiStrip
from src.gui.components.quality_charts import QualityChartsPanel
from src.gui.components.studio_tabs import StudioTabs
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import PALETTE, apply_studio_theme
from src.models.dataset_models import (
    AnomalyMethod,
    CaseMode,
    CleaningAction,
    ColumnProfile,
    DatasetTable,
    ImputeStrategy,
    RuleType,
    ValidationRule,
)


def _new_hidden_root() -> tk.Tk:
    last_err: Exception | None = None
    for _ in range(3):
        try:
            root = tk.Tk()
            root.withdraw()
            apply_studio_theme(root)
            return root
        except tk.TclError as exc:
            last_err = exc
            gc.collect()
            time.sleep(0.05)
    raise last_err  # type: ignore[misc]


# ---------------------------------------------------------------------------
# 2.1 Toolbar & KPI Strip
# ---------------------------------------------------------------------------
def test_toolbar_controls_states_and_callbacks() -> None:
    root = _new_hidden_root()
    try:
        events: list[tuple[str, Any]] = []
        toolbar = StudioToolbar(
            root,
            on_open_dataset=lambda: events.append(("open", None)),
            on_seed_demo=lambda: events.append(("demo", None)),
            on_sheet_selected=lambda s: events.append(("sheet", s)),
            on_undo=lambda: events.append(("undo", None)),
            on_redo=lambda: events.append(("redo", None)),
            on_export_split=lambda: events.append(("split", None)),
            on_export_audit_json=lambda: events.append(("audit", None)),
            on_export_profiles_csv=lambda: events.append(("profiles", None)),
        )
        toolbar.pack(fill="x")
        root.update_idletasks()

        # Initial disabled states
        assert str(toolbar.btn_undo["state"]) == "disabled"
        assert str(toolbar.btn_redo["state"]) == "disabled"
        assert str(toolbar.btn_export_split["state"]) == "disabled"

        # Enable states
        toolbar.set_dataset_loaded(True)
        toolbar.set_history_state(can_undo=True, can_redo=True)
        toolbar.set_sheets(["Q4_Orders", "Region_Lookup"], "Q4_Orders")
        root.update_idletasks()

        assert str(toolbar.btn_undo["state"]) == "normal"
        assert str(toolbar.btn_redo["state"]) == "normal"
        assert str(toolbar.btn_export_split["state"]) == "normal"
        assert str(toolbar.sheet_combo["state"]) == "readonly"

        # Invoke all button callbacks
        toolbar.btn_open.invoke()
        toolbar.btn_demo.invoke()
        toolbar.btn_undo.invoke()
        toolbar.btn_redo.invoke()
        toolbar.btn_export_split.invoke()
        toolbar.btn_audit_json.invoke()
        toolbar.btn_profiles_csv.invoke()

        toolbar.sheet_var.set("Region_Lookup")
        toolbar.sheet_combo.event_generate("<<ComboboxSelected>>")
        root.update_idletasks()

        fired = [e[0] for e in events]
        assert fired == ["open", "demo", "undo", "redo", "split", "audit", "profiles", "sheet"]
        assert events[-1] == ("sheet", "Region_Lookup")

        # Single-sheet disables dropdown
        toolbar.set_sheets(["OnlySheet"], "OnlySheet")
        assert str(toolbar.sheet_combo["state"]) == "disabled"
    finally:
        root.destroy()


def test_kpi_strip_quality_tiers_and_empty_state() -> None:
    root = _new_hidden_root()
    try:
        kpi = KpiStrip(root)
        kpi.pack(fill="x")
        root.update_idletasks()

        # Empty state
        kpi.update_metrics(0, 0, 100.0, 0, 0, 0, 0)
        assert kpi.card_rows._value_lbl["text"] == "0"
        assert kpi.card_score._value_lbl["fg"] == PALETTE["mint"]

        # High quality (>= 90% Mint)
        kpi.update_metrics(500, 10, 96.5, 2, 3, 1, 0)
        assert kpi.card_score._value_lbl["text"] == "96.5%"
        assert kpi.card_score._value_lbl["fg"] == PALETTE["mint"]
        assert kpi.card_errors._value_lbl["fg"] == PALETTE["rose"]

        # Moderate quality (70-89% Tangerine)
        kpi.update_metrics(500, 10, 78.0, 110, 140, 5, 4)
        assert kpi.card_score._value_lbl["fg"] == PALETTE["tangerine"]

        # Low quality (< 70% Rose-Crimson)
        kpi.update_metrics(500, 10, 42.0, 290, 410, 12, 9)
        assert kpi.card_score._value_lbl["fg"] == PALETTE["rose"]
        assert kpi.card_duplicates._value_lbl["text"] == "9"
        root.update_idletasks()
    finally:
        root.destroy()


# ---------------------------------------------------------------------------
# 2.2 Pure-Tkinter Column Completeness & Validation Health Canvas Charts
# ---------------------------------------------------------------------------
def test_quality_charts_empty_clean_mixed_and_resize() -> None:
    root = _new_hidden_root()
    try:
        charts = QualityChartsPanel(root)
        charts.pack(fill="both", expand=True)
        root.update_idletasks()

        # 1. Empty dataset
        charts.update_data([], total_rows=0, clean_rows=0, anomaly_rows=0, invalid_rows=0)
        assert len(charts.completeness_canvas.find_all()) >= 1
        assert len(charts.health_canvas.find_all()) >= 1

        # 2. 100% clean dataset
        clean_profiles = [
            ColumnProfile(i, f"col_{i}", 100, 100, 0, 0.0, 50, "Integer") for i in range(4)
        ]
        charts.update_data(clean_profiles, total_rows=100, clean_rows=100, anomaly_rows=0, invalid_rows=0)
        assert len(charts.completeness_canvas.find_all()) > 4
        assert len(charts.health_canvas.find_all()) > 4

        # 3. Mixed dataset with 12 columns (verifies top-8 truncation)
        mixed_profiles = [
            ColumnProfile(
                i,
                f"very_long_column_name_{i}",
                200,
                200 - (i * 15),
                i * 15,
                (i * 15) / 2.0,
                40,
                "Text",
            )
            for i in range(12)
        ]
        charts.update_data(mixed_profiles, total_rows=200, clean_rows=140, anomaly_rows=15, invalid_rows=60)
        # Each shown column draws: 1 label text + 1 bg track + 1 fill bar (or 0 if 0%) + 1 pct text <= 4 items -> max 32 items for 8 cols
        assert len(charts.completeness_canvas.find_all()) <= 32

        # 4. Resize stress (<Configure> with extreme tiny and large dimensions)
        for w, h in [(1, 1), (900, 220), (320, 140)]:
            charts.completeness_canvas.configure(width=w, height=h)
            charts.health_canvas.configure(width=w, height=h)
            charts.completeness_canvas.event_generate("<Configure>", width=w, height=h)
            charts.health_canvas.event_generate("<Configure>", width=w, height=h)
            root.update_idletasks()
            assert len(charts.completeness_canvas.find_all()) > 0
            assert len(charts.health_canvas.find_all()) > 0
    finally:
        root.destroy()


# ---------------------------------------------------------------------------
# 2.3 4-Tab Data Cleaning & Validation Workspace
# ---------------------------------------------------------------------------
def test_studio_tabs_pagination_filters_rules_cleaning_and_profiler() -> None:
    root = _new_hidden_root()
    try:
        fired: list[tuple[str, Any]] = []
        tabs = StudioTabs(
            root,
            page_size=250,
            on_add_rule=lambda c, rt, pa, pb: fired.append(("add_rule", (c, rt, pa, pb))),
            on_toggle_rule=lambda rid: fired.append(("toggle_rule", rid)),
            on_remove_rule=lambda rid: fired.append(("remove_rule", rid)),
            on_save_schema=lambda: fired.append(("save_schema", None)),
            on_load_schema=lambda: fired.append(("load_schema", None)),
            on_trim_whitespace=lambda c: fired.append(("trim", c)),
            on_standardize_case=lambda c, m: fired.append(("case", (c, m))),
            on_normalize_dates=lambda c: fired.append(("dates", c)),
            on_clean_currency=lambda c: fired.append(("currency", c)),
            on_deduplicate=lambda c: fired.append(("dedupe", c)),
            on_impute_missing=lambda c, s, v: fired.append(("impute", (c, s, v))),
            on_drop_invalid=lambda: fired.append(("drop_invalid", None)),
            on_anomaly_method_changed=lambda m: fired.append(("anom_method", m)),
        )
        tabs.pack(fill="both", expand=True)

        # Build 600-row dataset with invalid rows and numeric outliers
        rows = []
        for i in range(600):
            email = "bad-email" if i < 10 else f"user{i}@corp.com"
            amt = "99999" if i in (15, 16) else str(100 + (i % 50))
            rows.append([f"ID-{i}", email, amt])
        table = DatasetTable("grid600.csv", headers=["id", "email", "amount"], rows=rows)

        rules = [
            ValidationRule("r_email", "email", RuleType.EMAIL),
            ValidationRule("r_amt", "amount", RuleType.NUMERIC_RANGE, "0", "200000"),
        ]
        report = ValidationEngine().validate(table, rules)
        profiles, anomalies, _ = DatasetProfiler().profile_table(table)
        history = [
            CleaningAction(1, "12:00:00", "Trim Whitespace", "(All Columns)", "Trimmed", 5, 8)
        ]

        tabs.refresh_all(table, report, rules, profiles, anomalies, history)
        root.update_idletasks()

        # Tab 1: Pagination (600 rows / 250 = 3 pages)
        assert "Page 1 of 3" in tabs.page_label_var.get()
        assert len(tabs.grid_tree.get_children()) == 250
        tabs._next_page()
        assert "Page 2 of 3" in tabs.page_label_var.get()
        tabs._prev_page()
        assert "Page 1 of 3" in tabs.page_label_var.get()

        # Tab 1: Row Filter modes + Search + Issue Banner on invalid row
        tabs.filter_var.set("Invalid / Errors Only")
        tabs._apply_grid_filter(reset_page=True)
        assert len(tabs.grid_tree.get_children()) == 10

        tabs.grid_tree.selection_set("r_0")
        tabs.grid_tree.event_generate("<<TreeviewSelect>>")
        root.update_idletasks()
        assert "ERROR:" in tabs.issue_banner_var.get()

        tabs.filter_var.set("Anomalies Only")
        tabs._apply_grid_filter(reset_page=True)
        assert len(tabs.grid_tree.get_children()) == 2

        tabs.filter_var.set("Clean Rows Only")
        tabs._apply_grid_filter(reset_page=True)
        assert "590 rows" in tabs.page_label_var.get()

        tabs.filter_var.set("All Rows")
        tabs.search_var.set("ID-599")
        tabs._apply_grid_filter(reset_page=True)
        assert len(tabs.grid_tree.get_children()) == 1

        # Tab 2: Add, Toggle, Remove Rule + Schema callbacks
        tabs.rule_col_var.set("amount")
        tabs.rule_type_var.set(RuleType.NUMERIC_RANGE.value)
        tabs.rule_param_a_var.set("10")
        tabs.rule_param_b_var.set("5000")
        tabs._handle_add_rule()
        assert ("add_rule", ("amount", RuleType.NUMERIC_RANGE, "10", "5000")) in fired

        first_rule_iid = tabs.rules_tree.get_children()[0]
        tabs.rules_tree.selection_set(first_rule_iid)
        tabs._handle_toggle_rule()
        tabs._handle_remove_rule()
        assert ("toggle_rule", "r_email") in fired
        assert ("remove_rule", "r_email") in fired

        tabs._on_save_schema()
        tabs._on_load_schema()
        assert ("save_schema", None) in fired
        assert ("load_schema", None) in fired

        # Tab 3: Cleaning Pipeline callbacks & Change Log population
        assert len(tabs.log_tree.get_children()) == 1
        tabs.clean_col_var.set("email")
        tabs.case_mode_var.set(CaseMode.LOWER.value)
        tabs._handle_standardize_case()
        tabs.impute_strategy_var.set(ImputeStrategy.CONSTANT.value)
        tabs.impute_const_var.set("missing@corp.com")
        tabs._handle_impute()
        tabs._on_trim_whitespace("(All Columns)")
        tabs._on_normalize_dates("email")
        tabs._on_clean_currency("amount")
        tabs._on_deduplicate("(All Columns)")
        tabs._on_drop_invalid()
        assert ("case", ("email", CaseMode.LOWER)) in fired
        assert ("impute", ("email", ImputeStrategy.CONSTANT, "missing@corp.com")) in fired
        assert ("drop_invalid", None) in fired

        # Tab 4: Profiler & Anomalies + AnomalyMethod switch
        assert len(tabs.profiler_tree.get_children()) == 3
        assert len(tabs.anomaly_tree.get_children()) == 2
        tabs.anomaly_method_var.set(AnomalyMethod.ZSCORE.value)
        tabs._handle_anomaly_method(tk.Event())
        assert ("anom_method", AnomalyMethod.ZSCORE) in fired
    finally:
        root.destroy()
