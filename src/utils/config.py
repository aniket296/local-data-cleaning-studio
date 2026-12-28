"""Studio configuration loader and local workspace directory manager."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_GRID_PAGE_SIZE = 250
DEFAULT_MAX_UNDO_DEPTH = 25
DEFAULT_IQR_MULTIPLIER = 1.5
DEFAULT_ZSCORE_THRESHOLD = 3.0


def _parse_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        val = int(raw)
        return max(minimum, val)
    except ValueError:
        return default


def _parse_float(name: str, default: float, minimum: float = 0.1) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        val = float(raw)
        return max(minimum, val)
    except ValueError:
        return default


@dataclass(frozen=True)
class StudioConfig:
    """Typed studio settings and local vault directory paths."""

    app_log_level: str
    grid_page_size: int
    max_undo_depth: int
    iqr_multiplier: float
    zscore_threshold: float
    studio_dir: Path
    schemas_dir: Path
    demo_data_dir: Path
    log_file: Path


def get_studio_dir() -> Path:
    """Ensure and return ~/.local_data_cleaning_studio/ (with safe fallback if unwritable)."""
    override = os.getenv("STUDIO_HOME_DIR", "").strip()
    candidates = [Path(override)] if override else [Path.home() / ".local_data_cleaning_studio"]
    candidates.append(Path(tempfile.gettempdir()) / "local_data_cleaning_studio")

    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except OSError:
            continue

    return Path.cwd() / ".local_data_cleaning_studio"


def load_config(env_path: str | Path | None = None) -> StudioConfig:
    """Load `.env` safely and return typed StudioConfig with ensured local directories."""
    if env_path is not None:
        load_dotenv(dotenv_path=Path(env_path), override=False)
    else:
        load_dotenv(override=False)

    studio_dir = get_studio_dir()
    schemas_dir = studio_dir / "schemas"
    demo_data_dir = studio_dir / "demo_data"
    schemas_dir.mkdir(parents=True, exist_ok=True)
    demo_data_dir.mkdir(parents=True, exist_ok=True)
    log_file = studio_dir / "app.log"

    log_level = os.getenv("APP_LOG_LEVEL", DEFAULT_LOG_LEVEL).strip().upper() or DEFAULT_LOG_LEVEL

    return StudioConfig(
        app_log_level=log_level,
        grid_page_size=_parse_int("GRID_PAGE_SIZE", DEFAULT_GRID_PAGE_SIZE, minimum=10),
        max_undo_depth=_parse_int("MAX_UNDO_DEPTH", DEFAULT_MAX_UNDO_DEPTH, minimum=1),
        iqr_multiplier=_parse_float("IQR_MULTIPLIER", DEFAULT_IQR_MULTIPLIER, minimum=0.1),
        zscore_threshold=_parse_float("ZSCORE_THRESHOLD", DEFAULT_ZSCORE_THRESHOLD, minimum=0.5),
        studio_dir=studio_dir,
        schemas_dir=schemas_dir,
        demo_data_dir=demo_data_dir,
        log_file=log_file,
    )


def get_grid_page_size() -> int:
    return load_config().grid_page_size


def get_max_undo_depth() -> int:
    return load_config().max_undo_depth


def get_iqr_multiplier() -> float:
    return load_config().iqr_multiplier


def get_zscore_threshold() -> float:
    return load_config().zscore_threshold
