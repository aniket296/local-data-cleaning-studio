"""Entrypoint for Local CSV/Excel Data Cleaning & Validation Studio."""

from __future__ import annotations

import ctypes
import sys

from src.gui.app import DataCleaningStudioApp
from src.utils.config import load_config
from src.utils.logger import setup_logger


def _enable_windows_high_dpi() -> None:
    """Enable Windows High-DPI awareness so Tkinter renders crisply on 4K/scaled displays."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main() -> None:
    _enable_windows_high_dpi()
    cfg = load_config()
    logger = setup_logger(cfg)
    logger.info("Launching Local CSV/Excel Data Cleaning & Validation Studio...")

    app = DataCleaningStudioApp(config=cfg)
    app.mainloop()


if __name__ == "__main__":
    main()
