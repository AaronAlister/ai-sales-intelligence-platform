
"""Canonical product-category names for the Sales Intelligence Platform."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable

import pandas as pd


# Explicitly approved aliases. Add mappings only after review.
CATEGORY_ALIASES: dict[str, str] = {
    "commercial heat pumps": "Commercial Heat Pumps",
    "commercial heatpump": "Commercial Heat Pumps",
    "domestic heat pumps": "Domestic Heat Pumps",
    "domestic heatpump": "Domestic Heat Pumps",
    "filter spare": "Filter Spares",
    "filter spares": "Filter Spares",
    "heat pump spares": "Heat Pump Spares",
    "heatpump spares": "Heat Pump Spares",
    "prefilter spare": "Prefilter Spares",
    "prefilter spares": "Prefilter Spares",
}


def _is_missing(value: object) -> bool:
    """Check common missing scalar values safely."""
    if value is None or value is pd.NA or value is pd.NaT:
        return True

    return isinstance(value, float) and math.isnan(value)


def _comparison_key(value: object) -> str:
    """Create a case-insensitive key with normalized whitespace."""
    if _is_missing(value):
        return ""

    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def normalize_category(value: object) -> str:
    """Return the canonical category or a cleaned original label."""
    if _is_missing(value):
        return ""

    cleaned = re.sub(r"\s+", " ", str(value)).strip()

    if not cleaned:
        return ""

    return CATEGORY_ALIASES.get(
        _comparison_key(cleaned),
        cleaned,
    )


def normalize_categories(
    values: Iterable[object],
) -> list[str]:
    """Normalize multiple category values."""
    return [normalize_category(value) for value in values]


def normalize_category_series(
    series: pd.Series,
) -> pd.Series:
    """Normalize a category Series while preserving its index."""
    return series.map(normalize_category).astype("string")
