from config import PRODUCT_NAME
from orchestrator import Orchestrator


if __name__ == "__main__":
    results = Orchestrator().run(PRODUCT_NAME)
    print("\nContent Recommendations:")
    for result in results:
        print(f"\nTopic: {result.get('topic', 'N/A')}")
        print(f"Why suggested: {result.get('why_suggested', 'N/A')}")
        print(f"Recommended format: {result.get('recommended_format', 'N/A')}")
        print(f"Audience: {result.get('audience', 'N/A')}")
        print(f"Pain point: {result.get('pain_point', 'N/A')}")
        print(f"Supporting signals: {result.get('supporting_signal_count', 'N/A')}")
        evidence = result.get("evidence", []) or []
        if evidence:
            print("Evidence:")
            for item in evidence:
                print(f"- {item}")
        outline = result.get("outline", []) or []
        if outline:
            print("Outline:")
            for item in outline:
                print(f"- {item}")
