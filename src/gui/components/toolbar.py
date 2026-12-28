"""Top studio action bar with Dataset/Sheet and History/Export grouped controls."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from src.gui.styles import FONTS, PALETTE


class StudioToolbar(tk.Frame):
    """Top action bar for loading datasets, switching Excel sheets, Undo/Redo, and exports."""

    def __init__(
        self,
        parent: tk.Widget,
        on_open_dataset: Callable[[], None],
        on_seed_demo: Callable[[], None],
        on_sheet_selected: Callable[[str], None],
        on_undo: Callable[[], None],
        on_redo: Callable[[], None],
        on_export_split: Callable[[], None],
        on_export_audit_json: Callable[[], None],
        on_export_profiles_csv: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            bg=PALETTE["panel"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        self._on_sheet_selected = on_sheet_selected

        # Left group: Brand + Dataset & Sheet
        left_group = tk.Frame(self, bg=PALETTE["panel"])
        left_group.pack(side="left", fill="y")

        brand = tk.Label(
            left_group,
            text="◆ DATA CLEANING STUDIO",
            bg=PALETTE["panel"],
            fg=PALETTE["mint"],
            font=FONTS["title"],
        )
        brand.pack(side="left", padx=(0, 14))

        self.btn_open = ttk.Button(
            left_group,
            text="📂 Open CSV / Excel...",
            style="Mint.TButton",
            command=on_open_dataset,
        )
        self.btn_open.pack(side="left", padx=(0, 6))

        self.btn_demo = ttk.Button(
            left_group,
            text="✨ Seed Messy Demo",
            style="Tangerine.TButton",
            command=on_seed_demo,
        )
        self.btn_demo.pack(side="left", padx=(0, 10))

        sheet_lbl = tk.Label(
            left_group,
            text="Sheet:",
            bg=PALETTE["panel"],
            fg=PALETTE["muted"],
            font=FONTS["body"],
        )
        sheet_lbl.pack(side="left", padx=(4, 4))

        self.sheet_var = tk.StringVar(value="Sheet1")
        self.sheet_combo = ttk.Combobox(
            left_group,
            textvariable=self.sheet_var,
            state="disabled",
            width=16,
            style="Studio.TCombobox",
        )
        self.sheet_combo.pack(side="left", padx=(0, 6))
        self.sheet_combo.bind("<<ComboboxSelected>>", self._handle_sheet_change)

        # Right group: History & Exports
        right_group = tk.Frame(self, bg=PALETTE["panel"])
        right_group.pack(side="right", fill="y")

        self.btn_undo = ttk.Button(
            right_group,
            text="↩ Undo",
            style="Studio.TButton",
            command=on_undo,
            state="disabled",
        )
        self.btn_undo.pack(side="left", padx=(0, 4))

        self.btn_redo = ttk.Button(
            right_group,
            text="↪ Redo",
            style="Studio.TButton",
            command=on_redo,
            state="disabled",
        )
        self.btn_redo.pack(side="left", padx=(0, 10))

        self.btn_export_split = ttk.Button(
            right_group,
            text="✅ Export Clean + Quarantine...",
            style="Mint.TButton",
            command=on_export_split,
            state="disabled",
        )
        self.btn_export_split.pack(side="left", padx=(0, 6))

        self.btn_audit_json = ttk.Button(
            right_group,
            text="🧾 Audit JSON",
            style="Studio.TButton",
            command=on_export_audit_json,
            state="disabled",
        )
        self.btn_audit_json.pack(side="left", padx=(0, 4))

        self.btn_profiles_csv = ttk.Button(
            right_group,
            text="📊 Profiles CSV",
            style="Studio.TButton",
            command=on_export_profiles_csv,
            state="disabled",
        )
        self.btn_profiles_csv.pack(side="left")

    def _handle_sheet_change(self, _event: tk.Event) -> None:
        selected = self.sheet_var.get().strip()
        if selected:
            self._on_sheet_selected(selected)

    def set_sheets(self, sheets: list[str], active_sheet: str) -> None:
        """Populate the workbook sheet dropdown; enable only when multiple sheets exist."""
        self.sheet_combo["values"] = sheets
        self.sheet_var.set(active_sheet)
        if len(sheets) > 1:
            self.sheet_combo.configure(state="readonly")
        else:
            self.sheet_combo.configure(state="disabled")

    def set_history_state(self, can_undo: bool, can_redo: bool) -> None:
        """Enable or disable Undo and Redo buttons."""
        self.btn_undo.configure(state="normal" if can_undo else "disabled")
        self.btn_redo.configure(state="normal" if can_redo else "disabled")

    def set_dataset_loaded(self, loaded: bool) -> None:
        """Enable or disable export buttons based on dataset availability."""
        state = "normal" if loaded else "disabled"
        self.btn_export_split.configure(state=state)
        self.btn_audit_json.configure(state=state)
        self.btn_profiles_csv.configure(state=state)
