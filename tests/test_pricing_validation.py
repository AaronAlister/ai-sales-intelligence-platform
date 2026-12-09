from engines.pricing_engine import PricingEngine


def main() -> None:
    engine = PricingEngine()

    # Test negative discounts
    print("\n--- NEGATIVE DISCOUNTS ---")

    discount_data = engine._discount_data()

    negative_discounts = discount_data[
        discount_data["discount_percent"] < 0
    ]

    print(negative_discounts)
    print(f"Count: {len(negative_discounts)}")

    # Test zero discounts
    print("\n--- ZERO DISCOUNTS ---")

    zero_discounts = discount_data[
        discount_data["discount_percent"] == 0
    ]

    print(zero_discounts.head(10))
    print(f"Count: {len(zero_discounts)}")

    # Test high discounts
    print("\n--- HIGH DISCOUNTS (50%+) ---")

    high_discounts = discount_data[
        discount_data["discount_percent"] >= 50
    ]   

    print(high_discounts[[
        "item_code",
        "discount_percent",
        "rate",
        "amount",
        "gross_value",
        "discount_amount"
    ]].head(10))

    print(f"Count: {len(high_discounts)}")
    print(
        f"Average discount: "
        f"{high_discounts['discount_percent'].mean():.2f}%"
    )

    # Test discount boundaries
    print("\n--- DISCOUNT BOUNDARIES ---")

    raw_data = engine._sales_data()

    print("100% discounts:")
    print(raw_data[raw_data["discount_percent"] == 100])

    print("\nDiscounts above 100%:")
    print(raw_data[raw_data["discount_percent"] > 100])

    print("\nMaximum discount:")
    print(raw_data["discount_percent"].max())

    # Test discount boundaries
    print("\n--- DISCOUNT BOUNDARIES ---")

    raw_data = engine._sales_data()

    print("100% discounts:")
    print(raw_data[raw_data["discount_percent"] == 100])

    print("\nDiscounts above 100%:")
    print(raw_data[raw_data["discount_percent"] > 100])

    print("\nMaximum discount:")
    print(raw_data["discount_percent"].max())

    # Test discount boundaries
    print("\n--- DISCOUNT BOUNDARIES ---")

    raw_data = engine._sales_data()

    print("100% discounts:")
    print(raw_data[raw_data["discount_percent"] == 100])

    print("\nDiscounts above 100%:")
    print(raw_data[raw_data["discount_percent"] > 100])

    print("\nMaximum discount:")
    print(raw_data["discount_percent"].max())

if __name__ == "__main__":
    main()

