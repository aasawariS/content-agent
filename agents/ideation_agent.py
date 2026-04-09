from memory.mongo_client import content_ideas
from models.llm import generate_text, parse_json_response


class IdeationAgent:
    def generate(self, themes):
        ideas = []
        for theme in themes:
            prompt = f"""
Create content recommendations for this product pain point.

Theme: {theme.get('theme', '')}
Pain point: {theme.get('pain_point', '')}
Why suggested: {theme.get('why_suggested', '')}
Audience: {theme.get('audience', '')}
Evidence: {theme.get('evidence', [])}
Supporting signal count: {theme.get('supporting_signal_count', 0)}

Output JSON list:
[
  {{
    "topic":"specific and clear content topic",
    "why_suggested":"why this topic should be created based on the pain point",
    "recommended_format":"blog post, demo video, workshop, livestream, guide, etc",
    "audience":"who this content is for",
    "pain_point":"the problem this topic addresses",
    "outline":["3-5 specific outline points"],
    "evidence":["1-3 short supporting observations"],
    "supporting_signal_count": 0
  }}
]
"""
            resp = generate_text(prompt)
            parsed = parse_json_response(resp)
            if isinstance(parsed, dict):
                parsed = [parsed]

            for idea in parsed:
                enriched = {
                    "product": theme.get("product", ""),
                    "theme": theme.get("theme", ""),
                    "pain_point": theme.get("pain_point", ""),
                    "supporting_signal_count": theme.get("supporting_signal_count", 0),
                    **idea,
                }
                content_ideas.insert_one(enriched)
                ideas.append(enriched)
        return ideas
