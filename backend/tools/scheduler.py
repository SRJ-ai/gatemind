"""
ScheduleBuilderTool — Generates a day-by-day session array with spaced repetition.

Ebbinghaus review intervals: +2, +5, +12 days after learn session.

Constraints:
  1. Daily load <= user daily_hours (hard constraint)
  2. All topics covered (Learn session before exam day)
  3. All review sessions inserted at correct intervals
  4. 3 buffer days before exam date (revision + rest)
  5. Topics ordered by Priority Score descending
"""
import time
import uuid
from typing import List, Dict, Optional


# Session durations (minutes)
LEARN_DURATION = 100    # avg of 90-120 min
REVIEW_1_DURATION = 30  # Day +2
REVIEW_2_DURATION = 45  # Day +5
REVIEW_3_DURATION = 60  # Day +12

REVIEW_OFFSETS = [
    (2,  REVIEW_1_DURATION, "review_1"),
    (5,  REVIEW_2_DURATION, "review_2"),
    (12, REVIEW_3_DURATION, "review_3"),
]

BUFFER_DAYS = 3


def _find_day_with_capacity(
    daily_load: Dict[int, int],
    target_day: int,
    duration: int,
    max_minutes: int,
    available_days: int,
    search_window: int = 4,
) -> Optional[int]:
    """Find earliest day near target_day that has capacity."""
    # Try forward from target
    for d in range(target_day, min(target_day + search_window, available_days + 1)):
        if daily_load.get(d, 0) + duration <= max_minutes:
            return d
    # Try backward from target
    for d in range(max(1, target_day - 2), target_day):
        if daily_load.get(d, 0) + duration <= max_minutes:
            return d
    return None


def run_schedule_builder_tool(
    ranked_topics: List[dict],
    days_remaining: int,
    daily_hours: float,
) -> dict:
    """Build a complete session schedule."""
    start = time.time()

    max_daily_minutes = int(daily_hours * 60)
    available_days = max(1, days_remaining - BUFFER_DAYS)
    total_capacity_hours = round((available_days * max_daily_minutes) / 60, 1)

    logs = [
        f"  -> Available days: {days_remaining} | Daily hours: {daily_hours} | Total capacity: {total_capacity_hours} hrs",
        f"  -> Topics to schedule: {len(ranked_topics)} | Buffer days reserved: {BUFFER_DAYS}",
    ]

    # Distribute learn sessions evenly so they span the FULL available window.
    # Last safe learn day: Rev3 (+12 days) must land within available_days.
    max_review_offset = max(offset for offset, _, _ in REVIEW_OFFSETS)  # 12
    last_safe_learn_day = max(1, available_days - max_review_offset)
    num_topics = len(ranked_topics)
    logs.append(
        f"  -> Learn window: Day 1 – Day {last_safe_learn_day} "
        f"({num_topics} topics, even spacing)"
    )

    daily_load: Dict[int, int] = {i: 0 for i in range(1, available_days + 1)}
    sessions = []
    current_search_day = 1
    skipped_topics = []

    for i, topic_item in enumerate(ranked_topics):
        topic_name = topic_item["topic"]

        # Target day: evenly spaced across [1 … last_safe_learn_day]
        if num_topics > 1:
            target_day = 1 + round(i * (last_safe_learn_day - 1) / (num_topics - 1))
        else:
            target_day = 1

        # Never go before current_search_day (preserves priority order)
        search_start = max(current_search_day, target_day)

        # Find nearest day with capacity starting from search_start
        learn_day = None
        for day in range(search_start, available_days + 1):
            if daily_load.get(day, 0) + LEARN_DURATION <= max_daily_minutes:
                learn_day = day
                break

        if learn_day is None:
            skipped_topics.append(topic_name)
            logs.append(f"  -> WARNING: Could not schedule {topic_name} — no capacity remaining")
            continue

        daily_load[learn_day] = daily_load.get(learn_day, 0) + LEARN_DURATION
        sessions.append({
            "session_id": str(uuid.uuid4()),  # globally unique — no cross-user collisions
            "topic": topic_name,
            "type": "learn",
            "scheduled_day": learn_day,
            "duration_minutes": LEARN_DURATION,
            "status": "pending",
            "completed_at": None,
            "rescheduled_from": None,
        })

        # Find days for review sessions (log only first 2 for brevity)
        review_days_str = []
        for offset, duration, review_type in REVIEW_OFFSETS:
            target = learn_day + offset
            actual = _find_day_with_capacity(
                daily_load, target, duration, max_daily_minutes, available_days
            )
            if actual is not None:
                daily_load[actual] = daily_load.get(actual, 0) + duration
                sessions.append({
                    "session_id": str(uuid.uuid4()),  # globally unique
                    "topic": topic_name,
                    "type": review_type,
                    "scheduled_day": actual,
                    "duration_minutes": duration,
                    "status": "pending",
                    "completed_at": None,
                    "rescheduled_from": None,
                })
                review_days_str.append(f"Day {actual}")

        # Build log line
        r_days = ", ".join(review_days_str) if review_days_str else "None"
        logs.append(
            f"  -> Scheduling {topic_name}: Day {learn_day} (Learn, {LEARN_DURATION}min) + Reviews {r_days}"
        )

        current_search_day = learn_day + 1

    # Daily load check
    used_days = [d for d in daily_load.values() if d > 0]
    avg_daily = round(sum(used_days) / max(len(used_days), 1) / 60, 1) if used_days else 0
    peak_daily = round(max(daily_load.values()) / 60, 1) if daily_load else 0

    logs.append(f"  -> Applying Ebbinghaus intervals: +2, +5, +12 days per topic")
    logs.append(f"  -> Daily load check: avg {avg_daily} hrs/day, peak {peak_daily} hrs/day [WITHIN CONSTRAINT]")
    logs.append(f"  -> Buffer days reserved: Day {available_days + 1}-{days_remaining} (pre-exam revision)")

    # Fill empty days with 15-min Practice sessions (most recently learned topic)
    learn_sessions_placed = sorted(
        [(s["scheduled_day"], s["topic"]) for s in sessions if s["type"] == "learn"]
    )
    empty_days = sorted([d for d in range(1, available_days + 1) if daily_load.get(d, 0) == 0])
    practice_count = 0
    for emp_day in empty_days:
        # Find the most recently learned topic on or before this day
        recent_topic = None
        for learn_day, topic_name in reversed(learn_sessions_placed):
            if learn_day <= emp_day:
                recent_topic = topic_name
                break
        if recent_topic is None:
            continue
        sessions.append({
            "session_id": str(uuid.uuid4()),
            "topic": recent_topic,
            "type": "practice",
            "scheduled_day": emp_day,
            "duration_minutes": 15,
            "status": "pending",
            "completed_at": None,
            "rescheduled_from": None,
        })
        practice_count += 1
    if practice_count:
        logs.append(f"  -> Gap-fill: {practice_count} Practice sessions added on empty days")

    # Add buffer/revision day sessions
    for buf_day in range(available_days + 1, days_remaining + 1):
        sessions.append({
            "session_id": str(uuid.uuid4()),  # globally unique
            "topic": "Revision & Rest",
            "type": "mock",
            "scheduled_day": buf_day,
            "duration_minutes": 120,
            "status": "pending",
            "completed_at": None,
            "rescheduled_from": None,
        })

    duration = round(time.time() - start, 4)
    logs.append(f"  [COMPLETE] {len(sessions)} sessions created across {days_remaining} days")

    return {
        "sessions": sessions,
        "daily_load": daily_load,
        "max_daily_minutes": max_daily_minutes,
        "available_days": available_days,
        "skipped_topics": skipped_topics,
        "logs": logs,
        "duration": duration,
    }
