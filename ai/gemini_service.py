
from __future__ import annotations

import os
import time
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()


class GeminiServiceError(Exception):
    """Raised when Gemini API requests fail."""


class GeminiService:
    """
    Handles communication with the Gemini API.

    Responsibilities:
    - API initialization
    - Prompt submission
    - Response extraction
    - Retry handling
    - API error handling
    """

    def __init__(
        self,
        model: str = "gemini-3.5-flash-lite",
        temperature: float = 0.3,
        max_output_tokens: int = 2048,
        max_retries: int = 3,
    ) -> None:
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise GeminiServiceError(
                "GEMINI_API_KEY is missing from environment variables."
            )

        self.model = model
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.max_retries = max_retries

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=30_000,
            ),
        )

    # =====================================================
    # GENERATE RESPONSE
    # =====================================================

    def generate_response(
        self,
        prompt: str,
    ) -> dict[str, Any]:

        if not prompt.strip():
            raise GeminiServiceError(
                "Prompt cannot be empty."
            )

        for attempt in range(self.max_retries + 1):

            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig.model_validate(
                        {
                            "temperature": self.temperature,
                            "max_output_tokens": self.max_output_tokens,
                        }
                    ),
                )

                response_text = response.text

                if not response_text:
                    raise GeminiServiceError(
                        "Gemini returned an empty response."
                    )

                return {
                    "response": response_text.strip(),
                    "model": self.model,
                    "success": True,
                    "usage": self._extract_usage(response),
                }

            except GeminiServiceError:
                raise

            except Exception as exc:

                if not self._is_retryable_error(exc):
                    raise GeminiServiceError(
                        f"Gemini API request failed: {exc}"
                    ) from exc

                if attempt >= self.max_retries:
                    raise GeminiServiceError(
                        "Gemini API is temporarily unavailable "
                        f"after {self.max_retries + 1} attempts: {exc}"
                    ) from exc

                wait_time = 2 ** attempt

                print(
                    f"Gemini request failed. "
                    f"Retrying in {wait_time} seconds... "
                    f"(Attempt {attempt + 2}/{self.max_retries + 1})"
                )

                time.sleep(wait_time)

        raise GeminiServiceError(
            "Gemini request failed unexpectedly."
        )

    # =====================================================
    # RETRY HANDLING
    # =====================================================

    @staticmethod
    def _is_retryable_error(
        error: Exception,
    ) -> bool:

        error_message = str(error).lower()

        retryable_codes = (
            "429",
            "500",
            "502",
            "503",
            "504",
        )

        retryable_messages = (
            "unavailable",
            "overloaded",
            "high demand",
            "rate limit",
            "resource exhausted",
            "temporarily unavailable",
            "timeout",
        )

        return (
            any(code in error_message for code in retryable_codes)
            or any(
                message in error_message
                for message in retryable_messages
            )
        )

    # =====================================================
    # USAGE METADATA
    # =====================================================

    @staticmethod
    def _extract_usage(
        response: Any,
    ) -> dict[str, Any]:

        usage_metadata = getattr(
            response,
            "usage_metadata",
            None,
        )

        if usage_metadata is None:
            return {}

        return {
            "prompt_tokens": getattr(
                usage_metadata,
                "prompt_token_count",
                None,
            ),
            "response_tokens": getattr(
                usage_metadata,
                "candidates_token_count",
                None,
            ),
            "total_tokens": getattr(
                usage_metadata,
                "total_token_count",
                None,
            ),
        }
