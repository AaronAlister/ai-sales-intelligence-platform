"""
Reusable sales database queries.

These functions are used by dashboards and the upload page.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from database.db import get_connection
from database.history import (
    get_last_upload,
    get_successful_upload_count,
    get_upload_count,
    get_upload_history,
)


class SalesQueries:
    """Queries used by the sales intelligence dashboards."""

    @staticmethod
    def customer_sales() -> list[dict[str, Any]]:
        """Return all sales records."""

        conn = get_connection()

        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT * FROM sales
                WHERE LOWER(TRIM(COALESCE(customer, ''))) NOT IN (
                    'aqvastar smart flow solutions (internal)',
                    'aqvastar smart flow solutions - w2',
                    'aqvastar smart flow solutions -delhi'
                )
                """,
            )
            return [dict(row) for row in cursor.fetchall()]

        finally:
            conn.close()

    @staticmethod
    def get_dataset_summary() -> dict[str, Any]:
        """Return high-level dataset statistics."""

        conn = get_connection()

        try:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM sales")
            total_records = int(cursor.fetchone()[0])

            cursor.execute(
                """
                SELECT COUNT(DISTINCT invoice)
                FROM sales
                """
            )
            total_invoices = int(cursor.fetchone()[0])

            cursor.execute(
                """
                SELECT MIN(posting_date), MAX(posting_date)
                FROM sales
                """
            )
            date_range = cursor.fetchone()

            return {
                "total_records": total_records,
                "total_invoices": total_invoices,
                "first_date": date_range[0],
                "last_date": date_range[1],
                "total_uploads": get_successful_upload_count(),
                "successful_uploads": get_successful_upload_count(),
                "last_upload": get_last_upload(),
            }

        finally:
            conn.close()

    @staticmethod
    def get_tax_analytics() -> dict[str, Any]:
        """Return tax totals and tax-inclusive/exclusive revenue."""
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    COALESCE(SUM(amount), 0) AS revenue_excluding_tax,
                    COALESCE(SUM(total_amount), 0) AS revenue_including_tax,
                    COALESCE(SUM(cgst_amount), 0) AS cgst,
                    COALESCE(SUM(igst_amount), 0) AS igst,
                    COALESCE(SUM(sgst_amount), 0) AS sgst,
                    COALESCE(SUM(total_tax), 0) AS total_tax,
                    COALESCE(SUM(total_other_charges), 0) AS other_charges,
                    COUNT(*) AS transaction_rows,
                    SUM(CASE WHEN total_amount IS NOT NULL THEN 1 ELSE 0 END)
                        AS rows_with_total
                FROM sales
                WHERE transaction_type = 'Sale'
                  AND LOWER(TRIM(COALESCE(customer, ''))) NOT IN (
                    'aqvastar smart flow solutions (internal)',
                    'aqvastar smart flow solutions - w2',
                    'aqvastar smart flow solutions -delhi'
                )
                """
            )
            row = cursor.fetchone()
            return dict(row) if row is not None else {}
        finally:
            conn.close()

    @staticmethod
    def get_customer_group_analytics() -> list[dict[str, Any]]:
        """Aggregate sales by ERP customer group."""
        return SalesQueries._get_grouped_analytics(
            "customer_group", "customer_group"
        )

    @staticmethod
    def get_payment_mode_analytics() -> list[dict[str, Any]]:
        """Aggregate sales by mode of payment."""
        return SalesQueries._get_grouped_analytics(
            "mode_of_payment", "mode_of_payment"
        )

    @staticmethod
    def get_territory_analytics() -> list[dict[str, Any]]:
        """Aggregate sales by ERP territory."""
        return SalesQueries._get_grouped_analytics(
            "territory", "territory"
        )

    @staticmethod
    def _get_grouped_analytics(
        column_name: str,
        output_name: str,
    ) -> list[dict[str, Any]]:
        """Return grouped revenue, quantity and transaction counts."""
        allowed_columns = {
            "customer_group",
            "mode_of_payment",
            "territory",
        }
        if column_name not in allowed_columns:
            raise ValueError("Unsupported analytics grouping column.")

        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT
                    COALESCE(NULLIF(TRIM({column_name}), ''), 'Unspecified')
                        AS group_name,
                    COALESCE(SUM(amount), 0) AS revenue_excluding_tax,
                    COALESCE(SUM(total_amount), 0) AS revenue_including_tax,
                    COALESCE(SUM(total_tax), 0) AS total_tax,
                    COALESCE(SUM(stock_qty), 0) AS quantity,
                    COUNT(*) AS transaction_rows,
                    COUNT(DISTINCT invoice) AS invoice_count
                FROM sales
                WHERE transaction_type = 'Sale'
                  AND LOWER(TRIM(COALESCE(customer, ''))) NOT IN (
                    'aqvastar smart flow solutions (internal)',
                    'aqvastar smart flow solutions - w2',
                    'aqvastar smart flow solutions -delhi'
                )
                GROUP BY group_name
                ORDER BY revenue_excluding_tax DESC
                """
            )
            rows = cursor.fetchall()
            return [
                {output_name: row["group_name"], **dict(row)}
                for row in rows
            ]
        finally:
            conn.close()

    @staticmethod
    def get_latest_posting_date() -> pd.Timestamp | None:
        """Return the latest transaction date in the sales database."""

        conn = get_connection()

        try:
            cursor = conn.cursor()
            cursor.execute("SELECT MAX(posting_date) FROM sales")
            row = cursor.fetchone()

            if row is None or row[0] is None:
                return None

            parsed_date = pd.to_datetime(row[0], errors="coerce")

            if pd.isna(parsed_date):
                return None

            return pd.Timestamp(parsed_date)

        finally:
            conn.close()

    @staticmethod
    def get_upload_history(limit: int = 20) -> list[dict[str, Any]]:
        """Return recent upload history."""

        return get_upload_history(limit=limit)

    @staticmethod
    def get_last_upload() -> dict[str, Any] | None:
        """Return the latest upload."""

        return get_last_upload()