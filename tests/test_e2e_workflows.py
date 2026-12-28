"""Full-stack End-to-End (E2E) GUI-to-data-engine workflow and regression tests."""

from __future__ import annotations

import csv
import gc
import json
from pathlib import Path
import time
from tkinter import filedialog, messagebox

import pytest

from src.core.dataset_io import load_dataset
from src.core.report_exporter import ERROR_AUDIT_COLUMN
from src.gui.app import DataCleaningStudioApp
from src.models.dataset_models import RuleType
from src.utils.config import load_config


def _pump_until_loaded(app: DataCleaningStudioApp, timeout: float = 5.0) -> None:
    """Pump Tkinter events until background dataset loading completes."""
    deadline = time.perf_counter() + timeout
    while app._is_loading and time.perf_counter() < deadline:
        app.update()
        time.sleep(0.02)
    app.update()
    assert not app._is_loading, "Timed out waiting for background dataset loader."


def _boot_isolated_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> DataCleaningStudioApp:
    studio_home = tmp_path / ".local_data_cleaning_studio"
    monkeypatch.setenv("STUDIO_HOME_DIR", str(studio_home))
    cfg = load_config()
    last_err: Exception | None = None
    for _ in range(3):
        try:
            app = DataCleaningStudioApp(config=cfg)
            app.withdraw()
            app.update_idletasks()
            return app
        except Exception as exc:
            last_err = exc
            gc.collect()
            time.sleep(0.05)
    raise last_err  # type: ignore[misc]


def _shutdown_app(app: DataCleaningStudioApp) -> None:
    app.on_close()
    del app
    gc.collect()


def test_e2e_app_boot_and_clean_shutdown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = _boot_isolated_app(monkeypatch, tmp_path)
    assert app.toolbar is not None
    assert app.kpi_strip is not None
    assert app.quality_charts is not None
    assert app.studio_tabs is not None
    assert app._poll_after_id is not None

    # Clean shutdown via WM_DELETE_WINDOW handler
    app.on_close()
    assert app._closing is True
    assert app._poll_after_id is None
    gc.collect()


def test_e2e_seed_demo_profile_validate_and_chart_sync(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = _boot_isolated_app(monkeypatch, tmp_path)
    try:
        app.on_seed_demo()
        _pump_until_loaded(app)

        assert app.current_table is not None
        assert app.current_report is not None
        assert list(app.toolbar.sheet_combo["values"]) == ["Q4_Orders", "Region_Lookup"]
        assert app.toolbar.sheet_var.get() == "Q4_Orders"

        # Verify KPI strip values
        assert app.kpi_strip.card_rows._value_lbl["text"] == "30"
        assert app.current_report.invalid_count > 0
        assert len(app.current_anomalies) > 0
        assert app.current_duplicates == 2
        assert app.kpi_strip.card_duplicates._value_lbl["text"] == "2"

        # Verify QualityCharts drew items
        assert len(app.quality_charts.completeness_canvas.find_all()) > 0
        assert len(app.quality_charts.health_canvas.find_all()) > 0

        # Verify Tab 1 highlights invalid & anomaly rows
        tags_used = {
            app.studio_tabs.grid_tree.item(iid, "tags")[0]
            for iid in app.studio_tabs.grid_tree.get_children()
        }
        assert "invalid_row" in tags_used
        assert "anomaly_row" in tags_used
    finally:
        _shutdown_app(app)


def test_e2e_multi_step_cleaning_pipeline_and_undo_redo_roundtrip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = _boot_isolated_app(monkeypatch, tmp_path)
    try:
        app.on_seed_demo()
        _pump_until_loaded(app)

        assert app.current_table is not None
        assert app.current_report is not None
        initial_rows = app.current_table.row_count
        initial_score = app.current_report.quality_score_pct
        assert initial_rows == 30
        assert initial_score < 100.0

        # Execute 5-step batch cleaning pipeline
        app.on_trim_whitespace("(All Columns)")
        app.on_normalize_dates("order_date")
        app.on_clean_currency("amount")
        app.on_deduplicate("(All Columns)")
        app.on_drop_invalid()
        app.update_idletasks()

        assert app.current_report is not None
        assert app.current_report.quality_score_pct == 100.0
        assert app.current_report.invalid_count == 0
        assert app.kpi_strip.card_score._value_lbl["text"] == "100.0%"
        assert app.kpi_strip.card_errors._value_lbl["text"] == "0 rows"
        cleaned_row_count = app.current_table.row_count
        assert cleaned_row_count < initial_rows

        # Undo all 5 steps back to initial state
        steps_undone = 0
        while app.cleaner.can_undo:
            app.on_undo()
            steps_undone += 1
        assert steps_undone == 5
        assert app.current_table.row_count == initial_rows
        assert app.current_report.quality_score_pct == initial_score
        assert app.kpi_strip.card_rows._value_lbl["text"] == str(initial_rows)

        # Redo all 5 steps forward back to 100% clean state
        steps_redone = 0
        while app.cleaner.can_redo:
            app.on_redo()
            steps_redone += 1
        assert steps_redone == 5
        assert app.current_table.row_count == cleaned_row_count
        assert app.current_report.quality_score_pct == 100.0
        assert app.kpi_strip.card_rows._value_lbl["text"] == str(cleaned_row_count)
    finally:
        _shutdown_app(app)


def test_e2e_sheet_switching_and_custom_schema_save_reload(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = _boot_isolated_app(monkeypatch, tmp_path)
    try:
        app.on_seed_demo()
        _pump_until_loaded(app)

        # Switch sheet to Region_Lookup
        app.on_sheet_selected("Region_Lookup")
        _pump_until_loaded(app)
        assert app.current_table is not None
        assert app.current_table.sheet_name == "Region_Lookup"
        assert app.current_table.headers == ["region_code", "region_name", "currency", "tax_rate_pct"]
        assert app.current_table.row_count == 4

        # Add a custom rule and save/reload schema JSON
        app.rules.clear()
        app.on_add_rule("region_code", RuleType.REQUIRED, "", "")
        app.on_add_rule("currency", RuleType.ALLOWED_VALUES, "USD, EUR", "")
        assert len(app.rules) == 2

        schema_file = tmp_path / "custom_regions_schema.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kw: str(schema_file))
        app.on_save_schema()
        assert schema_file.exists()

        app.rules.clear()
        monkeypatch.setattr(filedialog, "askopenfilename", lambda **kw: str(schema_file))
        app.on_load_schema()
        assert len(app.rules) == 2
        assert app.current_report is not None
        assert app.current_report.quality_score_pct == 100.0
    finally:
        _shutdown_app(app)


def test_e2e_clean_quarantine_split_and_audit_exports(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    app = _boot_isolated_app(monkeypatch, tmp_path)
    try:
        app.on_seed_demo()
        _pump_until_loaded(app)
        assert app.current_report is not None
        expected_clean = app.current_report.clean_count
        expected_invalid = app.current_report.invalid_count

        clean_xlsx = tmp_path / "clean_out.xlsx"
        quar_xlsx = tmp_path / "quarantine_out.xlsx"
        save_paths = iter([str(clean_xlsx), str(quar_xlsx)])
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kw: next(save_paths))
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: True)
        monkeypatch.setattr(messagebox, "showinfo", lambda *a, **kw: None)

        app.on_export_split()
        assert clean_xlsx.exists() and quar_xlsx.exists()

        clean_tbl = load_dataset(str(clean_xlsx))
        quar_tbl = load_dataset(str(quar_xlsx))
        assert clean_tbl.row_count == expected_clean
        assert quar_tbl.row_count == expected_invalid
        assert ERROR_AUDIT_COLUMN in quar_tbl.headers
        assert all(r[-1].strip() != "" for r in quar_tbl.rows)

        # Export Audit JSON
        audit_json = tmp_path / "e2e_audit.json"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kw: str(audit_json))
        app.on_export_audit_json()
        parsed_audit = json.loads(audit_json.read_text(encoding="utf-8"))
        assert parsed_audit["total_rows"] == 30
        assert parsed_audit["invalid_rows"] == expected_invalid

        # Export Column Profiles CSV
        profiles_csv = tmp_path / "e2e_profiles.csv"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kw: str(profiles_csv))
        app.on_export_profiles_csv()
        with profiles_csv.open("r", encoding="utf-8-sig") as f:
            prof_rows = list(csv.DictReader(f))
        assert len(prof_rows) == 8
    finally:
        _shutdown_app(app)
