"""Main Tkinter application coordinator for Local CSV/Excel Data Cleaning & Validation Studio."""

from __future__ import annotations

from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional
import uuid

from src.core.cleaning_engine import ReversibleCleaningEngine
from src.core.dataset_io import load_dataset
from src.core.demo_seeder import seed_messy_demo_workspace
from src.core.profiler_engine import DatasetProfiler
from src.core.report_exporter import (
    export_clean_and_quarantine,
    export_column_profiles_csv,
    export_quality_audit_json,
)
from src.core.validation_engine import ValidationEngine
from src.gui.components.kpi_strip import KpiStrip
from src.gui.components.quality_charts import QualityChartsPanel
from src.gui.components.studio_tabs import StudioTabs
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import PALETTE, apply_studio_theme
from src.models.dataset_models import (
    AnomalyMethod,
    AnomalyPoint,
    AuditSummary,
    CaseMode,
    ColumnProfile,
    DatasetTable,
    ImputeStrategy,
    RuleType,
    ValidationReport,
    ValidationRule,
)
from src.utils.config import StudioConfig, load_config
from src.utils.logger import get_logger, get_status_queue


def resolve_asset_path(relative_path: str) -> Path:
    """Resolve asset paths in both source checkout and PyInstaller bundled modes."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent))
    return base / relative_path


class DataCleaningStudioApp(tk.Tk):
    """High-DPI Windows desktop Data Cleaning & Validation Studio."""

    def __init__(self, config: Optional[StudioConfig] = None) -> None:
        super().__init__()
        self.config_obj = config or load_config()
        self.logger = get_logger("gui")

        # Core engines
        self.profiler = DatasetProfiler()
        self.validator = ValidationEngine()
        self.cleaner = ReversibleCleaningEngine(max_undo_depth=self.config_obj.max_undo_depth)

        # Live workspace state
        self.current_table: Optional[DatasetTable] = None
        self.rules: list[ValidationRule] = []
        self.current_report: Optional[ValidationReport] = None
        self.current_profiles: list[ColumnProfile] = []
        self.current_anomalies: list[AnomalyPoint] = []
        self.current_duplicates: int = 0
        self.anomaly_method: AnomalyMethod = AnomalyMethod.IQR
        self._is_loading: bool = False
        self._closing: bool = False
        self._poll_after_id: Optional[str] = None
        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()

        self.title("Local CSV/Excel Data Cleaning & Validation Studio")
        self.geometry("1380x880")
        self.minsize(1140, 720)

        self._apply_window_icon()
        apply_studio_theme(self)

        self._build_layout()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._poll_status_queue()

    def _apply_window_icon(self) -> None:
        icon_path = resolve_asset_path("assets/app_icon.ico")
        if icon_path.exists():
            try:
                self.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass

    def _build_layout(self) -> None:
        container = tk.Frame(self, bg=PALETTE["bg"], padx=12, pady=10)
        container.pack(fill="both", expand=True)

        # 1. Top Toolbar
        self.toolbar = StudioToolbar(
            container,
            on_open_dataset=self.on_open_dataset,
            on_seed_demo=self.on_seed_demo,
            on_sheet_selected=self.on_sheet_selected,
            on_undo=self.on_undo,
            on_redo=self.on_redo,
            on_export_split=self.on_export_split,
            on_export_audit_json=self.on_export_audit_json,
            on_export_profiles_csv=self.on_export_profiles_csv,
        )
        self.toolbar.pack(fill="x", pady=(0, 8))

        # 2. Upper 5-Card KPI Strip
        self.kpi_strip = KpiStrip(container)
        self.kpi_strip.pack(fill="x", pady=(0, 8))

        # 3. Middle Quality Charts Panel
        self.quality_charts = QualityChartsPanel(container)
        self.quality_charts.pack(fill="x", pady=(0, 8))

        # 4. Bottom 4-Tab Studio Workspace
        self.studio_tabs = StudioTabs(
            container,
            page_size=self.config_obj.grid_page_size,
            on_add_rule=self.on_add_rule,
            on_toggle_rule=self.on_toggle_rule,
            on_remove_rule=self.on_remove_rule,
            on_save_schema=self.on_save_schema,
            on_load_schema=self.on_load_schema,
            on_trim_whitespace=self.on_trim_whitespace,
            on_standardize_case=self.on_standardize_case,
            on_normalize_dates=self.on_normalize_dates,
            on_clean_currency=self.on_clean_currency,
            on_deduplicate=self.on_deduplicate,
            on_impute_missing=self.on_impute_missing,
            on_drop_invalid=self.on_drop_invalid,
            on_anomaly_method_changed=self.on_anomaly_method_changed,
        )
        self.studio_tabs.pack(fill="both", expand=True)

        # 5. Bottom Status Bar
        self.status_var = tk.StringVar(
            value="Ready — Open a CSV/Excel file or click 'Seed Messy Demo' to begin."
        )
        status_bar = ttk.Label(
            self,
            textvariable=self.status_var,
            style="Status.TLabel",
            anchor="w",
        )
        status_bar.pack(fill="x", side="bottom")

    def on_close(self) -> None:
        """Cancel scheduled polling timers and shut down the window cleanly."""
        self._closing = True
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        try:
            self.update_idletasks()
            self.quit()
            self.destroy()
        except tk.TclError:
            pass

    def _poll_status_queue(self) -> None:
        if self._closing:
            return
        # Drain thread-safe UI callbacks posted by background worker threads
        while True:
            try:
                callback = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            if not self._closing:
                callback()

        q = get_status_queue()
        latest: Optional[str] = None
        while not q.empty():
            try:
                latest = q.get_nowait()
            except Exception:
                break
        if latest and not self._closing:
            self.status_var.set(latest)
        if not self._closing:
            self._poll_after_id = self.after(50, self._poll_status_queue)

    # ------------------------------------------------------------------
    # Background-Threaded Dataset Loading & Live Refresh
    # ------------------------------------------------------------------
    def _load_file_async(
        self,
        file_path: str,
        sheet_name: Optional[str] = None,
        schema_path: Optional[str] = None,
    ) -> None:
        if self._is_loading:
            return
        self._is_loading = True
        self.status_var.set(f"Loading dataset: {Path(file_path).name}...")
        self.configure(cursor="watch")

        def worker() -> None:
            try:
                table = load_dataset(file_path, sheet_name=sheet_name)
                loaded_rules: Optional[list[ValidationRule]] = None
                if schema_path:
                    loaded_rules = self.validator.load_schema(schema_path)
                if not self._closing:
                    self._ui_queue.put(lambda: self._on_dataset_loaded(table, loaded_rules))
            except Exception as exc:
                err_msg = str(exc)
                self.logger.exception("Failed to load dataset: %s", file_path)
                if not self._closing:
                    self._ui_queue.put(lambda: self._on_load_failed(err_msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_load_failed(self, error_msg: str) -> None:
        self._is_loading = False
        self.configure(cursor="")
        self.status_var.set(f"Error loading dataset: {error_msg}")
        messagebox.showerror("Load Error", f"Could not load dataset:\n\n{error_msg}")

    def _on_dataset_loaded(
        self,
        table: DatasetTable,
        loaded_rules: Optional[list[ValidationRule]] = None,
    ) -> None:
        self._is_loading = False
        self.configure(cursor="")
        self.current_table = table
        self.cleaner.reset()
        if loaded_rules is not None:
            self.rules = loaded_rules

        self.toolbar.set_sheets(table.available_sheets, table.sheet_name)
        self.toolbar.set_dataset_loaded(True)
        self._recompute_and_refresh(
            f"Loaded {Path(table.source_path).name} [{table.sheet_name}] — "
            f"{table.row_count:,} rows x {table.col_count} columns."
        )

    def _recompute_and_refresh(self, status_msg: Optional[str] = None) -> None:
        """Re-run profiling and rule validation, then refresh KPI strip, charts, and all 4 tabs."""
        if self.current_table is None:
            return

        table = self.current_table
        profiles, anomalies, duplicates = self.profiler.profile_table(
            table,
            anomaly_method=self.anomaly_method,
            iqr_multiplier=self.config_obj.iqr_multiplier,
            zscore_threshold=self.config_obj.zscore_threshold,
        )
        report = self.validator.validate(table, self.rules)

        self.current_profiles = profiles
        self.current_anomalies = anomalies
        self.current_duplicates = duplicates
        self.current_report = report

        self.kpi_strip.update_metrics(
            total_rows=table.row_count,
            total_columns=table.col_count,
            quality_score_pct=report.quality_score_pct,
            invalid_rows=report.invalid_count,
            total_cell_errors=report.total_cell_errors,
            total_anomalies=len(anomalies),
            duplicate_rows=duplicates,
        )

        anomaly_row_count = len({a.row_index for a in anomalies})
        self.quality_charts.update_data(
            profiles=profiles,
            total_rows=table.row_count,
            clean_rows=report.clean_count,
            anomaly_rows=anomaly_row_count,
            invalid_rows=report.invalid_count,
        )

        self.studio_tabs.refresh_all(
            table=table,
            report=report,
            rules=self.rules,
            profiles=profiles,
            anomalies=anomalies,
            cleaning_history=self.cleaner.history,
        )

        self.toolbar.set_history_state(self.cleaner.can_undo, self.cleaner.can_redo)
        if status_msg:
            self.logger.info(status_msg)
            self.status_var.set(status_msg)

    # ------------------------------------------------------------------
    # Toolbar Actions
    # ------------------------------------------------------------------
    def on_open_dataset(self) -> None:
        path = filedialog.askopenfilename(
            title="Open CSV or Excel Dataset",
            filetypes=[
                ("Spreadsheets", "*.csv *.tsv *.xlsx"),
                ("CSV / TSV Files", "*.csv *.tsv"),
                ("Excel Workbooks", "*.xlsx"),
                ("All Files", "*.*"),
            ],
        )
        if path:
            self._load_file_async(path)

    def on_seed_demo(self) -> None:
        try:
            info = seed_messy_demo_workspace(str(self.config_obj.demo_data_dir))
            self.logger.info("Seeded messy CRM/Sales demo workspace in %s", self.config_obj.demo_data_dir)
            self._load_file_async(
                str(info["xlsx_path"]),
                sheet_name="Q4_Orders",
                schema_path=str(info["schema_path"]),
            )
        except Exception as exc:
            self.logger.exception("Failed to seed demo workspace.")
            messagebox.showerror("Demo Error", f"Could not seed demo dataset:\n\n{exc}")

    def on_sheet_selected(self, sheet_name: str) -> None:
        if self.current_table is None:
            return
        if sheet_name == self.current_table.sheet_name:
            return
        self._load_file_async(self.current_table.source_path, sheet_name=sheet_name)

    def on_undo(self) -> None:
        if self.current_table is None or not self.cleaner.can_undo:
            return
        prev = self.cleaner.undo(self.current_table)
        if prev is not None:
            self.current_table = prev
            self._recompute_and_refresh("Undid last cleaning transform.")

    def on_redo(self) -> None:
        if self.current_table is None or not self.cleaner.can_redo:
            return
        nxt = self.cleaner.redo(self.current_table)
        if nxt is not None:
            self.current_table = nxt
            self._recompute_and_refresh("Redid cleaning transform.")

    # ------------------------------------------------------------------
    # Validation Rule Actions
    # ------------------------------------------------------------------
    def on_add_rule(self, column: str, rule_type: RuleType, param_a: str, param_b: str) -> None:
        rule = ValidationRule(
            rule_id=f"rule_{uuid.uuid4().hex[:8]}",
            column=column,
            rule_type=rule_type,
            param_a=param_a,
            param_b=param_b,
            enabled=True,
        )
        self.rules.append(rule)
        self._recompute_and_refresh(f"Added rule: {rule_type.value} on '{column}'.")

    def on_toggle_rule(self, rule_id: str) -> None:
        for rule in self.rules:
            if rule.rule_id == rule_id:
                rule.enabled = not rule.enabled
                state = "enabled" if rule.enabled else "disabled"
                self._recompute_and_refresh(f"Rule '{rule.rule_type.value}' on '{rule.column}' {state}.")
                return

    def on_remove_rule(self, rule_id: str) -> None:
        before = len(self.rules)
        self.rules = [r for r in self.rules if r.rule_id != rule_id]
        if len(self.rules) != before:
            self._recompute_and_refresh("Removed validation rule.")

    def on_save_schema(self) -> None:
        if not self.rules:
            messagebox.showinfo("Save Schema", "Add at least one validation rule before saving a schema.")
            return
        path = filedialog.asksaveasfilename(
            title="Save Validation Schema Profile",
            initialdir=str(self.config_obj.schemas_dir),
            defaultextension=".json",
            filetypes=[("JSON Schema Profile", "*.json")],
        )
        if not path:
            return
        try:
            self.validator.save_schema(self.rules, path)
            self.logger.info("Saved schema profile to %s", path)
            self.status_var.set(f"Saved {len(self.rules)} rules to {Path(path).name}.")
        except Exception as exc:
            messagebox.showerror("Save Schema Error", str(exc))

    def on_load_schema(self) -> None:
        path = filedialog.askopenfilename(
            title="Load Validation Schema Profile",
            initialdir=str(self.config_obj.schemas_dir),
            filetypes=[("JSON Schema Profile", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            self.rules = self.validator.load_schema(path)
            self._recompute_and_refresh(f"Loaded {len(self.rules)} rules from {Path(path).name}.")
        except Exception as exc:
            messagebox.showerror("Load Schema Error", str(exc))

    # ------------------------------------------------------------------
    # Reversible Cleaning Actions
    # ------------------------------------------------------------------
    def _require_single_column(self, col: str, action_name: str) -> Optional[str]:
        if self.current_table is None:
            messagebox.showinfo(action_name, "Load a dataset first.")
            return None
        if not col or col == "(All Columns)":
            messagebox.showwarning(
                action_name,
                f"Select a specific target column before running '{action_name}'.",
            )
            return None
        return col

    def on_trim_whitespace(self, col: str) -> None:
        if self.current_table is None:
            return
        updated, action = self.cleaner.trim_whitespace(self.current_table, col)
        self.current_table = updated
        self._recompute_and_refresh(
            f"{action.operation}: {action.cells_modified:,} cell(s) cleaned across {action.rows_affected:,} row(s)."
        )

    def on_standardize_case(self, col: str, mode: CaseMode) -> None:
        target = self._require_single_column(col, "Standardize Case")
        if not target or self.current_table is None:
            return
        updated, action = self.cleaner.standardize_case(self.current_table, target, mode)
        self.current_table = updated
        self._recompute_and_refresh(
            f"{action.operation} ({mode.value}) on '{target}': {action.cells_modified:,} cell(s) updated."
        )

    def on_normalize_dates(self, col: str) -> None:
        target = self._require_single_column(col, "Normalize Dates")
        if not target or self.current_table is None:
            return
        updated, action = self.cleaner.normalize_dates(self.current_table, target)
        self.current_table = updated
        self._recompute_and_refresh(
            f"Normalized {action.cells_modified:,} date cell(s) in '{target}' to ISO YYYY-MM-DD."
        )

    def on_clean_currency(self, col: str) -> None:
        target = self._require_single_column(col, "Clean Currency / Numbers")
        if not target or self.current_table is None:
            return
        updated, action = self.cleaner.clean_currency_numbers(self.current_table, target)
        self.current_table = updated
        self._recompute_and_refresh(
            f"Cleaned {action.cells_modified:,} numeric/currency cell(s) in '{target}'."
        )

    def on_deduplicate(self, col: str) -> None:
        if self.current_table is None:
            return
        updated, action = self.cleaner.deduplicate_rows(self.current_table, col)
        self.current_table = updated
        self._recompute_and_refresh(f"Removed {action.rows_affected:,} duplicate row(s).")

    def on_impute_missing(self, col: str, strategy: ImputeStrategy, constant_val: str) -> None:
        target = self._require_single_column(col, "Impute Missing Values")
        if not target or self.current_table is None:
            return
        updated, action = self.cleaner.impute_missing(self.current_table, target, strategy, constant_val)
        self.current_table = updated
        self._recompute_and_refresh(
            f"Imputed {action.cells_modified:,} missing cell(s) in '{target}' ({action.details})."
        )

    def on_drop_invalid(self) -> None:
        if self.current_table is None or self.current_report is None:
            return
        if self.current_report.invalid_count == 0:
            messagebox.showinfo("Drop Invalid Rows", "There are currently 0 invalid rows to drop.")
            return
        updated, action = self.cleaner.drop_invalid_rows(
            self.current_table, self.current_report.invalid_row_indices
        )
        self.current_table = updated
        self._recompute_and_refresh(f"Dropped {action.rows_affected:,} invalid row(s) (Undo available).")

    def on_anomaly_method_changed(self, method: AnomalyMethod) -> None:
        self.anomaly_method = method
        self._recompute_and_refresh(f"Switched statistical anomaly detector to {method.value}.")

    # ------------------------------------------------------------------
    # Clean + Quarantine Split Exports & Audit Reports
    # ------------------------------------------------------------------
    def _build_audit_summary(self) -> Optional[AuditSummary]:
        if self.current_table is None or self.current_report is None:
            return None
        return AuditSummary(
            source_path=self.current_table.source_path,
            sheet_name=self.current_table.sheet_name,
            total_rows=self.current_table.row_count,
            total_columns=self.current_table.col_count,
            quality_score_pct=self.current_report.quality_score_pct,
            clean_rows=self.current_report.clean_count,
            invalid_rows=self.current_report.invalid_count,
            total_cell_errors=self.current_report.total_cell_errors,
            total_anomalies=len(self.current_anomalies),
            duplicate_rows=self.current_duplicates,
            column_profiles=self.current_profiles,
            anomalies=self.current_anomalies,
            cleaning_history=self.cleaner.history,
        )

    def on_export_split(self) -> None:
        if self.current_table is None or self.current_report is None:
            return
        clean_path = filedialog.asksaveasfilename(
            title="Export Clean Passing Rows",
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")],
        )
        if not clean_path:
            return

        quarantine_path: Optional[str] = None
        if self.current_report.invalid_count > 0:
            want_q = messagebox.askyesno(
                "Export Quarantine Rows?",
                f"Found {self.current_report.invalid_count:,} invalid row(s).\n"
                "Would you also like to export a Quarantine file with the '_validation_errors' column?",
            )
            if want_q:
                quarantine_path = filedialog.asksaveasfilename(
                    title="Export Quarantined Rows (with _validation_errors)",
                    defaultextension=".xlsx",
                    filetypes=[("Excel Workbook", "*.xlsx"), ("CSV File", "*.csv")],
                ) or None

        try:
            counts = export_clean_and_quarantine(
                self.current_table, self.current_report, clean_path, quarantine_path
            )
            msg = (
                f"Exported {counts['clean_exported']:,} clean row(s) to {Path(clean_path).name}"
                + (
                    f" and {counts['quarantine_exported']:,} quarantined row(s)."
                    if quarantine_path
                    else "."
                )
            )
            self.logger.info(msg)
            self.status_var.set(msg)
            messagebox.showinfo("Export Complete", msg)
        except Exception as exc:
            self.logger.exception("Clean + Quarantine export failed.")
            messagebox.showerror("Export Error", str(exc))

    def on_export_audit_json(self) -> None:
        summary = self._build_audit_summary()
        if summary is None:
            return
        path = filedialog.asksaveasfilename(
            title="Export Data Quality Audit JSON",
            defaultextension=".json",
            filetypes=[("JSON Report", "*.json")],
        )
        if not path:
            return
        try:
            export_quality_audit_json(summary, self.rules, path)
            msg = f"Exported Data Quality Audit JSON to {Path(path).name}."
            self.logger.info(msg)
            self.status_var.set(msg)
        except Exception as exc:
            messagebox.showerror("Audit Export Error", str(exc))

    def on_export_profiles_csv(self) -> None:
        if not self.current_profiles:
            return
        path = filedialog.asksaveasfilename(
            title="Export Column Profiles CSV",
            defaultextension=".csv",
            filetypes=[("CSV File", "*.csv")],
        )
        if not path:
            return
        try:
            export_column_profiles_csv(self.current_profiles, path)
            msg = f"Exported Column Profiles CSV to {Path(path).name}."
            self.logger.info(msg)
            self.status_var.set(msg)
        except Exception as exc:
            messagebox.showerror("Profiles Export Error", str(exc))
