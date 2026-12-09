import sqlite3
import pandas as pd


def main() -> None:
    with sqlite3.connect("data/sales.db") as conn:
        categories = pd.read_sql_query(
            """
            SELECT
                COALESCE(NULLIF(TRIM(item_group), ''), '(Blank)') AS category,
                COUNT(*) AS records
            FROM sales
            GROUP BY COALESCE(NULLIF(TRIM(item_group), ''), '(Blank)')
            ORDER BY records DESC
            """,
            conn,
        )

    print("\nPRODUCT CATEGORIES")
    print("=" * 45)
    print(categories.to_string(index=False))
    print(f"\nTotal categories: {len(categories)}")


if __name__ == "__main__":
    main()