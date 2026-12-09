import sqlite3
from pathlib import Path
from typing import Any

# =====================================================
# Database Configuration
# =====================================================

DB_PATH = Path("data/sales.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _ensure_upload_tracking_schema(conn: sqlite3.Connection) -> None:
    """Add upload-to-record ownership to existing databases safely."""
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(sales)")
    sales_columns = {str(row["name"]) for row in cursor.fetchall()}

    if not sales_columns:
        return

    migration_columns = {
        "upload_id": "INTEGER",
        "customer_group": "TEXT",
        "mode_of_payment": "TEXT",
        "territory": "TEXT",
        "cgst_rate": "REAL",
        "cgst_amount": "REAL",
        "igst_rate": "REAL",
        "igst_amount": "REAL",
        "sgst_rate": "REAL",
        "sgst_amount": "REAL",
        "professional_fees_rate": "REAL",
        "professional_fees_amount": "REAL",
        "total_tax": "REAL",
        "total_other_charges": "REAL",
        "total_amount": "REAL",
    }

    for column_name, column_type in migration_columns.items():
        if column_name not in sales_columns:
            cursor.execute(
                f"ALTER TABLE sales ADD COLUMN {column_name} {column_type}"
            )

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_sales_upload_id ON sales(upload_id)"
    )


def get_connection() -> sqlite3.Connection:
    """Create a database connection and apply lightweight schema migration."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_upload_tracking_schema(conn)
    conn.commit()
    return conn


def create_database() -> None:
    """Create all required tables and migrate existing sales databases."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_hash TEXT,
            invoice TEXT NOT NULL,
            item_code TEXT NOT NULL,
            item_name TEXT NOT NULL,
            item_group TEXT,
            customer TEXT NOT NULL,
            place_of_supply TEXT,
            posting_date DATE NOT NULL,
            stock_qty REAL NOT NULL,
            discount_percent REAL,
            rate REAL NOT NULL,
            amount REAL NOT NULL,
            transaction_type TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            upload_id INTEGER,
            customer_group TEXT,
            mode_of_payment TEXT,
            territory TEXT,
            cgst_rate REAL,
            cgst_amount REAL,
            igst_rate REAL,
            igst_amount REAL,
            sgst_rate REAL,
            sgst_amount REAL,
            professional_fees_rate REAL,
            professional_fees_amount REAL,
            total_tax REAL,
            total_other_charges REAL,
            total_amount REAL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS upload_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            upload_timestamp TIMESTAMP NOT NULL,
            file_name TEXT NOT NULL,
            file_hash TEXT NOT NULL,
            rows_read INTEGER NOT NULL,
            rows_after_preprocessing INTEGER NOT NULL,
            rows_inserted INTEGER NOT NULL,
            rows_skipped INTEGER NOT NULL,
            duplicate_file BOOLEAN NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            message TEXT
        )
        """
    )

    _ensure_upload_tracking_schema(conn)
    conn.commit()
    conn.close()
    print("Database created successfully.")


if __name__ == "__main__":
    create_database()
