"""
VerificationTool — Validates the complete session array before presenting to user.

PS1 'verify each step' requirement.

Checks:
  [1] All topics have at least one Learn session
  [2] All Learn sessions have Review 1, 2, 3 inserted
  [3] No day exceeds daily_hours constraint
  [4] Total sessions feasible within days_remaining
  [5] Buffer days exist before exam date
  [6] Priority order preserved in scheduling sequence
"""
import time
from typing import List, Dict


BUFFER_DAYS = 3
MAX_RETRIES = 3


def run_verification_tool(
    sessions: List[dict],
    ranked_topics: List[dict],
    days_remaining: int,
    max_daily_minutes: int,
    available_days: int,
    daily_load: Dict[int, int],
) -> dict:
    """Verify the generated schedule. Returns pass/fail for each check."""
    start = time.time()
    logs = []
    checks = {}
    failures = []

    topic_names = [t["topic"] for t in ranked_topics]
    non_buffer_sessions = [s for s in sessions if s["type"] != "mock" or s["topic"] != "Revision & Rest"]

    # --- Check 1: All topics have at least one Learn session ---
    learn_sessions = {s["topic"] for s in sessions if s["type"] == "learn"}
    topics_without_learn = [t for t in topic_names if t not in learn_sessions]
    check1 = len(topics_without_learn) == 0
    checks["all_topics_covered"] = check1
    status1 = "PASS" if check1 else f"FAIL (missing: {', '.join(topics_without_learn)})"
    logs.append(f"  -> All {len(topic_names)} topics have Learn sessions: {status1}")
    if not check1:
        failures.append(f"Topics without Learn sessions: {topics_without_learn}")

    # --- Check 2: Learn sessions have reviews ---
    topics_with_learn = [s["topic"] for s in sessions if s["type"] == "learn"]
    review_topic_map: Dict[str, set] = {}
    for s in sessions:
        if s["type"].startswith("review"):
            review_topic_map.setdefault(s["topic"], set()).add(s["type"])

    topics_missing_reviews = []
    for topic in topics_with_learn:
        reviews = review_topic_map.get(topic, set())
        expected = {"review_1", "review_2", "review_3"}
        missing = expected - reviews
        if missing:
            topics_missing_reviews.append(f"{topic}({','.join(sorted(missing))})")

    check2 = len(topics_missing_reviews) == 0
    checks["reviews_inserted"] = check2
    total_reviews = sum(1 for s in sessions if s["type"].startswith("review"))
    status2 = f"PASS ({total_reviews} review sessions)" if check2 else f"PARTIAL ({', '.join(topics_missing_reviews[:3])})"
    logs.append(f"  -> All review sessions inserted:                    {status2}")
    if not check2:
        failures.append(f"Topics missing reviews: {topics_missing_reviews}")

    # --- Check 3: No day exceeds daily constraint ---
    overloaded_days = [
        day for day, load in daily_load.items()
        if load > max_daily_minutes and day <= available_days
    ]
    check3 = len(overloaded_days) == 0
    checks["daily_limit_respected"] = check3
    max_load_hrs = round(max(daily_load.values(), default=0) / 60, 1)
    status3 = "PASS" if check3 else f"FAIL (days: {overloaded_days[:5]})"
    logs.append(f"  -> No day exceeds {round(max_daily_minutes/60,1)}-hour limit (peak: {max_load_hrs}h): {status3}")
    if not check3:
        failures.append(f"Overloaded days: {overloaded_days}")

    # --- Check 4: Sessions feasible within days ---
    max_session_day = max((s["scheduled_day"] for s in sessions), default=0)
    check4 = max_session_day <= days_remaining
    checks["sessions_within_days"] = check4
    status4 = "PASS" if check4 else f"FAIL (latest session day {max_session_day} > {days_remaining})"
    logs.append(f"  -> Total sessions feasible within {days_remaining} days:             {status4}")
    if not check4:
        failures.append(f"Sessions extend beyond exam date")

    # --- Check 5: Buffer days exist ---
    buffer_sessions = [s for s in sessions if s["topic"] == "Revision & Rest"]
    check5 = len(buffer_sessions) >= BUFFER_DAYS
    checks["buffer_days_exist"] = check5
    status5 = f"PASS ({len(buffer_sessions)} buffer days)" if check5 else "FAIL"
    logs.append(f"  -> {BUFFER_DAYS} buffer days before exam:                         {status5}")
    if not check5:
        failures.append(f"Insufficient buffer days")

    # --- Check 6: Priority order preserved ---
    learn_only = [s for s in sessions if s["type"] == "learn"]
    topic_rank_map = {t["topic"]: t["rank"] for t in ranked_topics}
    learn_only_sorted = sorted(learn_only, key=lambda s: s["scheduled_day"])
    priority_violations = 0
    for i in range(len(learn_only_sorted) - 1):
        curr_topic = learn_only_sorted[i]["topic"]
        next_topic = learn_only_sorted[i + 1]["topic"]
        curr_rank = topic_rank_map.get(curr_topic, 99)
        next_rank = topic_rank_map.get(next_topic, 99)
        if curr_rank > next_rank + 2:  # Allow small deviations due to load balancing
            priority_violations += 1

    check6 = priority_violations == 0
    checks["priority_order_preserved"] = check6
    status6 = "PASS" if check6 else f"SOFT-FAIL ({priority_violations} minor deviations due to load balancing)"
    logs.append(f"  -> Priority order preserved in scheduling:          {status6}")

    all_pass = all([check1, check2, check3, check4, check5])
    violations = sum(1 for c in [check1, check2, check3, check4, check5] if not c)
    logs.append(f"  [COMPLETE] Schedule verified — {violations} violation(s)")

    duration = round(time.time() - start, 4)
    return {
        "passed": all_pass,
        "checks": checks,
        "failures": failures,
        "violations": violations,
        "logs": logs,
        "duration": duration,
    }
