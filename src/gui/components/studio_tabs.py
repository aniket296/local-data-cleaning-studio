"""4-Tab Data Cleaning, Validation Rules, Cleaning Pipeline & Profiler Workspace."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from src.gui.styles import FONTS, PALETTE
from src.models.dataset_models import (
    AnomalyMethod,
    AnomalyPoint,
    CaseMode,
    CleaningAction,
    ColumnProfile,
    DatasetTable,
    ImputeStrategy,
    RuleType,
    ValidationReport,
    ValidationRule,
)

ROW_FILTER_OPTIONS = (
    "All Rows",
    "Invalid / Errors Only",
    "Anomalies Only",
    "Clean Rows Only",
)


def _fmt_num(val: Optional[float]) -> str:
    if val is None:
        return "—"
    if float(val).is_integer():
        return f"{int(val):,}"
    return f"{val:,.2f}"


class StudioTabs(ttk.Notebook):
    """Four-tab workspace for Data Grid, Validation Rules, Cleaning Pipeline, and Profiler."""

    def __init__(
        self,
        parent: tk.Widget,
        page_size: int,
        on_add_rule: Callable[[str, RuleType, str, str], None],
        on_toggle_rule: Callable[[str], None],
        on_remove_rule: Callable[[str], None],
        on_save_schema: Callable[[], None],
        on_load_schema: Callable[[], None],
        on_trim_whitespace: Callable[[str], None],
        on_standardize_case: Callable[[str, CaseMode], None],
        on_normalize_dates: Callable[[str], None],
        on_clean_currency: Callable[[str], None],
        on_deduplicate: Callable[[str], None],
        on_impute_missing: Callable[[str, ImputeStrategy, str], None],
        on_drop_invalid: Callable[[], None],
        on_anomaly_method_changed: Callable[[AnomalyMethod], None],
    ) -> None:
        super().__init__(parent, style="Studio.TNotebook")
        self._page_size = max(10, page_size)

        # Callbacks
        self._on_add_rule = on_add_rule
        self._on_toggle_rule = on_toggle_rule
        self._on_remove_rule = on_remove_rule
        self._on_save_schema = on_save_schema
        self._on_load_schema = on_load_schema
        self._on_trim_whitespace = on_trim_whitespace
        self._on_standardize_case = on_standardize_case
        self._on_normalize_dates = on_normalize_dates
        self._on_clean_currency = on_clean_currency
        self._on_deduplicate = on_deduplicate
        self._on_impute_missing = on_impute_missing
        self._on_drop_invalid = on_drop_invalid
        self._on_anomaly_method_changed = on_anomaly_method_changed

        # Internal display state
        self._table: Optional[DatasetTable] = None
        self._report: Optional[ValidationReport] = None
        self._anomalies: list[AnomalyPoint] = []
        self._anomaly_by_row: dict[int, list[AnomalyPoint]] = {}
        self._filtered_row_indices: list[int] = []
        self._current_page: int = 1
        self._total_pages: int = 1
        self._rule_id_by_iid: dict[str, str] = {}

        self._build_tab_grid()
        self._build_tab_rules()
        self._build_tab_cleaning()
        self._build_tab_profiler()

    # ------------------------------------------------------------------
    # Tab 1: Data Grid & Cell Inspector
    # ------------------------------------------------------------------
    def _build_tab_grid(self) -> None:
        tab = tk.Frame(self, bg=PALETTE["panel"], padx=10, pady=8)
        self.add(tab, text="📑 Data Grid & Cell Inspector")

        # Filter & Pagination bar
        ctrl = tk.Frame(tab, bg=PALETTE["panel"])
        ctrl.pack(fill="x", pady=(0, 6))

        tk.Label(
            ctrl, text="Search:", bg=PALETTE["panel"], fg=PALETTE["muted"], font=FONTS["body"]
        ).pack(side="left", padx=(0, 4))

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(
            ctrl, textvariable=self.search_var, width=26, style="Studio.TEntry"
        )
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _e: self._apply_grid_filter(reset_page=True))

        tk.Label(
            ctrl, text="Row Filter:", bg=PALETTE["panel"], fg=PALETTE["muted"], font=FONTS["body"]
        ).pack(side="left", padx=(0, 4))

        self.filter_var = tk.StringVar(value=ROW_FILTER_OPTIONS[0])
        self.filter_combo = ttk.Combobox(
            ctrl,
            textvariable=self.filter_var,
            values=list(ROW_FILTER_OPTIONS),
            state="readonly",
            width=22,
            style="Studio.TCombobox",
        )
        self.filter_combo.pack(side="left", padx=(0, 12))
        self.filter_combo.bind("<<ComboboxSelected>>", lambda _e: self._apply_grid_filter(reset_page=True))

        # Pagination controls on right
        page_bar = tk.Frame(ctrl, bg=PALETTE["panel"])
        page_bar.pack(side="right")

        self.btn_prev_page = ttk.Button(
            page_bar, text="◀ Prev", style="Studio.TButton", command=self._prev_page, state="disabled"
        )
        self.btn_prev_page.pack(side="left", padx=(0, 6))

        self.page_label_var = tk.StringVar(value="Page 1 of 1 (0 rows)")
        tk.Label(
            page_bar,
            textvariable=self.page_label_var,
            bg=PALETTE["panel"],
            fg=PALETTE["sky"],
            font=FONTS["mono_bold"],
        ).pack(side="left", padx=6)

        self.btn_next_page = ttk.Button(
            page_bar, text="Next ▶", style="Studio.TButton", command=self._next_page, state="disabled"
        )
        self.btn_next_page.pack(side="left", padx=(6, 0))

        # Selected Row Issue Banner
        self.issue_banner_var = tk.StringVar(
            value="Click any row to inspect validation errors or statistical anomalies."
        )
        self.issue_banner = tk.Label(
            tab,
            textvariable=self.issue_banner_var,
            bg=PALETTE["bg"],
            fg=PALETTE["muted"],
            font=FONTS["mono"],
            anchor="w",
            padx=10,
            pady=6,
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        self.issue_banner.pack(fill="x", pady=(0, 6))

        # Paginated Treeview with both scrollbars
        tree_wrap = tk.Frame(tab, bg=PALETTE["panel"])
        tree_wrap.pack(fill="both", expand=True)

        self.grid_tree = ttk.Treeview(
            tree_wrap,
            show="headings",
            style="Studio.Treeview",
            selectmode="browse",
        )
        vsb = ttk.Scrollbar(
            tree_wrap, orient="vertical", command=self.grid_tree.yview, style="Studio.Vertical.TScrollbar"
        )
        hsb = ttk.Scrollbar(
            tree_wrap, orient="horizontal", command=self.grid_tree.xview, style="Studio.Horizontal.TScrollbar"
        )
        self.grid_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.grid_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tree_wrap.rowconfigure(0, weight=1)
        tree_wrap.columnconfigure(0, weight=1)

        self.grid_tree.tag_configure("invalid_row", background=PALETTE["row_invalid_bg"], foreground=PALETTE["text"])
        self.grid_tree.tag_configure("anomaly_row", background=PALETTE["row_anomaly_bg"], foreground=PALETTE["text"])
        self.grid_tree.tag_configure("clean_row", background=PALETTE["row_clean_bg"], foreground=PALETTE["text"])
        self.grid_tree.tag_configure("clean_alt", background=PALETTE["row_alt_bg"], foreground=PALETTE["text"])

        self.grid_tree.bind("<<TreeviewSelect>>", self._on_grid_row_selected)

    def _prev_page(self) -> None:
        if self._current_page > 1:
            self._current_page -= 1
            self._render_grid_page()

    def _next_page(self) -> None:
        if self._current_page < self._total_pages:
            self._current_page += 1
            self._render_grid_page()

    def _apply_grid_filter(self, reset_page: bool = False) -> None:
        if self._table is None:
            self._filtered_row_indices = []
            self._current_page = 1
            self._total_pages = 1
            self._render_grid_page()
            return

        query = self.search_var.get().strip().lower()
        mode = self.filter_var.get()
        invalid_set = set(self._report.invalid_row_indices) if self._report else set()
        anomaly_set = set(self._anomaly_by_row.keys())

        indices: list[int] = []
        for idx, row in enumerate(self._table.rows):
            if mode == "Invalid / Errors Only" and idx not in invalid_set:
                continue
            elif mode == "Anomalies Only" and idx not in anomaly_set:
                continue
            elif mode == "Clean Rows Only" and idx in invalid_set:
                continue

            if query:
                if not any(query in cell.lower() for cell in row):
                    continue
            indices.append(idx)

        self._filtered_row_indices = indices
        self._total_pages = max(1, math.ceil(len(indices) / self._page_size))
        if reset_page or self._current_page > self._total_pages:
            self._current_page = 1
        self._render_grid_page()

    def _render_grid_page(self) -> None:
        self.grid_tree.delete(*self.grid_tree.get_children())
        if self._table is None:
            self.page_label_var.set("Page 1 of 1 (0 rows)")
            self.btn_prev_page.configure(state="disabled")
            self.btn_next_page.configure(state="disabled")
            return

        total_filtered = len(self._filtered_row_indices)
        start = (self._current_page - 1) * self._page_size
        end = min(total_filtered, start + self._page_size)
        page_indices = self._filtered_row_indices[start:end]

        invalid_set = set(self._report.invalid_row_indices) if self._report else set()
        anomaly_set = set(self._anomaly_by_row.keys())

        for display_pos, row_idx in enumerate(page_indices):
            row = self._table.rows[row_idx]
            if row_idx in invalid_set:
                tag = "invalid_row"
            elif row_idx in anomaly_set:
                tag = "anomaly_row"
            else:
                tag = "clean_row" if display_pos % 2 == 0 else "clean_alt"

            self.grid_tree.insert(
                "",
                "end",
                iid=f"r_{row_idx}",
                values=[str(row_idx + 1)] + list(row),
                tags=(tag,),
            )

        self.page_label_var.set(
            f"Page {self._current_page} of {self._total_pages} ({total_filtered:,} rows)"
        )
        self.btn_prev_page.configure(state="normal" if self._current_page > 1 else "disabled")
        self.btn_next_page.configure(
            state="normal" if self._current_page < self._total_pages else "disabled"
        )

    def _on_grid_row_selected(self, _event: tk.Event) -> None:
        sel = self.grid_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if not iid.startswith("r_"):
            return
        row_idx = int(iid[2:])

        messages: list[str] = []
        if self._report and row_idx in self._report.row_errors:
            for issue in self._report.row_errors[row_idx]:
                messages.append(f"ERROR: {issue.message}")
        if row_idx in self._anomaly_by_row:
            for anom in self._anomaly_by_row[row_idx]:
                messages.append(
                    f"ANOMALY [{anom.col_name}]: '{anom.raw_value}' -> {anom.score_summary}"
                )

        if messages:
            is_err = bool(self._report and row_idx in self._report.row_errors)
            self.issue_banner.configure(fg=PALETTE["rose"] if is_err else PALETTE["tangerine"])
            self.issue_banner_var.set(f"Row #{row_idx + 1} — " + "  |  ".join(messages))
        else:
            self.issue_banner.configure(fg=PALETTE["mint"])
            self.issue_banner_var.set(
                f"Row #{row_idx + 1} — Clean passing row (no validation errors or anomalies)."
            )

    # ------------------------------------------------------------------
    # Tab 2: No-Code Validation Rules
    # ------------------------------------------------------------------
    def _build_tab_rules(self) -> None:
        tab = tk.Frame(self, bg=PALETTE["panel"], padx=10, pady=8)
        self.add(tab, text="✅ No-Code Validation Rules")

        composer = tk.Frame(tab, bg=PALETTE["bg"], padx=10, pady=8, highlightbackground=PALETTE["border"], highlightthickness=1)
        composer.pack(fill="x", pady=(0, 8))

        # Row 0: Column, Rule Type, Param A, Param B
        tk.Label(composer, text="Column:", bg=PALETTE["bg"], fg=PALETTE["muted"], font=FONTS["body"]).grid(row=0, column=0, sticky="w", padx=(0, 4))
        self.rule_col_var = tk.StringVar()
        self.rule_col_combo = ttk.Combobox(composer, textvariable=self.rule_col_var, state="readonly", width=18, style="Studio.TCombobox")
        self.rule_col_combo.grid(row=0, column=1, padx=(0, 10))

        tk.Label(composer, text="Rule Type:", bg=PALETTE["bg"], fg=PALETTE["muted"], font=FONTS["body"]).grid(row=0, column=2, sticky="w", padx=(0, 4))
        self.rule_type_var = tk.StringVar(value=RuleType.REQUIRED.value)
        self.rule_type_combo = ttk.Combobox(
            composer,
            textvariable=self.rule_type_var,
            values=[rt.value for rt in RuleType],
            state="readonly",
            width=24,
            style="Studio.TCombobox",
        )
        self.rule_type_combo.grid(row=0, column=3, padx=(0, 10))

        tk.Label(composer, text="Param A (Min / List / Regex):", bg=PALETTE["bg"], fg=PALETTE["muted"], font=FONTS["body"]).grid(row=0, column=4, sticky="w", padx=(0, 4))
        self.rule_param_a_var = tk.StringVar()
        ttk.Entry(composer, textvariable=self.rule_param_a_var, width=22, style="Studio.TEntry").grid(row=0, column=5, padx=(0, 10))

        tk.Label(composer, text="Param B (Max):", bg=PALETTE["bg"], fg=PALETTE["muted"], font=FONTS["body"]).grid(row=0, column=6, sticky="w", padx=(0, 4))
        self.rule_param_b_var = tk.StringVar()
        ttk.Entry(composer, textvariable=self.rule_param_b_var, width=12, style="Studio.TEntry").grid(row=0, column=7, padx=(0, 10))

        ttk.Button(composer, text="+ Add Rule", style="Mint.TButton", command=self._handle_add_rule).grid(row=0, column=8)

        # Action bar for existing rules & Schema Profiles
        actions = tk.Frame(tab, bg=PALETTE["panel"])
        actions.pack(fill="x", pady=(0, 6))

        ttk.Button(actions, text="Toggle Enable", style="Studio.TButton", command=self._handle_toggle_rule).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Remove Rule", style="Rose.TButton", command=self._handle_remove_rule).pack(side="left", padx=(0, 12))
        ttk.Button(actions, text="💾 Save Schema JSON", style="Studio.TButton", command=self._on_save_schema).pack(side="right", padx=(6, 0))
        ttk.Button(actions, text="📂 Load Schema JSON", style="Studio.TButton", command=self._on_load_schema).pack(side="right")

        # Rules table
        tree_wrap = tk.Frame(tab, bg=PALETTE["panel"])
        tree_wrap.pack(fill="both", expand=True)

        cols = ("status", "column", "rule_type", "parameters", "failing")
        self.rules_tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", style="Studio.Treeview", selectmode="browse")
        headings = {
            "status": ("Status", 95),
            "column": ("Column", 180),
            "rule_type": ("Rule Type", 220),
            "parameters": ("Parameters", 340),
            "failing": ("Failing Cells", 110),
        }
        for col_key, (label, width) in headings.items():
            self.rules_tree.heading(col_key, text=label)
            self.rules_tree.column(col_key, width=width, anchor="w" if col_key != "failing" else "center")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.rules_tree.yview, style="Studio.Vertical.TScrollbar")
        self.rules_tree.configure(yscrollcommand=vsb.set)
        self.rules_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _handle_add_rule(self) -> None:
        col = self.rule_col_var.get().strip()
        if not col:
            return
        rule_type = RuleType.from_value(self.rule_type_var.get())
        self._on_add_rule(col, rule_type, self.rule_param_a_var.get().strip(), self.rule_param_b_var.get().strip())
        self.rule_param_a_var.set("")
        self.rule_param_b_var.set("")

    def _selected_rule_id(self) -> Optional[str]:
        sel = self.rules_tree.selection()
        if not sel:
            return None
        return self._rule_id_by_iid.get(sel[0])

    def _handle_toggle_rule(self) -> None:
        rid = self._selected_rule_id()
        if rid:
            self._on_toggle_rule(rid)

    def _handle_remove_rule(self) -> None:
        rid = self._selected_rule_id()
        if rid:
            self._on_remove_rule(rid)

    # ------------------------------------------------------------------
    # Tab 3: Cleaning Pipeline & Log
    # ------------------------------------------------------------------
    def _build_tab_cleaning(self) -> None:
        tab = tk.Frame(self, bg=PALETTE["panel"], padx=10, pady=8)
        self.add(tab, text="🧹 Cleaning Pipeline & Log")

        tab.columnconfigure(0, weight=0)
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        # Left panel: Batch Transform Controls
        left = tk.Frame(
            tab,
            bg=PALETTE["bg"],
            padx=12,
            pady=10,
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            width=360,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_propagate(False)

        tk.Label(
            left,
            text="BATCH TRANSFORM CONTROLS",
            bg=PALETTE["bg"],
            fg=PALETTE["mint"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        tk.Label(left, text="Target Column:", bg=PALETTE["bg"], fg=PALETTE["muted"], font=FONTS["body"], anchor="w").pack(fill="x")
        self.clean_col_var = tk.StringVar(value="(All Columns)")
        self.clean_col_combo = ttk.Combobox(
            left, textvariable=self.clean_col_var, state="readonly", style="Studio.TCombobox"
        )
        self.clean_col_combo.pack(fill="x", pady=(2, 10))

        ttk.Button(
            left,
            text="✂ Trim & Collapse Whitespace",
            style="Studio.TButton",
            command=lambda: self._on_trim_whitespace(self.clean_col_var.get()),
        ).pack(fill="x", pady=(0, 6))

        # Standardize Case row
        case_row = tk.Frame(left, bg=PALETTE["bg"])
        case_row.pack(fill="x", pady=(0, 6))
        self.case_mode_var = tk.StringVar(value=CaseMode.TITLE.value)
        ttk.Combobox(
            case_row,
            textvariable=self.case_mode_var,
            values=[m.value for m in CaseMode],
            state="readonly",
            width=13,
            style="Studio.TCombobox",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            case_row,
            text="Aa Standardize Case",
            style="Studio.TButton",
            command=self._handle_standardize_case,
        ).pack(side="left", fill="x", expand=True)

        ttk.Button(
            left,
            text="📅 Normalize Dates → ISO (YYYY-MM-DD)",
            style="Studio.TButton",
            command=lambda: self._on_normalize_dates(self.clean_col_var.get()),
        ).pack(fill="x", pady=(0, 6))

        ttk.Button(
            left,
            text="💲 Clean Currency / Formatting → Number",
            style="Studio.TButton",
            command=lambda: self._on_clean_currency(self.clean_col_var.get()),
        ).pack(fill="x", pady=(0, 6))

        ttk.Button(
            left,
            text="🧬 Deduplicate Rows",
            style="Studio.TButton",
            command=lambda: self._on_deduplicate(self.clean_col_var.get()),
        ).pack(fill="x", pady=(0, 10))

        # Impute Missing section
        tk.Label(
            left,
            text="Impute Missing Values:",
            bg=PALETTE["bg"],
            fg=PALETTE["sky"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(4, 4))

        imp_row = tk.Frame(left, bg=PALETTE["bg"])
        imp_row.pack(fill="x", pady=(0, 6))
        self.impute_strategy_var = tk.StringVar(value=ImputeStrategy.MEDIAN.value)
        ttk.Combobox(
            imp_row,
            textvariable=self.impute_strategy_var,
            values=[s.value for s in ImputeStrategy],
            state="readonly",
            width=12,
            style="Studio.TCombobox",
        ).pack(side="left", padx=(0, 6))

        self.impute_const_var = tk.StringVar(value="N/A")
        ttk.Entry(imp_row, textvariable=self.impute_const_var, width=12, style="Studio.TEntry").pack(
            side="left", fill="x", expand=True
        )

        ttk.Button(
            left,
            text="🩹 Impute Missing Values",
            style="Tangerine.TButton",
            command=self._handle_impute,
        ).pack(fill="x", pady=(0, 12))

        ttk.Button(
            left,
            text="🗑 Drop All Invalid Rows",
            style="Rose.TButton",
            command=self._on_drop_invalid,
        ).pack(fill="x", side="bottom")

        # Right panel: Applied Cleaning Change Log
        right = tk.Frame(tab, bg=PALETTE["panel"])
        right.grid(row=0, column=1, sticky="nsew")

        tk.Label(
            right,
            text="APPLIED CLEANING CHANGE LOG (REVERSIBLE VIA UNDO / REDO)",
            bg=PALETTE["panel"],
            fg=PALETTE["sky"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        log_wrap = tk.Frame(right, bg=PALETTE["panel"])
        log_wrap.pack(fill="both", expand=True)

        log_cols = ("id", "time", "operation", "column", "rows", "cells", "details")
        self.log_tree = ttk.Treeview(log_wrap, columns=log_cols, show="headings", style="Studio.Treeview")
        log_heads = {
            "id": ("#", 40),
            "time": ("Time", 80),
            "operation": ("Operation", 160),
            "column": ("Column", 130),
            "rows": ("Rows Affected", 100),
            "cells": ("Cells Modified", 100),
            "details": ("Details", 280),
        }
        for key, (lbl, w) in log_heads.items():
            self.log_tree.heading(key, text=lbl)
            self.log_tree.column(key, width=w, anchor="center" if key in ("id", "time", "rows", "cells") else "w")

        vsb = ttk.Scrollbar(log_wrap, orient="vertical", command=self.log_tree.yview, style="Studio.Vertical.TScrollbar")
        self.log_tree.configure(yscrollcommand=vsb.set)
        self.log_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _handle_standardize_case(self) -> None:
        mode = next(m for m in CaseMode if m.value == self.case_mode_var.get())
        self._on_standardize_case(self.clean_col_var.get(), mode)

    def _handle_impute(self) -> None:
        strat = next(s for s in ImputeStrategy if s.value == self.impute_strategy_var.get())
        self._on_impute_missing(self.clean_col_var.get(), strat, self.impute_const_var.get())

    # ------------------------------------------------------------------
    # Tab 4: Column Profiler & Anomalies
    # ------------------------------------------------------------------
    def _build_tab_profiler(self) -> None:
        tab = tk.Frame(self, bg=PALETTE["panel"], padx=10, pady=8)
        self.add(tab, text="🔬 Column Profiler & Anomalies")

        # Top: Column Quality Profile
        top_hdr = tk.Frame(tab, bg=PALETTE["panel"])
        top_hdr.pack(fill="x", pady=(0, 4))

        tk.Label(
            top_hdr,
            text="COLUMN QUALITY PROFILE",
            bg=PALETTE["panel"],
            fg=PALETTE["sky"],
            font=FONTS["heading"],
        ).pack(side="left")

        method_box = tk.Frame(top_hdr, bg=PALETTE["panel"])
        method_box.pack(side="right")
        tk.Label(
            method_box, text="Anomaly Detector:", bg=PALETTE["panel"], fg=PALETTE["muted"], font=FONTS["body"]
        ).pack(side="left", padx=(0, 6))

        self.anomaly_method_var = tk.StringVar(value=AnomalyMethod.IQR.value)
        method_combo = ttk.Combobox(
            method_box,
            textvariable=self.anomaly_method_var,
            values=[m.value for m in AnomalyMethod],
            state="readonly",
            width=12,
            style="Studio.TCombobox",
        )
        method_combo.pack(side="left")
        method_combo.bind("<<ComboboxSelected>>", self._handle_anomaly_method)

        prof_wrap = tk.Frame(tab, bg=PALETTE["panel"])
        prof_wrap.pack(fill="both", expand=True, pady=(0, 8))

        p_cols = ("col", "type", "null_pct", "distinct", "dirty", "min", "median", "mean", "max", "outliers")
        self.profiler_tree = ttk.Treeview(prof_wrap, columns=p_cols, show="headings", style="Studio.Treeview", height=7)
        p_heads = {
            "col": ("Column", 150),
            "type": ("Inferred Type", 100),
            "null_pct": ("Null %", 75),
            "distinct": ("Distinct", 75),
            "dirty": ("Dirty Spaces", 95),
            "min": ("Min", 95),
            "median": ("Median", 95),
            "mean": ("Mean", 95),
            "max": ("Max", 95),
            "outliers": ("Outliers", 75),
        }
        for key, (lbl, w) in p_heads.items():
            self.profiler_tree.heading(key, text=lbl)
            self.profiler_tree.column(key, width=w, anchor="w" if key in ("col", "type") else "e")

        p_vsb = ttk.Scrollbar(prof_wrap, orient="vertical", command=self.profiler_tree.yview, style="Studio.Vertical.TScrollbar")
        self.profiler_tree.configure(yscrollcommand=p_vsb.set)
        self.profiler_tree.pack(side="left", fill="both", expand=True)
        p_vsb.pack(side="right", fill="y")

        # Bottom: Flagged Statistical Outliers
        tk.Label(
            tab,
            text="FLAGGED STATISTICAL OUTLIERS",
            bg=PALETTE["panel"],
            fg=PALETTE["tangerine"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(2, 4))

        anom_wrap = tk.Frame(tab, bg=PALETTE["panel"])
        anom_wrap.pack(fill="both", expand=True)

        a_cols = ("row", "col", "raw", "method", "diagnostic")
        self.anomaly_tree = ttk.Treeview(anom_wrap, columns=a_cols, show="headings", style="Studio.Treeview", height=5)
        a_heads = {
            "row": ("Row #", 70),
            "col": ("Column", 150),
            "raw": ("Raw Value", 140),
            "method": ("Method", 95),
            "diagnostic": ("Diagnostic", 380),
        }
        for key, (lbl, w) in a_heads.items():
            self.anomaly_tree.heading(key, text=lbl)
            self.anomaly_tree.column(key, width=w, anchor="center" if key in ("row", "method") else "w")

        a_vsb = ttk.Scrollbar(anom_wrap, orient="vertical", command=self.anomaly_tree.yview, style="Studio.Vertical.TScrollbar")
        self.anomaly_tree.configure(yscrollcommand=a_vsb.set)
        self.anomaly_tree.pack(side="left", fill="both", expand=True)
        a_vsb.pack(side="right", fill="y")

    def _handle_anomaly_method(self, _event: tk.Event) -> None:
        method = next(m for m in AnomalyMethod if m.value == self.anomaly_method_var.get())
        self._on_anomaly_method_changed(method)

    # ------------------------------------------------------------------
    # Public Refresh API
    # ------------------------------------------------------------------
    def refresh_all(
        self,
        table: DatasetTable,
        report: ValidationReport,
        rules: list[ValidationRule],
        profiles: list[ColumnProfile],
        anomalies: list[AnomalyPoint],
        cleaning_history: list[CleaningAction],
    ) -> None:
        """Synchronize all 4 tabs with the latest table, validation, profile, and history."""
        self._table = table
        self._report = report
        self._anomalies = list(anomalies)
        self._anomaly_by_row = {}
        for anom in anomalies:
            self._anomaly_by_row.setdefault(anom.row_index, []).append(anom)

        # Configure Grid columns dynamically
        grid_cols = ["#"] + list(table.headers)
        self.grid_tree["columns"] = grid_cols
        self.grid_tree.heading("#", text="#")
        self.grid_tree.column("#", width=52, minwidth=44, stretch=False, anchor="center")
        for h in table.headers:
            self.grid_tree.heading(h, text=h)
            self.grid_tree.column(h, width=max(115, min(220, len(h) * 11 + 35)), minwidth=80, anchor="w")

        self._apply_grid_filter(reset_page=False)

        # Update column dropdowns
        self.rule_col_combo["values"] = list(table.headers)
        if table.headers and self.rule_col_var.get() not in table.headers:
            self.rule_col_var.set(table.headers[0])

        clean_choices = ["(All Columns)"] + list(table.headers)
        self.clean_col_combo["values"] = clean_choices
        if self.clean_col_var.get() not in clean_choices:
            self.clean_col_var.set("(All Columns)")

        # Refresh Rules tree
        self.rules_tree.delete(*self.rules_tree.get_children())
        self._rule_id_by_iid.clear()
        rule_fail_counts: dict[str, int] = {}
        for issues in report.row_errors.values():
            for iss in issues:
                rule_fail_counts[iss.rule_id] = rule_fail_counts.get(iss.rule_id, 0) + 1

        for idx, rule in enumerate(rules):
            iid = f"rule_{idx}"
            self._rule_id_by_iid[iid] = rule.rule_id
            params = ""
            if rule.param_a and rule.param_b:
                params = f"{rule.param_a} .. {rule.param_b}"
            elif rule.param_a:
                params = rule.param_a
            elif rule.param_b:
                params = f".. {rule.param_b}"
            else:
                params = "—"

            status_txt = "ON" if rule.enabled else "OFF"
            fails = rule_fail_counts.get(rule.rule_id, 0)
            self.rules_tree.insert(
                "",
                "end",
                iid=iid,
                values=(status_txt, rule.column, rule.rule_type.value, params, f"{fails:,}"),
            )

        # Refresh Cleaning Change Log tree
        self.log_tree.delete(*self.log_tree.get_children())
        for act in cleaning_history:
            self.log_tree.insert(
                "",
                "end",
                values=(
                    act.action_id,
                    act.timestamp,
                    act.operation,
                    act.target_column,
                    f"{act.rows_affected:,}",
                    f"{act.cells_modified:,}",
                    act.details,
                ),
            )

        # Refresh Column Profiler tree
        self.profiler_tree.delete(*self.profiler_tree.get_children())
        for p in profiles:
            self.profiler_tree.insert(
                "",
                "end",
                values=(
                    p.name,
                    p.inferred_type,
                    f"{p.null_pct:.1f}%",
                    f"{p.distinct_count:,}",
                    f"{p.whitespace_dirty_count:,}",
                    _fmt_num(p.min_val),
                    _fmt_num(p.median_val),
                    _fmt_num(p.mean_val),
                    _fmt_num(p.max_val),
                    f"{p.anomaly_count:,}",
                ),
            )

        # Refresh Outliers tree
        self.anomaly_tree.delete(*self.anomaly_tree.get_children())
        for anom in anomalies:
            self.anomaly_tree.insert(
                "",
                "end",
                values=(
                    anom.row_index + 1,
                    anom.col_name,
                    anom.raw_value,
                    anom.method.value,
                    anom.score_summary,
                ),
            )
