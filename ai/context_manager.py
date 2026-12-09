from __future__ import annotations

from typing import Any


class ContextManager:
    """
    Prepares analytical results for the AI prompt.

    Responsibilities:
    - Filter and limit large datasets
    - Preserve relevant metadata
    - Normalize context structure
    - Keep context within a manageable size
    """

    MAX_RECORDS_PER_DATASET = 10
    MAX_STRING_LENGTH = 500
    MAX_CONTEXT_CHARACTERS = 25_000

    def build_context(
        self,
        routed_data: dict[str, Any],
    ) -> dict[str, Any]:

        results = routed_data.get("results", {})

        processed_results = self._process_results(results)

        context: dict[str, Any] = {
            "query": routed_data.get("query", ""),
            "query_type": routed_data.get("query_type", ""),
            "engines_used": routed_data.get(
                "engines_used",
                [],
            ),
            "requires_comparison": routed_data.get(
                "requires_comparison",
                False,
            ),
            "requires_forecast": routed_data.get(
                "requires_forecast",
                False,
            ),
            "results": processed_results,
            "errors": routed_data.get("errors", []),
        }

        context = self._limit_context_size(context)

        return context

    # =====================================================
    # RESULT PROCESSING
    # =====================================================

    def _process_results(
        self,
        results: dict[str, Any],
    ) -> dict[str, Any]:

        processed: dict[str, Any] = {}

        for engine_name, engine_data in results.items():

            processed[engine_name] = self._process_value(
                engine_data
            )

        return processed

    def _process_value(
        self,
        value: Any,
    ) -> Any:

        if isinstance(value, dict):

            return {
                key: self._process_value(item)
                for key, item in value.items()
            }

        if isinstance(value, list):

            limited_records = value[
                :self.MAX_RECORDS_PER_DATASET
            ]

            return [
                self._process_value(item)
                for item in limited_records
            ]

        if isinstance(value, str):

            if len(value) > self.MAX_STRING_LENGTH:
                return (
                    value[:self.MAX_STRING_LENGTH]
                    + "... [truncated]"
                )

            return value

        return value

    # =====================================================
    # CONTEXT SIZE CONTROL
    # =====================================================

    def _limit_context_size(
        self,
        context: dict[str, Any],
    ) -> dict[str, Any]:

        context_size = len(str(context))

        if context_size <= self.MAX_CONTEXT_CHARACTERS:
            return context

        # Reduce the number of records if the context
        # remains too large.
        reduced_results = self._reduce_results(
            context["results"],
            max_records=5,
        )

        context["results"] = reduced_results

        context_size = len(str(context))

        if context_size > self.MAX_CONTEXT_CHARACTERS:

            context["results"] = self._reduce_results(
                reduced_results,
                max_records=3,
            )

        return context

    def _reduce_results(
        self,
        results: dict[str, Any],
        max_records: int,
    ) -> dict[str, Any]:

        reduced: dict[str, Any] = {}

        for engine_name, engine_data in results.items():

            reduced[engine_name] = self._reduce_value(
                engine_data,
                max_records,
            )

        return reduced

    def _reduce_value(
        self,
        value: Any,
        max_records: int,
    ) -> Any:

        if isinstance(value, dict):

            return {
                key: self._reduce_value(
                    item,
                    max_records,
                )
                for key, item in value.items()
            }

        if isinstance(value, list):

            return [
                self._reduce_value(item, max_records)
                for item in value[:max_records]
            ]

        return value

    # =====================================================
    # METADATA
    # =====================================================

    def get_context_summary(
        self,
        context: dict[str, Any],
    ) -> dict[str, Any]:

        return {
            "query": context.get("query"),
            "query_type": context.get("query_type"),
            "engines_used": context.get(
                "engines_used",
                [],
            ),
            "result_sections": list(
                context.get("results", {}).keys()
            ),
            "has_errors": bool(
                context.get("errors")
            ),
        }