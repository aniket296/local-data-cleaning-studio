"""5-Card Data Quality KPI Strip component."""

from __future__ import annotations

import tkinter as tk

from src.gui.styles import FONTS, PALETTE


class _KpiCard(tk.Frame):
    """Elevated single-metric card with top accent bar, value, and subtitle."""

    def __init__(self, parent: tk.Widget, title: str, accent: str) -> None:
        super().__init__(
            parent,
            bg=PALETTE["panel"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        self._accent_bar = tk.Frame(self, bg=accent, height=3)
        self._accent_bar.pack(fill="x", side="top")

        body = tk.Frame(self, bg=PALETTE["panel"], padx=12, pady=8)
        body.pack(fill="both", expand=True)

        self._title_lbl = tk.Label(
            body,
            text=title.upper(),
            bg=PALETTE["panel"],
            fg=PALETTE["muted"],
            font=FONTS["kpi_label"],
            anchor="w",
        )
        self._title_lbl.pack(fill="x")

        self._value_lbl = tk.Label(
            body,
            text="—",
            bg=PALETTE["panel"],
            fg=accent,
            font=FONTS["kpi_value"],
            anchor="w",
        )
        self._value_lbl.pack(fill="x", pady=(2, 0))

        self._sub_lbl = tk.Label(
            body,
            text="No dataset loaded",
            bg=PALETTE["panel"],
            fg=PALETTE["muted"],
            font=FONTS["kpi_sub"],
            anchor="w",
        )
        self._sub_lbl.pack(fill="x", pady=(2, 0))

    def update_metric(self, value: str, subtitle: str, accent: str | None = None) -> None:
        self._value_lbl.configure(text=value)
        self._sub_lbl.configure(text=subtitle)
        if accent:
            self._value_lbl.configure(fg=accent)
            self._accent_bar.configure(bg=accent)


class KpiStrip(tk.Frame):
    """Five-card data-quality KPI strip displayed at the top of the studio."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, bg=PALETTE["bg"])

        for col in range(5):
            self.columnconfigure(col, weight=1, uniform="kpi")

        self.card_rows = _KpiCard(self, "Total Rows", PALETTE["sky"])
        self.card_rows.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.card_score = _KpiCard(self, "Data Quality Score", PALETTE["mint"])
        self.card_score.grid(row=0, column=1, sticky="nsew", padx=6)

        self.card_errors = _KpiCard(self, "Validation Errors", PALETTE["rose"])
        self.card_errors.grid(row=0, column=2, sticky="nsew", padx=6)

        self.card_anomalies = _KpiCard(self, "Statistical Anomalies", PALETTE["tangerine"])
        self.card_anomalies.grid(row=0, column=3, sticky="nsew", padx=6)

        self.card_duplicates = _KpiCard(self, "Duplicate Rows", PALETTE["sky"])
        self.card_duplicates.grid(row=0, column=4, sticky="nsew", padx=(6, 0))

    def update_metrics(
        self,
        total_rows: int,
        total_columns: int,
        quality_score_pct: float,
        invalid_rows: int,
        total_cell_errors: int,
        total_anomalies: int,
        duplicate_rows: int,
    ) -> None:
        """Refresh all five KPI cards with live dataset quality statistics."""
        self.card_rows.update_metric(
            f"{total_rows:,}",
            f"{total_columns} column{'s' if total_columns != 1 else ''} profiled",
            PALETTE["sky"],
        )

        if quality_score_pct >= 90.0:
            score_color = PALETTE["mint"]
            score_label = "Production ready"
        elif quality_score_pct >= 70.0:
            score_color = PALETTE["tangerine"]
            score_label = "Needs cleaning"
        else:
            score_color = PALETTE["rose"]
            score_label = "High quarantine risk"

        self.card_score.update_metric(
            f"{quality_score_pct:.1f}%",
            score_label,
            score_color,
        )

        err_color = PALETTE["rose"] if invalid_rows > 0 else PALETTE["mint"]
        self.card_errors.update_metric(
            f"{invalid_rows:,} rows",
            f"{total_cell_errors:,} failing cell{'s' if total_cell_errors != 1 else ''}",
            err_color,
        )

        anom_color = PALETTE["tangerine"] if total_anomalies > 0 else PALETTE["mint"]
        self.card_anomalies.update_metric(
            f"{total_anomalies:,}",
            "Statistical outliers flagged" if total_anomalies > 0 else "No numeric outliers",
            anom_color,
        )

        dup_color = PALETTE["tangerine"] if duplicate_rows > 0 else PALETTE["mint"]
        self.card_duplicates.update_metric(
            f"{duplicate_rows:,}",
            "Exact duplicate rows" if duplicate_rows > 0 else "All rows unique",
            dup_color,
        )
