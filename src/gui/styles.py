"""Deep Slate-Cobalt & Crisp Mint-Tangerine studio visual theme for Tkinter/TTK."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PALETTE = {
    "bg": "#0D131F",              # Deep Slate-Cobalt Canvas
    "panel": "#162033",           # Elevated Panel / Card Surface
    "panel_alt": "#1B2840",       # Subtle Hover / Secondary Surface
    "border": "#283856",          # Structural Border / Divider
    "mint": "#2DD4BF",            # Primary Brand Accent / Clean & Passing
    "mint_hover": "#14B8A6",      # Mint Active / Hover
    "tangerine": "#FB923C",       # Statistical Anomalies & Warnings
    "sky": "#38BDF8",             # Column Profiling & Info Badges
    "rose": "#F43F5E",            # Validation Errors & Quarantine
    "text": "#F8FAFC",            # Primary Text
    "muted": "#94A3B8",           # Muted Text
    "dark_text": "#09101A",       # High-contrast dark ink on bright accents
    "row_invalid_bg": "#3B1826",  # Subtle Rose tint for invalid rows
    "row_anomaly_bg": "#3B2618",  # Subtle Tangerine tint for anomaly rows
    "row_clean_bg": "#162033",    # Normal panel row
    "row_alt_bg": "#121B2B",      # Subtle zebra stripe
}

FONTS = {
    "title": ("Segoe UI", 13, "bold"),
    "subtitle": ("Segoe UI", 9, "normal"),
    "heading": ("Segoe UI", 10, "bold"),
    "body": ("Segoe UI", 9, "normal"),
    "kpi_label": ("Segoe UI", 8, "bold"),
    "kpi_value": ("Segoe UI", 17, "bold"),
    "kpi_sub": ("Segoe UI", 8, "normal"),
    "mono": ("Consolas", 9, "normal"),
    "mono_bold": ("Consolas", 9, "bold"),
}


def apply_studio_theme(root: tk.Tk) -> ttk.Style:
    """Configure TTK clam theme with Deep Slate-Cobalt & Crisp Mint-Tangerine palette."""
    root.configure(bg=PALETTE["bg"])

    style = ttk.Style(root)
    style.theme_use("clam")

    # Frames & Labels
    style.configure("Studio.TFrame", background=PALETTE["bg"])
    style.configure("Panel.TFrame", background=PALETTE["panel"])
    style.configure(
        "Card.TFrame",
        background=PALETTE["panel"],
        borderwidth=1,
        relief="solid",
    )

    style.configure(
        "Studio.TLabel",
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
        font=FONTS["body"],
    )
    style.configure(
        "Panel.TLabel",
        background=PALETTE["panel"],
        foreground=PALETTE["text"],
        font=FONTS["body"],
    )
    style.configure(
        "Muted.TLabel",
        background=PALETTE["panel"],
        foreground=PALETTE["muted"],
        font=FONTS["subtitle"],
    )
    style.configure(
        "Status.TLabel",
        background=PALETTE["panel"],
        foreground=PALETTE["muted"],
        font=FONTS["mono"],
        padding=(10, 4),
    )

    # Buttons
    style.configure(
        "Studio.TButton",
        background=PALETTE["panel_alt"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        focuscolor=PALETTE["sky"],
        font=FONTS["body"],
        padding=(10, 5),
    )
    style.map(
        "Studio.TButton",
        background=[("active", PALETTE["border"]), ("disabled", PALETTE["bg"])],
        foreground=[("disabled", PALETTE["muted"])],
    )

    style.configure(
        "Mint.TButton",
        background=PALETTE["mint"],
        foreground=PALETTE["dark_text"],
        bordercolor=PALETTE["mint"],
        lightcolor=PALETTE["mint"],
        darkcolor=PALETTE["mint_hover"],
        font=FONTS["heading"],
        padding=(11, 5),
    )
    style.map(
        "Mint.TButton",
        background=[("active", PALETTE["mint_hover"]), ("disabled", PALETTE["border"])],
        foreground=[("disabled", PALETTE["muted"])],
    )

    style.configure(
        "Tangerine.TButton",
        background=PALETTE["tangerine"],
        foreground=PALETTE["dark_text"],
        bordercolor=PALETTE["tangerine"],
        font=FONTS["heading"],
        padding=(10, 5),
    )
    style.map(
        "Tangerine.TButton",
        background=[("active", "#F97316"), ("disabled", PALETTE["border"])],
        foreground=[("disabled", PALETTE["muted"])],
    )

    style.configure(
        "Rose.TButton",
        background=PALETTE["rose"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["rose"],
        font=FONTS["heading"],
        padding=(10, 5),
    )
    style.map(
        "Rose.TButton",
        background=[("active", "#E11D48"), ("disabled", PALETTE["border"])],
        foreground=[("disabled", PALETTE["muted"])],
    )

    # Entry & Combobox
    style.configure(
        "Studio.TEntry",
        fieldbackground=PALETTE["bg"],
        foreground=PALETTE["text"],
        insertcolor=PALETTE["mint"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        font=FONTS["mono"],
        padding=(6, 4),
    )
    style.configure(
        "Studio.TCombobox",
        fieldbackground=PALETTE["bg"],
        background=PALETTE["panel_alt"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["mint"],
        bordercolor=PALETTE["border"],
        font=FONTS["body"],
        padding=(6, 3),
    )
    style.map(
        "Studio.TCombobox",
        fieldbackground=[("readonly", PALETTE["bg"]), ("disabled", PALETTE["panel"])],
        foreground=[("readonly", PALETTE["text"]), ("disabled", PALETTE["muted"])],
    )

    # Notebook Tabs
    style.configure(
        "Studio.TNotebook",
        background=PALETTE["bg"],
        borderwidth=0,
        tabmargins=(2, 4, 2, 0),
    )
    style.configure(
        "Studio.TNotebook.Tab",
        background=PALETTE["panel"],
        foreground=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        font=FONTS["heading"],
        padding=(14, 7),
    )
    style.map(
        "Studio.TNotebook.Tab",
        background=[("selected", PALETTE["panel_alt"]), ("active", PALETTE["border"])],
        foreground=[("selected", PALETTE["mint"]), ("active", PALETTE["text"])],
    )

    # Treeview
    style.configure(
        "Studio.Treeview",
        background=PALETTE["panel"],
        fieldbackground=PALETTE["panel"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        rowheight=26,
        font=FONTS["mono"],
    )
    style.configure(
        "Studio.Treeview.Heading",
        background=PALETTE["bg"],
        foreground=PALETTE["sky"],
        bordercolor=PALETTE["border"],
        relief="flat",
        font=FONTS["heading"],
        padding=(6, 5),
    )
    style.map(
        "Studio.Treeview",
        background=[("selected", "#1E3A5F")],
        foreground=[("selected", PALETTE["text"])],
    )
    style.map(
        "Studio.Treeview.Heading",
        background=[("active", PALETTE["panel_alt"])],
    )

    # Scrollbars
    style.configure(
        "Studio.Vertical.TScrollbar",
        background=PALETTE["panel_alt"],
        troughcolor=PALETTE["bg"],
        bordercolor=PALETTE["bg"],
        arrowcolor=PALETTE["muted"],
    )
    style.configure(
        "Studio.Horizontal.TScrollbar",
        background=PALETTE["panel_alt"],
        troughcolor=PALETTE["bg"],
        bordercolor=PALETTE["bg"],
        arrowcolor=PALETTE["muted"],
    )

    # Combobox dropdown list colors
    root.option_add("*TCombobox*Listbox.background", PALETTE["panel"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["mint"])
    root.option_add("*TCombobox*Listbox.selectForeground", PALETTE["dark_text"])

    return style
