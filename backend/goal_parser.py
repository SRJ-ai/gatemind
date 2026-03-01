"""
Goal Parser — Parses natural language exam goal using Gemini API.
Falls back to regex parsing if Gemini is unavailable.
"""
import re
import json
import uuid
import os
from typing import Dict, List, Tuple

# All recognized topic aliases
TOPIC_ALIASES = {
    "dsa": "DSA", "data structures": "DSA", "algorithms": "DSA", "ds": "DSA",
    "os": "OS", "operating systems": "OS", "operating system": "OS",
    "cn": "CN", "computer networks": "CN", "networks": "CN", "networking": "CN",
    "dbms": "DBMS", "database": "DBMS", "databases": "DBMS",
    "toc": "TOC", "theory of computation": "TOC", "automata": "TOC",
    "cd": "CD", "compiler": "CD", "compilers": "CD", "compiler design": "CD",
    "coa": "COA", "computer organisation": "COA", "computer organization": "COA", "architecture": "COA",
    "dm": "DM", "discrete mathematics": "DM", "discrete maths": "DM", "discrete math": "DM",
    "math": "Math", "maths": "Math", "engineering mathematics": "Math", "engineering maths": "Math",
    "dl": "DL", "digital logic": "DL", "digital": "DL",
    "aptitude": "Aptitude", "general aptitude": "Aptitude", "ga": "Aptitude",
}

ALL_TOPICS = ["DSA", "Aptitude", "DM", "Math", "OS", "CN", "COA", "DBMS", "TOC", "CD", "DL"]


def normalize_topic(text: str) -> str | None:
    text_lower = text.strip().lower()
    return TOPIC_ALIASES.get(text_lower)


def regex_parse_goal(goal_text: str) -> Dict:
    """Fallback regex-based parser for the goal text."""
    text = goal_text.lower()

    # Extract days
    days = 45  # default
    day_match = re.search(r'(\d+)\s*(?:day|days)', text)
    if day_match:
        days = int(day_match.group(1))

    # Extract hours
    hours = 4.0  # default
    hour_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:hour|hours|hr|hrs)', text)
    if hour_match:
        hours = float(hour_match.group(1))

    # Cap hours
    hours = min(hours, 8.0)

    # Extract weak topics
    weak_topics = []
    weak_match = re.search(r'weak\s+in\s+([\w\s,&and]+?)(?:\.|strong|$)', text)
    if weak_match:
        weak_str = weak_match.group(1)
        # Split by , and "and"
        parts = re.split(r'[,&]|\band\b', weak_str)
        for part in parts:
            normalized = normalize_topic(part.strip())
            if normalized:
                weak_topics.append(normalized)

    # Extract strong topics
    strong_topics = []
    strong_match = re.search(r'strong\s+in\s+([\w\s,&and]+?)(?:\.|weak|$)', text)
    if strong_match:
        strong_str = strong_match.group(1)
        parts = re.split(r'[,&]|\band\b', strong_str)
        for part in parts:
            normalized = normalize_topic(part.strip())
            if normalized:
                strong_topics.append(normalized)

    # Remaining topics = unknown (default Medium weakness)
    known = set(weak_topics + strong_topics)
    unknown_topics = [t for t in ALL_TOPICS if t not in known]

    return {
        "exam_type": "GATE CSE",
        "days_remaining": max(1, days),
        "daily_hours": hours,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "unknown_topics": unknown_topics,
    }


def build_weakness_vector(
    weak_topics: List[str],
    strong_topics: List[str],
    unknown_topics: List[str],
) -> Dict[str, str]:
    """Build the weakness vector for all topics."""
    vector = {}
    for t in weak_topics:
        vector[t] = "High"
    for t in strong_topics:
        vector[t] = "Low"
    for t in unknown_topics:
        vector[t] = "Medium"
    return vector


async def parse_goal_with_gemini(goal_text: str) -> Dict:
    """Use Gemini to extract structured parameters from the goal text."""
    try:
        import google.generativeai as genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("No API key")

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        prompt = f"""Extract structured exam preparation parameters from this text.

Input: "{goal_text}"

Extract and return ONLY a JSON object with these exact fields:
{{
  "exam_type": "GATE CSE",
  "days_remaining": <integer, number of days>,
  "daily_hours": <float, hours per day, max 8>,
  "weak_topics": <list of topic codes from: DSA, OS, CN, DBMS, TOC, CD, COA, DM, Math, DL, Aptitude>,
  "strong_topics": <list of topic codes>,
  "unknown_topics": <all remaining topics not mentioned>
}}

Rules:
- If days not specified, use 45
- If hours not specified, use 4
- If no weakness mentioned, weak_topics = []
- Map topic names to codes: "Operating Systems"/"OS" -> "OS", "Theory of Computation"/"TOC" -> "TOC", etc.
- unknown_topics = all 11 topics not in weak_topics or strong_topics
- Return ONLY the JSON object, no other text."""

        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Extract JSON from response
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            # Validate and clamp
            parsed["daily_hours"] = min(float(parsed.get("daily_hours", 4.0)), 8.0)
            parsed["days_remaining"] = max(1, int(parsed.get("days_remaining", 45)))
            return parsed
    except Exception:
        pass

    # Fallback to regex
    return regex_parse_goal(goal_text)


def build_confirmation_message(parsed: Dict) -> str:
    weak = ", ".join(parsed["weak_topics"]) if parsed["weak_topics"] else "None"
    strong = ", ".join(parsed["strong_topics"]) if parsed["strong_topics"] else "None"
    return (
        f"I understood: {parsed['exam_type']}, "
        f"{parsed['days_remaining']} days, "
        f"{parsed['daily_hours']} hrs/day, "
        f"Weak in: {weak}, Strong in: {strong}. "
        f"Shall I generate your strategy?"
    )


def get_edge_case_warnings(parsed: Dict) -> List[str]:
    warnings = []
    if parsed["days_remaining"] <= 3:
        warnings.append(
            "CRITICAL: Only " + str(parsed["days_remaining"]) + " days remaining. "
            "Generating triage plan for highest-weightage topics only."
        )
    elif parsed["days_remaining"] <= 10:
        warnings.append(
            f"WARNING: Only {parsed['days_remaining']} days. Plan will prioritize top topics."
        )
    if parsed["daily_hours"] >= 8.0:
        warnings.append("Daily hours capped at 8 for realistic planning.")
    return warnings
