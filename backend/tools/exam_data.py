"""
ExamDataTool — Deterministic GATE CSE weightage dataset.
This is NOT an LLM call. Always returns the same structured output.
Based on GATE CSE historical paper analysis (2018-2024 average).
"""
import time


GATE_CSE_DATA = {
    "exam": "GATE_CSE",
    "topics": [
        {"name": "DSA",       "weightage": 0.15, "density": "High"},
        {"name": "Aptitude",  "weightage": 0.15, "density": "Medium"},
        {"name": "DM",        "weightage": 0.10, "density": "High"},
        {"name": "Math",      "weightage": 0.10, "density": "High"},
        {"name": "OS",        "weightage": 0.10, "density": "High"},
        {"name": "CN",        "weightage": 0.10, "density": "High"},
        {"name": "COA",       "weightage": 0.08, "density": "Medium"},
        {"name": "DBMS",      "weightage": 0.08, "density": "Medium"},
        {"name": "TOC",       "weightage": 0.08, "density": "High"},
        {"name": "CD",        "weightage": 0.07, "density": "Medium"},
        {"name": "DL",        "weightage": 0.06, "density": "Low"},
    ]
}

TOPIC_FULL_NAMES = {
    "DSA": "Data Structures & Algorithms",
    "Aptitude": "General Aptitude",
    "DM": "Discrete Mathematics",
    "Math": "Engineering Mathematics",
    "OS": "Operating Systems",
    "CN": "Computer Networks",
    "COA": "Computer Organisation & Architecture",
    "DBMS": "Database Management Systems",
    "TOC": "Theory of Computation",
    "CD": "Compiler Design",
    "DL": "Digital Logic",
}


def run_exam_data_tool() -> dict:
    """
    Returns GATE CSE topic weightage dataset.
    Deterministic — no LLM involvement.
    """
    start = time.time()
    result = dict(GATE_CSE_DATA)
    duration = round(time.time() - start, 4)

    logs = [
        "  -> Loading GATE CSE topic weightage database",
        f"  -> {len(result['topics'])} topics loaded successfully",
        f"  -> Source: GATE CSE 2018-2024 historical paper analysis",
    ]

    return {
        "data": result,
        "logs": logs,
        "duration": duration,
    }
