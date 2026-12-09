from __future__ import annotations

import pandas as pd

INTERNAL_CUSTOMER_NAMES: frozenset[str] = frozenset(
    {
        "aqvastar smart flow solutions (internal)",
        "aqvastar smart flow solutions - w2",
        "aqvastar smart flow solutions -delhi",
    }
)


def exclude_internal_customer(
    df: pd.DataFrame,
    customer_column: str = "customer",
) -> pd.DataFrame:
    """Exclude the three specified internal AQUASTAR customer accounts."""
    if customer_column not in df.columns:
        return df.copy()

    normalized = (
        df[customer_column]
        .astype("string")
        .str.strip()
        .str.casefold()
    )
    return df.loc[~normalized.isin(INTERNAL_CUSTOMER_NAMES)].copy()
