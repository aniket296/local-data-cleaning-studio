"""Main Tkinter application shell for Local CSV/Excel Data Cleaning & Validation Studio."""

from __future__ import annotations

from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
from typing import Optional

from src.gui.components.kpi_strip import KpiStrip
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import PALETTE, apply_studio_theme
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

        self.title("Local CSV/Excel Data Cleaning & Validation Studio")
        self.geometry("1360x860")
        self.minsize(1120, 700)

        self._apply_window_icon()
        apply_studio_theme(self)

        self._build_shell()
        self._poll_status_queue()

    def _apply_window_icon(self) -> None:
        icon_path = resolve_asset_path("assets/app_icon.ico")
        if icon_path.exists():
            try:
                self.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass

    def _build_shell(self) -> None:
        container = tk.Frame(self, bg=PALETTE["bg"], padx=12, pady=10)
        container.pack(fill="both", expand=True)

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
        self.toolbar.pack(fill="x", pady=(0, 10))

        self.kpi_strip = KpiStrip(container)
        self.kpi_strip.pack(fill="x", pady=(0, 10))

        self.workspace_host = tk.Frame(container, bg=PALETTE["bg"])
        self.workspace_host.pack(fill="both", expand=True)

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

    def _poll_status_queue(self) -> None:
        q = get_status_queue()
        latest: Optional[str] = None
        while not q.empty():
            try:
                latest = q.get_nowait()
            except Exception:
                break
        if latest:
            self.status_var.set(latest)
        self.after(300, self._poll_status_queue)

    def on_open_dataset(self) -> None:
        self.logger.info("Open CSV/Excel requested.")

    def on_seed_demo(self) -> None:
        self.logger.info("Seed Messy Demo requested.")

    def on_sheet_selected(self, sheet_name: str) -> None:
        self.logger.info("Sheet switch requested: %s", sheet_name)

    def on_undo(self) -> None:
        self.logger.info("Undo requested.")

    def on_redo(self) -> None:
        self.logger.info("Redo requested.")

    def on_export_split(self) -> None:
        self.logger.info("Clean + Quarantine export requested.")

    def on_export_audit_json(self) -> None:
        self.logger.info("Audit JSON export requested.")

    def on_export_profiles_csv(self) -> None:
        self.logger.info("Column Profiles CSV export requested.")
