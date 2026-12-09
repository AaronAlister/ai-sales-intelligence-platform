from ai.gemini_service import GeminiService


def test_gemini_connection() -> None:

    gemini = GeminiService()

    result = gemini.generate_response(
        "Explain what a sales intelligence platform does in 3 sentences."
    )

    print("\nGemini Response:")
    print(result["response"])

    print("\nToken Usage:")
    print(result["usage"])

    assert result["success"] is True
    assert result["response"]

if __name__ == "__main__":
    test_gemini_connection()