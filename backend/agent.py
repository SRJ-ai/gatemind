"""
GATEMind Agent Pipeline — Orchestrates the 5 tools with SSE streaming.

Streams events as each tool executes, enabling the live Reasoning Panel.
Event types: tool_call | tool_log | tool_complete | plan_ready | error | done
"""
import asyncio
import json
import time
from typing import AsyncGenerator, Dict, List, Optional

from tools.exam_data import run_exam_data_tool
from tools.priority import run_priority_calculator_tool
from tools.scheduler import run_schedule_builder_tool
from tools.verification import run_verification_tool
from tools.replan import run_replan_tool, compute_readiness_score


def _sse_event(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def stream_tool_execution(
    tool_name: str,
    logs: List[str],
    duration: float,
) -> AsyncGenerator[str, None]:
    """Stream tool_call → tool_log lines → tool_complete."""
    yield _sse_event({"type": "tool_call", "tool": tool_name, "message": f"Calling {tool_name}..."})
    await asyncio.sleep(0.05)

    for log_line in logs:
        yield _sse_event({"type": "tool_log", "message": log_line})
        await asyncio.sleep(0.08)  # Dramatic typing effect

    yield _sse_event({
        "type": "tool_complete",
        "tool": tool_name,
        "duration": duration,
        "message": f"[COMPLETE] {tool_name} executed in {duration}s",
    })
    await asyncio.sleep(0.15)


async def run_agent_pipeline(
    days_remaining: int,
    daily_hours: float,
    weakness_vector: Dict[str, str],
    user_id: str,
) -> AsyncGenerator[str, None]:
    """
    Full agent pipeline: ExamData → Priority → Schedule → Verify → PlanReady.
    Streams SSE events throughout.
    """
    yield _sse_event({"type": "start", "message": "GATEMind agent pipeline initiated..."})
    await asyncio.sleep(0.1)

    # --- Tool 1: ExamDataTool ---
    result1 = run_exam_data_tool()
    async for event in stream_tool_execution("ExamDataTool", result1["logs"], result1["duration"]):
        yield event

    topics = result1["data"]["topics"]

    # --- Tool 2: PriorityCalculatorTool ---
    result2 = run_priority_calculator_tool(topics, weakness_vector)
    async for event in stream_tool_execution("PriorityCalculatorTool", result2["logs"], result2["duration"]):
        yield event

    ranked_topics = result2["ranked"]

    # --- Tool 3: ScheduleBuilderTool ---
    # Handle very short timelines
    effective_topics = ranked_topics
    if days_remaining <= 5:
        effective_topics = ranked_topics[:5]  # Triage: top 5 only
        yield _sse_event({
            "type": "tool_log",
            "message": f"  -> TRIAGE MODE: Only top 5 topics scheduled due to {days_remaining} days remaining"
        })

    result3 = run_schedule_builder_tool(effective_topics, days_remaining, daily_hours)
    async for event in stream_tool_execution("ScheduleBuilderTool", result3["logs"], result3["duration"]):
        yield event

    sessions = result3["sessions"]

    # --- Tool 4: VerificationTool (with retry) ---
    verify_attempts = 0
    verify_result = None

    while verify_attempts < 3:
        verify_result = run_verification_tool(
            sessions=sessions,
            ranked_topics=effective_topics,
            days_remaining=days_remaining,
            max_daily_minutes=result3["max_daily_minutes"],
            available_days=result3["available_days"],
            daily_load=result3["daily_load"],
        )
        verify_attempts += 1

        async for event in stream_tool_execution("VerificationTool", verify_result["logs"], verify_result["duration"]):
            yield event

        if verify_result["passed"]:
            break
        else:
            if verify_attempts < 3:
                yield _sse_event({
                    "type": "tool_log",
                    "message": f"  -> Verification failed ({verify_result['violations']} violations). Retry {verify_attempts}/3..."
                })
                # Retry with slight adjustment: reduce daily_hours by 10% to relax constraint
                adjusted_hours = daily_hours * (1.0 - 0.05 * verify_attempts)
                result3 = run_schedule_builder_tool(effective_topics, days_remaining, adjusted_hours)
                sessions = result3["sessions"]
            else:
                yield _sse_event({
                    "type": "tool_log",
                    "message": f"  -> Max retries reached. Proceeding with best-effort schedule."
                })

    # --- Compute Initial Readiness Score ---
    readiness = 0  # Day 0 baseline

    # --- Finalize ---
    yield _sse_event({
        "type": "status",
        "message": f"PLAN READY. Readiness Score: {readiness}/100 (Day 0 baseline)"
    })
    await asyncio.sleep(0.1)

    # Serialize sessions for response
    serialized_sessions = []
    for s in sessions:
        s_copy = dict(s)
        if s_copy.get("completed_at") is None:
            s_copy["completed_at"] = None
        serialized_sessions.append(s_copy)

    yield _sse_event({
        "type": "plan_ready",
        "data": {
            "user_id": user_id,
            "ranked_topics": ranked_topics,
            "sessions": serialized_sessions,
            "total_sessions": len(sessions),
            "readiness_score": readiness,
            "days_remaining": days_remaining,
            "daily_hours": daily_hours,
            "verification": verify_result,
        }
    })

    yield _sse_event({"type": "done"})


async def run_replan_pipeline(
    all_sessions: List[dict],
    ranked_topics: List[dict],
    days_remaining: int,
    daily_hours: float,
    current_day: int,
    user_id: str,
    missed_session_id: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """
    Replan pipeline: stateful rebuild triggered by missed session.
    Streams SSE events.
    """
    yield _sse_event({"type": "start", "message": "Triggering ReplanTool — stateful schedule rebuild..."})
    await asyncio.sleep(0.1)

    yield _sse_event({"type": "tool_call", "tool": "ReplanTool", "message": "Calling ReplanTool..."})
    await asyncio.sleep(0.05)

    result = run_replan_tool(
        all_sessions=all_sessions,
        ranked_topics=ranked_topics,
        days_remaining=days_remaining,
        daily_hours=daily_hours,
        current_day=current_day,
        missed_session_id=missed_session_id,
    )

    for log_line in result["logs"]:
        yield _sse_event({"type": "tool_log", "message": log_line})
        await asyncio.sleep(0.08)

    yield _sse_event({
        "type": "tool_complete",
        "tool": "ReplanTool",
        "duration": result["duration"],
        "message": f"[COMPLETE] ReplanTool executed in {result['duration']}s",
    })
    await asyncio.sleep(0.1)

    yield _sse_event({"type": "status", "message": result["message"]})

    yield _sse_event({
        "type": "replan_ready",
        "data": {
            "user_id": user_id,
            "sessions": result["sessions"],
            "readiness_score": result["readiness_score"],
            "at_risk_topics": result["at_risk_topics"],
            "critical_topics": result["critical_topics"],
            "message": result["message"],
        }
    })

    yield _sse_event({"type": "done"})
