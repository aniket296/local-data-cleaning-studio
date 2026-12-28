<div align="center">

# ◆ Local CSV/Excel Data Cleaning & Validation Studio

**Offline-first Windows desktop workbench for profiling, validating, cleaning, and quarantining messy `.csv` & `.xlsx` spreadsheets before BI, SQL, or ERP ingestion.**

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0D131F?style=for-the-badge&logo=windows&logoColor=38BDF8)](https://github.com/aniket296/local-data-cleaning-studio)
[![Python](https://img.shields.io/badge/Python-3.11%2B-162033?style=for-the-badge&logo=python&logoColor=2DD4BF)](https://www.python.org/)
[![Formats](https://img.shields.io/badge/Formats-CSV%20%7C%20TSV%20%7C%20Multi--Sheet%20XLSX-162033?style=for-the-badge&logo=microsoftexcel&logoColor=2DD4BF)](#key-features)
[![Rules](https://img.shields.io/badge/Validation-No--Code%20Rules%20%2B%20JSON%20Schemas-162033?style=for-the-badge&color=38BDF8)](#key-features)
[![Pipeline](https://img.shields.io/badge/Cleaning-Reversible%20Undo%20%2F%20Redo-162033?style=for-the-badge&color=FB923C)](#key-features)
[![Privacy](https://img.shields.io/badge/Privacy-100%25%20Offline%20Local-0D131F?style=for-the-badge&color=2DD4BF)](#why-this-exists)
[![Packaging](https://img.shields.io/badge/Dist-PyInstaller%20%2B%20Inno%20Setup-162033?style=for-the-badge&color=FB923C)](#quickstart-guide)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D131F?style=for-the-badge&color=94A3B8)](LICENSE)

</div>

---

## Why This Exists

Every week, business analysts, finance teams, and operations specialists receive vendor exports, CRM dumps, and regional Excel workbooks packed with:
- Mixed date formats (`11/15/2026`, `2026/11/18`, `Nov 20, 2026`)
- Currency strings and accounting negatives (`$1,450.00`, `₹ 4,500`, `(120.00)`)
- Hidden whitespace, inconsistent casing (`north america`, `EUROPE`), and exact duplicate rows
- Missing primary keys, malformed emails, and extreme numeric outliers that silently skew dashboards

Uploading confidential customer or financial spreadsheets to random online cleaning websites is a non-starter for enterprise compliance. **Local CSV/Excel Data Cleaning & Validation Studio** runs **100% locally on Windows** with zero cloud dependencies, letting teams profile, validate, sanitize, and split clean vs. quarantined rows cleanly before loading into **Power BI, Tableau, SQL databases, or ERP pipelines**.

---

## Key Features

| Capability | What It Does |
| :--- | :--- |
| **Smart CSV & Multi-Sheet XLSX Loader** | Auto-detects CSV delimiters (`,`, `;`, `\t`, `\|`) and encodings (`utf-8-sig`, `utf-8`, `cp1252`, `latin-1`), normalizes ragged rows/headers, and switches sheets interactively across multi-sheet `.xlsx` workbooks in a background thread. |
| **Automated Column Profiler & Anomaly Detector** | Computes completeness (`%`), null counts, distinct values, inferred semantic types (`Integer`, `Float`, `Date`, `Email`, `Boolean`, `Text`, `Mixed`), dirty whitespace counts, numeric quartiles (`Min`, `Q1`, `Median`, `Mean`, `Q3`, `Max`, `StdDev`), duplicate row counts, and flags outliers via **IQR (`1.5 * IQR`)** or **Z-Score (`\|z\| >= 3.0`)**. |
| **No-Code Visual Validation & JSON Schemas** | Compose plain-English rules (`Required`, `Numeric Range`, `Email Format`, `Date ISO`, `Allowed Values List`, `Unique Key`, `Regex Pattern`, `Text Length Range`), see live cell-level error diagnostics & **Data Quality Score (`0–100%`)**, and save/reload reusable `.json` **Schema Profiles** for recurring vendor drops. |
| **Reversible Batch Cleaning Pipeline (Undo/Redo)** | Run non-destructive transforms (**Trim & Collapse Whitespace**, **Standardize Case**, **Normalize Dates → ISO `YYYY-MM-DD`**, **Clean Currency/Formatting → Number**, **Deduplicate Rows**, **Impute Missing Values** via `Constant`/`Mean`/`Median`/`Mode`, and **Drop Invalid Rows**) backed by a bounded **Undo / Redo** stack and itemized change log. |
| **Clean + Quarantine Split Exports & Audit Reports** | Export passing rows to clean `.csv` or styled `.xlsx` (bold header, frozen `A2` pane, auto-fitted column widths) while isolating failing rows into a separate **Quarantine** file with a rose-highlighted `_validation_errors` audit column, plus **Data Quality Audit JSON** and **Column Profiles CSV**. |
| **Pure-Tkinter Quality Charts & Messy Demo Seeder** | Live dual `tk.Canvas` **Column Completeness (%)** and **Row Validation Health Breakdown** charts, plus one-click **✨ Seed Messy Demo** generating a realistic 30-row, 2-sheet CRM/Sales workbook and matching schema profile. |

---

## Visual Architecture

```text
local-data-cleaning-studio/
├── run_local.bat                         # One-click venv bootstrap & app launcher
├── build_windows.spec                    # PyInstaller standalone .exe specification
├── pyproject.toml & requirements.txt     # Project metadata & runtime dependencies
├── assets/
│   └── app_icon.ico                      # Programmatic multi-res Slate-Cobalt/Mint icon
├── installer/
│   └── setup.iss                         # Inno Setup 6 Windows installer script
├── scripts/
│   ├── generate_icon.py                  # Pillow programmatic .ico generator
│   ├── build_exe.bat                     # Pytest gate + PyInstaller standalone build
│   └── build_installer.bat               # Automated EXE + Inno Setup installer builder
├── src/
│   ├── main.py                           # High-DPI Windows entrypoint
│   ├── models/
│   │   └── dataset_models.py             # DatasetTable, ColumnProfile, ValidationRule, AuditSummary
│   ├── utils/
│   │   ├── config.py                     # .env loader & ~/.local_data_cleaning_studio vault
│   │   └── logger.py                     # Rotating file logger + GUI status queue
│   ├── core/
│   │   ├── dataset_io.py                 # Auto-delimiter CSV/TSV & styled multi-sheet XLSX I/O
│   │   ├── profiler_engine.py            # Column type inference, quartiles, IQR/Z-Score outliers
│   │   ├── validation_engine.py          # 8-rule no-code validator & JSON schema profiles
│   │   ├── cleaning_engine.py            # 7 batch transforms with bounded Undo/Redo stack
│   │   ├── demo_seeder.py                # Messy CRM/Sales 2-sheet demo & schema generator
│   │   └── report_exporter.py            # Clean + Quarantine split & Audit JSON/CSV exporters
│   └── gui/
│       ├── styles.py                     # Deep Slate-Cobalt & Crisp Mint-Tangerine TTK theme
│       ├── app.py                        # Threaded dataset coordinator & export workflows
│       └── components/
│           ├── toolbar.py                # Dataset, Sheet selector, Undo/Redo & Export bar
│           ├── kpi_strip.py              # 5-card live Data Quality KPI strip
│           ├── quality_charts.py         # Dual tk.Canvas Completeness & Row Health charts
│           └── studio_tabs.py            # 4-Tab Grid, Rule Builder, Cleaning Pipeline & Profiler
└── tests/
    ├── conftest.py
    ├── test_dataset_io_and_profiler.py
    ├── test_validation_and_cleaning.py
    └── test_reports_and_demo.py
```

---

## Quickstart Guide

### Option 1: Windows Installer (`LocalDataCleaningStudio_Setup.exe`)
1. Download `LocalDataCleaningStudio_Setup.exe` from the repository's **GitHub Releases** page.
2. Run the wizard to install to `%LOCALAPPDATA%\Programs\LocalDataCleaningStudio` with optional Desktop & Start Menu shortcuts.
3. Launch **Local Data Cleaning Studio** and click **✨ Seed Messy Demo** to explore a complete CRM/Sales cleaning workflow immediately.

### Option 2: One-Click Local Source Launcher (`run_local.bat`)
Clone the repository and double-click (or run from Command Prompt):
```bat
run_local.bat
```
This automatically creates `.venv`, installs `requirements.txt`, ensures `assets\app_icon.ico` exists, and launches the High-DPI desktop studio.

### Option 3: Developer Terminal Setup
```powershell
git clone https://github.com/aniket296/local-data-cleaning-studio.git
cd local-data-cleaning-studio
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python -m src.main
```

### Option 4: Rebuilding the Standalone `.exe` & Windows Installer
- **Standalone executable (`dist\LocalDataCleaningStudio.exe`):**
  ```bat
  scripts\build_exe.bat
  ```
- **Windows Setup Installer (`dist_installer\LocalDataCleaningStudio_Setup.exe`):**
  ```bat
  scripts\build_installer.bat
  ```
  *(Automatically runs `pytest`, builds the standalone `.exe`, and compiles `installer\setup.iss` if Inno Setup 6 is installed; exits cleanly with a direct download link if Inno Setup 6 is not present.)*

---

## Tech Stack & Testing

| Layer | Technology |
| :--- | :--- |
| **Runtime & Stdlib** | Python 3.11+ (`csv`, `json`, `re`, `statistics`, `datetime`, `collections`, `threading`) |
| **Desktop UI** | Native Windows High-DPI Tkinter / TTK (`clam` theme + pure `tk.Canvas` charts) |
| **Excel & Assets** | `openpyxl` (multi-sheet read/write & styled quarantine exports), `Pillow` (multi-res `.ico`) |
| **Configuration** | `python-dotenv` (`.env` defaults + `~/.local_data_cleaning_studio/` local schema vault) |
| **Testing & Packaging** | `pytest`, `PyInstaller`, `Inno Setup 6` |

Run the full automated unit test suite anytime:
```powershell
pytest -v
```
