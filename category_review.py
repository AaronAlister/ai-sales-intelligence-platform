
import re
import sqlite3
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import pandas as pd


DB_PATH = Path("data/sales.db")
OUTPUT_PATH = Path("reports/category_review.xlsx")


def normalize_category(value: str) -> str:
    """Normalize superficial naming differences for comparison."""
    value = value.casefold().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    words = value.split()

    normalized_words = [
        word[:-1] if len(word) > 3 and word.endswith("s") else word
        for word in words
    ]
    return " ".join(normalized_words)


def compact_category(value: str) -> str:
    """Remove spaces and punctuation after normalization."""
    return re.sub(r"[^a-z0-9]", "", normalize_category(value))


def main() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        categories = pd.read_sql_query(
            """
            SELECT
                TRIM(item_group) AS category,
                COUNT(*) AS records
            FROM sales
            WHERE item_group IS NOT NULL
              AND TRIM(item_group) != ''
            GROUP BY TRIM(item_group)
            ORDER BY category COLLATE NOCASE
            """,
            conn,
        )

    # Part 1: Complete category inventory.
    inventory = categories.copy()
    inventory.insert(0, "No.", range(1, len(inventory) + 1))

    # Part 2: Candidate pairs with only superficial differences.
    category_records = categories.to_dict(orient="records")
    candidates: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()

    for left, right in combinations(category_records, 2):
        name_a = str(left["category"])
        name_b = str(right["category"])

        normalized_a = normalize_category(name_a)
        normalized_b = normalize_category(name_b)

        # Exact match after ignoring case, punctuation, spacing,
        # and basic plural endings.
        if normalized_a != normalized_b:
            # Catch joined/separated words, such as Heatpump/Heat Pump.
            if compact_category(name_a) != compact_category(name_b):
                continue

        pair = tuple(sorted((name_a.casefold(), name_b.casefold())))
        pair_key: tuple[str, str] = (pair[0], pair[1])
        if pair_key in seen:
            continue
        seen.add(pair_key)

        candidates.append(
            {
                "Category A": name_a,
                "Records A": int(left["records"]),
                "Category B": name_b,
                "Records B": int(right["records"]),
                "Combined Records": int(left["records"])
                + int(right["records"]),
                "Reason": "Spacing / capitalization / plural variation",
                "Review Status": "Confirm before merging",
            }
        )

    duplicates = pd.DataFrame(
        candidates,
        columns=[
            "Category A",
            "Records A",
            "Category B",
            "Records B",
            "Combined Records",
            "Reason",
            "Review Status",
        ],
    )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        inventory.to_excel(
            writer,
            sheet_name="All Categories",
            index=False,
        )
        duplicates.to_excel(
            writer,
            sheet_name="Naming Duplicates",
            index=False,
        )

        for worksheet in writer.sheets.values():
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column_cells in worksheet.columns:
                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column_cells
                )
                worksheet.column_dimensions[
                    column_cells[0].column_letter
                ].width = min(max_length + 3, 45)

    print(f"Categories checked: {len(inventory)}")
    print(f"Likely naming duplicates: {len(duplicates)}")
    print(f"Report saved to: {OUTPUT_PATH.resolve()}")

    print("\nALL CATEGORIES")
    print(inventory.to_string(index=False))

    print("\nLIKELY NAMING DUPLICATES")
    if duplicates.empty:
        print("No exact naming variations detected.")
    else:
        print(duplicates.to_string(index=False))


if __name__ == "__main__":
    main()
