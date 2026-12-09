import sqlite3
from pathlib import Path

import pandas as pd

from utils.category_filter import apply_category_filter
from utils.customer_filter import exclude_internal_customer


class PricingEngine:
    """
    Pricing Intelligence Engine.

    Analyzes product-level pricing, discounts,
    revenue after discounts, and the relationship
    between discounts and sales.
    """

    def __init__(self, db_path: str = "data/sales.db") -> None:
        self.db_path = Path(db_path)

    # =====================================================
    # DATABASE CONNECTION
    # =====================================================

    def _get_connection(self) -> sqlite3.Connection:
        """
        Creates and returns a connection to the SQLite database.
        """
        return sqlite3.connect(self.db_path)

    # =====================================================
    # LOAD PRICING DATA
    # =====================================================

    def _load_pricing_data(self) -> pd.DataFrame:
        """
        Loads the fields required for pricing analysis.
        """

        query = """
        SELECT
            invoice,
            item_code,
            item_name,
            item_group,
            customer,
            place_of_supply,
            posting_date,
            stock_qty,
            discount_percent,
            rate,
            amount,
            transaction_type
        FROM sales
        """

        with self._get_connection() as conn:
            df = pd.read_sql_query(query, conn)

        return exclude_internal_customer(df)

    # =====================================================
    # CLEAN PRICING DATA
    # =====================================================

    def _clean_pricing_data(
        self,
        df: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Cleans and standardizes pricing data.
        """

        df = df.copy()

        # -------------------------------------------------
        # Clean text columns
        # -------------------------------------------------

        text_columns = [
            "invoice",
            "item_code",
            "item_name",
            "item_group",
            "customer",
            "place_of_supply",
            "transaction_type",
        ]

        for column in text_columns:
            if column in df.columns:
                df[column] = (
                    df[column]
                    .astype("string")
                    .str.strip()
                )

        # -------------------------------------------------
        # Convert numeric columns
        # -------------------------------------------------

        numeric_columns = [
            "stock_qty",
            "discount_percent",
            "rate",
            "amount",
        ]

        for column in numeric_columns:
            df[column] = pd.to_numeric(
                df[column],
                errors="coerce",
            )

        # -------------------------------------------------
        # Required numeric fields
        # -------------------------------------------------

        df = df.dropna(
            subset=[
                "stock_qty",
                "rate",
                "amount",
            ]
        ).copy()

        # Preserve missing discounts as missing data.
        # Discount analytics explicitly use only valid 0-100% values.

        # -------------------------------------------------
        # Convert posting date
        # -------------------------------------------------

        df["posting_date"] = pd.to_datetime(
            df["posting_date"],
            errors="coerce",
        )

        # -------------------------------------------------
        # Normalize transaction type
        # -------------------------------------------------

        df["transaction_type"] = (
            df["transaction_type"]
            .str.strip()
            .str.title()
        )

        return df

    # =====================================================
    # SALES DATA
    # =====================================================

    def _sales_data(self) -> pd.DataFrame:
        """
        Return cleaned Sale transactions for the selected category.

        Returns are excluded from pricing analytics.
        """

        df = self._load_pricing_data()
        df = self._clean_pricing_data(df)

        # Apply category filtering before any aggregation.
        df = apply_category_filter(df)

        return df.loc[
            df["transaction_type"] == "Sale"
        ].copy()

    # =====================================================
    # DISCOUNT DATA (SHARED CALCULATION)
    # =====================================================

    def _discount_data(self) -> pd.DataFrame:
        """
        Returns sales records with validated monetary
        discount calculations.

        Rate is assumed to be the post-discount selling rate.
        """

        df = self._sales_data()

        if df.empty:
            return df.assign(
                original_rate=pd.Series(dtype="float64"),
                gross_value=pd.Series(dtype="float64"),
                discount_amount=pd.Series(dtype="float64"),
            )

        valid = df.loc[
            df["discount_percent"].notna()
            & df["discount_percent"].ge(0)
            & df["discount_percent"].lt(100)
        ].copy()

        if valid.empty:
            return valid.assign(
                original_rate=pd.Series(dtype="float64"),
                gross_value=pd.Series(dtype="float64"),
                discount_amount=pd.Series(dtype="float64"),
            )

        discount_factor = (
            1.0 - valid["discount_percent"] / 100.0
        )

        valid["original_rate"] = (
            valid["rate"] / discount_factor
        )

        valid["gross_value"] = (
            valid["original_rate"] * valid["stock_qty"]
        )

        valid["discount_amount"] = (
            valid["gross_value"] - valid["amount"]
        )

        return valid

    # =====================================================
    # 1. PRICING SUMMARY
    # =====================================================

    def pricing_summary(self) -> pd.DataFrame:
        """
        Returns the overall pricing summary.

        Metrics:
            Revenue
            Quantity
            Orders
            Products
            Average Discount
        """

        df = self._sales_data()

        if df.empty:
            return pd.DataFrame(
                columns=[
                    "Metric",
                    "Value",
                ]
            )

        quantity = float(df["stock_qty"].sum())
        gross_sales = float(df["amount"].sum())

        all_transactions = self._clean_pricing_data(
            self._load_pricing_data()
        )
        all_transactions = apply_category_filter(all_transactions)
        return_rows = all_transactions.loc[
            all_transactions["transaction_type"].eq("Return")
        ]
        returns_value = abs(float(return_rows["amount"].sum()))
        revenue = gross_sales - returns_value

        orders = int(df["invoice"].nunique())
        products = int(df["item_code"].nunique())

        # -------------------------------------------------
        # Revenue-weighted average discount
        # -------------------------------------------------

        discount_df = self._discount_data()

        gross_value = float(
            discount_df["gross_value"].sum()
        )

        total_discount = float(
            discount_df["discount_amount"].sum()
        )

        if gross_value > 0:
            weighted_discount = (
                total_discount / gross_value
            ) * 100.0
        else:
            weighted_discount = 0.0

        return pd.DataFrame(
            {
                "Metric": [
                    "Revenue",
                    "Quantity",
                    "Orders",
                    "Products",
                    "Average Discount",
                ],
                "Value": [
                    revenue,
                    quantity,
                    orders,
                    products,
                    weighted_discount,
                ],
            }
        )

    # =====================================================
    # 2. AVERAGE DISCOUNT BY PRODUCT
    # =====================================================

    def average_discount_by_product(
        self,
    ) -> pd.DataFrame:
        """
        Calculates the average discount for every product.

        Uses validated monetary discount calculations
        (revenue-weighted).

        Returns:
            Item Code
            Product
            Quantity
            Revenue
            Average Discount %
        """

        df = self._discount_data()

        columns = [
            "Item Code",
            "Product",
            "Quantity",
            "Revenue",
            "Average Discount %",
        ]

        if df.empty:
            return pd.DataFrame(columns=columns)

        result = (
            df.groupby(
                ["item_code", "item_name"],
                as_index=False,
            )
            .agg(
                Quantity=("stock_qty", "sum"),
                Revenue=("amount", "sum"),
                Gross_Value=("gross_value", "sum"),
                Discount_Amount=("discount_amount", "sum"),
            )
        )

        result["Average Discount %"] = 0.0

        valid_gross = result["Gross_Value"] > 0

        result.loc[
            valid_gross,
            "Average Discount %",
        ] = (
            result.loc[valid_gross, "Discount_Amount"]
            / result.loc[valid_gross, "Gross_Value"]
        ) * 100.0

        result.rename(
            columns={
                "item_code": "Item Code",
                "item_name": "Product",
            },
            inplace=True,
        )

        result["Average Discount %"] = (
            result["Average Discount %"].round(2)
        )

        return (
            result[columns]
            .sort_values(
                by="Average Discount %",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # =====================================================
    # 3. HIGHEST DISCOUNTED PRODUCTS
    # =====================================================

    def highest_discounted_products(
        self,
        limit: int = 10,
    ) -> pd.DataFrame:
        """
        Returns products with the highest average discounts.
        """

        columns = [
            "Rank",
            "Item Code",
            "Product",
            "Quantity",
            "Revenue",
            "Average Discount %",
        ]

        if limit <= 0:
            return pd.DataFrame(columns=columns)

        result = self.average_discount_by_product()

        if result.empty:
            return pd.DataFrame(columns=columns)

        result = (
            result
            .sort_values(
                by="Average Discount %",
                ascending=False,
            )
            .head(limit)
            .reset_index(drop=True)
        )

        result.insert(
            0,
            "Rank",
            range(1, len(result) + 1),
        )

        return result[
            columns
        ]

    # =====================================================
    # 4. AVERAGE DISCOUNT BY CUSTOMER
    # =====================================================

    def average_discount_by_customer(
        self,
    ) -> pd.DataFrame:
        """
        Returns the average discount given to each customer.

        Uses validated monetary discount calculations
        (revenue-weighted).

        Returns:
            DataFrame containing:
                - Customer
                - Quantity
                - Revenue
                - Average Discount %
        """

        df = self._discount_data()

        columns = [
            "Customer",
            "Quantity",
            "Revenue",
            "Average Discount %",
        ]

        if df.empty:
            return pd.DataFrame(columns=columns)

        df = df.loc[
            df["customer"].notna()
            & df["customer"].ne("")
        ].copy()

        if df.empty:
            return pd.DataFrame(columns=columns)

        result = (
            df.groupby("customer", as_index=False)
            .agg(
                Quantity=("stock_qty", "sum"),
                Revenue=("amount", "sum"),
                Gross_Value=("gross_value", "sum"),
                Discount_Amount=("discount_amount", "sum"),
            )
        )

        result["Average Discount %"] = 0.0

        valid_gross = result["Gross_Value"] > 0

        result.loc[
            valid_gross,
            "Average Discount %",
        ] = (
            result.loc[valid_gross, "Discount_Amount"]
            / result.loc[valid_gross, "Gross_Value"]
        ) * 100.0

        result.rename(
            columns={"customer": "Customer"},
            inplace=True,
        )

        result["Average Discount %"] = (
            result["Average Discount %"].round(2)
        )

        return (
            result[columns]
            .sort_values(
                by="Average Discount %",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # =====================================================
    # 5. AVERAGE DISCOUNT BY REGION
    # =====================================================

    def average_discount_by_region(
        self,
    ) -> pd.DataFrame:
        """
        Returns the average discount given in each region.

        Uses validated monetary discount calculations
        (revenue-weighted).

        Region names are standardized so that
        "34-Pondicherry" and "34-Puducherry"
        roll up together.

        Returns:
            DataFrame containing:
                - Region
                - Quantity
                - Revenue
                - Average Discount %
        """

        df = self._discount_data()

        columns = [
            "Region",
            "Quantity",
            "Revenue",
            "Average Discount %",
        ]

        if df.empty:
            return pd.DataFrame(columns=columns)

        df = df.loc[
            df["place_of_supply"].notna()
            & df["place_of_supply"].ne("")
        ].copy()

        if df.empty:
            return pd.DataFrame(columns=columns)

        # -------------------------------------------------
        # Standardize region names
        # -------------------------------------------------

        df["place_of_supply"] = (
            df["place_of_supply"]
            .astype("string")
            .str.strip()
            .replace(
                {
                    "34-Pondicherry": "34-Puducherry",
                }
            )
        )

        result = (
            df.groupby("place_of_supply", as_index=False)
            .agg(
                Quantity=("stock_qty", "sum"),
                Revenue=("amount", "sum"),
                Gross_Value=("gross_value", "sum"),
                Discount_Amount=("discount_amount", "sum"),
            )
        )

        result["Average Discount %"] = 0.0

        valid_gross = result["Gross_Value"] > 0

        result.loc[
            valid_gross,
            "Average Discount %",
        ] = (
            result.loc[valid_gross, "Discount_Amount"]
            / result.loc[valid_gross, "Gross_Value"]
        ) * 100.0

        result.rename(
            columns={"place_of_supply": "Region"},
            inplace=True,
        )

        result["Average Discount %"] = (
            result["Average Discount %"].round(2)
        )

        return (
            result[columns]
            .sort_values(
                by="Average Discount %",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # =====================================================
    # 6. DISCOUNT BAND ANALYSIS (NEW)
    # =====================================================

    def discount_band_analysis(
        self,
    ) -> pd.DataFrame:
        """
        Groups sales transactions into discount bands.

        Discount bands:
            0-5%
            5-10%
            10-15%
            15-20%
            20%+

        Returns:
            DataFrame containing:
                - Discount Band
                - Orders
                - Quantity
                - Revenue
                - Average Revenue per Order
        """

        df = self._sales_data()

        if df.empty:
            return pd.DataFrame(
                columns=[
                    "Discount Band",
                    "Orders",
                    "Quantity",
                    "Revenue",
                    "Average Revenue per Order",
                ]
            )

        # -------------------------------------------------
        # Keep valid discount records
        # -------------------------------------------------

        valid = df[
            (df["discount_percent"] >= 0)
            & (df["discount_percent"] <= 100)
        ].copy()

        if valid.empty:
            return pd.DataFrame(
                columns=[
                    "Discount Band",
                    "Orders",
                    "Quantity",
                    "Revenue",
                    "Average Revenue per Order",
                ]
            )

        # -------------------------------------------------
        # Create discount bands
        # -------------------------------------------------

        valid["Discount Band"] = pd.cut(
            valid["discount_percent"],
            bins=[
                -0.000001,
                5,
                10,
                15,
                20,
                float("inf"),
            ],
            labels=[
                "0-5%",
                "5-10%",
                "10-15%",
                "15-20%",
                "20%+",
            ],
            include_lowest=True,
            right=False,
        )

        # -------------------------------------------------
        # Aggregate
        # -------------------------------------------------

        result = (
            valid.groupby(
                "Discount Band",
                observed=False,
                as_index=False,
            )
            .agg(
                Orders=("invoice", "nunique"),
                Quantity=("stock_qty", "sum"),
                Revenue=("amount", "sum"),
            )
        )

        # -------------------------------------------------
        # Calculate average revenue per order
        # -------------------------------------------------

        result["Average Revenue per Order"] = 0.0

        valid_orders = result["Orders"] > 0

        result.loc[
            valid_orders,
            "Average Revenue per Order",
        ] = (
            result.loc[
                valid_orders,
                "Revenue",
            ]
            / result.loc[
                valid_orders,
                "Orders",
            ]
        )

        # -------------------------------------------------
        # Preserve business order of discount bands
        # -------------------------------------------------

        band_order = [
            "0-5%",
            "5-10%",
            "10-15%",
            "15-20%",
            "20%+",
        ]

        result["Discount Band"] = pd.Categorical(
            result["Discount Band"],
            categories=band_order,
            ordered=True,
        )

        result = (
            result
            .sort_values("Discount Band")
            .reset_index(drop=True)
        )

        return result

    # =====================================================
    # 7. REVENUE AFTER DISCOUNTS
    # =====================================================

    def revenue_after_discounts(
        self,
    ) -> pd.DataFrame:
        """
        Calculates revenue after discounts for each product.

        The `amount` field is treated as the actual
        post-discount transaction revenue.

        Gross Value and Discount Amount are reconstructed
        via the shared _discount_data() helper, which:

          - Excludes invalid discount records
            (missing, negative, or 100% discounts)
          - Reconstructs the pre-discount rate using:

                List Rate =
                    Rate / (1 - Discount % / 100)

                Gross Value =
                    List Rate × Quantity

                Discount Amount =
                    Gross Value - Revenue

        Note:
            The overall revenue figures elsewhere in the
            engine remain unchanged; only this discount
            analysis filters out invalid discount records.

        Returns:
            Item Code
            Product
            Quantity
            Gross Value
            Discount Amount
            Revenue After Discounts
            Average Discount %
        """

        columns = [
            "Item Code",
            "Product",
            "Quantity",
            "Gross Value",
            "Discount Amount",
            "Revenue After Discounts",
            "Average Discount %",
        ]

        df = self._discount_data()

        if df.empty:
            return pd.DataFrame(columns=columns)

        result = (
            df.groupby(
                ["item_code", "item_name"],
                as_index=False,
            )
            .agg(
                Quantity=("stock_qty", "sum"),
                Gross_Value=("gross_value", "sum"),
                Discount_Amount=("discount_amount", "sum"),
                Revenue_After_Discounts=("amount", "sum"),
            )
        )

        result["Average Discount %"] = 0.0

        valid_gross = result["Gross_Value"] > 0

        result.loc[
            valid_gross,
            "Average Discount %",
        ] = (
            result.loc[valid_gross, "Discount_Amount"]
            / result.loc[valid_gross, "Gross_Value"]
        ) * 100.0

        result.rename(
            columns={
                "item_code": "Item Code",
                "item_name": "Product",
                "Gross_Value": "Gross Value",
                "Discount_Amount": "Discount Amount",
                "Revenue_After_Discounts": (
                    "Revenue After Discounts"
                ),
            },
            inplace=True,
        )

        result["Average Discount %"] = (
            result["Average Discount %"].round(2)
        )

        return (
            result[columns]
            .sort_values(
                by="Revenue After Discounts",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # =====================================================
    # 8. DISCOUNT VS SALES ANALYSIS
    # =====================================================

    def discount_vs_sales(self) -> dict:
        """
        Analyzes the relationship between product-level
        discount percentage and quantity sold.

        Returns:
            correlation
            interpretation
            product_data
        """

        data = self.average_discount_by_product()

        if data.empty:
            return {
                "correlation": 0.0,
                "interpretation": (
                    "No pricing data available."
                ),
                "product_data": data,
            }

        analysis = data[
            [
                "Item Code",
                "Product",
                "Quantity",
                "Revenue",
                "Average Discount %",
            ]
        ].copy()

        analysis = analysis.dropna(
            subset=[
                "Quantity",
                "Average Discount %",
            ]
        )

        if len(analysis) < 2:
            return {
                "correlation": 0.0,
                "interpretation": (
                    "Insufficient product data to "
                    "calculate discount-sales "
                    "correlation."
                ),
                "product_data": (
                    analysis.reset_index(drop=True)
                ),
            }

        correlation_value = analysis[
            "Average Discount %"
        ].corr(
            analysis["Quantity"]
        )

        if pd.isna(correlation_value):
            correlation = 0.0
        else:
            correlation = float(correlation_value)

        # -------------------------------------------------
        # Interpret correlation
        # -------------------------------------------------

        if correlation >= 0.5:
            interpretation = (
                "Strong positive relationship: "
                "products with higher discounts tend "
                "to have higher sales."
            )
        elif correlation >= 0.2:
            interpretation = (
                "Moderate positive relationship: "
                "higher discounts are generally "
                "associated with higher sales."
            )
        elif correlation > -0.2:
            interpretation = (
                "Weak or negligible relationship: "
                "discount level has little linear "
                "relationship with sales."
            )
        elif correlation > -0.5:
            interpretation = (
                "Moderate negative relationship: "
                "higher discounts are generally "
                "associated with lower sales."
            )
        else:
            interpretation = (
                "Strong negative relationship: "
                "products with higher discounts tend "
                "to have lower sales."
            )

        return {
            "correlation": round(
                correlation,
                4,
            ),
            "interpretation": interpretation,
            "product_data": (
                analysis.reset_index(drop=True)
            ),
        }

    # =====================================================
    # 9. PRODUCT PRICING DETAILS
    # =====================================================

    def product_price_details(
        self,
        item_code: str,
    ) -> pd.DataFrame:
        """
        Returns pricing details for a specific product.

        Item-code lookup is:

        - Case-insensitive
        - Whitespace-insensitive

        Example:

            aspfc
            ASPFC
            AspFc

        all resolve to the same product.

        Quantity and Revenue reflect all Sale transactions
        for the product. Discount % is computed from
        validated monetary discount records via the
        shared _discount_data() helper, so invalid
        discount records (missing, negative, or 100%)
        are excluded only from the discount portion.

        Returns:
            Item Code
            Product
            Quantity
            Revenue
            Average Selling Price
            Average Discount %
        """

        code = (
            str(item_code)
            .strip()
            .casefold()
        )

        if not code:
            raise ValueError(
                "Item Code cannot be empty."
            )

        # -------------------------------------------------
        # Load cleaned sales data.
        # -------------------------------------------------

        data = self._sales_data()

        if data.empty:
            raise ValueError(
                f"No pricing data found for Item Code: "
                f"{item_code}"
            )

        # -------------------------------------------------
        # Case-insensitive item-code comparison.
        # -------------------------------------------------

        data["_item_code_lookup"] = (
            data["item_code"]
            .astype("string")
            .str.strip()
            .str.casefold()
        )

        product_data = data[
            data["_item_code_lookup"] == code
        ].copy()

        if product_data.empty:
            raise ValueError(
                f"No pricing data found for Item Code: "
                f"{item_code}"
            )

        # -------------------------------------------------
        # Quantity and Revenue
        # -------------------------------------------------

        quantity = float(
            product_data["stock_qty"].sum()
        )

        revenue = float(
            product_data["amount"].sum()
        )

        # -------------------------------------------------
        # Monetary-weighted discount calculation
        # -------------------------------------------------

        discount_data = self._discount_data()
        discount_data["_item_code_lookup"] = (
            discount_data["item_code"]
            .astype("string")
            .str.strip()
            .str.casefold()
        )

        discount_data = discount_data[
            discount_data["_item_code_lookup"] == code
        ].copy()

        gross_value = float(
            discount_data["gross_value"].sum()
        )
        discount_amount = float(
            discount_data["discount_amount"].sum()
        )

        average_discount = (
            (discount_amount / gross_value) * 100.0
            if gross_value > 0
            else 0.0
        )

        # -------------------------------------------------
        # Average Selling Price
        # -------------------------------------------------

        average_selling_price = (
            revenue / quantity
            if quantity != 0
            else 0.0
        )

        # -------------------------------------------------
        # Return result
        # -------------------------------------------------

        return pd.DataFrame(
            [
                {
                    "Item Code": product_data["item_code"].iloc[0],
                    "Product": product_data["item_name"].iloc[0],
                    "Quantity": round(quantity, 2),
                    "Revenue": round(revenue, 2),
                    "Average Selling Price": round(
                        average_selling_price, 2
                    ),
                    "Average Discount %": round(
                        average_discount, 2
                    ),
                }
            ]
        )

    # =====================================================
    # 10. AVERAGE SELLING PRICE
    # =====================================================

    def average_selling_price(
        self,
    ) -> pd.DataFrame:
        """
        Calculates weighted average selling price
        for every product.

        Formula:

            Revenue / Quantity
        """

        df = self._sales_data()

        columns = [
            "Item Code",
            "Product",
            "Quantity",
            "Revenue",
            "Average Selling Price",
        ]

        if df.empty:
            return pd.DataFrame(columns=columns)

        result = (
            df.groupby(
                [
                    "item_code",
                    "item_name",
                ],
                as_index=False,
            )
            .agg(
                Quantity=("stock_qty", "sum"),
                Revenue=("amount", "sum"),
            )
        )

        result["Average Selling Price"] = 0.0

        valid_quantity = (
            result["Quantity"] != 0
        )

        result.loc[
            valid_quantity,
            "Average Selling Price",
        ] = (
            result.loc[
                valid_quantity,
                "Revenue",
            ]
            /
            result.loc[
                valid_quantity,
                "Quantity",
            ]
        )

        result.rename(
            columns={
                "item_code": "Item Code",
                "item_name": "Product",
            },
            inplace=True,
        )

        result = result[
            columns
        ]

        return (
            result
            .sort_values(
                by="Average Selling Price",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # =====================================================
    # 11. HIGHEST PRICED PRODUCTS
    # =====================================================

    def highest_priced_products(
        self,
        n: int = 10,
    ) -> pd.DataFrame:
        """
        Returns products with the highest
        average selling price.
        """

        if n <= 0:
            raise ValueError(
                "n must be greater than 0."
            )

        result = self.average_selling_price()

        return (
            result
            .head(n)
            .reset_index(drop=True)
            .assign(
                Rank=lambda frame: range(
                    1,
                    len(frame) + 1,
                )
            )
            [
                [
                    "Rank",
                    "Item Code",
                    "Product",
                    "Quantity",
                    "Revenue",
                    "Average Selling Price",
                ]
            ]
        )

    # =====================================================
    # 12. LOWEST PRICED PRODUCTS
    # =====================================================

    def lowest_priced_products(
        self,
        n: int = 10,
    ) -> pd.DataFrame:
        """
        Returns products with the lowest
        average selling price.
        """

        if n <= 0:
            raise ValueError(
                "n must be greater than 0."
            )

        result = (
            self.average_selling_price()
            .sort_values(
                by="Average Selling Price",
                ascending=True,
            )
            .head(n)
            .reset_index(drop=True)
        )

        result.insert(
            0,
            "Rank",
            range(1, len(result) + 1),
        )

        return result

    # =====================================================
    # 13. PRICE REALIZATION
    # =====================================================

    def price_realization(
        self,
    ) -> pd.DataFrame:
        """
        Calculates price realization by product.

        Uses the shared _discount_data() helper, so
        invalid discount records (missing, negative,
        or 100% discounts) are excluded consistently.

        Gross Value is reconstructed as:

            List Rate =
                Rate / (1 - Discount % / 100)

            Gross Value =
                List Rate × Quantity

        Price Realization:

            Revenue / Gross Value × 100

        Returns:
            Item Code
            Product
            Gross Value
            Revenue
            Discount Amount
            Price Realization %
        """

        columns = [
            "Item Code",
            "Product",
            "Gross Value",
            "Revenue",
            "Discount Amount",
            "Price Realization %",
        ]

        df = self._discount_data()

        if df.empty:
            return pd.DataFrame(columns=columns)

        result = (
            df.groupby(
                ["item_code", "item_name"],
                as_index=False,
            )
            .agg(
                Gross_Value=("gross_value", "sum"),
                Revenue=("amount", "sum"),
                Discount_Amount=("discount_amount", "sum"),
            )
        )

        result["Price Realization %"] = 0.0

        valid_gross = result["Gross_Value"] > 0

        result.loc[
            valid_gross,
            "Price Realization %",
        ] = (
            result.loc[valid_gross, "Revenue"]
            / result.loc[valid_gross, "Gross_Value"]
        ) * 100.0

        result.rename(
            columns={
                "item_code": "Item Code",
                "item_name": "Product",
                "Gross_Value": "Gross Value",
                "Discount_Amount": "Discount Amount",
            },
            inplace=True,
        )

        result["Price Realization %"] = (
            result["Price Realization %"].round(2)
        )

        return (
            result[columns]
            .sort_values(
                by="Revenue",
                ascending=False,
            )
            .reset_index(drop=True)
        )



