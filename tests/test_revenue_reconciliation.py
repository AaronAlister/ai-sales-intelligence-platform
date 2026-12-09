"""
Revenue reconciliation diagnostic for the AI Sales Intelligence Platform.

Run from the project root:
    python tests/test_revenue_reconciliation.py

The script is read-only. It does not modify the SQLite database.
It checks revenue by transaction type after excluding the three internal accounts,
then compares database-level net revenue with customer-level aggregation.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Any

import pandas as pd


DB_PATH = Path("data/sales.db")
INTERNAL_CUSTOMERS = (
    "aqvastar smart flow solutions (internal)",
    "aqvastar smart flow solutions - w2",
    "aqvastar smart flow solutions -delhi",
)


def main() -> int:
    if not DB_PATH.exists():
        print(f"ERROR: Database not found: {DB_PATH.resolve()}")
        print("Run this script from your project root, where the data folder exists.")
        return 1

    try:
        with sqlite3.connect(DB_PATH) as connection:
            columns = pd.read_sql_query("PRAGMA table_info(sales)", connection)
            available_columns = set(columns["name"].astype(str))

            required = {"customer", "amount", "transaction_type"}
            missing = required - available_columns
            if missing:
                print(f"ERROR: sales table is missing columns: {sorted(missing)}")
                print(f"Available columns: {sorted(available_columns)}")
                return 1

            placeholders = ", ".join("?" for _ in INTERNAL_CUSTOMERS)
            exclusion = (
                "LOWER(TRIM(COALESCE(customer, ''))) "
                f"NOT IN ({placeholders})"
            )

            params: tuple[Any, ...] = INTERNAL_CUSTOMERS

            summary_query = f"""
                SELECT
                    COALESCE(NULLIF(TRIM(transaction_type), ''), '(blank)')
                        AS transaction_type,
                    COUNT(*) AS records,
                    COUNT(DISTINCT customer) AS distinct_customers,
                    SUM(COALESCE(CAST(amount AS REAL), 0)) AS revenue
                FROM sales
                WHERE {exclusion}
                GROUP BY COALESCE(NULLIF(TRIM(transaction_type), ''), '(blank)')
                ORDER BY transaction_type
            """
            summary = pd.read_sql_query(
                summary_query, connection, params=params
            )

            total_query = f"""
                SELECT
                    COUNT(*) AS records,
                    COUNT(DISTINCT customer) AS distinct_customers,
                    SUM(COALESCE(CAST(amount AS REAL), 0)) AS net_revenue
                FROM sales
                WHERE {exclusion}
            """
            totals = pd.read_sql_query(total_query, connection, params=params)

            customer_query = f"""
                SELECT
                    TRIM(customer) AS customer,
                    COUNT(*) AS records,
                    SUM(
                        CASE
                            WHEN LOWER(TRIM(COALESCE(transaction_type, ''))) = 'sale'
                            THEN COALESCE(CAST(amount AS REAL), 0)
                            ELSE 0
                        END
                    ) AS sale_revenue,
                    SUM(
                        CASE
                            WHEN LOWER(TRIM(COALESCE(transaction_type, ''))) = 'return'
                            THEN COALESCE(CAST(amount AS REAL), 0)
                            ELSE 0
                        END
                    ) AS return_revenue,
                    SUM(COALESCE(CAST(amount AS REAL), 0)) AS net_revenue
                FROM sales
                WHERE {exclusion}
                GROUP BY TRIM(customer)
                ORDER BY net_revenue DESC
            """
            customer_totals = pd.read_sql_query(
                customer_query, connection, params=params
            )

            internal_query = """
                SELECT
                    TRIM(customer) AS customer,
                    COUNT(*) AS records,
                    SUM(COALESCE(CAST(amount AS REAL), 0)) AS revenue
                FROM sales
                WHERE LOWER(TRIM(COALESCE(customer, ''))) IN (
                    ?, ?, ?
                )
                GROUP BY TRIM(customer)
                ORDER BY customer
            """
            internal_rows = pd.read_sql_query(
                internal_query, connection, params=params
            )

    except sqlite3.Error as exc:
        print(f"SQLite error: {exc}")
        return 1
    except (OSError, ValueError, KeyError) as exc:
        print(f"Diagnostic error: {exc}")
        return 1

    print("\n=== REVENUE BY TRANSACTION TYPE (3 INTERNAL ACCOUNTS EXCLUDED) ===")
    if summary.empty:
        print("No matching sales records found.")
    else:
        print(summary.to_string(index=False))

    print("\n=== DATABASE TOTALS AFTER EXCLUSION ===")
    print(totals.to_string(index=False))

    print("\n=== CUSTOMER-LEVEL AGGREGATION CHECK ===")
    print(f"Customers in grouped result: {len(customer_totals)}")
    print(
        "Sum of customer net revenue: "
        f"{customer_totals['net_revenue'].sum():,.2f}"
    )
    print(
        "Database net revenue: "
        + totals["net_revenue"].to_string(index=False)
    )

    print("\n=== EXCLUDED INTERNAL ACCOUNTS (FOR VERIFICATION) ===")
    if internal_rows.empty:
        print("No matching internal-account rows found.")
    else:
        print(internal_rows.to_string(index=False))

    output_dir = Path("reports")
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / "revenue_reconciliation_diagnostic.xlsx"

    try:
        with pd.ExcelWriter(output_path) as writer:
            summary.to_excel(writer, sheet_name="By Transaction Type", index=False)
            totals.to_excel(writer, sheet_name="Database Totals", index=False)
            customer_totals.to_excel(writer, sheet_name="Customer Aggregation", index=False)
            internal_rows.to_excel(writer, sheet_name="Excluded Accounts", index=False)
    except (OSError, ValueError, ImportError) as exc:
        print(f"\nCould not write Excel report: {exc}")
        print("The diagnostic results above are still valid.")

    print(f"\nExcel report: {output_path.resolve()}")
    print("\nDiagnostic complete. No database records were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
