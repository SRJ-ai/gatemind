"""
ReplanTool — Stateful adaptive replanning triggered by missed sessions.

PS1 'adapt and re-plan in real time' requirement.

Logic:
  Step 1: Read current state (completed, missed, pending)
  Step 2: Recalculate remaining days
  Step 3: Identify topics at risk
  Step 4: Recompute Priority Scores with urgency factor:
          Urgency = (Days Overdue / Days Remaining) × 0.15
          New Priority = Old Priority + Urgency
  Step 5: Rebuild schedule for pending sessions only
  Step 6: Run VerificationTool on new schedule
  Step 7: Update Readiness Score
  Step 8: Notify user of topics at critical risk

What Replan does NOT do:
  - Does NOT shift all sessions forward by 1 day (naive approach)
  - Does NOT drop topics to fit the new timeline
  - DOES warn if any topic is now impossible to cover
"""
import time
from datetime import date, timedelta
from typing import List, Dict, Optional
from .scheduler import run_schedule_builder_tool, LEARN_DURATION, REVIEW_OFFSETS
from .verification import run_verification_tool


def compute_readiness_score(sessions: List[dict]) -> int:
    """
    Readiness Score = (Topics Completed / Total Topics) × 70
                    + (Reviews On-Track / Total Reviews) × 30
    """
    topic_sessions = [s for s in sessions if s["type"] == "learn"]
    review_sessions = [s for s in sessions if s["type"].startswith("review")]

    if not topic_sessions:
        return 0

    topics_completed = sum(1 for s in topic_sessions if s["status"] == "completed")
    total_topics = len(topic_sessions)

    reviews_completed = sum(1 for s in review_sessions if s["status"] == "completed")
    total_reviews = len(review_sessions)

    topic_component = (topics_completed / total_topics) * 70 if total_topics > 0 else 0
    review_component = (reviews_completed / total_reviews) * 30 if total_reviews > 0 else 0

    return round(topic_component + review_component)


def run_replan_tool(
    all_sessions: List[dict],
    ranked_topics: List[dict],
    days_remaining: int,
    daily_hours: float,
    current_day: int,
    missed_session_id: Optional[str] = None,
) -> dict:
    """
    Stateful replan. Takes the full session list and rebuilds from current state.
    """
    start = time.time()
    logs = []

    # Step 1: Analyze current state
    completed = [s for s in all_sessions if s["status"] == "completed"]
    missed = [s for s in all_sessions if s["status"] == "missed"]
    pending = [s for s in all_sessions if s["status"] == "pending"]

    logs.append(f"  -> Reading current state: {len(completed)} completed, {len(missed)} missed, {len(pending)} pending")

    # Step 2: Recalculate remaining days
    recalc_days = days_remaining - current_day + 1
    logs.append(f"  -> Remaining days recalculated: {recalc_days} (from day {current_day})")

    # Step 3: Identify topics at risk
    completed_topics = {s["topic"] for s in completed if s["type"] == "learn"}
    missed_learn_topics = {s["topic"] for s in missed if s["type"] == "learn"}
    missed_review_topics = {s["topic"] for s in missed if s["type"].startswith("review")}

    at_risk = []
    critical_topics = []

    for topic_item in ranked_topics:
        topic = topic_item["topic"]
        topic_pending = [s for s in pending if s["topic"] == topic]
        topic_missed = [s for s in missed if s["topic"] == topic]

        if topic_missed and topic not in completed_topics:
            overdue_days = len(topic_missed)
            if recalc_days < 5 and topic not in completed_topics:
                critical_topics.append(topic)
                logs.append(f"  -> {topic} is now CRITICAL — insufficient time to cover")
            else:
                at_risk.append(topic)

    if at_risk:
        logs.append(f"  -> Topics at risk: {', '.join(at_risk)}")
    if critical_topics:
        logs.append(f"  -> Topics IMPOSSIBLE to cover: {', '.join(critical_topics)}")

    # Step 4: Recompute priority scores with urgency factor
    logs.append("  -> Recomputing priority scores with urgency factor:")
    adjusted_topics = []
    for topic_item in ranked_topics:
        topic = topic_item["topic"]
        old_score = topic_item["score"]

        topic_missed_count = sum(1 for s in missed if s["topic"] == topic)
        urgency = 0.0
        if topic_missed_count > 0 and recalc_days > 0:
            urgency = (topic_missed_count / recalc_days) * 0.15

        # Urgency boost: 0-15 points
        urgency_boost = round(urgency * 100)
        new_score = min(100, old_score + urgency_boost)

        if urgency_boost > 0:
            logs.append(f"  -> {topic}: {old_score} + {urgency_boost} urgency = {new_score}/100")

        adjusted_topics.append({**topic_item, "score": new_score, "urgency_boost": urgency_boost})

    # Re-rank
    adjusted_topics.sort(key=lambda x: x["score"], reverse=True)
    for i, item in enumerate(adjusted_topics):
        item["rank"] = i + 1

    # Step 5: Rebuild schedule for pending sessions (re-run scheduler with remaining time)
    logs.append(f"  -> Rebuilding schedule for {recalc_days} remaining days...")
    schedule_result = run_schedule_builder_tool(adjusted_topics, recalc_days, daily_hours)
    new_pending_sessions = schedule_result["sessions"]

    # Merge: keep completed/missed, replace pending with new schedule
    # Adjust scheduled_day by adding current_day offset
    for s in new_pending_sessions:
        s["scheduled_day"] = s["scheduled_day"] + current_day - 1
        if s.get("rescheduled_from") is None and s["session_id"]:
            # Mark as rescheduled
            s["rescheduled_from"] = current_day

    all_rebuilt = completed + missed + new_pending_sessions

    # Step 6: Run verification on new schedule
    verify_result = run_verification_tool(
        sessions=all_rebuilt,
        ranked_topics=adjusted_topics,
        days_remaining=days_remaining,
        max_daily_minutes=int(daily_hours * 60),
        available_days=days_remaining - 3,
        daily_load=schedule_result["daily_load"],
    )
    logs.extend(verify_result["logs"])

    # Step 7: Compute readiness score
    readiness = compute_readiness_score(all_rebuilt)
    logs.append(f"  -> Readiness Score updated: {readiness}/100")

    # Step 8: Notify about critical topics
    if critical_topics:
        for ct in critical_topics:
            logs.append(f"  -> WARNING: {ct} flagged as CRITICAL RISK — schedule if any slot opens")

    duration = round(time.time() - start, 4)

    return {
        "sessions": all_rebuilt,
        "ranked_topics": adjusted_topics,
        "readiness_score": readiness,
        "at_risk_topics": at_risk,
        "critical_topics": critical_topics,
        "verification": verify_result,
        "logs": logs,
        "duration": duration,
        "message": (
            f"Schedule rebuilt. {len(completed)} sessions complete, "
            f"{len(at_risk)} topics at risk. Readiness: {readiness}/100."
        ),
    }
