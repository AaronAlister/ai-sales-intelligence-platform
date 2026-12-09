import sqlite3
import pandas as pd

conn = sqlite3.connect("data/sales.db")

df = pd.read_sql_query(
    """
    SELECT stock_qty, rate, amount, discount_percent
    FROM sales
    WHERE transaction_type = 'Sale'
    """,
    conn,
)

conn.close()

for column in ["stock_qty", "rate", "amount", "discount_percent"]:
    df[column] = pd.to_numeric(df[column], errors="coerce")

df = df.dropna(subset=["stock_qty", "rate", "amount"])

df["calculated_amount"] = df["stock_qty"] * df["rate"]
df["difference"] = (df["amount"] - df["calculated_amount"]).abs()

print("Total records:", len(df))
print("Matching Amount ≈ Rate × Quantity:", (df["difference"] < 0.01).sum())
print("Non-matching records:", (df["difference"] >= 0.01).sum())

print("\nDiscount-wise comparison:")
print(
    df.groupby("discount_percent", dropna=False)
    .agg(
        records=("amount", "size"),
        actual_amount=("amount", "sum"),
        calculated_amount=("calculated_amount", "sum"),
    )
    .head(15)
)

# Identify invalid discount records
conn = sqlite3.connect("data/sales.db")

invalid_records = pd.read_sql_query(
    """
    SELECT
        invoice,
        item_code,
        item_name,
        stock_qty,
        rate,
        amount,
        discount_percent
    FROM sales
    WHERE transaction_type = 'Sale'
      AND discount_percent < 0
    """,
    conn,
)

conn.close()

print(invalid_records.to_string(index=False))