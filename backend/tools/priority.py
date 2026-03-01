"""
PriorityCalculatorTool — Applies the Priority Scoring Formula.

Priority Score = (Weightage × 0.50) + (Weakness × 0.30) + (Density × 0.20)

Where:
  Weightage = Normalized topic exam weight (0.0 to 1.0)
  Weakness  = User self-report (High=1.0, Medium=0.6, Low=0.2)
  Density   = Topic study complexity (High=1.0, Medium=0.6, Low=0.2)

Output: Score normalized to 0-100 for display
"""
import time
from typing import Dict, List

DENSITY_VALUES = {"High": 1.0, "Medium": 0.6, "Low": 0.2}
WEAKNESS_VALUES = {"High": 1.0, "Medium": 0.6, "Low": 0.2}
WEAKNESS_LABELS = {1.0: "High", 0.6: "Medium", 0.2: "Low"}

PRIORITY_THRESHOLDS = {
    "CRITICAL": 80,
    "HIGH": 65,
    "MEDIUM": 50,
    "LOW": 0,
}


def get_priority_label(score: int) -> str:
    if score >= PRIORITY_THRESHOLDS["CRITICAL"]:
        return "CRITICAL"
    elif score >= PRIORITY_THRESHOLDS["HIGH"]:
        return "HIGH"
    elif score >= PRIORITY_THRESHOLDS["MEDIUM"]:
        return "MEDIUM"
    else:
        return "LOW"


def compute_priority(weightage: float, weakness: float, density: float) -> float:
    return (weightage * 0.50) + (weakness * 0.30) + (density * 0.20)


def normalize_to_100(raw: float, max_possible: float = 0.60) -> int:
    """Normalize raw score (max ~0.60) to 0-100."""
    return min(100, round((raw / max_possible) * 100))


def run_priority_calculator_tool(
    topics: List[dict],
    weakness_vector: Dict[str, str],
) -> dict:
    """
    Compute priority scores for all topics using the PRD formula.
    weakness_vector: {topic_name: "High" | "Medium" | "Low"}
    """
    start = time.time()
    ranked = []
    logs = [
        "  -> Applying Priority Formula: (Weightage × 0.5) + (Weakness × 0.3) + (Density × 0.2)",
    ]

    for topic in topics:
        name = topic["name"]
        weightage = topic["weightage"]
        density_str = topic["density"]
        density_val = DENSITY_VALUES.get(density_str, 0.6)

        weakness_str = weakness_vector.get(name, "Medium")
        weakness_val = WEAKNESS_VALUES.get(weakness_str, 0.6)

        raw_score = compute_priority(weightage, weakness_val, density_val)
        score = normalize_to_100(raw_score)
        label = get_priority_label(score)

        reason_parts = []
        if weakness_str == "High":
            reason_parts.append("User weak")
        elif weakness_str == "Low":
            reason_parts.append("User strong")
        if weightage >= 0.12:
            reason_parts.append("High weight")
        elif weightage >= 0.09:
            reason_parts.append("Med weight")
        if density_str == "High":
            reason_parts.append("High density")

        reason = " + ".join(reason_parts) if reason_parts else "Baseline"

        log_line = (
            f"  -> {name}: ({weightage}×0.5) + ({weakness_val}×0.3) + ({density_val}×0.2)"
            f" = {raw_score:.3f} → {score}/100  [{label}]"
        )
        if weakness_str == "Low":
            log_line += " — User Strong"

        logs.append(log_line)

        ranked.append({
            "topic": name,
            "score": score,
            "reason": reason,
            "label": label,
            "weightage": weightage,
            "density": density_str,
            "weakness": weakness_str,
            "raw_score": raw_score,
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)
    for i, item in enumerate(ranked):
        item["rank"] = i + 1

    logs.append(f"  [COMPLETE] {len(ranked)} topics ranked")

    duration = round(time.time() - start, 4)
    return {
        "ranked": ranked,
        "logs": logs,
        "duration": duration,
    }
