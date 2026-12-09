import sqlite3

conn = sqlite3.connect("data/sales.db")

print("Schema:")
print(conn.execute("PRAGMA table_info(sales)").fetchall())

print("\nCategory counts:")
print(
    conn.execute("""
        SELECT
            COALESCE(NULLIF(TRIM(item_group), ''), 'Missing') AS category,
            COUNT(*) AS rows
        FROM sales
        GROUP BY category
        ORDER BY rows DESC
    """).fetchall()
)

conn.close()