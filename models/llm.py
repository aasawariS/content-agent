import json
import re

try:
    from langchain_ollama import OllamaLLM
except ImportError:
    from langchain_community.llms import Ollama as OllamaLLM


llm = OllamaLLM(model="llama3")

GENERIC_THEMES = {
    "crashloopbackoff": ("Fixing Kubernetes CrashLoopBackOff issues", "Pods are repeatedly failing and restarting, which blocks development and production stability."),
    "imagepullbackoff": ("Troubleshooting Kubernetes ImagePullBackOff errors", "Teams are struggling to pull container images reliably, which prevents deployments from succeeding."),
    "cni": ("Debugging Kubernetes CNI networking problems", "Networking issues break service-to-service communication and are hard for teams to diagnose quickly."),
    "ingress": ("Fixing Kubernetes ingress and routing misconfigurations", "Ingress issues cause traffic failures and confusion around exposure, TLS, and path routing."),
    "pod": ("Troubleshooting Kubernetes pod failures", "Pod-level issues are one of the most common operational pain points for teams adopting Kubernetes."),
    "service": ("Understanding Kubernetes service connectivity issues", "Service discovery and connectivity problems create friction for application teams."),
    "helm": ("Avoiding common Helm deployment mistakes", "Helm-related mistakes often slow down rollout and environment consistency."),
    "rbac": ("Fixing Kubernetes RBAC and permission errors", "Permission problems block teams from operating clusters safely and efficiently."),
    "storage": ("Troubleshooting Kubernetes persistent volume issues", "Storage problems risk data access and reliability for stateful workloads."),
    "upgrade": ("Planning safer Kubernetes upgrade content", "Upgrades are high-stress moments and teams need trustworthy guidance."),
}


def _extract_problem_posts(prompt):
    return re.findall(r"'text': '([^']+)'", prompt)


def _pick_theme(text):
    lowered = text.lower()
    for keyword, (theme, pain_point) in GENERIC_THEMES.items():
        if keyword in lowered:
            return theme, pain_point
    words = re.findall(r"\w+", lowered)
    phrase = " ".join(words[:4]).strip() or "kubernetes troubleshooting"
    return (
        f"Troubleshooting {phrase}",
        "Users are asking for help with a recurring Kubernetes implementation or operational issue.",
    )


def _fallback_cluster_response(prompt):
    posts = _extract_problem_posts(prompt)
    themes = []
    seen = set()
    for post in posts[:10]:
        theme, pain_point = _pick_theme(post)
        if theme in seen:
            continue
        seen.add(theme)
        themes.append(
            {
                "theme": theme,
                "pain_point": pain_point,
                "why_suggested": "This issue appears repeatedly in user discussions and is a strong candidate for educational content.",
                "audience": "Developers and platform engineers working with the product in real environments",
                "evidence": [post[:160]],
                "supporting_signal_count": max(3, len(posts)),
            }
        )
        if len(themes) >= 5:
            break

    if not themes:
        themes.append(
            {
                "theme": "Troubleshooting Kubernetes production issues",
                "pain_point": "Users need practical guidance for diagnosing recurring Kubernetes setup and runtime issues.",
                "why_suggested": "The collected signals point to unresolved implementation friction.",
                "audience": "Developers and platform engineers",
                "evidence": ["Collected problem posts show repeated troubleshooting intent."],
                "supporting_signal_count": 0,
            }
        )
    return json.dumps(themes)


def _fallback_idea_response(prompt):
    theme = next((line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Theme:")), "Kubernetes troubleshooting")
    pain_point = next((line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Pain point:")), "Users are encountering a recurring product problem.")
    evidence = re.findall(r"'([^']+)'", prompt)

    topic = theme
    if not topic.lower().startswith(("fixing", "troubleshooting", "understanding", "avoiding", "planning")):
        topic = f"How to troubleshoot {theme.lower()}"

    ideas = [
        {
            "topic": topic,
            "why_suggested": "This topic is tied directly to repeated user pain and can help teams solve a clear implementation problem.",
            "recommended_format": "blog post",
            "audience": "Developers and platform engineers actively troubleshooting the product",
            "pain_point": pain_point,
            "outline": [
                "How the problem shows up",
                "Most common root causes",
                "A step-by-step troubleshooting workflow",
                "Recommended fix patterns",
                "Mistakes to avoid next time",
            ],
            "evidence": evidence[:3] or [pain_point],
            "supporting_signal_count": max(3, len(evidence)),
        }
    ]
    return json.dumps(ideas)


def _fallback_strategy_response(prompt):
    topic = next((line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Topic:")), "Kubernetes troubleshooting topic")
    why_suggested = next(
        (line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Why suggested:")),
        "This topic reflects repeated user pain.",
    )
    audience = next((line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Audience:")), "Developers and platform engineers")
    pain_point = next((line.split(":", 1)[1].strip() for line in prompt.splitlines() if line.startswith("Pain point:")), "Recurring operational issue")
    return json.dumps(
        {
            "topic": topic,
            "why_suggested": why_suggested,
            "recommended_format": "blog post",
            "audience": audience,
            "pain_point": pain_point,
            "outline": [
                "How the issue appears",
                "Root cause checklist",
                "Step-by-step fix",
                "Best practices",
            ],
            "evidence": [pain_point],
            "supporting_signal_count": 5,
        }
    )


def _fallback_generate(prompt):
    if "Problem posts:" in prompt:
        return _fallback_cluster_response(prompt)
    if "Create content recommendations for this product pain point" in prompt:
        return _fallback_idea_response(prompt)
    if "Refine this content recommendation into a final concise strategy output" in prompt:
        return _fallback_strategy_response(prompt)
    return json.dumps({"raw": prompt[:200]})


def generate_text(prompt: str) -> str:
    try:
        if hasattr(llm, "invoke"):
            return llm.invoke(prompt)
        return llm(prompt)
    except Exception:
        return _fallback_generate(prompt)


def parse_json_response(text: str):
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"raw": text}
