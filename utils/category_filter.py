
"""Shared persistent product-category filtering."""

from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

from utils.category_normalizer import normalize_category

ALL_CATEGORIES = "All Categories"
DB_PATH = Path(__file__).resolve().parents[1] / "data" / "sales.db"

# Persistent value survives navigation between dashboards.
CATEGORY_STATE_KEY = "selected_item_group"

# Temporary Streamlit widget state.
CATEGORY_WIDGET_KEY = "_category_filter_widget"


def get_category_options() -> list[str]:
    """Return unique canonical category names."""
    query = """
        SELECT DISTINCT item_group
        FROM sales
        WHERE item_group IS NOT NULL
          AND TRIM(item_group) != ''
    """

    with sqlite3.connect(DB_PATH) as connection:
        rows = connection.execute(query).fetchall()

    categories = {
        normalize_category(row[0])
        for row in rows
        if row[0] is not None
    }

    return [
        ALL_CATEGORIES,
        *sorted(
            (category for category in categories if category),
            key=str.casefold,
        ),
    ]


def _save_category_selection() -> None:
    """Save the widget selection independently of widget lifecycle."""
    selected = st.session_state.get(
        CATEGORY_WIDGET_KEY,
        ALL_CATEGORIES,
    )
    st.session_state[CATEGORY_STATE_KEY] = selected


def get_selected_category() -> str:
    """Get the persistent category selection."""
    selected = st.session_state.get(
        CATEGORY_STATE_KEY,
        ALL_CATEGORIES,
    )

    return selected if isinstance(selected, str) else ALL_CATEGORIES


def apply_category_filter(df: pd.DataFrame) -> pd.DataFrame:
    """Filter source records before calculating dashboard metrics."""
    selected = get_selected_category()

    if selected == ALL_CATEGORIES or "item_group" not in df.columns:
        return df.copy()

    normalized = df["item_group"].map(normalize_category)

    return df.loc[normalized == selected].copy()


def render_category_filter() -> str:
    """Render a category selector that remembers choices across pages."""
    options = get_category_options()
    selected = get_selected_category()

    if selected not in options:
        selected = ALL_CATEGORIES
        st.session_state[CATEGORY_STATE_KEY] = selected

    # Restore the widget from the persistent value when needed.
    if CATEGORY_WIDGET_KEY not in st.session_state:
        st.session_state[CATEGORY_WIDGET_KEY] = selected

    # Handle categories that may have changed in the database.
    if st.session_state[CATEGORY_WIDGET_KEY] not in options:
        st.session_state[CATEGORY_WIDGET_KEY] = selected

    st.selectbox(
        "Product Category",
        options=options,
        key=CATEGORY_WIDGET_KEY,
        on_change=_save_category_selection,
        help="This selection is shared across dashboards.",
    )

    return get_selected_category()
