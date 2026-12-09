"""
AQVASTAR Sales Intelligence Platform.

Sales Performance dashboard rendered from the Home page.

This module is dashboard orchestration only. Existing analytics engines
remain responsible for business logic; this file composes their outputs
into the executive Sales Performance view.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from collections.abc import Callable
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboards.components.navigation import (
    render_brand,
    render_navigation,
)
from dashboards.components.theme import (
    AQUA,
    DEEP_OCEAN,
    OCEAN,
    apply_theme,
)
from engines.regional_engine import RegionalEngine
from engines.forecast_engine import TimeSeriesEngine
from utils.category_filter import render_category_filter
from utils.category_normalizer import normalize_category
from utils.formatters import format_inr, format_indian_number


# ============================================================
# DESIGN SYSTEM
# ============================================================

BACKGROUND = "#F3F8FA"
WHITE = "#FFFFFF"
TEXT = "#102631"
MUTED = "#617982"
BORDER = "#D9E8EC"

DEEP_OCEAN = "#063D4A"
OCEAN = "#075D6D"
AQUA = "#11AFC1"
AQUA_LIGHT = "#CDEFF2"
AQUA_SOFT = "#E8F7F9"

AXIS_LIGHT = "#D8F5F7"
GRID_DARK = "rgba(216,245,247,0.55)"

SHADOW = "0 12px 32px rgba(5, 57, 70, 0.08)"

# Internal company transactions must not contribute to external sales KPIs.
INTERNAL_CUSTOMER_NAMES = frozenset(
    {
        "aqvastar smart flow solutions (internal)",
        "aqvastar smart flow solutions - w2",
        "aqvastar smart flow solutions -delhi",
    }
)


# ============================================================
# FORMATTING
# ============================================================

def format_currency(value: float) -> str:
    """Format Indian currency using the shared formatter."""

    return format_inr(value, decimals=2, compact=True)


def format_number(value: float) -> str:
    """Format counts and quantities using Indian comma grouping."""

    return format_indian_number(value, decimals=1)


def safe_float(
    value: object,
    default: float = 0.0,
) -> float:
    """Convert a value to float safely."""

    try:
        numeric_value = float(value)  # type: ignore[arg-type]

        if pd.isna(numeric_value):
            return default

        return numeric_value

    except (TypeError, ValueError):
        return default


# ============================================================
# DATA
# ============================================================

def _get_sales_dataframe(
    db_path: str = "data/sales.db",
) -> pd.DataFrame:
    """Load the sales fact data required by the dashboard."""

    database_path = Path(db_path)

    if not database_path.exists():
        return pd.DataFrame()

    # Select optional ERP fields only when they exist in this database.
    # This keeps the dashboard compatible with older sales.db versions.
    base_columns = [
        "invoice",
        "item_name",
        "item_group",
        "customer",
        "place_of_supply",
        "posting_date",
        "stock_qty",
        "amount",
        "transaction_type",
    ]
    optional_columns = [
        "item_code",
        "total_amount",
        "total_tax",
        "total_other_charges",
        "cgst_amount",
        "igst_amount",
        "sgst_amount",
        "discount_percent",
        "rate",
    ]

    try:
        with sqlite3.connect(database_path) as connection:
            schema_rows = connection.execute(
                "PRAGMA table_info(sales)"
            ).fetchall()
            available_columns = {
                str(row[1]) for row in schema_rows
            }
            selected_columns = [
                column
                for column in base_columns + optional_columns
                if column in available_columns
            ]
            if not selected_columns:
                return pd.DataFrame()

            query = (
                "SELECT "
                + ", ".join(f'"{column}"' for column in selected_columns)
                + " FROM sales"
            )
            dataframe = pd.read_sql_query(query, connection)
    except sqlite3.Error:
        return pd.DataFrame()

    if dataframe.empty:
        return dataframe

    dataframe["posting_date"] = pd.to_datetime(
        dataframe["posting_date"],
        errors="coerce",
    )

    numeric_columns = [
        "stock_qty",
        "amount",
        "total_amount",
        "total_tax",
        "total_other_charges",
        "cgst_amount",
        "igst_amount",
        "sgst_amount",
        "discount_percent",
        "rate",
    ]
    for column in numeric_columns:
        if column in dataframe.columns:
            dataframe[column] = pd.to_numeric(
                dataframe[column],
                errors="coerce",
            ).fillna(0.0)

    dataframe["transaction_type"] = (
        dataframe["transaction_type"]
        .astype("string")
        .str.strip()
        .str.title()
    )

    dataframe["item_group"] = (
        dataframe["item_group"]
        .astype("string")
        .str.strip()
    )

    dataframe["place_of_supply"] = (
        dataframe["place_of_supply"]
        .astype("string")
        .str.strip()
    )

    return dataframe


def _external_transactions(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Return external Sale and Return transactions with valid dates."""

    if dataframe.empty:
        return dataframe.copy()

    transactions = dataframe.loc[
        dataframe["transaction_type"].isin(["Sale", "Return"])
    ].copy()

    if "customer" in transactions.columns:
        normalized_customers = (
            transactions["customer"]
            .astype("string")
            .str.strip()
            .str.casefold()
        )
        transactions = transactions.loc[
            ~normalized_customers.isin(INTERNAL_CUSTOMER_NAMES)
        ].copy()

    return transactions.dropna(
        subset=["posting_date"],
    ).copy()


def _sales_only(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:
    """Return dated external Sale transactions only.

    Internal company transactions are excluded consistently before KPI,
    invoice-history, and revenue-chart calculations. Original database rows
    remain untouched.
    """

    if dataframe.empty:
        return dataframe.copy()

    external_sales = dataframe.loc[
        dataframe["transaction_type"].eq("Sale")
    ].copy()

    if "customer" in external_sales.columns:
        normalized_customers = (
            external_sales["customer"]
            .astype("string")
            .str.strip()
            .str.casefold()
        )
        external_sales = external_sales.loc[
            ~normalized_customers.isin(INTERNAL_CUSTOMER_NAMES)
        ].copy()

    return external_sales.dropna(
        subset=["posting_date"],
    ).copy()


# ============================================================
# CSS
# ============================================================

def inject_sales_css() -> None:
    """Inject the Sales Performance visual system."""

    st.markdown(
        f"""
        <style>

        /* ==================================================
           APP
        ================================================== */

        .stApp {{
            background:
                radial-gradient(
                    circle at 100% 0%,
                    rgba(22, 174, 192, 0.045),
                    transparent 24%
                ),
                {BACKGROUND};

            color: {TEXT};
        }}

        [data-testid="stMainBlockContainer"] {{
            max-width: 1380px;
            padding-top: 0.55rem;
            padding-bottom: 2.5rem;
        }}

        [data-testid="stHeader"] {{
            background: transparent;
        }}

        div[data-testid="column"] {{
            min-width: 0;
        }}


        /* ==================================================
           FIXED BACK TO HOME
        ================================================== */

        .sales-floating-home {{
            position: fixed;
            left: 28px;
            bottom: 28px;
            z-index: 999999;

            display: inline-flex;
            align-items: center;
            gap: 10px;

            min-height: 50px;
            padding: 0 18px 0 10px;

            border: 1px solid #CFE3E7;
            border-radius: 16px;

            background: rgba(255, 255, 255, 0.98);
            color: #164B59 !important;

            box-shadow:
                0 12px 32px rgba(4, 62, 76, 0.18);

            text-decoration: none !important;

            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.055em;

            transition:
                transform 160ms ease,
                box-shadow 160ms ease,
                border-color 160ms ease;

            backdrop-filter: blur(10px);
        }}

        .sales-floating-home:hover {{
            transform: translateY(-3px);

            border-color: {AQUA};

            box-shadow:
                0 16px 36px rgba(4, 62, 76, 0.22);

            color: #087C8A !important;
        }}

        .sales-floating-home-icon {{
            display: flex;
            align-items: center;
            justify-content: center;

            width: 32px;
            height: 32px;

            border-radius: 10px;

            background: {DEEP_OCEAN};
            color: #FFFFFF;

            font-size: 0.95rem;
            font-weight: 800;
            line-height: 1;
        }}

        .sales-floating-home-text {{
            white-space: nowrap;
        }}


        /* ==================================================
           HERO
        ================================================== */

        .sales-hero {{
            position: relative;
            overflow: hidden;

            min-height: 176px;

            padding: 2rem 2.25rem;
            margin: 0.35rem 0 0.85rem;

            border-radius: 20px;

            background:
                radial-gradient(
                    circle at 83% 30%,
                    rgba(50, 202, 215, 0.50),
                    transparent 28%
                ),
                linear-gradient(
                    115deg,
                    {DEEP_OCEAN} 0%,
                    {OCEAN} 58%,
                    #1597A6 100%
                );

            box-shadow:
                0 14px 34px rgba(5, 60, 74, 0.14);
        }}

        .sales-hero-content {{
            position: relative;
            z-index: 3;
            max-width: 760px;
        }}

        .sales-hero-eyebrow {{
            color: #3BD0D8;

            font-size: 0.60rem;
            font-weight: 800;

            letter-spacing: 0.18em;
            text-transform: uppercase;

            margin-bottom: 0.58rem;
        }}

        .sales-hero-title {{
            color: #FFFFFF;

            font-size: clamp(
                1.85rem,
                3.1vw,
                3rem
            );

            line-height: 1.02;
            font-weight: 800;

            letter-spacing: -0.045em;

            margin-bottom: 0.62rem;
        }}

        .sales-hero-description {{
            max-width: 620px;

            color: rgba(
                255,
                255,
                255,
                0.76
            );

            font-size: 0.76rem;
            line-height: 1.45;
        }}

        .sales-hero-asof {{
            position: absolute;

            right: 2.25rem;
            top: 2rem;

            z-index: 4;

            color: rgba(
                255,
                255,
                255,
                0.62
            );

            font-size: 0.65rem;
            line-height: 1.4;

            text-align: right;
        }}

        .sales-hero-asof strong {{
            display: block;

            color: #FFFFFF;

            font-size: 0.75rem;

            margin-top: 0.15rem;
        }}

        .sales-hero-ring {{
            position: absolute;

            border:
                1px solid
                rgba(255,255,255,0.13);

            border-radius: 50%;

            pointer-events: none;
        }}


        /* ==================================================
           SECTION CONTAINERS
        ================================================== */

        .st-key-sales_revenue_section,
        .st-key-sales_breakdown_section {{
            position: relative;
            overflow: hidden;

            border-radius: 20px;

            margin-top: 1.05rem;
            margin-bottom: 1.45rem;

            padding: 1.25rem 1.35rem 2.05rem;
        }}

        .st-key-sales_revenue_section {{
            background:
                linear-gradient(
                    145deg,
                    #064652 0%,
                    #0B6C79 100%
                );

            box-shadow:
                0 16px 38px
                rgba(5, 57, 70, 0.13);
        }}

        .st-key-sales_breakdown_section {{
            background:
                linear-gradient(
                    145deg,
                    #F7FCFD 0%,
                    #EAF7F9 100%
                );

            border: 1px solid #D8EAEE;

            box-shadow:
                0 12px 32px
                rgba(5, 57, 70, 0.07);
        }}


        /* ==================================================
           SECTION HEADING
        ================================================== */

        .sales-section-heading {{
            display: flex;
            align-items: flex-start;

            gap: 16px;

            margin-bottom: 1.15rem;
        }}

        .sales-section-icon {{
            display: flex;

            align-items: center;
            justify-content: center;

            flex: 0 0 auto;

            width: 52px;
            height: 52px;

            border-radius: 15px;

            background: #11AFC1;
            color: #FFFFFF;

            font-size: 1.1rem;
            font-weight: 800;

            box-shadow:
                0 8px 18px
                rgba(17, 175, 193, 0.22);
        }}

        .sales-section-eyebrow {{
            color: #0794A5;

            font-size: 0.60rem;
            font-weight: 800;

            letter-spacing: 0.18em;
            text-transform: uppercase;

            margin-bottom: 0.28rem;
        }}

        .sales-section-title {{
            color: {TEXT};

            font-size: 1.32rem;
            font-weight: 800;

            letter-spacing: -0.035em;

            line-height: 1.1;
        }}

        .sales-section-description {{
            color: {MUTED};

            font-size: 0.73rem;
            line-height: 1.45;

            margin-top: 0.32rem;
        }}

        .sales-section-heading.dark
        .sales-section-eyebrow {{
            color: #3BD0D8;
        }}

        .sales-section-heading.dark
        .sales-section-title {{
            color: #FFFFFF;
        }}

        .sales-section-heading.dark
        .sales-section-description {{
            color: rgba(
                255,
                255,
                255,
                0.70
            );
        }}


        /* ==================================================
           EXECUTIVE KPI
        ================================================== */

        .sales-executive-summary {{
            position: relative;
            overflow: hidden;
            margin: 0.85rem 0 1.15rem;
            padding: 0.15rem 0 0.05rem;
        }}

        .sales-executive-kicker {{
            color: #11899A;
            font-size: 0.64rem;
            font-weight: 800;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            margin-bottom: 0.18rem;
        }}

        .sales-executive-title {{
            color: {TEXT};
            font-size: 1.32rem;
            line-height: 1.15;
            font-weight: 800;
            letter-spacing: -0.025em;
            margin-bottom: 0.18rem;
        }}

        .sales-executive-description {{
            color: {MUTED};
            font-size: 0.74rem;
            line-height: 1.4;
            margin-bottom: 0.68rem;
        }}

        .sales-kpi-strip {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.65rem;
        }}

        /* Base style for HTML KPI cards */
        .sales-kpi {{
            box-sizing: border-box;
            min-width: 0;
            height: 86px;
            padding: 0.78rem 0.82rem;
            border: 1px solid #D6E7EB;
            border-radius: 13px;
            background: #FFFFFF;
            box-shadow: 0 6px 18px rgba(7,63,76,0.045);
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
        }}

        .sales-kpi-label {{
            color: #198C9B;
            font-size: 0.57rem;
            font-weight: 800;
            letter-spacing: 0.10em;
            text-transform: uppercase;
        }}

        .sales-kpi-value {{
            color: {TEXT};
            font-size: 1.28rem;
            line-height: 1.05;
            font-weight: 800;
            letter-spacing: -0.025em;
            margin: 0.30rem 0 0.16rem;
        }}

        .sales-kpi-note {{
            color: {MUTED};
            font-size: 0.57rem;
            line-height: 1.3;
        }}

        /* Monthly Order History matches the Executive KPI typography. */
        .sales-order-kpi-strip {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.65rem;
            margin: 0.75rem 0 0.55rem;
        }}

        .sales-order-kpi {{
            box-sizing: border-box;
            min-width: 0;
            min-height: 86px;
            padding: 0.78rem 0.82rem;
            border: 1px solid #D6E7EB;
            border-radius: 13px;
            background: #FFFFFF;
            box-shadow: 0 6px 18px rgba(7,63,76,0.045);
            display: flex;
            flex-direction: column;
            justify-content: flex-start;
        }}

        .sales-order-kpi-label {{
            color: #198C9B;
            font-size: 0.57rem;
            font-weight: 800;
            letter-spacing: 0.10em;
            text-transform: uppercase;
        }}

        .sales-order-kpi-value {{
            color: {TEXT};
            font-size: 1.28rem;
            line-height: 1.05;
            font-weight: 800;
            letter-spacing: -0.025em;
            margin: 0.30rem 0 0.16rem;
        }}

        .sales-order-kpi-note {{
            color: {MUTED};
            font-size: 0.57rem;
            line-height: 1.3;
        }}


        /* ==================================================
           REVENUE DRILLDOWN
        ================================================== */

        .sales-drilldown-header {{
            margin: 0.35rem 0 0.75rem;
        }}

        .sales-drilldown-kicker {{
            color: #11899A;
            font-size: 0.60rem;
            font-weight: 800;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            margin-bottom: 0.18rem;
        }}

        .sales-drilldown-title {{
            color: {TEXT};
            font-size: 1.12rem;
            font-weight: 800;
            letter-spacing: -0.025em;
        }}

        .sales-drilldown-description {{
            color: {MUTED};
            font-size: 0.72rem;
            line-height: 1.4;
            margin-top: 0.22rem;
        }}


        /* ==================================================
           MONTHLY ORDER HISTORY: CLEAN LIGHT SURFACE
        ================================================== */

        .st-key-sales_order_history_section {{
            margin: 1.1rem 0 1.65rem;
            padding: 1.25rem 1.35rem 1.35rem;
            border: 1px solid #D9E8EC;
            border-radius: 18px;
            background: #FFFFFF;
            box-shadow: 0 10px 28px rgba(5, 57, 70, 0.055);
            color: {TEXT};
            font-family: inherit !important;
        }}

        /* Keep Order History typography consistent with the rest of the app. */
        .st-key-sales_order_history_section,
        .st-key-sales_order_history_section *,
        .st-key-sales_order_history_section [data-baseweb],
        .st-key-sales_order_history_section [data-testid="stMetric"] * {{
            font-family: inherit !important;
        }}

        /* Streamlit's dataframe uses Glide Data Grid for canvas text. */
        .st-key-sales_order_history_section [data-testid="stDataFrame"] {{
            --gdg-font-family: inherit;
            --gdg-font-style: normal;
            font-family: inherit !important;
        }}

        .st-key-sales_order_history_section [data-testid="stWidgetLabel"] p,
        .st-key-sales_order_history_section label,
        .st-key-sales_order_history_section [data-testid="stMetricLabel"],
        .st-key-sales_order_history_section [data-testid="stMetricValue"],
        .st-key-sales_order_history_section [data-testid="stMetricDelta"] {{
            color: {TEXT} !important;
        }}

        .st-key-sales_order_history_section [data-baseweb="select"] > div,
        .st-key-sales_order_history_section [data-baseweb="input"] > div,
        .st-key-sales_order_history_section input {{
            background: #F8FBFC !important;
            color: {TEXT} !important;
            border-color: #D6E6EA !important;
            border-radius: 10px !important;
        }}

        .st-key-sales_order_history_section [data-baseweb="select"] *,
        .st-key-sales_order_history_section input::placeholder {{
            color: {TEXT} !important;
            -webkit-text-fill-color: {TEXT} !important;
        }}

        .st-key-sales_order_history_section [data-testid="stMetric"] {{
            padding: 0.8rem 0.9rem;
            border: 1px solid #E1ECEF;
            border-radius: 12px;
            background: #F8FBFC;
        }}

        .st-key-sales_order_history_section [data-testid="stDataFrame"] {{
            border: 1px solid #E0EAED;
            border-radius: 12px;
            overflow: hidden;
            color-scheme: light;
        }}

        .st-key-sales_order_history_section [data-testid="stCaptionContainer"] p {{
            color: #617982 !important;
            font-size: 0.72rem;
            line-height: 1.45;
        }}


        /* ==================================================
           CHARTS
        ================================================== */

        .sales-chart-grid {{
            display: grid;

            grid-template-columns:
                1fr 1fr;

            gap: 18px;

            margin-bottom: 18px;
        }}

        .sales-chart-card {{
            min-width: 0;

            background: #FFFFFF;

            border:
                1px solid
                #E0EAED;

            border-radius: 18px;

            box-shadow:
                0 10px 28px
                rgba(5,57,70,0.06);

            overflow: hidden;
        }}

        .sales-chart-header {{
            display: flex;

            align-items: center;
            justify-content: space-between;

            min-height: 62px;

            padding:
                14px
                18px
                10px;

            border-bottom:
                1px solid
                #EDF2F3;
        }}

        .sales-chart-title {{
            color: {TEXT};

            font-size: 0.96rem;
            font-weight: 800;

            letter-spacing: -0.02em;
        }}

        .sales-chart-description {{
            color: #71878E;

            font-size: 0.67rem;

            margin-top: 3px;
        }}

        .sales-chart-badge {{
            padding:
                6px
                9px;

            border-radius: 8px;

            background: #E8F7F9;

            color: #087C8A;

            font-size: 0.61rem;
            font-weight: 800;
        }}


        /* ==================================================
           RESPONSIVE
        ================================================== */

        @media (max-width: 900px) {{

            .sales-kpi-strip {{
                grid-template-columns:
                    repeat(
                        2,
                        minmax(0, 1fr)
                    );
            }}

            .sales-kpi {{
                border: 1px solid #E1ECEF;
            }}

            .sales-order-kpi-strip {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}

            .sales-chart-grid {{
                grid-template-columns: 1fr;
            }}
        }}

        @media (max-width: 650px) {{

            [data-testid="stMainBlockContainer"] {{
                padding-left: 0.65rem;
                padding-right: 0.65rem;
            }}

            .sales-hero {{
                min-height: 150px;
                padding: 1.4rem 1.2rem;
            }}

            .sales-hero-title {{
                font-size: 1.75rem;
            }}

            .sales-hero-description {{
                font-size: 0.74rem;
            }}

            .sales-floating-home {{
                left: 12px;
                bottom: 14px;
                min-height: 44px;
                padding-right: 13px;
            }}

            .sales-kpi-strip,
            .sales-order-kpi-strip {{
                grid-template-columns: 1fr;
            }}
        }}

        </style>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# CHART HELPERS
# ============================================================

def _chart_layout(
    height: int = 285,
) -> dict[str, Any]:
    """Return shared Plotly styling."""

    return {
        "height": height,
        "margin": {
            "l": 48,
            "r": 22,
            "t": 16,
            "b": 42,
        },
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {
            "family": "Arial, sans-serif",
            "size": 10,
            "color": TEXT,
        },
        "showlegend": False,
    }


def _empty_figure(
    message: str,
    height: int = 285,
) -> go.Figure:
    """Create a readable empty chart."""

    figure = go.Figure()

    figure.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": MUTED,
        },
    )

    layout = _chart_layout(height)

    figure.update_layout(
        **layout,
        xaxis={"visible": False},
        yaxis={"visible": False},
    )

    return figure


# ============================================================
# SECTION HEADING
# ============================================================

def render_section_heading(
    eyebrow: str,
    title: str,
    description: str,
    icon: str,
    dark: bool = False,
) -> None:
    """Render a dashboard section heading."""

    section_class = (
        " dark"
        if dark
        else ""
    )

    html = (
        f'<div class="sales-section-heading{section_class}">'
        f'<div class="sales-section-icon">{icon}</div>'
        '<div>'
        f'<div class="sales-section-eyebrow">'
        f'{eyebrow}'
        '</div>'
        f'<div class="sales-section-title">'
        f'{title}'
        '</div>'
        f'<div class="sales-section-description">'
        f'{description}'
        '</div>'
        '</div>'
        '</div>'
    )

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


# ============================================================
# HERO + KPIs
# ============================================================

def render_header(
    latest_date: pd.Timestamp | None,
) -> None:
    """Render the Sales Performance hero."""

    date_text = (
        latest_date.strftime("%d %b %Y")
        if latest_date is not None
        else "No sales date available"
    )

    html = (
        '<section class="sales-hero">'

        '<div class="sales-hero-ring" '
        'style="'
        'width:330px;'
        'height:330px;'
        'right:-100px;'
        'bottom:-205px;'
        '"></div>'

        '<div class="sales-hero-ring" '
        'style="'
        'width:460px;'
        'height:460px;'
        'right:-165px;'
        'bottom:-285px;'
        'opacity:.62;'
        '"></div>'

        '<div class="sales-hero-ring" '
        'style="'
        'width:190px;'
        'height:190px;'
        'right:80px;'
        'top:-110px;'
        'opacity:.50;'
        '"></div>'

        '<div class="sales-hero-content">'

        '<div class="sales-hero-eyebrow">'
        'Sales Performance'
        '</div>'

        '<div class="sales-hero-title">'
        'Track revenue.<br>'
        'Understand what drives performance.'
        '</div>'

        '<div class="sales-hero-description">'
        'Monitor revenue, sales velocity, growth and the factors '
        'shaping business performance over time.'
        '</div>'

        '</div>'

        '<div class="sales-hero-asof">'
        'Data as of:'
        f'<strong>{date_text}</strong>'
        '</div>'

        '</section>'
    )

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


def render_kpis(
    sales: pd.DataFrame,
    transactions: pd.DataFrame | None = None,
) -> None:
    """Render executive KPIs using revenue after returns."""

    revenue_transactions = (
        transactions
        if transactions is not None
        else sales
    )
    total_revenue = safe_float(
        revenue_transactions["amount"].sum()
    )

    total_orders = float(
        sales["invoice"].nunique()
    )

    average_order_value = (
        total_revenue / total_orders
        if total_orders > 0
        else 0.0
    )

    sales_velocity = 0.0

    if not revenue_transactions.empty:
        first_date = revenue_transactions["posting_date"].min()
        last_date = revenue_transactions["posting_date"].max()

        if (
            not pd.isna(first_date)
            and not pd.isna(last_date)
        ):
            day_count = max(
                int(
                    (
                        last_date
                        - first_date
                    ).days
                ) + 1,
                1,
            )

            sales_velocity = (
                total_revenue
                / day_count
            )

    monthly = (
        revenue_transactions.assign(
            month=revenue_transactions["posting_date"]
            .dt.to_period("M")
        )
        .groupby(
            "month",
            as_index=False,
        )["amount"]
        .sum()
        .sort_values(
            by="month"
        )  # type: ignore[call-overload]
    )

    growth_rate = 0.0

    if len(monthly) >= 2:
        previous = safe_float(
            monthly.iloc[-2]["amount"]
        )

        current = safe_float(
            monthly.iloc[-1]["amount"]
        )

        if previous != 0:
            growth_rate = (
                (current - previous)
                / abs(previous)
                * 100.0
            )

    # Header (title/description) for the executive KPI block.
    st.markdown(
        '<div class="sales-executive-summary">'
        '<div class="sales-executive-kicker">Revenue</div>'
        '<div class="sales-executive-title">Executive KPIs</div>'
        '<div class="sales-executive-description">'
        'A quick view of revenue scale, order value, '
        'sales velocity and growth.'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    kpi_columns = st.columns(
        5,
        gap="small",
    )

    # ----- Total Revenue: normal KPI card -----
    with kpi_columns[0]:
        st.markdown(
            '<div class="sales-kpi">'
            '<div class="sales-kpi-label">'
            'NET REVENUE'
            '</div>'
            '<div class="sales-kpi-value">'
            f'{format_currency(total_revenue)}'
            '</div>'
            '<div class="sales-kpi-note">'
            'Sales revenue after returns'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # ----- Other four KPIs remain HTML cards -----
    other_metrics = [
        (
            "TOTAL ORDERS",
            format_number(total_orders),
            "Distinct sales invoices",
        ),
        (
            "AVG ORDER VALUE",
            format_currency(average_order_value),
            "Revenue per order",
        ),
        (
            "SALES VELOCITY",
            (
                f"{format_currency(sales_velocity)}"
                " / day"
            ),
            "Average revenue per active day",
        ),
        (
            "GROWTH RATE",
            f"{growth_rate:+.2f}%",
            "Latest month vs previous month",
        ),
    ]

    for column, (label, value, note) in zip(
        kpi_columns[1:],
        other_metrics,
    ):
        with column:
            st.markdown(
                '<div class="sales-kpi">'
                f'<div class="sales-kpi-label">'
                f'{label}'
                '</div>'
                f'<div class="sales-kpi-value">'
                f'{value}'
                '</div>'
                f'<div class="sales-kpi-note">'
                f'{note}'
                '</div>'
                '</div>',
                unsafe_allow_html=True,
            )


def render_monthly_order_history(
    sales: pd.DataFrame,
) -> None:
    """Render monthly invoice history with expandable line-item details."""

    st.markdown(
        '<div class="sales-drilldown-header">'
        '<div class="sales-drilldown-kicker">TRANSACTION TRACEABILITY</div>'
        '<div class="sales-drilldown-title">Monthly Order History</div>'
        '<div class="sales-drilldown-description">'
        'Choose a month and year to inspect invoices and verify the '
        'revenue total against individual transactions.'
        '</div></div>',
        unsafe_allow_html=True,
    )

    if sales.empty or "posting_date" not in sales.columns:
        st.info("No invoice history is available for the current selection.")
        return

    history = sales.copy()
    history["posting_date"] = pd.to_datetime(
        history["posting_date"],
        errors="coerce",
    )
    history = history.dropna(subset=["posting_date", "invoice"]).copy()
    if history.empty:
        st.info("No dated invoices are available for the current selection.")
        return

    history["invoice"] = history["invoice"].astype("string").str.strip()
    history = history[history["invoice"].notna() & history["invoice"].ne("")]
    if history.empty:
        st.info("No valid invoice numbers are available.")
        return

    history["year"] = history["posting_date"].dt.year
    history["month"] = history["posting_date"].dt.month
    year_values = sorted(
        {int(value) for value in history["year"].dropna().tolist()},
        reverse=True,
    )
    if not year_values:
        st.info("No invoice dates are available.")
        return

    selector_columns = st.columns(2)
    with selector_columns[0]:
        selected_year = st.selectbox(
            "Year",
            options=year_values,
            key="sales_order_history_year",
        )

    available_months = sorted(
        {
            int(value)
            for value in history.loc[
                history["year"] == selected_year, "month"
            ].dropna().tolist()
        }
    )
    month_labels = {
        month: pd.Timestamp(
            year=int(selected_year), month=month, day=1
        ).strftime("%B")
        for month in available_months
    }
    with selector_columns[1]:
        selected_month = st.selectbox(
            "Month",
            options=available_months,
            format_func=lambda value: month_labels[int(value)],
            key="sales_order_history_month",
        )

    monthly = history.loc[
        (history["year"] == selected_year)
        & (history["month"] == selected_month)
    ].copy()
    if monthly.empty:
        st.info("No invoices found for this month.")
        return

    search_value = st.text_input(
        "Search invoice or customer",
        placeholder="Enter an invoice number or customer name",
        key="sales_order_history_search",
    ).strip().casefold()

    invoice_records: list[dict[str, Any]] = []
    for invoice_number, invoice_rows in monthly.groupby(
        "invoice", sort=False, dropna=True
    ):
        amount = safe_float(invoice_rows["amount"].sum())
        has_complete_total = (
            "total_amount" in invoice_rows.columns
            and invoice_rows["total_amount"].notna().all()
        )
        total_amount: float | None = (
            safe_float(invoice_rows["total_amount"].sum())
            if has_complete_total
            else None
        )
        tax = (
            safe_float(invoice_rows["total_tax"].sum())
            if "total_tax" in invoice_rows.columns
            else 0.0
        )
        customers = invoice_rows["customer"].dropna().astype(str).unique()
        dates = invoice_rows["posting_date"].dropna()
        invoice_records.append(
            {
                "Invoice": str(invoice_number),
                "Date": dates.min().strftime("%d %b %Y") if not dates.empty else "",
                "Customer": ", ".join(customers[:2]) if len(customers) else "Unspecified",
                "Items": int(len(invoice_rows)),
                "Revenue (excl. tax)": amount,
                "Tax": tax,
                "Invoice Total": total_amount,
                "_rows": invoice_rows,
            }
        )

    if search_value:
        invoice_records = [
            record for record in invoice_records
            if search_value in record["Invoice"].casefold()
            or search_value in record["Customer"].casefold()
        ]

    invoice_records.sort(
        key=lambda record: record["Date"],
        reverse=True,
    )
    if not invoice_records:
        st.info("No invoices match your search.")
        return

    visible_revenue = sum(
        safe_float(record["Revenue (excl. tax)"])
        for record in invoice_records
    )
    complete_total_records = [
        record for record in invoice_records
        if record["Invoice Total"] is not None
    ]
    visible_total = sum(
        safe_float(record["Invoice Total"])
        for record in complete_total_records
    )
    order_kpis = [
        ("INVOICES", format_number(float(len(invoice_records))), "Invoices in selected month"),
        ("REVENUE (EXCL. TAX)", format_currency(visible_revenue), "Tax-exclusive invoice value"),
        ("INVOICE TOTAL", format_currency(visible_total), "Tax-inclusive total where available"),
    ]
    order_kpi_cards = "".join(
        (
            '<div class="sales-order-kpi">'
            f'<div class="sales-order-kpi-label">{label}</div>'
            f'<div class="sales-order-kpi-value">{value}</div>'
            f'<div class="sales-order-kpi-note">{note}</div>'
            '</div>'
        )
        for label, value, note in order_kpis
    )
    st.markdown(
        f'<div class="sales-order-kpi-strip">{order_kpi_cards}</div>',
        unsafe_allow_html=True,
    )

    st.caption(
        "Reconciliation uses the same tax-exclusive Amount field as Total Revenue. "
        "Tax-inclusive invoice totals are shown only when every line has an ERP "
        "Total value. The figures reflect the current category filter and search."
    )

    table_rows = [
        {
            key: value
            for key, value in record.items()
            if not key.startswith("_")
        }
        for record in invoice_records
    ]
    display_table = pd.DataFrame(table_rows)
    for column in ("Revenue (excl. tax)", "Tax", "Invoice Total"):
        if column in display_table.columns:
            display_table[column] = display_table[column].map(
                lambda value: (
                    format_currency(safe_float(value))
                    if value is not None and not pd.isna(value)
                    else "Unavailable"
                )
            )
    st.caption("Select an invoice row to view its individual line items.")
    table_event = st.dataframe(
        display_table,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="sales_order_history_table",
    )

    # Streamlit's dataframe selection state is a TypedDict whose
    # `selection` and `rows` keys are optional. Use `.get()` so Pylance
    # and runtime both handle an unselected table safely.
    selection_state = table_event.get("selection")
    selected_rows = (
        selection_state.get("rows", [])
        if selection_state is not None
        else []
    )
    if selected_rows:
        selected_index = int(selected_rows[0])
        if 0 <= selected_index < len(invoice_records):
            selected_record = invoice_records[selected_index]
            invoice_rows = selected_record["_rows"]
            invoice_total = selected_record["Invoice Total"]
            total_text = (
                format_currency(safe_float(invoice_total))
                if invoice_total is not None
                else "Unavailable"
            )
            st.markdown(
                f'**Invoice details: {selected_record["Invoice"]}**'
            )
            st.caption(
                f'{selected_record["Customer"]} · '
                f'{selected_record["Date"]} · Invoice total: {total_text}'
            )

            detail_columns = [
                column
                for column in (
                    "item_code",
                    "item_name",
                    "stock_qty",
                    "rate",
                    "discount_percent",
                    "amount",
                    "total_tax",
                    "total_amount",
                )
                if column in invoice_rows.columns
            ]
            if not detail_columns:
                st.info("Line-item details are not available in this database.")
            else:
                details = invoice_rows[detail_columns].copy()
                details = details.rename(
                    columns={
                        "item_code": "Item Code",
                        "item_name": "Product",
                        "stock_qty": "Quantity",
                        "rate": "Rate",
                        "discount_percent": "Discount %",
                        "amount": "Line Amount",
                        "total_tax": "Tax",
                        "total_amount": "Line Total",
                    }
                )
                for amount_column in ("Line Amount", "Tax", "Line Total", "Rate"):
                    if amount_column in details.columns:
                        details[amount_column] = details[amount_column].map(
                            lambda value: (
                                format_currency(safe_float(value))
                                if value is not None and not pd.isna(value)
                                else "Unavailable"
                            )
                        )
                st.dataframe(
                    details,
                    use_container_width=True,
                    hide_index=True,
                            )


def render_revenue_breakdown(
    sales: pd.DataFrame,
) -> None:
    """Render the revenue breakdown drilldown tabs."""

    st.markdown(
        '<div class="sales-drilldown-header">'
        '<div class="sales-drilldown-kicker">'
        'Revenue Breakdown'
        '</div>'
        '<div class="sales-drilldown-title">'
        'Where is revenue coming from?'
        '</div>'
        '<div class="sales-drilldown-description">'
        'Top contributors by category, region, '
        'customer and product for the current '
        'selection.'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    dimensions = [
        ("Category", "item_group"),
        ("Region", "place_of_supply"),
        ("Customer", "customer"),
        ("Product", "item_name"),
    ]

    tabs = st.tabs(
        [label for label, _ in dimensions]
    )

    for tab, (label, column_name) in zip(
        tabs,
        dimensions,
    ):
        with tab:
            if column_name not in sales.columns:
                st.info(
                    f"{label} data is not available."
                )
                continue

            contributors = sales.dropna(
                subset=[column_name]
            ).copy()

            if contributors.empty:
                st.info(
                    f"No {label.lower()} are available "
                    "for this selection."
                )
                continue

            summary = (
                contributors.groupby(
                    column_name,
                    as_index=False,
                )
                .agg(
                    Revenue=("amount", "sum"),
                    Orders=("invoice", "nunique"),
                )
                .sort_values(
                    "Revenue",
                    ascending=False,
                )
                .head(10)
            )

            total = safe_float(
                sales["amount"].sum()
            )

            summary["Revenue Share"] = (
                summary["Revenue"].map(
                    lambda value: (
                        f"{safe_float(value) / total:.1%}"
                        if total != 0
                        else "0.0%"
                    )
                )
            )

            summary["Revenue"] = (
                summary["Revenue"].map(
                    format_currency
                )
            )

            st.dataframe(
                summary,
                use_container_width=True,
                hide_index=True,
            )

    if st.button(
        "Close revenue breakdown",
        key="close_revenue_drilldown",
    ):
        st.session_state[
            "sales_revenue_drilldown_open"
        ] = False
        st.rerun()


# ============================================================
# REVENUE OVER TIME
# ============================================================

def render_revenue_over_time(
    timeseries_engine: TimeSeriesEngine,
    sales: pd.DataFrame,
) -> None:
    """Render daily revenue."""

    daily = pd.DataFrame()

    if not sales.empty:
        daily = (
            sales.assign(
                Date=sales["posting_date"]
                .dt.normalize()
            )
            .groupby(
                "Date",
                as_index=False,
            )["amount"]
            .sum()
            .rename(
                columns={
                    "amount": "Revenue"
                }
            )  # type: ignore[call-overload]
        )
    else:
        try:
            daily = (
                timeseries_engine
                .daily_sales()
            )
        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            daily = pd.DataFrame()

    figure = _daily_revenue_figure(
        daily
    )

    st.markdown(
        '<article class="sales-chart-card">'
        '<div class="sales-chart-header">'
        '<div>'
        '<div class="sales-chart-title">'
        'Revenue Over Time'
        '</div>'
        '<div class="sales-chart-description">'
        'Daily revenue trend'
        '</div>'
        '</div>'
        '<div class="sales-chart-badge">'
        'Daily'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.plotly_chart(
        figure,
        use_container_width=True,
        config={
            "displayModeBar": False
        },
    )

    st.markdown(
        '</article>',
        unsafe_allow_html=True,
    )


def _daily_revenue_figure(
    daily: pd.DataFrame,
) -> go.Figure:
    """Build the daily revenue figure."""

    date_column = next(
        (
            column
            for column in (
                "Date",
                "date",
            )
            if column in daily.columns
        ),
        None,
    )

    revenue_column = next(
        (
            column
            for column in (
                "Revenue",
                "revenue",
            )
            if column in daily.columns
        ),
        None,
    )

    if (
        date_column is None
        or revenue_column is None
    ):
        return _empty_figure(
            "Daily revenue data is not available."
        )

    plot = daily.copy()

    plot[date_column] = pd.to_datetime(
        plot[date_column],
        errors="coerce",
    )

    plot[revenue_column] = pd.to_numeric(
        plot[revenue_column],
        errors="coerce",
    ).fillna(0.0)

    plot = plot.dropna(
        subset=[date_column],
    ).sort_values(
        by=date_column
    )  # type: ignore[call-overload]

    if plot.empty:
        return _empty_figure(
            "Daily revenue data is not available."
        )

    figure = go.Figure(
        go.Scatter(
            x=plot[date_column],
            y=plot[revenue_column],
            mode="lines",
            line={
                "color": AQUA,
                "width": 2.5,
            },
            fill="tozeroy",
            fillcolor=(
                "rgba(17,175,193,0.12)"
            ),
            hovertemplate=(
                "<b>%{x|%d %b %Y}</b><br>"
                "Revenue: ₹%{y:,.0f}"
                "<extra></extra>"
            ),
        )
    )

    figure.update_layout(
        **_chart_layout(300)
    )

    figure.update_xaxes(
        showgrid=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": AXIS_LIGHT,
        },
        tickformat="%b %d",
        nticks=7,
    )

    figure.update_yaxes(
        showgrid=True,
        gridcolor=GRID_DARK,
        gridwidth=1,
        zeroline=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": AXIS_LIGHT,
        },
        tickprefix="₹",
        tickformat=",.0f",
    )

    return figure


# ============================================================
# REVENUE BY TIME PERIOD
# ============================================================

def render_revenue_by_period(
    timeseries_engine: TimeSeriesEngine,
    sales: pd.DataFrame,
) -> None:
    """Render monthly revenue."""

    monthly = pd.DataFrame()

    if not sales.empty:
        monthly = (
            sales.assign(
                Month=sales["posting_date"]
                .dt.to_period("M")
                .astype(str)
            )
            .groupby(
                "Month",
                as_index=False,
            )["amount"]
            .sum()
            .rename(
                columns={
                    "amount": "Revenue"
                }
            )  # type: ignore[call-overload]
        )
    else:
        try:
            monthly = (
                timeseries_engine
                .monthly_sales()
            )
        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            monthly = pd.DataFrame()

    figure = _monthly_revenue_figure(
        monthly
    )

    st.markdown(
        '<article class="sales-chart-card">'
        '<div class="sales-chart-header">'
        '<div>'
        '<div class="sales-chart-title">'
        'Revenue by Time Period'
        '</div>'
        '<div class="sales-chart-description">'
        'Compare performance across monthly periods'
        '</div>'
        '</div>'
        '<div class="sales-chart-badge">'
        'Monthly'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.plotly_chart(
        figure,
        use_container_width=True,
        config={
            "displayModeBar": False
        },
    )

    st.markdown(
        '</article>',
        unsafe_allow_html=True,
    )


def _monthly_revenue_figure(
    monthly: pd.DataFrame,
) -> go.Figure:
    """Build the monthly revenue figure."""

    if monthly.empty:
        return _empty_figure(
            "Monthly revenue data is not available."
        )

    period_column = next(
        (
            column
            for column in (
                "Month",
                "month",
            )
            if column in monthly.columns
        ),
        None,
    )

    revenue_column = next(
        (
            column
            for column in (
                "Revenue",
                "revenue",
            )
            if column in monthly.columns
        ),
        None,
    )

    if (
        period_column is None
        or revenue_column is None
    ):
        return _empty_figure(
            "Monthly revenue data is not available."
        )

    plot = monthly.copy()

    plot[revenue_column] = pd.to_numeric(
        plot[revenue_column],
        errors="coerce",
    ).fillna(0.0)

    plot = plot.tail(12)

    labels = [
        str(value)[:7]
        for value in plot[
            period_column
        ].tolist()
    ]

    values = [
        safe_float(value)
        for value in plot[
            revenue_column
        ].tolist()
    ]

    bar_colors = [
        (
            DEEP_OCEAN
            if index == len(values) - 1
            else AQUA_LIGHT
        )
        for index in range(
            len(values)
        )
    ]

    figure = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker_color=bar_colors,
            text=[
                format_currency(value)
                for value in values
            ],
            textposition="outside",
            textfont={
                "family": "Arial, sans-serif",
                "size": 11,
                "color": "#FFFFFF",
            },
            cliponaxis=False,
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Revenue: ₹%{y:,.0f}"
                "<extra></extra>"
            ),
        )
    )

    chart_layout = _chart_layout(300)

    chart_layout["margin"] = {
        "l": 48,
        "r": 18,
        "t": 28,
        "b": 46,
    }

    figure.update_layout(
        **chart_layout
    )

    figure.update_xaxes(
        showgrid=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": AXIS_LIGHT,
        },
        ticks="outside",
        tickcolor="rgba(216,245,247,0.75)",
    )

    figure.update_yaxes(
        showgrid=True,
        gridcolor=GRID_DARK,
        gridwidth=1,
        zeroline=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": AXIS_LIGHT,
        },
        tickprefix="₹",
        tickformat=",.0f",
    )

    return figure


# ============================================================
# CATEGORY + REGION
# ============================================================

def render_category_and_region(
    sales: pd.DataFrame,
    regional_engine: RegionalEngine,
) -> None:
    """Render category contribution and regional revenue."""

    category_figure = _category_figure(
        sales
    )

    region_figure = _region_figure(
        regional_engine,
        sales,
    )

    st.markdown(
        '<div class="sales-chart-grid">',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<article class="sales-chart-card">'
        '<div class="sales-chart-header">'
        '<div>'
        '<div class="sales-chart-title">'
        'Revenue by Category'
        '</div>'
        '<div class="sales-chart-description">'
        'Top 10 categories by revenue contribution'
        '</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.plotly_chart(
        category_figure,
        use_container_width=True,
        config={
            "displayModeBar": False
        },
    )

    st.markdown(
        '</article>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<article class="sales-chart-card">'
        '<div class="sales-chart-header">'
        '<div>'
        '<div class="sales-chart-title">'
        'Revenue by Region'
        '</div>'
        '<div class="sales-chart-description">'
        'Top performing regions'
        '</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.plotly_chart(
        region_figure,
        use_container_width=True,
        config={
            "displayModeBar": False
        },
    )

    st.markdown(
        '</article>'
        '</div>',
        unsafe_allow_html=True,
    )


def _category_figure(
    sales: pd.DataFrame,
) -> go.Figure:
    """Build the clean Top-10 revenue-by-category donut."""

    if sales.empty:
        return _empty_figure(
            "Category revenue is not available.",
            390,
        )

    grouped = (
        sales.dropna(subset=["item_group"])
        .groupby("item_group", as_index=False)["amount"]
        .sum()
        .sort_values(
            by="amount",
            ascending=False,
        )  # type: ignore[call-overload]
        .head(10)
    )

    if grouped.empty:
        return _empty_figure(
            "Category revenue is not available.",
            390,
        )

    category_names = grouped["item_group"].astype(str).tolist()
    category_values = [
        safe_float(value)
        for value in grouped["amount"].tolist()
    ]

    top_10_revenue = sum(category_values)
    total_revenue = safe_float(sales["amount"].sum())
    top_10_share = (
        top_10_revenue / total_revenue * 100.0
        if total_revenue > 0
        else 0.0
    )

    legend_labels = [
        (
            f"{name}  •  "
            f"{value / total_revenue * 100:.1f}%"
        )
        if total_revenue > 0
        else name
        for name, value in zip(
            category_names,
            category_values,
        )
    ]

    figure = go.Figure(
        go.Pie(
            labels=legend_labels,
            customdata=category_names,
            values=category_values,
            hole=0.64,
            textinfo="none",
            sort=False,
            direction="clockwise",
            domain={
                "x": [0.28, 0.66],
                "y": [0.08, 0.94],
            },
            marker={
                "colors": [
                    DEEP_OCEAN,
                    AQUA,
                    "#35BFCB",
                    "#74D3D9",
                    "#8FDCE1",
                    "#B8E9ED",
                    "#CBECEF",
                    "#DDEFF1",
                    "#78B9E8",
                    "#4D9FDD",
                ],
                "line": {
                    "color": WHITE,
                    "width": 2,
                },
            },
            hovertemplate=(
                "<b>%{customdata}</b><br>"
                "Revenue: ₹%{value:,.0f}<br>"
                "Share: %{percent}"
                "<extra></extra>"
            ),
        )
    )

    figure.update_layout(
        height=390,
        margin={
            "l": 8,
            "r": 8,
            "t": 8,
            "b": 8,
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={
            "family": "Arial, sans-serif",
            "size": 10,
            "color": TEXT,
        },
        showlegend=True,
        legend={
            "orientation": "v",
            "x": 0.72,
            "xanchor": "left",
            "y": 0.50,
            "yanchor": "middle",
            "font": {
                "family": "Arial, sans-serif",
                "size": 10,
                "color": TEXT,
            },
            "bgcolor": "rgba(255,255,255,0)",
            "borderwidth": 0,
            "itemsizing": "constant",
            "tracegroupgap": 2,
        },
        shapes=[
            {
                "type": "rect",
                "xref": "paper",
                "yref": "paper",
                "x0": 0.035,
                "x1": 0.285,
                "y0": 0.035,
                "y1": 0.300,
                "line": {
                    "color": "#D6E7EA",
                    "width": 1,
                },
                "fillcolor": "#FFFFFF",
                "layer": "below",
            },
        ],
        annotations=[
            {
                "text": "TOP 10 CATEGORY REVENUE",
                "x": 0.050,
                "y": 0.265,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "yanchor": "top",
                "showarrow": False,
                "font": {
                    "family": "Arial Black, Arial, sans-serif",
                    "size": 10,
                    "color": "#008FA3",
                },
            },
            {
                "text": format_currency(top_10_revenue),
                "x": 0.050,
                "y": 0.180,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "yanchor": "top",
                "showarrow": False,
                "font": {
                    "family": "Arial Black, Arial, sans-serif",
                    "size": 18,
                    "color": "#082F3A",
                },
            },
            {
                "text": f"{top_10_share:.1f}% of total revenue",
                "x": 0.050,
                "y": 0.095,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "yanchor": "top",
                "showarrow": False,
                "font": {
                    "family": "Arial, sans-serif",
                    "size": 9,
                    "color": "#617982",
                },
            },
        ],
    )

    return figure


# ============================================================
# REGION FIGURE
# ============================================================

def _region_figure(
    regional_engine: RegionalEngine,
    sales: pd.DataFrame,
) -> go.Figure:
    """Build the top-region revenue bars."""

    summary = pd.DataFrame()

    if not sales.empty:
        summary = (
            sales.dropna(
                subset=["place_of_supply"]
            )
            .groupby(
                "place_of_supply",
                as_index=False,
            )["amount"]
            .sum()
            .rename(
                columns={
                    "place_of_supply": "Region",
                    "amount": "Revenue",
                }
            )  # type: ignore[call-overload]
            .sort_values(
                by="Revenue",
                ascending=False,
            )
            .head(5)
        )
    else:
        try:
            summary = (
                regional_engine
                .top_regions_by_revenue(5)
            )
        except (
            AttributeError,
            KeyError,
            TypeError,
            ValueError,
        ):
            summary = pd.DataFrame()

    if summary.empty:
        return _empty_figure(
            "Regional revenue is not available.",
            330,
        )

    region_column = next(
        (
            column
            for column in (
                "Region",
                "region",
            )
            if column in summary.columns
        ),
        None,
    )

    revenue_column = next(
        (
            column
            for column in (
                "Revenue",
                "revenue",
            )
            if column in summary.columns
        ),
        None,
    )

    if (
        region_column is None
        or revenue_column is None
    ):
        return _empty_figure(
            "Regional revenue is not available.",
            330,
        )

    plot = summary.copy()

    plot[revenue_column] = pd.to_numeric(
        plot[revenue_column],
        errors="coerce",
    ).fillna(0.0)

    plot = plot.sort_values(
        by=revenue_column,
        ascending=True,
    )  # type: ignore[call-overload]

    values = [
        safe_float(value)
        for value in plot[
            revenue_column
        ].tolist()
    ]

    labels = [
        str(value)
        for value in plot[
            region_column
        ].tolist()
    ]

    figure = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=AQUA,
            text=[
                format_currency(value)
                for value in values
            ],
            textposition="outside",
            textfont={
                "family": "Arial, sans-serif",
                "size": 10,
                "color": TEXT,
            },
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Revenue: ₹%{x:,.0f}"
                "<extra></extra>"
            ),
        )
    )

    figure.update_layout(
        height=330,
        margin={
            "l": 72,
            "r": 76,
            "t": 18,
            "b": 44,
        },
        paper_bgcolor=(
            "rgba(0,0,0,0)"
        ),
        plot_bgcolor=(
            "rgba(0,0,0,0)"
        ),
        font={
            "family": "Arial, sans-serif",
            "size": 10,
            "color": TEXT,
        },
        showlegend=False,
    )

    figure.update_xaxes(
        showgrid=True,
        gridcolor="#DCEBED",
        gridwidth=1,
        zeroline=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": TEXT,
        },
        tickprefix="₹",
        tickformat=",.0f",
        ticks="outside",
        tickcolor="#9FBBC2",
        title_font={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": TEXT,
        },
    )

    figure.update_yaxes(
        showgrid=False,
        tickfont={
            "family": "Arial, sans-serif",
            "size": 11,
            "color": TEXT,
        },
        ticks="",
    )

    return figure


# ============================================================
# PUBLIC RENDER FUNCTION
# ============================================================

def render_sales_performance_dashboard(
    on_back: Callable[[], None] | None = None,
) -> None:
    """
    Render the expanded Sales Performance dashboard.
    """

    del on_back

    inject_sales_css()

    render_brand()
    render_navigation("sales")

    st.markdown(
        '<a href="?page=home" '
        'target="_self" '
        'class="sales-floating-home" '
        'aria-label="Back to Home">'
        '<span class="sales-floating-home-icon">'
        '⌂'
        '</span>'
        '<span class="sales-floating-home-text">'
        'BACK TO HOME'
        '</span>'
        '</a>',
        unsafe_allow_html=True,
    )

    # Load the unfiltered dataset once. The hero's "as of" date
    # should reflect the whole dataset, while KPIs and charts are
    # scoped by the category filter.
    raw_sales = _get_sales_dataframe()
    unfiltered_sales = _sales_only(raw_sales)

    latest_date: pd.Timestamp | None = None

    if not unfiltered_sales.empty:
        candidate = unfiltered_sales["posting_date"].max()

        if not pd.isna(candidate):
            latest_date = pd.Timestamp(
                candidate
            )

    st.markdown(
        '<div class="sales-performance-page">',
        unsafe_allow_html=True,
    )

    render_header(
        latest_date
    )

    # ----- Single, dashboard-scoped category filter -----
    # Positioned immediately below the hero. This is the ONLY
    # call to render_category_filter() in this module. The
    # shared key `selected_item_group` is defined inside
    # utils.category_filter and MUST NOT be changed — it is
    # what preserves the selection across tab navigation.
    selected_category = render_category_filter()

    # Normalize labels before filtering so approved aliases are treated
    # as one category. Use the selected value returned by the widget,
    # rather than relying on a second read of session state.
    normalized_sales = raw_sales.copy()
    if not normalized_sales.empty and "item_group" in normalized_sales.columns:
        normalized_sales["item_group"] = normalized_sales[
            "item_group"
        ].map(normalize_category)

    # Full dataset for Revenue Breakdown.
    # This section must remain independent of the category filter.
    all_sales = _sales_only(normalized_sales)

    if selected_category == "All Categories":
        category_sales = normalized_sales
    elif "item_group" in normalized_sales.columns:
        category_sales = normalized_sales.loc[
            normalized_sales["item_group"] == selected_category
        ].copy()
    else:
        category_sales = normalized_sales

    # Filter before aggregating KPIs or rendering charts.
    sales = _sales_only(category_sales)

    render_kpis(
        sales,
        _external_transactions(category_sales),
    )

    with st.container(key="sales_order_history_section"):
        render_monthly_order_history(sales)

    timeseries_engine = (
        TimeSeriesEngine()
    )

    regional_engine = (
        RegionalEngine()
    )

    with st.container(
        key="sales_revenue_section"
    ):
        render_section_heading(
            "Revenue Performance",
            "How is revenue moving?",
            (
                "Track daily movement and compare "
                "performance across monthly periods."
            ),
            "↗",
            dark=True,
        )

        st.markdown(
            '<div class="sales-chart-grid">',
            unsafe_allow_html=True,
        )

        render_revenue_over_time(
            timeseries_engine,
            sales,
        )

        render_revenue_by_period(
            timeseries_engine,
            sales,
        )

        st.markdown(
            '</div>',
            unsafe_allow_html=True,
        )

    with st.container(
        key="sales_breakdown_section"
    ):
        render_section_heading(
            "Revenue Breakdown",
            "Where is revenue coming from?",
            (
                "Explore overall category contribution and "
                "the regions generating the most revenue, "
                "across the entire sales dataset."
            ),
            "▥",
        )

        render_category_and_region(
            all_sales,
            regional_engine,
        )

    st.markdown(
        '</div>',
        unsafe_allow_html=True,
    )


def main() -> None:
    """Render the Sales Performance dashboard."""

    apply_theme(
        "AQVASTAR | Sales Performance"
    )

    render_sales_performance_dashboard()


if __name__ == "__main__":
    main()