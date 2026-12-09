from __future__ import annotations

from typing import Any

import pandas as pd

from engines.kpi_engine import KPIEngine
from engines.product_engine import ProductEngine
from engines.customer_engine import CustomerEngine
from engines.regional_engine import RegionalEngine
from engines.pricing_engine import PricingEngine
from engines.forecast_engine import TimeSeriesEngine
from database.queries import SalesQueries

from ai.query_classifier import QueryClassification


class EngineRouter:
    """
    Routes classified business queries to relevant analytics engines.

    Responsibilities:
    - Initialize analytical engines
    - Select relevant engine methods
    - Execute analytical queries
    - Normalize results into JSON-compatible structures
    - Handle individual engine errors
    """

    def __init__(self) -> None:
        self.engines: dict[str, Any] = {
            "kpi": KPIEngine(),
            "product": ProductEngine(),
            "customer": CustomerEngine(),
            "regional": RegionalEngine(),
            "pricing": PricingEngine(),
            "forecast": TimeSeriesEngine(),
            "dimensions": SalesQueries,
        }

    # =====================================================
    # MAIN ROUTER
    # =====================================================

    def route_query(
        self,
        query: str,
        classification: QueryClassification,
    ) -> dict[str, Any]:

        selected_engines = classification["engines"]

        results: dict[str, Any] = {}
        errors: list[str] = []

        for engine_name in selected_engines:

            engine = self.engines.get(engine_name)

            if engine is None:
                errors.append(
                    f"Unknown engine: {engine_name}"
                )
                continue

            try:
                engine_results = self._execute_engine(
                    engine_name=engine_name,
                    query=query,
                    engine=engine,
                )

                results[engine_name] = self._normalize(
                    engine_results
                )

            except Exception as exc:
                errors.append(
                    f"{engine_name} engine error: {str(exc)}"
                )

        return {
            "query": query,
            "query_type": classification["query_type"],
            "engines_used": list(results.keys()),
            "requires_comparison": classification[
                "requires_comparison"
            ],
            "requires_forecast": classification[
                "requires_forecast"
            ],
            "results": results,
            "errors": errors,
        }

    # =====================================================
    # ENGINE EXECUTION
    # =====================================================

    def _execute_engine(
        self,
        engine_name: str,
        query: str,
        engine: Any,
    ) -> dict[str, Any]:

        query_lower = query.casefold()

        if engine_name == "kpi":
            return self._execute_kpi(engine, query_lower)

        if engine_name == "product":
            return self._execute_product(
                engine,
                query_lower,
            )

        if engine_name == "customer":
            return self._execute_customer(
                engine,
                query_lower,
            )

        if engine_name == "regional":
            return self._execute_regional(
                engine,
                query_lower,
            )

        if engine_name == "pricing":
            return self._execute_pricing(
                engine,
                query_lower,
            )

        if engine_name == "forecast":
            return self._execute_forecast(
                engine,
                query_lower,
            )

        if engine_name == "dimensions":
            return self._execute_dimensions(query_lower)

        return {}

    # =====================================================
    # KPI ENGINE
    # =====================================================

    def _execute_kpi(
        self,
        engine: KPIEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {
            "dashboard_summary": engine.dashboard_summary(),
            "gross_sales": engine.gross_sales(),
            "returns_value": engine.returns_value(),
            "net_sales": engine.net_sales(),
            "return_rate": engine.return_rate(),
            "total_orders": engine.total_orders(),
            "average_order_value": engine.average_order_value(),
            "average_items_per_order": (
                engine.average_items_per_order()
            ),
            "gross_quantity": engine.gross_quantity(),
            "net_quantity": engine.net_quantity(),
            "total_returns": engine.total_returns(),
            "total_products": engine.total_products(),
            "total_customers": engine.total_customers(),
            "average_customer_value": (
                engine.average_customer_value()
            ),
            "average_discount": engine.average_discount(),
        }

        if any(
            term in query
            for term in (
                "tax",
                "gst",
                "cgst",
                "sgst",
                "igst",
                "tax inclusive",
                "tax exclusive",
            )
        ):
            tax_method = getattr(engine, "tax_analytics", None)
            if callable(tax_method):
                results["tax_analytics"] = tax_method()
            else:
                results["tax_analytics"] = SalesQueries.get_tax_analytics()

        return results

    # =====================================================
    # PRODUCT ENGINE
    # =====================================================

    def _execute_product(
        self,
        engine: ProductEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {}

        if any(
            word in query
            for word in [
                "best selling",
                "top selling",
                "top seller",
                "most sold",
                "popular",
            ]
        ):
            results["top_selling_products"] = (
                engine.top_selling_products()
            )

        if any(
            word in query
            for word in [
                "lowest selling",
                "slow moving",
                "least selling",
                "bottom selling",
            ]
        ):
            results["bottom_selling_products"] = (
                engine.bottom_selling_products()
            )

        if any(
            word in query
            for word in [
                "highest revenue",
                "revenue product",
                "revenue generated by product",
            ]
        ):
            results["highest_revenue_products"] = (
                engine.highest_revenue_products()
            )

        if any(
            word in query
            for word in [
                "return",
                "returned",
                "refund",
            ]
        ):
            results["return_rate_by_product"] = (
                engine.return_rate_by_product()
            )

        if any(
            word in query
            for word in [
                "pareto",
                "80/20",
                "contribution",
                "contribute",
            ]
        ):
            results["pareto_summary"] = (
                engine.pareto_summary()
            )

            results["product_contribution_summary"] = (
                engine.product_contribution_summary()
            )

        if any(
            word in query
            for word in [
                "abc",
                "class a",
                "class b",
                "class c",
            ]
        ):
            results["abc_summary"] = (
                engine.abc_summary()
            )

        # General product questions.
        if not results:
            results["top_selling_products"] = (
                engine.top_selling_products()
            )

            results["highest_revenue_products"] = (
                engine.highest_revenue_products()
            )

            results["pareto_summary"] = (
                engine.pareto_summary()
            )

        return results

    # =====================================================
    # CUSTOMER ENGINE
    # =====================================================

    def _execute_customer(
        self,
        engine: CustomerEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {}

        if any(
            word in query
            for word in [
                "top customer",
                "highest customer",
                "most valuable",
                "biggest customer",
                "revenue customer",
            ]
        ):
            results["top_customers_by_revenue"] = (
                engine.top_customers_by_revenue()
            )

        if any(
            word in query
            for word in [
                "repeat",
                "loyal",
                "retention",
                "returning",
            ]
        ):
            results["repeat_customers"] = (
                engine.repeat_customers()
            )

            results["purchase_frequency"] = (
                engine.purchase_frequency()
            )

        if any(
            word in query
            for word in [
                "one time",
                "one-time",
                "single purchase",
            ]
        ):
            results["one_time_customers"] = (
                engine.one_time_customers()
            )

        if any(
            word in query
            for word in [
                "active",
                "currently buying",
            ]
        ):
            results["active_customers"] = (
                engine.active_customers()
            )

        if any(
            word in query
            for word in [
                "dormant",
                "inactive",
                "churn",
                "lost customer",
            ]
        ):
            results["dormant_customers"] = (
                engine.dormant_customers()
            )

        if any(
            word in query
            for word in [
                "new customer",
                "acquired",
                "acquisition",
            ]
        ):
            results["new_customers"] = (
                engine.new_customers()
            )

        if any(
            word in query
            for word in [
                "pareto",
                "80/20",
                "contribution",
            ]
        ):
            results["pareto_summary"] = (
                engine.pareto_summary()
            )

        if any(
            word in query
            for word in [
                "abc",
                "class a",
                "class b",
                "class c",
            ]
        ):
            results["abc_summary"] = (
                engine.abc_summary()
            )

        if not results:
            results["customer_summary"] = (
                engine.customer_summary()
            )

            results["top_customers_by_revenue"] = (
                engine.top_customers_by_revenue()
            )

            results["repeat_customers"] = (
                engine.repeat_customers()
            )

        return results

    # =====================================================
    # REGIONAL ENGINE
    # =====================================================

    def _execute_regional(
        self,
        engine: RegionalEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {}

        if "territory" in query or "territories" in query:
            territory_method = getattr(engine, "territory_summary", None)
            if callable(territory_method):
                results["territory_summary"] = territory_method()
            else:
                results["territory_summary"] = (
                    SalesQueries.get_territory_analytics()
                )

        if any(
            word in query
            for word in [
                "declining",
                "decline",
                "weak",
                "underperform",
                "drop",
            ]
        ):
            results["declining_regions"] = (
                engine.declining_regions()
            )

        if any(
            word in query
            for word in [
                "growth",
                "growing",
                "fastest growing",
                "increase",
            ]
        ):
            results["fastest_growing_regions"] = (
                engine.fastest_growing_regions()
            )

            results["regional_growth"] = (
                engine.regional_growth()
            )

        if any(
            word in query
            for word in [
                "top region",
                "highest region",
                "best region",
                "revenue region",
            ]
        ):
            results["top_regions_by_revenue"] = (
                engine.top_regions_by_revenue()
            )

        if any(
            word in query
            for word in [
                "quantity",
                "volume",
                "units",
            ]
        ):
            results["top_regions_by_quantity"] = (
                engine.top_regions_by_quantity()
            )

        if any(
            word in query
            for word in [
                "customer",
                "customers",
            ]
        ):
            results["region_customer_distribution"] = (
                engine.region_customer_distribution()
            )

        if any(
            word in query
            for word in [
                "pareto",
                "80/20",
                "contribution",
            ]
        ):
            results["regional_contribution"] = (
                engine.regional_contribution()
            )

            results["pareto_regions"] = (
                engine.pareto_regions()
            )

        if not results:
            results["region_summary"] = (
                engine.region_summary()
            )

            results["top_regions_by_revenue"] = (
                engine.top_regions_by_revenue()
            )

            results["regional_growth"] = (
                engine.regional_growth()
            )

        return results

    # =====================================================
    # PRICING ENGINE
    # =====================================================

    def _execute_pricing(
        self,
        engine: PricingEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {}

        if any(
            word in query
            for word in [
                "discount",
                "discounted",
                "discounting",
            ]
        ):
            results["pricing_summary"] = (
                engine.pricing_summary()
            )

            results["discount_band_analysis"] = (
                engine.discount_band_analysis()
            )

            results["highest_discounted_products"] = (
                engine.highest_discounted_products()
            )

        if any(
            word in query
            for word in [
                "price",
                "pricing",
                "expensive",
                "cheap",
            ]
        ):
            results["average_selling_price"] = (
                engine.average_selling_price()
            )

            results["highest_priced_products"] = (
                engine.highest_priced_products()
            )

            results["lowest_priced_products"] = (
                engine.lowest_priced_products()
            )

        if any(
            word in query
            for word in [
                "realization",
                "realisation",
                "realized",
                "realised",
            ]
        ):
            results["price_realization"] = (
                engine.price_realization()
            )

        if any(
            word in query
            for word in [
                "sales",
                "revenue",
                "impact",
                "correlation",
            ]
        ):
            results["discount_vs_sales"] = (
                engine.discount_vs_sales()
            )

            results["revenue_after_discounts"] = (
                engine.revenue_after_discounts()
            )

        if not results:
            results["pricing_summary"] = (
                engine.pricing_summary()
            )

            results["discount_vs_sales"] = (
                engine.discount_vs_sales()
            )

        return results

    # =====================================================
    # FORECAST ENGINE
    # =====================================================

    def _execute_forecast(
        self,
        engine: TimeSeriesEngine,
        query: str,
    ) -> dict[str, Any]:

        results: dict[str, Any] = {}

        if any(
            word in query
            for word in [
                "forecast",
                "predict",
                "prediction",
                "expected",
                "future",
                "next month",
                "next quarter",
            ]
        ):
            results["forecast_summary"] = (
                engine.forecast_summary()
            )

            results["forecast_reliability"] = (
                engine.forecast_reliability()
            )

            results["forecast_accuracy"] = (
                engine.forecast_accuracy()
            )

        if any(
            word in query
            for word in [
                "trend",
                "trending",
                "growth",
                "decline",
            ]
        ):
            results["trend_analysis"] = (
                engine.trend_analysis()
            )

            results["overall_trend"] = (
                engine.overall_trend()
            )

            results["revenue_growth_rate"] = (
                engine.revenue_growth_rate()
            )

        if any(
            word in query
            for word in [
                "seasonality",
                "seasonal",
                "month",
                "quarter",
            ]
        ):
            results["seasonality_summary"] = (
                engine.seasonality_summary()
            )

            results["monthly_seasonality"] = (
                engine.monthly_seasonality()
            )

        if not results:
            results["forecast_summary"] = (
                engine.forecast_summary()
            )

            results["trend_analysis"] = (
                engine.trend_analysis()
            )

        return results

    # =====================================================
    # CUSTOMER / PAYMENT DIMENSIONS
    # =====================================================

    @staticmethod
    def _execute_dimensions(query: str) -> dict[str, Any]:
        """Execute ERP customer-group and payment-mode analytics."""
        results: dict[str, Any] = {}

        if any(
            term in query
            for term in ("customer group", "customer segment")
        ):
            results["customer_group_analytics"] = (
                SalesQueries.get_customer_group_analytics()
            )

        if any(
            term in query
            for term in (
                "payment mode",
                "mode of payment",
                "payment method",
                "payment type",
            )
        ):
            results["payment_mode_analytics"] = (
                SalesQueries.get_payment_mode_analytics()
            )

        return results

    # =====================================================
    # RESULT NORMALIZATION
    # =====================================================

    @classmethod
    def _normalize(
        cls,
        value: Any,
    ) -> Any:

        if isinstance(value, pd.DataFrame):
            return value.to_dict(orient="records")

        if isinstance(value, pd.Series):
            return value.to_dict()

        if isinstance(value, dict):
            return {
                str(key): cls._normalize(item)
                for key, item in value.items()
            }

        if isinstance(value, list):
            return [
                cls._normalize(item)
                for item in value
            ]

        if hasattr(value, "item"):
            try:
                return value.item()
            except (ValueError, TypeError):
                pass

        if pd.isna(value):
            return None

        return value

    # =====================================================
    # CLEANUP
    # =====================================================

    def close(self) -> None:
        """Close engines that expose a close method."""

        for engine in self.engines.values():

            close_method = getattr(
                engine,
                "close",
                None,
            )

            if callable(close_method):
                try:
                    close_method()
                except Exception:
                    pass