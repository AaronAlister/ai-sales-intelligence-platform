from __future__ import annotations

from typing import Any

from ai.query_classifier import classify_query
from ai.engine_router import EngineRouter
from ai.context_manager import ContextManager
from ai.prompt_builder import PromptBuilder
from ai.gemini_service import GeminiService, GeminiServiceError


class AssistantOrchestrator:
    """
    Coordinates the complete Sales Intelligence AI pipeline.

    Pipeline:
    Query → Classification → Engine Routing → Context
    → Prompt Building → Gemini → Response
    """

    def __init__(self) -> None:
        self.engine_router = EngineRouter()
        self.context_manager = ContextManager()
        self.prompt_builder = PromptBuilder()
        self.gemini_service = GeminiService()

    def process_query(self, query: str) -> dict[str, Any]:
        """
        Process a user query through the complete AI pipeline.
        """

        if not query.strip():
            return {
                "success": False,
                "query": query,
                "response": "Please enter a question.",
                "error": "Query cannot be empty.",
            }

        try:
            # 1. Classify the query
            classification = classify_query(query)

            # 2. Route query to analytical engines
            routed_data = self.engine_router.route_query(
                query=query,
                classification=classification,
            )

            # 3. Prepare analytical context
            context = self.context_manager.build_context(
                routed_data
            )

            # 4. Build Gemini prompt
            prompt = self.prompt_builder.build_prompt(
                context
            )

            # 5. Generate AI response
            gemini_result = self.gemini_service.generate_response(
                prompt
            )

            return {
                "success": True,
                "query": query,
                "response": gemini_result["response"],
                "query_type": classification["query_type"],
                "engines_used": routed_data["engines_used"],
                "classification": classification,
                "context_summary": (
                    self.context_manager.get_context_summary(
                        context
                    )
                ),
                "usage": gemini_result.get("usage", {}),
                "model": gemini_result.get("model"),
                "errors": routed_data.get("errors", []),
            }

        except GeminiServiceError as exc:
            return {
                "success": False,
                "query": query,
                "response": (
                    "The AI service is temporarily unavailable. "
                    "Please try again later."
                ),
                "error": str(exc),
            }

        except Exception as exc:
            return {
                "success": False,
                "query": query,
                "response": (
                    "I encountered an error while analyzing "
                    "your question."
                ),
                "error": str(exc),
            }

    def close(self) -> None:
        """Release analytical engine resources."""

        self.engine_router.close()