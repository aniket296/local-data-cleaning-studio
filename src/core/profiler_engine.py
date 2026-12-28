"""Automated column profiler and IQR / Z-Score statistical anomaly detector."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import math
import re
import statistics
from typing import Optional

from src.models.dataset_models import (
    AnomalyMethod,
    AnomalyPoint,
    ColumnProfile,
    DatasetTable,
)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_INT_RE = re.compile(r"^[+-]?\d+$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_CANDIDATE_RE = re.compile(
    r"^(?:\d{1,4}[-/]\d{1,2}[-/]\d{2,4}(?:\s+\d{2}:\d{2}:\d{2})?|[A-Za-z]{3,9}\s+\d{1,2},\s*\d{4})$"
)
_BOOL_TOKENS = {"true", "false", "yes", "no", "y", "n"}
_CURRENCY_SYMBOLS = ("$", "₹", "€", "£")
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%Y-%m-%d %H:%M:%S",
)


def try_parse_float(raw: str) -> Optional[float]:
    """Parse standard numbers or currency-formatted strings safely into float.

    Returns None for empty strings, booleans, dates, or non-numeric text.
    """
    text = raw.strip()
    if not text:
        return None
    if text.lower() in _BOOL_TOKENS:
        return None

    # Reject obvious date-like patterns containing slashes or multiple hyphens
    if "/" in text or text.count("-") >= 2 or ":" in text:
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    for sym in _CURRENCY_SYMBOLS:
        if sym in text:
            text = text.replace(sym, "")

    text = text.replace(",", "").replace(" ", "").strip()
    if not text:
        return None

    try:
        val = float(text)
    except ValueError:
        return None

    if not math.isfinite(val):
        return None

    return -abs(val) if negative else val


def _is_date_string(raw: str) -> bool:
    text = raw.strip()
    if len(text) < 6 or len(text) > 32:
        return False
    if _ISO_DATE_RE.match(text):
        try:
            year = int(text[0:4])
            month = int(text[5:7])
            day = int(text[8:10])
            datetime(year, month, day)
            return True
        except ValueError:
            return False
    if not _DATE_CANDIDATE_RE.match(text):
        return False
    for fmt in _DATE_FORMATS:
        try:
            datetime.strptime(text, fmt)
            return True
        except ValueError:
            continue
    return False


def _classify_cell_and_number(raw: str) -> tuple[str, Optional[float]]:
    """Classify a non-empty cell and return its parsed float (if numeric) in one pass."""
    text = raw.strip()
    if not text:
        return "Empty", None
    if text.lower() in _BOOL_TOKENS:
        return "Boolean", None
    if "@" in text and _EMAIL_RE.match(text):
        return "Email", None
    if _INT_RE.match(text):
        return "Integer", float(text)
    if _is_date_string(text):
        return "Date", None

    parsed = try_parse_float(text)
    if parsed is not None:
        if "." not in text and "e" not in text.lower() and float(parsed).is_integer():
            return "Integer", parsed
        return "Float", parsed

    return "Text", None


def infer_cell_type(raw: str) -> str:
    """Classify a single non-empty cell value into a semantic data type."""
    cell_type, _ = _classify_cell_and_number(raw)
    return cell_type


def _compute_quartiles(sorted_vals: list[float]) -> tuple[float, float, float]:
    """Compute (Q1, median, Q3) using standard inclusive/exclusive median splits."""
    n = len(sorted_vals)
    med = statistics.median(sorted_vals)
    if n < 2:
        return sorted_vals[0], med, sorted_vals[0]
    if n >= 4:
        quantiles = statistics.quantiles(sorted_vals, n=4, method="inclusive")
        return quantiles[0], med, quantiles[2]
    mid = n // 2
    lower = sorted_vals[:mid]
    upper = sorted_vals[mid + (n % 2) :]
    q1 = statistics.median(lower) if lower else sorted_vals[0]
    q3 = statistics.median(upper) if upper else sorted_vals[-1]
    return q1, med, q3


def _determine_dominant_type(type_counts: Counter[str], non_null_count: int) -> str:
    """Determine dominant column type; mark 'Mixed' if incompatible types both exceed 15%."""
    if non_null_count == 0:
        return "Empty"

    # Collapse Integer + Float into Float if both are strictly numeric
    numeric_total = type_counts.get("Integer", 0) + type_counts.get("Float", 0)
    non_numeric_total = non_null_count - numeric_total

    if non_numeric_total == 0:
        return "Float" if type_counts.get("Float", 0) > 0 else "Integer"

    # Group compatible numeric types together when evaluating Mixed threshold
    grouped: Counter[str] = Counter()
    for t_name, cnt in type_counts.items():
        if t_name in ("Integer", "Float"):
            grouped["Numeric"] += cnt
        else:
            grouped[t_name] += cnt

    significant = [t for t, cnt in grouped.items() if (cnt / non_null_count) > 0.15]
    if len(significant) >= 2:
        return "Mixed"

    top_group, _ = grouped.most_common(1)[0]
    if top_group == "Numeric":
        return "Float" if type_counts.get("Float", 0) > 0 else "Integer"
    return top_group


class DatasetProfiler:
    """Profiles every column in a DatasetTable and detects statistical outliers."""

    def profile_table(
        self,
        table: DatasetTable,
        anomaly_method: AnomalyMethod = AnomalyMethod.IQR,
        iqr_multiplier: float = 1.5,
        zscore_threshold: float = 3.0,
    ) -> tuple[list[ColumnProfile], list[AnomalyPoint], int]:
        """Return (column_profiles, anomalies, duplicate_row_count)."""
        total_rows = table.row_count
        profiles: list[ColumnProfile] = []
        anomalies: list[AnomalyPoint] = []

        # Exact duplicate row count
        unique_rows = {tuple(row) for row in table.rows}
        duplicate_rows = max(0, total_rows - len(unique_rows))

        for col_idx, col_name in enumerate(table.headers):
            non_null_vals: list[str] = []
            whitespace_dirty = 0
            type_counts: Counter[str] = Counter()
            numeric_entries: list[tuple[int, str, float]] = []

            for row_idx, row in enumerate(table.rows):
                raw = row[col_idx] if col_idx < len(row) else ""
                if raw != raw.strip() or ("  " in raw.strip()):
                    whitespace_dirty += 1

                stripped = raw.strip()
                if stripped == "":
                    continue

                non_null_vals.append(stripped)
                cell_type, num_val = _classify_cell_and_number(stripped)
                type_counts[cell_type] += 1

                if num_val is not None:
                    numeric_entries.append((row_idx, raw, num_val))

            non_null_count = len(non_null_vals)
            null_count = total_rows - non_null_count
            null_pct = round((null_count / total_rows) * 100.0, 2) if total_rows > 0 else 0.0
            distinct_count = len(set(non_null_vals))
            inferred_type = _determine_dominant_type(type_counts, non_null_count)

            min_val: Optional[float] = None
            max_val: Optional[float] = None
            mean_val: Optional[float] = None
            median_val: Optional[float] = None
            q1_val: Optional[float] = None
            q3_val: Optional[float] = None
            std_val: Optional[float] = None
            col_anomalies: list[AnomalyPoint] = []

            # Compute numeric stats & outliers when column is predominantly numeric (>= 50% of non-null)
            if numeric_entries and non_null_count > 0 and (len(numeric_entries) / non_null_count) >= 0.5:
                nums = sorted(entry[2] for entry in numeric_entries)
                min_val = round(nums[0], 4)
                max_val = round(nums[-1], 4)
                mean_raw = statistics.mean(nums)
                mean_val = round(mean_raw, 4)
                q1_raw, med_raw, q3_raw = _compute_quartiles(nums)
                median_val = round(med_raw, 4)
                q1_val = round(q1_raw, 4)
                q3_val = round(q3_raw, 4)
                std_raw = statistics.pstdev(nums) if len(nums) >= 2 else 0.0
                std_val = round(std_raw, 4)

                if len(numeric_entries) >= 4:
                    if anomaly_method == AnomalyMethod.IQR:
                        iqr = q3_raw - q1_raw
                        if iqr > 0:
                            lower_bound = q1_raw - iqr_multiplier * iqr
                            upper_bound = q3_raw + iqr_multiplier * iqr
                            for r_idx, raw_s, val in numeric_entries:
                                if val < lower_bound or val > upper_bound:
                                    col_anomalies.append(
                                        AnomalyPoint(
                                            row_index=r_idx,
                                            col_name=col_name,
                                            raw_value=raw_s,
                                            numeric_value=val,
                                            method=AnomalyMethod.IQR,
                                            score_summary=(
                                                f"Outlier (IQR bounds: {lower_bound:.2f} – {upper_bound:.2f})"
                                            ),
                                        )
                                    )
                    elif anomaly_method == AnomalyMethod.ZSCORE:
                        if std_raw > 0:
                            for r_idx, raw_s, val in numeric_entries:
                                z = (val - mean_raw) / std_raw
                                if abs(z) >= zscore_threshold:
                                    col_anomalies.append(
                                        AnomalyPoint(
                                            row_index=r_idx,
                                            col_name=col_name,
                                            raw_value=raw_s,
                                            numeric_value=val,
                                            method=AnomalyMethod.ZSCORE,
                                            score_summary=f"z = {z:.2f}",
                                        )
                                    )

            anomalies.extend(col_anomalies)
            profiles.append(
                ColumnProfile(
                    col_index=col_idx,
                    name=col_name,
                    total_rows=total_rows,
                    non_null_count=non_null_count,
                    null_count=null_count,
                    null_pct=null_pct,
                    distinct_count=distinct_count,
                    inferred_type=inferred_type,
                    whitespace_dirty_count=whitespace_dirty,
                    min_val=min_val,
                    max_val=max_val,
                    mean_val=mean_val,
                    median_val=median_val,
                    q1_val=q1_val,
                    q3_val=q3_val,
                    std_val=std_val,
                    anomaly_count=len(col_anomalies),
                )
            )

        return profiles, anomalies, duplicate_rows
