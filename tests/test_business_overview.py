import sqlite3
from pathlib import Path


DB_PATH = Path("data/sales.db")


def get_business_overview() -> dict[str, int]:
    """Return total unique products, customers, regions, and invoices."""

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(DISTINCT item_code)
            FROM sales
        """)
        total_products = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT customer)
            FROM sales
        """)
        total_customers = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT place_of_supply)
            FROM sales
            WHERE place_of_supply IS NOT NULL
              AND TRIM(place_of_supply) != ''
        """)
        active_regions = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(DISTINCT invoice)
            FROM sales
            WHERE invoice IS NOT NULL
              AND TRIM(invoice) != ''
        """)
        total_invoices = cursor.fetchone()[0]

    return {
        "total_products": total_products,
        "total_customers": total_customers,
        "active_regions": active_regions,
        "total_invoices": total_invoices,
    }


if __name__ == "__main__":
    overview = get_business_overview()

    print("\n" + "=" * 45)
    print("          BUSINESS OVERVIEW")
    print("=" * 45)

    print(f"Total Products  : {overview['total_products']:,}")
    print(f"Total Customers : {overview['total_customers']:,}")
    print(f"Active Regions  : {overview['active_regions']:,}")
    print(f"Total Invoices  : {overview['total_invoices']:,}")

    print("=" * 45)