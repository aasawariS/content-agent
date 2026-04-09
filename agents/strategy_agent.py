from memory.mongo_client import content_strategy
from models.llm import generate_text, parse_json_response


class StrategyAgent:
    def decide(self, ideas):
        strategies = []
        for idea in ideas:
            prompt = f"""
Refine this content recommendation into a final concise strategy output.

Topic: {idea.get('topic', '')}
Why suggested: {idea.get('why_suggested', '')}
Recommended format: {idea.get('recommended_format', '')}
Audience: {idea.get('audience', '')}
Pain point: {idea.get('pain_point', '')}
Outline: {idea.get('outline', [])}
Evidence: {idea.get('evidence', [])}
Supporting signal count: {idea.get('supporting_signal_count', 0)}

Output JSON:
{{
  "topic":"specific topic title",
  "why_suggested":"clear reason this topic should be created",
  "recommended_format":"content format",
  "audience":"target audience",
  "pain_point":"problem being addressed",
  "outline":["3-5 outline points"],
  "evidence":["1-3 short observations"],
  "supporting_signal_count": 0
}}
"""
            resp = generate_text(prompt)
            parsed = parse_json_response(resp)
            content_strategy.insert_one({"idea": idea, "strategy": parsed})
            strategies.append(parsed)
        return strategies
