"""Pure-Tkinter dual Canvas data-quality visualization panel."""

from __future__ import annotations

import tkinter as tk

from src.gui.styles import FONTS, PALETTE
from src.models.dataset_models import ColumnProfile


class QualityChartsPanel(tk.Frame):
    """Side-by-side Column Completeness & Row Validation Health charts."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, bg=PALETTE["bg"])
        self.columnconfigure(0, weight=1, uniform="charts")
        self.columnconfigure(1, weight=1, uniform="charts")

        self._profiles: list[ColumnProfile] = []
        self._total_rows: int = 0
        self._clean_rows: int = 0
        self._anomaly_rows: int = 0
        self._invalid_rows: int = 0

        # Left chart card: Column Completeness
        left_card = tk.Frame(
            self,
            bg=PALETTE["panel"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        tk.Label(
            left_card,
            text="📋 Column Completeness (%)",
            bg=PALETTE["panel"],
            fg=PALETTE["sky"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.completeness_canvas = tk.Canvas(
            left_card,
            height=150,
            bg=PALETTE["panel"],
            highlightthickness=0,
        )
        self.completeness_canvas.pack(fill="both", expand=True)
        self.completeness_canvas.bind("<Configure>", lambda _e: self._draw_completeness())

        # Right chart card: Row Validation Health Breakdown
        right_card = tk.Frame(
            self,
            bg=PALETTE["panel"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        tk.Label(
            right_card,
            text="🩺 Row Validation Health Breakdown",
            bg=PALETTE["panel"],
            fg=PALETTE["mint"],
            font=FONTS["heading"],
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.health_canvas = tk.Canvas(
            right_card,
            height=150,
            bg=PALETTE["panel"],
            highlightthickness=0,
        )
        self.health_canvas.pack(fill="both", expand=True)
        self.health_canvas.bind("<Configure>", lambda _e: self._draw_health())

    def update_data(
        self,
        profiles: list[ColumnProfile],
        total_rows: int,
        clean_rows: int,
        anomaly_rows: int,
        invalid_rows: int,
    ) -> None:
        """Update chart state and redraw both canvases."""
        self._profiles = list(profiles)
        self._total_rows = max(0, total_rows)
        self._clean_rows = max(0, clean_rows)
        self._anomaly_rows = max(0, anomaly_rows)
        self._invalid_rows = max(0, invalid_rows)
        self._draw_completeness()
        self._draw_health()

    def _draw_completeness(self) -> None:
        canvas = self.completeness_canvas
        canvas.delete("all")
        w = max(220, canvas.winfo_width())
        h = max(120, canvas.winfo_height())

        if not self._profiles:
            canvas.create_text(
                w / 2,
                h / 2,
                text="Load a dataset to view column completeness.",
                fill=PALETTE["muted"],
                font=FONTS["body"],
            )
            return

        shown = self._profiles[:8]
        n = len(shown)
        top_pad = 6
        bottom_pad = 6
        usable_h = max(40, h - top_pad - bottom_pad)
        row_step = usable_h / max(1, n)
        bar_h = max(8, min(14, row_step * 0.58))

        label_w = min(130, int(w * 0.30))
        pct_w = 54
        bar_x0 = label_w + 8
        bar_max_w = max(40, w - bar_x0 - pct_w - 10)

        for idx, prof in enumerate(shown):
            cy = top_pad + idx * row_step + row_step / 2
            y0 = cy - bar_h / 2
            y1 = cy + bar_h / 2

            short_name = prof.name if len(prof.name) <= 15 else prof.name[:14] + "…"
            canvas.create_text(
                label_w,
                cy,
                text=short_name,
                fill=PALETTE["text"],
                font=FONTS["mono"],
                anchor="e",
            )

            # Background track
            canvas.create_rectangle(
                bar_x0,
                y0,
                bar_x0 + bar_max_w,
                y1,
                fill=PALETTE["bg"],
                outline=PALETTE["border"],
                width=1,
            )

            pct = max(0.0, min(100.0, prof.completeness_pct))
            fill_w = (pct / 100.0) * bar_max_w
            if pct >= 95.0:
                bar_color = PALETTE["mint"]
            elif pct >= 75.0:
                bar_color = PALETTE["sky"]
            else:
                bar_color = PALETTE["tangerine"]

            if fill_w > 0:
                canvas.create_rectangle(
                    bar_x0,
                    y0,
                    bar_x0 + fill_w,
                    y1,
                    fill=bar_color,
                    outline="",
                )

            canvas.create_text(
                bar_x0 + bar_max_w + 8,
                cy,
                text=f"{pct:5.1f}%",
                fill=PALETTE["muted"],
                font=FONTS["mono"],
                anchor="w",
            )

    def _draw_health(self) -> None:
        canvas = self.health_canvas
        canvas.delete("all")
        w = max(220, canvas.winfo_width())
        h = max(120, canvas.winfo_height())

        if self._total_rows <= 0:
            canvas.create_text(
                w / 2,
                h / 2,
                text="Load a dataset to inspect row validation health.",
                fill=PALETTE["muted"],
                font=FONTS["body"],
            )
            return

        total = float(self._total_rows)
        clean_pct = (self._clean_rows / total) * 100.0
        anom_pct = (self._anomaly_rows / total) * 100.0
        invalid_pct = (self._invalid_rows / total) * 100.0

        # Stacked summary bar at top (clean vs invalid)
        pad_x = 12
        stack_y0 = 10
        stack_y1 = 26
        track_w = max(60, w - 2 * pad_x)

        canvas.create_rectangle(
            pad_x,
            stack_y0,
            pad_x + track_w,
            stack_y1,
            fill=PALETTE["bg"],
            outline=PALETTE["border"],
            width=1,
        )

        clean_w = min(track_w, (self._clean_rows / total) * track_w)
        invalid_w = max(0.0, track_w - clean_w)

        if clean_w > 0:
            canvas.create_rectangle(
                pad_x,
                stack_y0,
                pad_x + clean_w,
                stack_y1,
                fill=PALETTE["mint"],
                outline="",
            )
        if invalid_w > 0:
            canvas.create_rectangle(
                pad_x + clean_w,
                stack_y0,
                pad_x + track_w,
                stack_y1,
                fill=PALETTE["rose"],
                outline="",
            )

        # Detailed 3-row breakdown bars
        items = [
            ("Clean Passing Rows", self._clean_rows, clean_pct, PALETTE["mint"]),
            ("Rows w/ Anomalies", self._anomaly_rows, anom_pct, PALETTE["tangerine"]),
            ("Invalid / Quarantine", self._invalid_rows, invalid_pct, PALETTE["rose"]),
        ]

        start_y = 44
        usable_h = max(60, h - start_y - 10)
        step = usable_h / len(items)
        bar_h = max(10, min(16, step * 0.48))

        label_w = min(155, int(w * 0.34))
        stat_w = 112
        bar_x0 = label_w + 8
        bar_max_w = max(40, w - bar_x0 - stat_w - 8)

        for idx, (label, count, pct, color) in enumerate(items):
            cy = start_y + idx * step + step / 2
            y0 = cy - bar_h / 2
            y1 = cy + bar_h / 2

            canvas.create_text(
                label_w,
                cy,
                text=label,
                fill=PALETTE["text"],
                font=FONTS["body"],
                anchor="e",
            )
            canvas.create_rectangle(
                bar_x0,
                y0,
                bar_x0 + bar_max_w,
                y1,
                fill=PALETTE["bg"],
                outline=PALETTE["border"],
                width=1,
            )

            clamped_pct = max(0.0, min(100.0, pct))
            fill_w = (clamped_pct / 100.0) * bar_max_w
            if fill_w > 0:
                canvas.create_rectangle(
                    bar_x0,
                    y0,
                    bar_x0 + fill_w,
                    y1,
                    fill=color,
                    outline="",
                )

            canvas.create_text(
                bar_x0 + bar_max_w + 8,
                cy,
                text=f"{count:,} ({clamped_pct:5.1f}%)",
                fill=color,
                font=FONTS["mono_bold"],
                anchor="w",
            )
