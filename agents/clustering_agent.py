from config import PROBLEM_SIGNAL_LIMIT
from memory.mongo_client import themes
from memory.vector_store import get_problem_signals
from models.llm import generate_text, parse_json_response


class ClusteringAgent:
    def process(self, product):
        docs = get_problem_signals(product, limit=PROBLEM_SIGNAL_LIMIT)
        problem_samples = [
            {
                "source": doc.get("source"),
                "text": doc.get("text"),
                "url": doc.get("url"),
            }
            for doc in docs
        ]

        prompt = f"""
You are analyzing product-feedback signals for "{product}".

Only use posts where users are clearly describing a problem, failure,
confusion, troubleshooting question, or implementation pain point.

Problem posts:
{problem_samples}

Output JSON:
[
  {{
    "theme":"short clear problem theme",
    "pain_point":"clear description of the problem users are facing",
    "why_suggested":"why this problem deserves content attention now",
    "audience":"who is facing this issue",
    "evidence":["2-3 short pieces of evidence from the posts"],
    "supporting_signal_count": 0
  }}
]
"""
        resp = generate_text(prompt)
        parsed = parse_json_response(resp)
        if isinstance(parsed, dict):
            parsed = [parsed]

        for theme in parsed:
            theme.setdefault("supporting_signal_count", len(docs))
            theme["product"] = product.lower()
            themes.insert_one(theme)
        return parsed
