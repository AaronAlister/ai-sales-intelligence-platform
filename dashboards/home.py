"""
AQVASTAR Sales Intelligence Platform.

Executive dashboard entry point.
"""

from __future__ import annotations

from textwrap import dedent

import streamlit as st

from dashboards.components.navigation import (
    render_brand,
    render_navigation,
)
from dashboards.components.theme import (
    AQUA,
    DEEP_OCEAN,
    OCEAN,
    SURFACE_DARK,
    apply_theme,
)

import hashlib
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd

from utils.formatters import format_indian_number

from database.db import get_connection
from database.etl_pipeline import (
    _incoming_business_key,
    _load_existing_record_counts,
    upload_excel,
)
from database.preprocessing import preprocess_data
from database.queries import SalesQueries
from database.validation import validate_data


# ============================================================
# HERO
# ============================================================


def render_hero() -> None:
    """Render the executive dashboard hero section."""

    hero_html = (
        '<section style="'
        "position:relative;"
        "overflow:hidden;"
        "min-height:410px;"
        "padding:3.8rem 3.6rem;"
        "margin-bottom:2.8rem;"
        "border-radius:18px;"
        f"background:"
        f"radial-gradient(circle at 88% 20%,"
        f"rgba(16,175,192,0.65),transparent 30%),"
        f"linear-gradient(120deg,"
        f"{DEEP_OCEAN} 0%,{OCEAN} 58%,#117F8D 100%);"
        "box-shadow:0 20px 60px rgba(6,59,73,0.16);"
        '">'

        '<div style="'
        "position:absolute;"
        "width:340px;"
        "height:340px;"
        "right:-70px;"
        "bottom:-190px;"
        "border:1px solid rgba(255,255,255,0.22);"
        "border-radius:50%;"
        '"></div>'

        '<div style="'
        "position:absolute;"
        "width:480px;"
        "height:480px;"
        "right:-140px;"
        "bottom:-260px;"
        "border:1px solid rgba(255,255,255,0.12);"
        "border-radius:50%;"
        '"></div>'

        '<div style="'
        "position:relative;"
        "max-width:720px;"
        "color:white;"
        '">'

        '<div style="'
        f"color:{AQUA};"
        "font-size:0.72rem;"
        "font-weight:800;"
        "letter-spacing:0.16em;"
        "text-transform:uppercase;"
        "margin-bottom:1.4rem;"
        '">'
        "Sales Intelligence Platform"
        "</div>"

        '<div style="'
        "font-size:clamp(3rem,5vw,5.4rem);"
        "line-height:0.92;"
        "font-weight:800;"
        "letter-spacing:-0.055em;"
        "margin-bottom:1.7rem;"
        '">'
        "Understand<br>"
        "What Drives<br>"
        "Your Business"
        "</div>"

        '<div style="'
        "max-width:560px;"
        "color:rgba(255,255,255,0.72);"
        "font-size:1rem;"
        "line-height:1.65;"
        '">'
        "A unified intelligence layer for revenue, "
        "customers, products, regions, pricing and "
        "business trends."
        "</div>"

        "</div>"
        "</section>"
    )

    st.markdown(
        hero_html,
        unsafe_allow_html=True,
    )



# ============================================================
# ASK AQVASTAR
# ============================================================


def _select_aqvastar_question(question: str) -> None:
    """Select a suggested question and queue it for processing."""
    st.session_state["aqvastar_question"] = question
    st.session_state["aqvastar_submit_pending"] = True
    st.session_state.pop("aqvastar_answer_result", None)
    st.session_state.pop("aqvastar_answer_error", None)


def render_ask_aqvastar() -> None:
    """Render Ask AQVASTAR and connect it to the AI orchestrator."""

    st.markdown(
        dedent(
            """
            <style>
            .st-key-aqvastar_ask_panel {
                margin: 0.2rem 0 2.8rem 0;
                padding: 1.5rem 1.6rem 1.35rem;
                border: 1px solid #CFE7EA;
                border-radius: 22px;
                background: linear-gradient(135deg, #FFFFFF 0%, #F2FAFB 100%);
                box-shadow: 0 10px 28px rgba(6, 59, 73, 0.05);
            }
            .aqv-ask-eyebrow {
                color: #078C9B;
                font-size: 0.72rem;
                font-weight: 800;
                letter-spacing: 0.13em;
                text-transform: uppercase;
                margin-bottom: 0.45rem;
            }
            .aqv-ask-title {
                color: #073F4A;
                font-size: 1.55rem;
                line-height: 1.25;
                font-weight: 780;
                letter-spacing: -0.025em;
                margin: 0;
            }
            .aqv-ask-copy {
                color: #607985;
                font-size: 0.94rem;
                margin-top: 0.4rem;
                margin-bottom: 0.9rem;
            }
            .st-key-aqvastar_ask_panel [data-testid="stTextInput"] input {
                border-color: #CFE1E5;
                border-radius: 11px;
                min-height: 2.8rem;
            }
            .st-key-aqvastar_ask_panel [data-testid="stFormSubmitButton"] button {
                background: #0AA7B5;
                color: #FFFFFF;
                border: 1px solid #0AA7B5;
                border-radius: 11px;
                min-height: 2.8rem;
                font-weight: 650;
            }
            .st-key-aqvastar_ask_panel [data-testid="stFormSubmitButton"] button:hover {
                background: #087F8C;
                border-color: #087F8C;
                color: #FFFFFF;
            }
            .aqv-suggestions-heading {
                display: flex;
                align-items: center;
                gap: 0.65rem;
                margin: 1.45rem 0 0.8rem;
                padding-bottom: 0.65rem;
                border-bottom: 1px solid #DCECEF;
            }
            .aqv-suggestions-badge {
                display: inline-flex;
                align-items: center;
                gap: 0.4rem;
                padding: 0.35rem 0.65rem;
                border: 1px solid #BFE5E9;
                border-radius: 7px;
                background: #E4F7F8;
                color: #087F8C;
                font-size: 0.72rem;
                font-weight: 800;
                letter-spacing: 0.08em;
                text-transform: uppercase;
            }
            .aqv-suggestions-help {
                color: #71858C;
                font-size: 0.82rem;
            }
            [class*="st-key-aqv_suggestion_card_"] {
                box-sizing: border-box !important;
                min-height: 4.25rem;
                padding: 0.35rem 0.75rem !important;
                border: 1px solid #C9E2E6 !important;
                border-radius: 12px !important;
                background: #FFFFFF !important;
                box-shadow: 0 3px 10px rgba(6, 59, 73, 0.06) !important;
                transition: background 150ms ease, border-color 150ms ease,
                    box-shadow 150ms ease, transform 150ms ease;
            }
            [class*="st-key-aqv_suggestion_card_"] [data-testid="stButton"] {
                width: 100%;
            }
            [class*="st-key-aqv_suggestion_card_"] [data-testid="stButton"] button {
                width: 100% !important;
                min-height: 3.2rem !important;
                padding: 0.45rem 0.35rem !important;
                justify-content: flex-start !important;
                text-align: left !important;
                white-space: normal !important;
                background: transparent !important;
                color: #245260 !important;
                border: none !important;
                box-shadow: none !important;
            }
            [class*="st-key-aqv_suggestion_card_"] [data-testid="stButton"] button p {
                width: 100%;
                margin: 0 !important;
                text-align: left !important;
                white-space: normal !important;
                line-height: 1.4 !important;
            }
            [class*="st-key-aqv_suggestion_card_"]:hover {
                background: #F1FBFC !important;
                border-color: #62C5CF !important;
                box-shadow: 0 6px 16px rgba(6, 125, 140, 0.12) !important;
                transform: translateY(-1px);
            }
            [class*="st-key-aqv_suggestion_card_"]:hover [data-testid="stButton"] button {
                color: #075B68 !important;
            }
            .st-key-aqvastar_answer_card {
                width: 100% !important;
                max-width: 100% !important;
                margin: 1.1rem 0 0 !important;
                padding: 1.2rem 0 0.35rem !important;
                box-sizing: border-box !important;
                border: none !important;
                border-top: 1px solid #DCECEF !important;
                border-radius: 0 !important;
                background: transparent !important;
                box-shadow: none !important;
                overflow-wrap: anywhere;
            }
            .aqv-answer-header {
                margin-bottom: 1.25rem;
                padding-bottom: 1rem;
                border-bottom: 1px solid #DCECEF;
            }
            .aqv-answer-kicker {
                display: inline-block;
                margin-bottom: 0.6rem;
                padding: 0.35rem 0.65rem;
                border: 1px solid #BFE5E9;
                border-radius: 7px;
                background: #E4F7F8;
                color: #087F8C;
                font-size: 0.72rem;
                font-weight: 800;
                letter-spacing: 0.09em;
            }
            .aqv-answer-title {
                margin: 0 !important;
                color: #073F4A !important;
                font-size: 1.6rem !important;
                font-weight: 760 !important;
            }
            .aqv-answer-subtitle {
                margin: 0.4rem 0 0;
                color: #607985;
                font-size: 0.9rem;
            }
            /* Keep technical information visually secondary and readable. */
            .st-key-aqvastar_answer_card [data-testid="stExpander"] {
                margin-top: 0.65rem;
                border: 1px solid #D5E7EA !important;
                border-radius: 10px !important;
                background: #F4FAFB !important;
                overflow: hidden;
            }
            .st-key-aqvastar_answer_card [data-testid="stExpander"] summary {
                background: #F4FAFB !important;
                color: #245260 !important;
            }
            .st-key-aqvastar_answer_card [data-testid="stExpander"] summary p,
            .st-key-aqvastar_answer_card [data-testid="stExpander"] summary span {
                color: #245260 !important;
                font-weight: 600 !important;
            }
            .st-key-aqvastar_answer_card [data-testid="stExpander"] summary:hover {
                background: #E8F5F7 !important;
            }
            .st-key-aqvastar_answer_card [data-testid="stExpander"] [data-testid="stJson"] {
                border-radius: 8px;
            }
            .st-key-aqvastar_answer_card [data-testid="stExpander"] pre {
                max-height: 24rem;
                overflow: auto;
            }
            .st-key-aqvastar_answer_card [data-testid="stAlert"] {
                margin-top: 0.75rem;
                border: 1px solid #E8D59A;
                border-radius: 10px;
                background: #FFF8E5;
                color: #654F16;
            }
            .st-key-aqvastar_answer_card [data-testid="stAlert"] p {
                color: #654F16 !important;
            }
            </style>
            """
        ),
        unsafe_allow_html=True,
    )

    with st.container(key="aqvastar_ask_panel", border=False):
        st.markdown(
            '<div class="aqv-ask-eyebrow">'
            'AI-POWERED SALES INTELLIGENCE</div>'
            '<div class="aqv-ask-title">'
            '✦ Ask AQVASTAR</div>'
            '<div class="aqv-ask-copy">'
            'Ask a question about your sales data and find out '
            'what to investigate next.</div>',
            unsafe_allow_html=True,
        )

        with st.form("aqvastar_question_form", clear_on_submit=False):
            input_col, button_col = st.columns([5, 1.25], gap="small")

            with input_col:
                question = st.text_input(
                    "Ask a question",
                    key="aqvastar_question",
                    placeholder=(
                        "e.g. Which products drove the change in revenue?"
                    ),
                    label_visibility="collapsed",
                )

            with button_col:
                submitted = st.form_submit_button(
                    "Ask AQVASTAR  →",
                    use_container_width=True,
                )

        st.markdown(
            '<div class="aqv-suggestions-heading">'
            '<span class="aqv-suggestions-badge">✦ Try asking</span>'
            '<span class="aqv-suggestions-help">'
            'Choose a question to get started</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        suggestions = [
            "Why did sales change this month?",
            "Which products generate the most revenue?",
            "Which customers have reduced their purchases?",
            "How are discounts affecting sales?",
            "How much tax was collected, split by CGST, SGST and IGST?",
            "What is revenue before tax versus after tax?",
            "Which customer groups generate the most revenue?",
            "Which payment modes are used most often?",
            "How is revenue distributed across ERP territories?",
        ]

        for row_start in range(0, len(suggestions), 2):
            suggestion_cols = st.columns(2, gap="medium")

            for offset, (col, suggested_question) in enumerate(
                zip(suggestion_cols, suggestions[row_start:row_start + 2])
            ):
                suggestion_index = row_start + offset
                with col:
                    with st.container(
                        key=f"aqv_suggestion_card_{suggestion_index}",
                        border=False,
                    ):
                        st.button(
                            suggested_question,
                            key=f"aqvastar_suggestion_{suggestion_index}",
                            use_container_width=True,
                            on_click=_select_aqvastar_question,
                            args=(suggested_question,),
                            type="tertiary",
                        )

        # A form submission or a suggestion click triggers the same pipeline.
        suggestion_pending = st.session_state.pop(
            "aqvastar_submit_pending",
            False,
        )
        should_process = submitted or suggestion_pending

        if should_process:
            query = st.session_state.get("aqvastar_question", "").strip()
            st.session_state.pop("aqvastar_answer_result", None)
            st.session_state.pop("aqvastar_answer_error", None)

            if not query:
                st.warning("Enter a question or choose one of the suggestions.")
            else:
                orchestrator = None
                try:
                    from ai.assistant_orchestrator import AssistantOrchestrator

                    with st.spinner("AQVASTAR is analyzing your sales data..."):
                        orchestrator = AssistantOrchestrator()
                        result = orchestrator.process_query(query)

                    st.session_state["aqvastar_answer_result"] = result

                    if not result.get("success"):
                        st.session_state["aqvastar_answer_error"] = result.get(
                            "error",
                            result.get("response", "Unable to generate an answer."),
                        )

                except Exception as exc:
                    error_message = str(exc)
                    normalized_error = error_message.upper()

                    if "503" in error_message or "UNAVAILABLE" in normalized_error:
                        st.session_state["aqvastar_answer_error"] = (
                            "Gemini is experiencing high demand. "
                            "Please wait a moment and try again."
                        )
                    elif (
                        "429" in error_message
                        or "RESOURCE_EXHAUSTED" in normalized_error
                    ):
                        st.session_state["aqvastar_answer_error"] = (
                            "The Gemini API usage limit has been reached. "
                            "Please try again later or check your API quota."
                        )
                    else:
                        st.session_state["aqvastar_answer_error"] = (
                            "AQVASTAR couldn't generate an answer. "
                            "Please try again. If the issue persists, "
                            "check the terminal for the error details."
                        )
                        print(f"AQVASTAR AI error: {error_message}")
                finally:
                    if orchestrator is not None:
                        orchestrator.close()

        answer_error = st.session_state.get("aqvastar_answer_error")
        answer_result = st.session_state.get("aqvastar_answer_result")

        if answer_error or answer_result:
            with st.container(key="aqvastar_answer_card", border=False):
                st.markdown(
                    """
                    <div class="aqv-answer-header">
                        <div class="aqv-answer-kicker">✦ AQVASTAR ANALYSIS</div>
                        <h2 class="aqv-answer-title">Your sales insights</h2>
                        <p class="aqv-answer-subtitle">
                            Findings based on your sales data, with supporting
                            context and recommended next steps.
                        </p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                if answer_error:
                    st.warning(answer_error, icon="⚠️")
                elif isinstance(answer_result, dict):
                    st.markdown(
                        answer_result.get(
                            "response",
                            "No answer was returned.",
                        )
                    )

                    engines_used = answer_result.get("engines_used", [])
                    if engines_used:
                        engine_labels = {
                            "kpi": "Sales Performance",
                            "product": "Product Analytics",
                            "customer": "Customer Analytics",
                            "regional": "Regional Analytics",
                            "pricing": "Pricing Analytics",
                            "forecast": "Sales Forecasting",
                        }
                        readable_engines = [
                            engine_labels.get(str(engine).lower(), str(engine).replace("_", " ").title())
                            for engine in engines_used
                        ]
                        st.caption(
                            "✓ Analysis powered by "
                            + " · ".join(readable_engines)
                        )

                    errors = answer_result.get("errors", [])
                    if errors:
                        st.warning(
                            "Some analytics engines encountered issues "
                            "while retrieving data."
                        )
                        with st.expander("View warnings"):
                            for error in errors:
                                st.markdown(f"- {error}")

# ============================================================
# SECTION HEADING
# ============================================================


def render_section_heading() -> None:
    """Render the intelligence section heading."""

    heading_html = (
        '<div style="'
        "margin-bottom:1.5rem;"
        "padding-left:0.15rem;"
        '">'

        '<div style="'
        f"color:{SURFACE_DARK};"
        "font-size:2rem;"
        "font-weight:750;"
        "letter-spacing:-0.035em;"
        "line-height:1.15;"
        '">'
        "Business intelligence, without the noise."
        "</div>"

        "</div>"
    )

    st.markdown(
        heading_html,
        unsafe_allow_html=True,
    )


# ============================================================
# ICONS
# ============================================================


def render_sales_icon() -> str:
    """Return the sales performance icon SVG."""

    return (
        '<svg width="42" height="42" viewBox="0 0 48 48" '
        'fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M8 34H40" '
        'stroke="#10AFC0" stroke-width="2.2" '
        'stroke-linecap="round"/>'
        '<rect x="11" y="24" width="6" height="10" rx="1.5" '
        'stroke="#10AFC0" stroke-width="2.2"/>'
        '<rect x="21" y="18" width="6" height="16" rx="1.5" '
        'stroke="#10AFC0" stroke-width="2.2"/>'
        '<rect x="31" y="11" width="6" height="23" rx="1.5" '
        'stroke="#10AFC0" stroke-width="2.2"/>'
        '</svg>'
    )


def render_customer_icon() -> str:
    """Return the customer icon SVG."""

    return (
        '<svg width="42" height="42" viewBox="0 0 48 48" '
        'fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="19" cy="18" r="6" '
        'stroke="#10AFC0" stroke-width="2.2"/>'
        '<circle cx="31" cy="20" r="5" '
        'stroke="#10AFC0" stroke-width="2.2"/>'
        '<path d="M8.5 35C9.8 28.8 14.1 26 19 26'
        'C23.9 26 28.2 28.8 29.5 35" '
        'stroke="#10AFC0" stroke-width="2.2" '
        'stroke-linecap="round"/>'
        '<path d="M27.5 29C29 27.1 31.2 26.2 33.5 26.2'
        'C37.2 26.2 40 28.6 40.5 33" '
        'stroke="#10AFC0" stroke-width="2.2" '
        'stroke-linecap="round"/>'
        "</svg>"
    )


def render_product_icon() -> str:
    """Return the product icon SVG."""

    return (
        '<svg width="42" height="42" viewBox="0 0 48 48" '
        'fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M24 7L38 15V32L24 41L10 32V15L24 7Z" '
        'stroke="white" stroke-width="2.2" '
        'stroke-linejoin="round"/>'
        '<path d="M10 15L24 23L38 15" '
        'stroke="white" stroke-width="2.2" '
        'stroke-linejoin="round"/>'
        '<path d="M24 23V41" '
        'stroke="white" stroke-width="2.2"/>'
        "</svg>"
    )


def render_region_icon() -> str:
    """Return the regional icon SVG."""

    return (
        '<svg width="42" height="42" viewBox="0 0 48 48" '
        'fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="24" cy="24" r="16" '
        'stroke="white" stroke-width="2.2"/>'
        '<path d="M8 24H40" '
        'stroke="white" stroke-width="2.2"/>'
        '<path d="M24 8C19.8 12.4 18 17.7 18 24'
        'C18 30.3 19.8 35.6 24 40" '
        'stroke="white" stroke-width="2.2"/>'
        '<path d="M24 8C28.2 12.4 30 17.7 30 24'
        'C30 30.3 28.2 35.6 24 40" '
        'stroke="white" stroke-width="2.2"/>'
        "</svg>"
    )


def render_pricing_icon() -> str:
    """Return the pricing icon SVG."""

    return (
        '<svg width="42" height="42" viewBox="0 0 48 48" '
        'fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M9 20L27 8H40V21L22 39L9 26V20Z" '
        'stroke="#10AFC0" stroke-width="2.2" '
        'stroke-linejoin="round"/>'
        '<circle cx="34" cy="15" r="2.5" '
        'fill="#10AFC0"/>'
        "</svg>"
    )


# ============================================================
# DECORATIVE GRAPHICS
# ============================================================


def render_customer_graphic() -> str:
    """Return the decorative customer illustration."""

    return (
        '<div style="'
        "position:absolute;"
        "right:0.9rem;"
        "bottom:0.2rem;"
        "width:150px;"
        "height:115px;"
        "opacity:0.92;"
        "pointer-events:none;"
        '">'

        '<svg width="150" height="115" '
        'viewBox="0 0 150 115" '
        'fill="none" '
        'xmlns="http://www.w3.org/2000/svg">'

        '<circle cx="80" cy="34" r="17" '
        'fill="rgba(16,175,192,0.13)" '
        'stroke="rgba(16,175,192,0.28)" '
        'stroke-width="1.5"/>'

        '<circle cx="47" cy="48" r="12" '
        'fill="rgba(16,175,192,0.09)"/>'

        '<circle cx="113" cy="48" r="12" '
        'fill="rgba(16,175,192,0.09)"/>'

        '<path d="M53 103C54 76 65 61 80 61'
        'C95 61 106 76 107 103Z" '
        'fill="rgba(16,175,192,0.13)"/>'

        '<path d="M25 101C26 82 35 70 47 70'
        'C55 70 62 75 66 84" '
        'fill="rgba(16,175,192,0.09)"/>'

        '<path d="M94 84C98 75 105 70 113 70'
        'C125 70 134 82 135 101" '
        'fill="rgba(16,175,192,0.09)"/>'

        "</svg>"
        "</div>"
    )


def render_product_graphic() -> str:
    """Return the decorative product wave graphic."""

    return (
        '<div style="'
        "position:absolute;"
        "right:-0.2rem;"
        "bottom:0;"
        "width:62%;"
        "height:42%;"
        "opacity:0.72;"
        "pointer-events:none;"
        '">'

        '<svg width="100%" height="100%" '
        'viewBox="0 0 360 150" '
        'preserveAspectRatio="none" '
        'fill="none" '
        'xmlns="http://www.w3.org/2000/svg">'

        '<path d="M0 145C55 128 72 134 110 116'
        'C155 95 177 104 211 83'
        'C252 58 281 69 360 18" '
        'stroke="rgba(91,224,235,0.50)" '
        'stroke-width="2"/>'

        '<path d="M0 150C55 138 80 140 118 126'
        'C157 111 184 112 218 95'
        'C260 74 292 82 360 38" '
        'stroke="rgba(255,255,255,0.30)" '
        'stroke-width="1.5"/>'

        '<path d="M30 150C77 143 100 145 137 133'
        'C175 121 202 121 238 105'
        'C279 87 310 91 360 58" '
        'stroke="rgba(91,224,235,0.26)" '
        'stroke-width="1.2"/>'

        "</svg>"
        "</div>"
    )


def render_region_graphic() -> str:
    """Return the decorative regional trend graphic."""

    return (
        '<div style="'
        "position:absolute;"
        "right:0.8rem;"
        "bottom:0.2rem;"
        "width:66%;"
        "height:35%;"
        "opacity:0.72;"
        "pointer-events:none;"
        '">'

        '<svg width="100%" height="100%" '
        'viewBox="0 0 420 130" '
        'fill="none" '
        'xmlns="http://www.w3.org/2000/svg">'

        '<path d="M10 105C42 88 55 101 78 89'
        'C101 77 113 93 137 81'
        'C164 68 180 88 205 73'
        'C230 59 249 78 272 62'
        'C298 44 315 63 337 51'
        'C360 38 378 56 407 37" '
        'stroke="rgba(16,175,192,0.82)" '
        'stroke-width="1.8" '
        'stroke-dasharray="3 5"/>'

        '<circle cx="78" cy="89" r="3" fill="#10AFC0"/>'
        '<circle cx="137" cy="81" r="3" fill="#10AFC0"/>'
        '<circle cx="205" cy="73" r="3" fill="#10AFC0"/>'
        '<circle cx="272" cy="62" r="3" fill="#10AFC0"/>'
        '<circle cx="337" cy="51" r="3" fill="#10AFC0"/>'

        "</svg>"
        "</div>"
    )


def render_pricing_graphic() -> str:
    """Return the decorative pricing chart."""

    bars = (
        '<rect x="8" y="88" width="10" height="8" rx="2" '
        'fill="rgba(16,175,192,0.10)"/>'
        '<rect x="25" y="82" width="10" height="14" rx="2" '
        'fill="rgba(16,175,192,0.12)"/>'
        '<rect x="42" y="76" width="10" height="20" rx="2" '
        'fill="rgba(16,175,192,0.15)"/>'
        '<rect x="59" y="79" width="10" height="17" rx="2" '
        'fill="rgba(16,175,192,0.17)"/>'
        '<rect x="76" y="67" width="10" height="29" rx="2" '
        'fill="rgba(16,175,192,0.20)"/>'
        '<rect x="93" y="57" width="10" height="39" rx="2" '
        'fill="rgba(16,175,192,0.23)"/>'
        '<rect x="110" y="45" width="10" height="51" rx="2" '
        'fill="rgba(16,175,192,0.27)"/>'
        '<rect x="127" y="29" width="10" height="67" rx="2" '
        'fill="rgba(16,175,192,0.31)"/>'
    )

    return (
        '<div style="'
        "position:absolute;"
        "right:0.8rem;"
        "bottom:0.45rem;"
        "width:145px;"
        "height:100px;"
        "opacity:0.9;"
        "pointer-events:none;"
        '">'

        '<svg width="145" height="100" '
        'viewBox="0 0 145 100" '
        'fill="none" '
        'xmlns="http://www.w3.org/2000/svg">'

        f"{bars}"

        "</svg>"
        "</div>"
    )


def render_sales_graphic() -> str:
    """Return the decorative sales growth graphic."""

    return (
        '<div style="'
        "position:absolute;"
        "right:0;"
        "bottom:0;"
        "width:62%;"
        "height:62%;"
        "pointer-events:none;"
        '">'

        '<svg width="100%" height="100%" '
        'viewBox="0 0 500 300" '
        'preserveAspectRatio="none" '
        'fill="none" '
        'xmlns="http://www.w3.org/2000/svg">'

        '<defs>'
        '<linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#10AFC0" stop-opacity="0.25"/>'
        '<stop offset="100%" stop-color="#10AFC0" stop-opacity="0"/>'
        "</linearGradient>"
        "</defs>"

        '<path d="M0 300C50 270 80 288 120 258'
        'C160 228 180 245 220 207'
        'C258 170 286 188 320 150'
        'C358 108 385 135 414 87'
        'C445 45 470 65 500 18L500 300Z" '
        'fill="url(#salesFill)"/>'

        '<path d="M0 270C50 240 80 258 120 228'
        'C160 198 180 215 220 177'
        'C258 140 286 158 320 120'
        'C358 78 385 105 414 57'
        'C445 15 470 35 500 0" '
        'stroke="#10AFC0" stroke-width="2.8" fill="none"/>'

        '<circle cx="414" cy="57" r="4" fill="#10AFC0"/>'
        '<circle cx="500" cy="0" r="6" fill="#10AFC0"/>'

        "</svg>"
        "</div>"
    )


# ============================================================
# BENTO GRID
# ============================================================


def render_bento_cards() -> None:
    """Render the six core intelligence modules."""

    cards_html = (
        '<style>'
        '.aq-home-grid {'
        'display:grid;'
        'grid-template-columns:repeat(3,minmax(0,1fr));'
        'grid-template-rows:240px 240px;'
        'gap:18px;'
        'margin-bottom:3rem;'
        'width:100%;'
        '}'
        '.aq-home-link {'
        'display:block;'
        'height:100%;'
        'min-height:0;'
        'text-decoration:none;'
        'color:inherit;'
        '}'
        '.aq-home-card {'
        'box-sizing:border-box;'
        'height:100%;'
        'min-height:0;'
        '}'
        '@media (max-width:900px) {'
        '.aq-home-grid {'
        'grid-template-columns:1fr;'
        'grid-template-rows:auto;'
        '}'
        '.aq-home-link { min-height:240px; }'
        '}'
        '</style>'

        '<div class="aq-home-grid">'

        # SALES
        '<a href="?page=sales" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;'
        'padding:1.65rem;border-radius:20px;'
        f'background:{DEEP_OCEAN};'
        'box-shadow:0 16px 40px rgba(6,59,73,0.14);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        f'<div style="color:{AQUA};font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Revenue</div>'
        '<div style="color:white;font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Sales<br>Performance</div>'
        '<div style="max-width:300px;color:rgba(255,255,255,0.78);font-size:0.94rem;line-height:1.55;">Track revenue, sales velocity and the factors driving business performance.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(255,255,255,0.11);z-index:4;">'
        f'{render_sales_icon()}'
        '</div>'
        f'{render_sales_graphic()}'
        '<div style="position:absolute;width:280px;height:280px;right:-110px;bottom:-180px;border:1px solid rgba(255,255,255,0.14);border-radius:50%;pointer-events:none;"></div>'
        '</div></a>'

        # CUSTOMERS
        '<a href="?page=customers" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;padding:1.65rem;border-radius:20px;background:#FFFFFF;border:1px solid rgba(13,61,75,0.06);box-shadow:0 12px 30px rgba(6,59,73,0.07);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        f'<div style="color:{AQUA};font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Customers</div>'
        f'<div style="color:{SURFACE_DARK};font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Customer<br>Intelligence</div>'
        '<div style="max-width:290px;color:#527080;font-size:0.94rem;line-height:1.55;">Understand customer value, retention and buying behaviour.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(16,175,192,0.08);z-index:4;">'
        f'{render_customer_icon()}'
        '</div>'
        f'{render_customer_graphic()}'
        '</div></a>'

        # PRODUCTS
        '<a href="?page=products" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;padding:1.65rem;border-radius:20px;'
        f'background:{OCEAN};'
        'box-shadow:0 12px 30px rgba(6,59,73,0.12);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        '<div style="color:white;font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Products</div>'
        '<div style="color:white;font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Product<br>Performance</div>'
        '<div style="max-width:300px;color:rgba(255,255,255,0.78);font-size:0.94rem;line-height:1.55;">Identify products that create growth and products that need attention.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(255,255,255,0.11);z-index:4;">'
        f'{render_product_icon()}'
        '</div>'
        f'{render_product_graphic()}'
        '</div></a>'

        # REGIONS
        '<a href="?page=regions" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;padding:1.65rem;border-radius:20px;'
        f'background:{OCEAN};'
        'box-shadow:0 12px 30px rgba(6,59,73,0.12);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        '<div style="color:white;font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Regions</div>'
        '<div style="color:white;font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Regional<br>Intelligence</div>'
        '<div style="max-width:300px;color:rgba(255,255,255,0.78);font-size:0.94rem;line-height:1.55;">Compare territories and uncover where demand is strongest.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(255,255,255,0.11);z-index:4;">'
        f'{render_region_icon()}'
        '</div>'
        f'{render_region_graphic()}'
        '</div></a>'

        # PRICING
        '<a href="?page=pricing" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;padding:1.65rem;border-radius:20px;background:#FFFFFF;border:1px solid rgba(13,61,75,0.06);box-shadow:0 12px 30px rgba(6,59,73,0.07);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        f'<div style="color:{AQUA};font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Pricing</div>'
        f'<div style="color:{SURFACE_DARK};font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Pricing<br>Intelligence</div>'
        '<div style="max-width:280px;color:#527080;font-size:0.94rem;line-height:1.55;">Measure discounts, price effectiveness and revenue impact.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(16,175,192,0.08);z-index:4;">'
        f'{render_pricing_icon()}'
        '</div>'
        f'{render_pricing_graphic()}'
        '</div></a>'

        # FORECAST
        '<a href="?page=forecast" target="_self" class="aq-home-link aq-module-link">'
        '<div class="aq-home-card" style="position:relative;overflow:hidden;padding:1.65rem;border-radius:20px;'
        f'background:{DEEP_OCEAN};'
        'box-shadow:0 12px 30px rgba(6,59,73,0.12);">'
        '<div style="position:relative;z-index:3;padding-right:72px;">'
        f'<div style="color:{AQUA};font-size:0.68rem;font-weight:800;letter-spacing:0.17em;text-transform:uppercase;margin-bottom:1.8rem;">Forecast</div>'
        '<div style="color:white;font-size:1.48rem;font-weight:800;letter-spacing:-0.035em;line-height:1.15;margin-bottom:0.9rem;">Revenue<br>Forecast</div>'
        '<div style="max-width:300px;color:rgba(255,255,255,0.78);font-size:0.94rem;line-height:1.55;">Look ahead with projected revenue, demand and business trends.</div>'
        '</div>'
        '<div style="position:absolute;top:1.55rem;right:1.55rem;width:52px;height:52px;display:flex;align-items:center;justify-content:center;border-radius:15px;background:rgba(255,255,255,0.11);z-index:4;">'
        '<svg width="27" height="27" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M4 18L9 13L13 16L20 7" stroke="{AQUA}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<path d="M16 7H20V11" stroke="{AQUA}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>'
        '</div>'
        '<div style="position:absolute;right:1.5rem;bottom:1.35rem;width:62%;height:64px;opacity:0.8;">'
        f'<svg width="100%" height="100%" viewBox="0 0 260 70" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M0 58 C28 55, 42 45, 62 48 S96 36, 116 39 S148 25, 168 30 S201 13, 220 19 S245 8, 260 4" stroke="{AQUA}" stroke-width="2.2" fill="none"/>'
        '<path d="M0 60 C28 57, 42 47, 62 50 S96 38, 116 41 S148 27, 168 32 S201 15, 220 21 S245 10, 260 6" stroke="rgba(255,255,255,0.18)" stroke-width="1" fill="none"/>'
        '</svg></div>'
        '</div></a>'

        '</div>'
    )

    st.markdown(cards_html, unsafe_allow_html=True)


# ============================================================
# DATA UPLOAD
# ============================================================


def _format_upload_number(value: int | float) -> str:
    """Format upload statistics using Indian comma grouping."""

    return format_indian_number(value, decimals=0)


def _format_upload_size(size_bytes: int) -> str:
    """Format file size."""

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"

    return f"{size_bytes / (1024 * 1024):.2f} MB"


def _get_file_hash(uploaded_file: Any) -> str:
    """Calculate SHA-256 for the selected file."""

    sha = hashlib.sha256()
    uploaded_file.seek(0)

    while chunk := uploaded_file.read(8192):
        sha.update(chunk)

    uploaded_file.seek(0)
    return sha.hexdigest()


def _save_temp_upload(uploaded_file: Any) -> Path:
    """Save the selected Streamlit file temporarily."""

    suffix = Path(uploaded_file.name).suffix or ".xlsx"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temporary_file:
        temporary_file.write(uploaded_file.getvalue())
        return Path(temporary_file.name)


def _preview_upload(file_path: Path) -> dict[str, Any]:
    """Analyze an uploaded Excel file without modifying the database."""

    try:
        temp = pd.read_excel(file_path, header=None)
        header_row: int | None = None

        for row_index, (_, row) in enumerate(temp.iterrows()):
            values = [str(value).strip() for value in row.tolist()]
            if "Item Code" in values:
                header_row = row_index
                break

        if header_row is None:
            return {"success": False, "message": "Could not find the ERP header row."}

        df = pd.read_excel(file_path, header=header_row)
        df = df.dropna(how="all")
        df.columns = df.columns.astype(str).str.strip()

        valid, validation_report = validate_data(df, header_row)
        if not valid:
            return {
                "success": False,
                "message": "The uploaded file contains validation errors.",
                "validation_report": validation_report,
            }

        clean_df, cleaning_report, data_quality_summary, report_path = preprocess_data(
            df, header_row
        )

        return {
            "success": True,
            "rows_read": len(df),
            "clean_df": clean_df,
            "rows_after_preprocessing": len(clean_df),
            "rows_removed": len(df) - len(clean_df),
            "cleaning_report": cleaning_report,
            "data_quality_summary": data_quality_summary,
            "report_path": report_path,
        }

    except Exception as exc:
        return {"success": False, "message": str(exc)}


def _get_existing_record_count(clean_df: pd.DataFrame) -> tuple[int, int]:
    """Compare uploaded records against existing database records."""

    conn = get_connection()

    try:
        cursor = conn.cursor()
        existing_counts = _load_existing_record_counts(cursor)
        existing_records = 0

        for _, row in clean_df.iterrows():
            business_key = _incoming_business_key(row)
            if existing_counts[business_key] > 0:
                existing_counts[business_key] -= 1
                existing_records += 1

        return existing_records, len(clean_df) - existing_records

    finally:
        conn.close()


def _clear_upload_state() -> None:
    """Clear temporary upload preview state."""

    st.session_state.pop("home_upload_preview", None)
    st.session_state.pop("home_upload_preview_key", None)
    st.session_state.pop("home_upload_hash", None)


def _link_single_legacy_upload_if_safe(conn: sqlite3.Connection) -> None:
    """Link legacy sales rows only when one upload unambiguously owns the whole database."""
    cursor = conn.cursor()

    # Do not attempt migration if the ownership column is unavailable.
    sales_columns = {
        str(row["name"])
        for row in cursor.execute("PRAGMA table_info(sales)").fetchall()
    }
    if "upload_id" not in sales_columns:
        return

    history = cursor.execute(
        """
        SELECT id, rows_inserted
        FROM upload_history
        WHERE UPPER(COALESCE(status, '')) = 'SUCCESS'
        """
    ).fetchall()

    # Require exactly one successful upload and no other upload-history entries.
    total_history = int(
        cursor.execute("SELECT COUNT(*) FROM upload_history").fetchone()[0]
    )
    if len(history) != 1 or total_history != 1:
        return

    upload_id = int(history[0]["id"])
    expected_rows = int(history[0]["rows_inserted"] or 0)

    total_sales = int(
        cursor.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    )
    unlinked_sales = int(
        cursor.execute(
            "SELECT COUNT(*) FROM sales WHERE upload_id IS NULL"
        ).fetchone()[0]
    )
    already_linked = int(
        cursor.execute(
            "SELECT COUNT(*) FROM sales WHERE upload_id = ?",
            (upload_id,),
        ).fetchone()[0]
    )

    # Link only if every sales row is unlinked and the counts exactly match
    # the sole successful upload's recorded inserted-row count.
    if (
        expected_rows > 0
        and total_sales == expected_rows
        and unlinked_sales == total_sales
        and already_linked == 0
    ):
        cursor.execute(
            "UPDATE sales SET upload_id = ? WHERE upload_id IS NULL",
            (upload_id,),
        )
        conn.commit()


def _get_upload_management_rows() -> list[dict[str, Any]]:
    """Return every upload with the number of sales rows owned by it."""
    conn = get_connection()
    try:
        _link_single_legacy_upload_if_safe(conn)
        rows = conn.execute(
            """
            SELECT
                h.id,
                h.upload_timestamp,
                h.file_name,
                h.rows_inserted,
                h.rows_skipped,
                h.status,
                COUNT(s.id) AS linked_rows
            FROM upload_history AS h
            LEFT JOIN sales AS s ON s.upload_id = h.id
            GROUP BY h.id
            ORDER BY h.upload_timestamp DESC, h.id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def _delete_uploads(upload_ids: list[int]) -> int:
    """Delete selected upload records and only the sales rows they own."""
    if not upload_ids:
        return 0

    conn = get_connection()
    try:
        cursor = conn.cursor()
        placeholders = ",".join("?" for _ in upload_ids)

        # A legacy upload with inserted rows but no ownership links cannot
        # be safely deleted. Validate again inside the transaction.
        cursor.execute(
            f"""
            SELECT h.id, h.rows_inserted, COUNT(s.id) AS linked_rows
            FROM upload_history AS h
            LEFT JOIN sales AS s ON s.upload_id = h.id
            WHERE h.id IN ({placeholders})
            GROUP BY h.id
            """,
            upload_ids,
        )
        selected = cursor.fetchall()
        for row in selected:
            if int(row["rows_inserted"]) > 0 and int(row["linked_rows"]) != int(row["rows_inserted"]):
                raise ValueError(
                    "One or more selected uploads contain legacy records "
                    "that cannot be safely matched to a source file."
                )

        cursor.execute(
            f"DELETE FROM sales WHERE upload_id IN ({placeholders})",
            upload_ids,
        )
        deleted_rows = int(cursor.rowcount)
        cursor.execute(
            f"DELETE FROM upload_history WHERE id IN ({placeholders})",
            upload_ids,
        )
        conn.commit()
        return deleted_rows
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _render_upload_history() -> None:
    """Render file management separately from the basic upload control."""
    # Reset widget values before their widgets are instantiated on this rerun.
    if st.session_state.pop("home_upload_reset_controls", False):
        st.session_state["home_upload_delete_confirm"] = False
        st.session_state["home_upload_edit_mode"] = False

    history = _get_upload_management_rows()
    if not history:
        return

    st.markdown(
        """
        <style>
        .aq-upload-history-title {
            color: #063B49;
            font-size: 0.70rem;
            font-weight: 850;
            letter-spacing: 0.105em;
            text-transform: uppercase;
            margin: 1rem 0 0.5rem;
        }
        .aq-history-card {
            padding: 0.9rem 1rem;
            border: 1px solid #D7EAED;
            border-radius: 14px;
            background: rgba(255,255,255,0.82);
        }
        .aq-history-name {
            color: #063B49;
            font-size: 0.84rem;
            font-weight: 750;
            overflow-wrap: anywhere;
        }
        .aq-history-meta {
            color: #71858D;
            font-size: 0.70rem;
            margin-top: 0.15rem;
        }
        .aq-history-stat {
            color: #245260;
            font-size: 0.78rem;
            font-weight: 650;
        }
        .aq-history-status {
            color: #16845B;
            font-size: 0.69rem;
            font-weight: 800;
            letter-spacing: 0.04em;
        }
        .st-key-aq_upload_history [data-testid="stCheckbox"] {
            padding-top: 0.2rem;
        }
        .st-key-aq_upload_history [data-testid="stCheckbox"] label {
            cursor: pointer !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.expander(f"Manage uploaded files · {len(history)}", expanded=False):
        st.markdown(
            '<div class="aq-upload-history-title">Uploaded files</div>',
            unsafe_allow_html=True,
        )

        with st.container(key="aq_upload_history", border=True):
            top_left, top_right = st.columns([3, 1])
            with top_left:
                st.markdown(
                    f"**{len(history):,} file(s) uploaded**"
                )
                st.caption("Manage files imported into your sales database")
            with top_right:
                edit_mode = st.toggle(
                    "Edit files",
                    key="home_upload_edit_mode",
                    help="Turn this on to select files for removal.",
                )

            if edit_mode:
                st.info(
                    "Select the checkbox beside each file you want to remove. "
                    "Deletion also removes the sales records created by that upload."
                )

            selected_ids: list[int] = []

            for row in history:
                upload_id = int(row["id"])
                inserted = int(row["rows_inserted"] or 0)
                linked = int(row["linked_rows"] or 0)
                skipped = int(row["rows_skipped"] or 0)
                safely_removable = inserted == 0 or linked == inserted

                with st.container(border=False):
                    if edit_mode and safely_removable:
                        selection_col, details_col, new_col, existing_col, status_col = (
                            st.columns([0.35, 3.5, 0.9, 1.0, 0.9], vertical_alignment="center")
                        )
                        with selection_col:
                            is_selected = st.checkbox(
                                f"Select {row['file_name']}",
                                key=f"home_upload_select_{upload_id}",
                                label_visibility="collapsed",
                            )
                            if is_selected:
                                selected_ids.append(upload_id)
                    else:
                        details_col, new_col, existing_col, status_col = st.columns(
                            [3.85, 0.9, 1.0, 0.9],
                            vertical_alignment="center",
                        )
                        if edit_mode and not safely_removable:
                            with details_col:
                                st.markdown(
                                    f'<div class="aq-history-name">{row["file_name"]}</div>',
                                    unsafe_allow_html=True,
                                )
                                st.markdown(
                                    '<div class="aq-history-meta">'
                                    f'{row["upload_timestamp"]} · Legacy records cannot be safely removed'
                                    '</div>',
                                    unsafe_allow_html=True,
                                )
                            with new_col:
                                st.markdown(f"**{inserted:,}**")
                            with existing_col:
                                st.markdown(f"{skipped:,}")
                            with status_col:
                                st.markdown(
                                    f'<div class="aq-history-status">{str(row["status"] or "UNKNOWN").upper()}</div>',
                                    unsafe_allow_html=True,
                                )
                            st.divider()
                            continue

                    with details_col:
                        st.markdown(
                            f'<div class="aq-history-name">{row["file_name"]}</div>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(
                            f'<div class="aq-history-meta">{row["upload_timestamp"]}</div>',
                            unsafe_allow_html=True,
                        )
                    with new_col:
                        st.markdown(
                            f'<div class="aq-history-stat">{inserted:,} new</div>',
                            unsafe_allow_html=True,
                        )
                    with existing_col:
                        st.markdown(
                            f'<div class="aq-history-stat">{skipped:,} existing</div>',
                            unsafe_allow_html=True,
                        )
                    with status_col:
                        status = str(row["status"] or "UNKNOWN").upper()
                        st.markdown(
                            f'<div class="aq-history-status">{status}</div>',
                            unsafe_allow_html=True,
                        )

                st.divider()

            if edit_mode and selected_ids:
                st.warning(
                    f"{len(selected_ids)} file(s) selected. "
                    "This permanently removes their linked sales records."
                )
                confirm = st.checkbox(
                    "I understand. Permanently remove the selected files and their sales data.",
                    key="home_upload_delete_confirm",
                )
                if st.button(
                    f"Remove {len(selected_ids)} selected file(s)",
                    type="primary",
                    disabled=not confirm,
                    key="home_confirm_remove_uploads",
                ):
                    try:
                        deleted_rows = _delete_uploads(selected_ids)
                        # Defer widget-state resets until the next rerun.
                        st.session_state["home_upload_reset_controls"] = True
                        st.success(
                            f"Removed {len(selected_ids)} file(s) and "
                            f"{deleted_rows:,} linked sales records."
                        )
                        st.rerun()
                    except (sqlite3.Error, ValueError) as exc:
                        st.error(f"Could not remove the selected files: {exc}")
            elif edit_mode:
                st.caption("No files selected yet.")


def render_data_upload() -> None:
    """Render the data overview and upload workflow as one unified panel."""

    st.markdown(
        dedent(
            """
            <style>
            /* =====================================================
               AQVASTAR DATA OVERVIEW
               ===================================================== */

            .st-key-aq_upload_panel {
                margin: 0.4rem 0 2.8rem 0;
                padding: 1.45rem 1.5rem 1.25rem 1.5rem;
                border: 1px solid #CFE7EA !important;
                border-radius: 24px !important;
                background:
                    radial-gradient(
                        circle at 92% 0%,
                        rgba(16, 175, 192, 0.07),
                        transparent 28%
                    ),
                    linear-gradient(
                        135deg,
                        #F5FBFC 0%,
                        #F8FCFD 55%,
                        #F1FAFB 100%
                    ) !important;
                box-shadow: 0 18px 45px rgba(6, 59, 73, 0.08);
            }

            .aq-upload-eyebrow {
                color: #0C9CAE;
                font-size: 0.64rem;
                font-weight: 850;
                letter-spacing: 0.16em;
                text-transform: uppercase;
                margin-bottom: 0.42rem;
            }

            .aq-upload-heading {
                color: #063B49;
                font-size: clamp(1.55rem, 2.3vw, 2.05rem);
                font-weight: 850;
                letter-spacing: -0.045em;
                line-height: 1.08;
                margin: 0 0 0.32rem 0;
            }

            .aq-upload-subheading {
                color: #527080;
                font-size: 0.82rem;
                line-height: 1.5;
                margin: 0 0 0.9rem 0;
            }

            /* Small metric boxes inside the main panel. */
            .aq-upload-stat {
                min-height: 96px;
                box-sizing: border-box;
                padding: 0.9rem 1rem;
                border-radius: 16px;
                border: 1px solid #D7EAED;
                background: rgba(255, 255, 255, 0.72);
                box-shadow: 0 5px 18px rgba(6, 59, 73, 0.035);
            }

            .aq-upload-stat:nth-child(1) {
                background: linear-gradient(
                    135deg,
                    #F0FBF8 0%,
                    #F8FCFC 100%
                );
            }

            .aq-upload-stat-label {
                color: #607782;
                font-size: 0.59rem;
                font-weight: 850;
                letter-spacing: 0.105em;
                text-transform: uppercase;
                margin-bottom: 0.38rem;
            }

            .aq-upload-stat-value {
                color: #063B49;
                font-size: 1.42rem;
                font-weight: 850;
                letter-spacing: -0.035em;
                line-height: 1.05;
                white-space: nowrap;
            }

            .aq-upload-stat-note {
                color: #6B818A;
                font-size: 0.67rem;
                margin-top: 0.36rem;
            }

            /* Compact upload workspace. Keep Streamlit's native controls intact. */
            .st-key-aq_upload_zone {
                margin-top: 1.15rem;
                padding: 1.05rem 1.15rem 0.8rem;
                border: 1px solid #D8EAED !important;
                border-radius: 17px !important;
                background: rgba(255,255,255,0.78) !important;
                box-shadow: 0 5px 18px rgba(6,59,73,0.035);
            }

            .aq-upload-zone-heading {
                display: flex;
                align-items: center;
                gap: 0.65rem;
                margin-bottom: 0.18rem;
                color: #063B49;
                font-size: 1rem;
                font-weight: 800;
                letter-spacing: -0.025em;
            }

            .aq-upload-zone-mark {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 2rem;
                height: 2rem;
                border-radius: 10px;
                background: #E5F7F8;
                color: #0799A8;
                font-size: 1rem;
            }

            .aq-upload-zone-copy {
                margin: 0 0 0.55rem 2.65rem;
                color: #71858D;
                font-size: 0.76rem;
                line-height: 1.4;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploader"] {
                width: 100%;
                background: transparent !important;
                color: #245260 !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzone"] {
                box-sizing: border-box !important;
                width: 100% !important;
                min-height: 4.1rem !important;
                padding: 0.55rem 0.8rem !important;
                border: 1px dashed #A8DDE2 !important;
                border-radius: 11px !important;
                background: #F8FDFD !important;
                color: #245260 !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzone"] button {
                background: #0AA7B5 !important;
                color: #FFFFFF !important;
                border: 1px solid #0AA7B5 !important;
                border-radius: 9px !important;
                box-shadow: none !important;
                font-weight: 650 !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzone"] button:hover {
                background: #087F8C !important;
                border-color: #087F8C !important;
                color: #FFFFFF !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzone"] button p,
            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzone"] button span {
                color: #FFFFFF !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzoneInstructions"],
            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzoneInstructions"] span,
            .st-key-aq_upload_zone [data-testid="stFileUploaderDropzoneInstructions"] small {
                color: #607782 !important;
            }

            .st-key-aq_upload_zone [data-testid="stFileUploader"] section {
                background: transparent !important;
            }

            /* Give the file manager a distinct but quiet surface. */
            .st-key-aq_upload_panel [data-testid="stExpander"] {
                margin-top: 0.9rem;
                border: 1px solid #D8EAED !important;
                border-radius: 13px !important;
                background: rgba(255,255,255,0.68) !important;
                overflow: hidden;
            }

            .st-key-aq_upload_panel [data-testid="stExpander"] summary {
                padding: 0.2rem 0.35rem;
                color: #245260 !important;
                font-weight: 650;
            }

            .st-key-aq_upload_panel [data-testid="stExpander"] summary:hover {
                background: #F0FAFB !important;
            }

            /* Uploaded file row. */
            .aq-upload-file {
                margin-top: 0.75rem;
                padding: 0.72rem 0.9rem;
                border-radius: 13px;
                background: #EFFBFC;
                border: 1px solid #D8F0F2;
            }

            .aq-upload-file-name {
                color: #063B49;
                font-size: 0.82rem;
                font-weight: 800;
            }

            .aq-upload-file-meta {
                color: #607782;
                font-size: 0.67rem;
                margin-top: 0.18rem;
            }

            .aq-upload-analysis-title,
            .aq-upload-history-title {
                color: #063B49;
                font-size: 0.70rem;
                font-weight: 850;
                letter-spacing: 0.105em;
                text-transform: uppercase;
                margin: 1rem 0 0.45rem;
            }

            .aq-upload-analysis-card {
                padding: 0.72rem 0.9rem;
                border: 1px solid #D5E4E7;
                border-radius: 13px;
                background: #FFFFFF;
            }

            .aq-upload-analysis-label {
                color: #607782;
                font-size: 0.59rem;
                font-weight: 850;
                letter-spacing: 0.08em;
                text-transform: uppercase;
            }

            .aq-upload-analysis-value {
                color: #063B49;
                font-size: 1.15rem;
                font-weight: 850;
                margin-top: 0.18rem;
            }

            /* Keep Streamlit messages visually aligned with the panel. */
            .st-key-aq_upload_panel .stAlert {
                border-radius: 12px !important;
            }

            @media (max-width: 900px) {
                .st-key-aq_upload_panel {
                    padding: 1.1rem;
                }

                .aq-upload-stat {
                    min-height: 92px;
                }

                .aq-upload-zone {
                    padding: 0.85rem;
                }
            }
            </style>
            """
        ),
        unsafe_allow_html=True,
    )

    summary = SalesQueries.get_dataset_summary()

    latest_date = SalesQueries.get_latest_posting_date()
    last_date = (
        latest_date.strftime("%Y-%m-%d")
        if latest_date is not None
        else "No data"
    )

    # One large container. Every data-management element belongs to it.
    with st.container(border=True, key="aq_upload_panel"):
        st.markdown(
            dedent(
                """
                <div class="aq-upload-eyebrow">Data Overview</div>
                <div class="aq-upload-heading">Keep Your Intelligence Up to Date</div>
                <div class="aq-upload-subheading">
                    Upload the latest sales register to update your business intelligence.
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

        # Three small cards inside the large overview panel.
        stat_columns = st.columns(3, gap="medium")

        stat_items = (
            (
                "Total Records",
                _format_upload_number(summary["total_records"]),
                "Sales records in database",
            ),
            (
                "Total Uploads",
                _format_upload_number(summary["total_uploads"]),
                "Files uploaded so far",
            ),
            (
                "Data Through",
                last_date,
                "Latest data available",
            ),
        )

        for column, (label, value, note) in zip(stat_columns, stat_items):
            with column:
                st.markdown(
                    dedent(
                        f"""
                        <div class="aq-upload-stat">
                            <div class="aq-upload-stat-label">{label}</div>
                            <div class="aq-upload-stat-value">{value}</div>
                            <div class="aq-upload-stat-note">{note}</div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

        with st.container(key="aq_upload_zone", border=True):
            st.markdown(
                '<div class="aq-upload-zone-heading">'
                '<span class="aq-upload-zone-mark">↑</span>'
                '<span>Add Sales Register</span>'
                '</div>'
                '<div class="aq-upload-zone-copy">'
                'Add an Excel sales register to refresh your business intelligence.'
                '</div>',
                unsafe_allow_html=True,
            )
            uploaded_file = st.file_uploader(
                "Choose a sales register",
                type=["xlsx", "xls"],
                key="home_sales_uploader",
                help="Excel files only · XLSX / XLS · Existing records are protected.",
            )

        _render_upload_history()

        if uploaded_file is None:
            return

        file_hash = _get_file_hash(uploaded_file)

        st.markdown(
            dedent(
                f"""
                <div class="aq-upload-file">
                    <div class="aq-upload-file-name">
                        {uploaded_file.name}
                    </div>
                    <div class="aq-upload-file-meta">
                        {_format_upload_size(uploaded_file.size)}
                        · SHA-256: {file_hash[:16]}...
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

        preview_key = f"home_upload_{file_hash}"

        if st.session_state.get("home_upload_preview_key") != preview_key:
            temporary_path = _save_temp_upload(uploaded_file)

            try:
                with st.spinner("Analyzing your sales data..."):
                    preview = _preview_upload(temporary_path)
            finally:
                try:
                    temporary_path.unlink()
                except OSError:
                    pass

            st.session_state["home_upload_preview_key"] = preview_key
            st.session_state["home_upload_preview"] = preview
            st.session_state["home_upload_hash"] = file_hash

        preview = st.session_state.get("home_upload_preview")

        if not isinstance(preview, dict):
            return

        if not preview.get("success"):
            st.error(
                preview.get(
                    "message",
                    "Unable to analyze the uploaded file.",
                )
            )

            validation_report = preview.get("validation_report", [])

            if validation_report:
                st.dataframe(
                    pd.DataFrame(validation_report),
                    use_container_width=True,
                    hide_index=True,
                )

            return

        clean_df = preview["clean_df"]
        existing_records, new_records = _get_existing_record_count(clean_df)

        st.markdown(
            '<div class="aq-upload-analysis-title">Upload Analysis</div>',
            unsafe_allow_html=True,
        )

        analysis_columns = st.columns(3, gap="small")

        analysis_items = [
            ("Records Found", len(clean_df)),
            ("Already Existing", existing_records),
            ("New Records", new_records),
        ]

        for column, (label, value) in zip(
            analysis_columns,
            analysis_items,
        ):
            with column:
                st.markdown(
                    dedent(
                        f"""
                        <div class="aq-upload-analysis-card">
                            <div class="aq-upload-analysis-label">
                                {label}
                            </div>
                            <div class="aq-upload-analysis-value">
                                {_format_upload_number(value)}
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

        if new_records == 0:
            st.warning(
                "No new records were found. Your existing data will not be changed."
            )
        elif existing_records > 0:
            st.info(
                f"{existing_records:,} existing records will be skipped and "
                f"{new_records:,} new records will be added."
            )
        else:
            st.success(
                f"All {new_records:,} records are new and ready to add."
            )

        if new_records > 0 and st.button(
            f"ADD {new_records:,} NEW RECORDS",
            type="primary",
            use_container_width=True,
            key="home_confirm_upload",
        ):
            temporary_path = _save_temp_upload(uploaded_file)

            try:
                with st.spinner("Adding new sales records..."):
                    result = upload_excel(temporary_path)
            finally:
                try:
                    temporary_path.unlink()
                except OSError:
                    pass

            if result.get("success"):
                _clear_upload_state()
                st.success(
                    result.get(
                        "message",
                        "Upload completed successfully.",
                    )
                )
                st.rerun()

            elif result.get("stage") == "duplicate_file":
                st.warning(
                    "This exact file has already been uploaded. "
                    "No records were added."
                )

            else:
                st.error(
                    result.get(
                        "message",
                        "The upload could not be completed.",
                    )
                )



# ============================================================
# MAIN
# ============================================================


def main() -> None:
    """Render the AQVASTAR home dashboard."""

    apply_theme("AQVASTAR | Sales Intelligence")

    render_brand()
    render_navigation("home")
    render_hero()
    render_data_upload()
    render_ask_aqvastar()
    render_section_heading()
    render_bento_cards()


if __name__ == "__main__":
    main()