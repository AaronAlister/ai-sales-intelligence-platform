from ai.assistant_orchestrator import AssistantOrchestrator


def main() -> None:
    assistant = AssistantOrchestrator()

    questions = [
        "How much revenue did we generate?",
        "Which products are performing best?",
        "Who are our top customers?",
        "Which region generates the most revenue?",
        "Are our discounts affecting sales?",
    ]

    for question in questions:
        print("\n" + "=" * 60)
        print(f"QUESTION: {question}")

        result = assistant.process_query(question)

        print("\nRESPONSE:")
        print(result["response"])

        print("\nENGINES USED:")
        print(result.get("engines_used", []))

        print("\nTOKEN USAGE:")
        print(result.get("usage", {}))

        if not result["success"]:
            print("\nERROR:")
            print(result.get("error"))

    assistant.close()


if __name__ == "__main__":
    main()