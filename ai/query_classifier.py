from __future__ import annotations

from typing import TypedDict


class QueryClassification(TypedDict):
    query_type: str
    engines: list[str]
    requires_comparison: bool
    requires_forecast: bool


ENGINE_KEYWORDS: dict[str, list[str]] = {
    "kpi": [
        "revenue",
        "sales",
        "turnover",
        "orders",
        "invoice",
        "overall",
        "overview",
        "performance",
        "business",
        "growth",
    ],
    "product": [
        "product",
        "item",
        "sku",
        "best selling",
        "top seller",
        "slow moving",
        "fast moving",
        "category",
    ],
    "customer": [
        "customer",
        "client",
        "buyer",
        "purchaser",
        "loyal",
        "retention",
        "churn",
    ],
    "regional": [
        "region",
        "state",
        "city",
        "location",
        "geographic",
        "territory",
    ],
    "pricing": [
        "discount",
        "price",
        "pricing",
        "realization",
        "margin",
        "expensive",
        "cheap",
    ],
    "forecast": [
        "forecast",
        "predict",
        "prediction",
        "future",
        "project",
        "expected",
        "next month",
        "next quarter",
    ],
    "dimensions": [
        "customer group",
        "customer segment",
        "payment mode",
        "mode of payment",
        "payment method",
        "payment type",
    ],
}


COMPARISON_KEYWORDS = [
    "compare",
    "comparison",
    "versus",
    "vs",
    "difference",
    "compared to",
    "compared with",
    "change",
    "increased",
    "decreased",
    "growth",
    "decline",
]


def classify_query(question: str) -> QueryClassification:
    """Classify a business question and identify relevant engines."""
    lowered = question.casefold()

    detected_engines: list[str] = []

    # Detect specialized analytical engines first.
    for engine in (
        "product",
        "customer",
        "regional",
        "pricing",
        "forecast",
        "dimensions",
    ):
        keywords = ENGINE_KEYWORDS[engine]
        if engine == "customer" and any(
            phrase in lowered
            for phrase in ("customer group", "customer segment")
        ):
            continue
        if any(keyword in lowered for keyword in keywords):
            detected_engines.append(engine)

    # Determine whether this is a general KPI question.
    kpi_keywords = ENGINE_KEYWORDS["kpi"]
    is_general_kpi = any(
        keyword in lowered
        for keyword in (
            "overall",
            "overview",
            "business performance",
            "total sales",
            "total revenue",
            "how much revenue",
            "how much did we sell",
            "sales performance",
            "tax",
            "gst",
            "cgst",
            "sgst",
            "igst",
            "tax inclusive",
            "tax exclusive",
            "revenue excluding tax",
            "revenue including tax",
        )
    )

    # Add KPI only when explicitly relevant or when no specialized engine
    # has been detected.
    if is_general_kpi or not detected_engines:
        detected_engines.insert(0, "kpi")

    # Detect comparisons.
    requires_comparison = any(
        keyword in lowered
        for keyword in COMPARISON_KEYWORDS
    )

    requires_forecast = "forecast" in detected_engines

    if len(detected_engines) == 1:
        query_type = detected_engines[0]
    else:
        query_type = "multi_engine"

    return {
        "query_type": query_type,
        "engines": detected_engines,
        "requires_comparison": requires_comparison,
        "requires_forecast": requires_forecast,
    }


if __name__ == "__main__":
    test_questions = [
        "How much revenue did we generate?",
        "Which products are performing best?",
        "Who are our top customers?",
        "Which region generates the most revenue?",
        "Are our discounts affecting sales?",
        "What is our expected revenue next month?",
        "Compare product performance across regions.",
        "Give me an overview of the business.",
        "How much GST did we collect?",
        "Compare revenue including and excluding tax.",
        "Which customer group generates the most revenue?",
        "Which payment mode is used most?",
        "Show sales by territory.",
    ]

    for question in test_questions:
        result = classify_query(question)

        print(f"\nQuestion: {question}")
        print(f"Classification: {result}")