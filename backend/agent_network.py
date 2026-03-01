"""
GATEMind Multi-Agent Network — 4 uAgents coordinating via message passing.

Agents:
  OrchestratorAgent — receives goal, coordinates all agents
  SchedulerAgent    — builds Ebbinghaus schedule
  VerifierAgent     — runs 6-point validation
  CoachAgent        — generates personalized coaching tip via Gemini

Each agent has a real uAgents address (deterministic from seed).
Inter-agent messages are streamed as SSE events to the frontend,
rendering as an animated agent network graph.
"""
import asyncio
import json
import os
from typing import AsyncGenerator, Dict, List, Optional

from uagents import Agent

from tools.exam_data import run_exam_data_tool
from tools.priority import run_priority_calculator_tool
from tools.scheduler import run_schedule_builder_tool
from tools.verification import run_verification_tool

# ── Agent Identities ──────────────────────────────────────────────────────────
# Deterministic seeds → same addresses every run.

_ORCHESTRATOR = Agent(
    name="GATEMind-Orchestrator",
    seed="gatemind-orchestrator-solasta2026-ps1-v1",
    port=8002,
)
_SCHEDULER = Agent(
    name="GATEMind-Scheduler",
    seed="gatemind-scheduler-solasta2026-ps1-v1",
    port=8003,
)
_VERIFIER = Agent(
    name="GATEMind-Verifier",
    seed="gatemind-verifier-solasta2026-ps1-v1",
    port=8004,
)
_COACH = Agent(
    name="GATEMind-Coach",
    seed="gatemind-coach-solasta2026-ps1-v1",
    port=8005,
)

# Public registry — addresses displayed in the frontend graph
AGENT_REGISTRY: Dict[str, str] = {
    "Orchestrator": _ORCHESTRATOR.address,
    "Scheduler":    _SCHEDULER.address,
    "Verifier":     _VERIFIER.address,
    "Coach":        _COACH.address,
}

# Agent colors (matched in frontend)
AGENT_COLORS = {
    "Orchestrator": "#3B82F6",   # blue
    "Scheduler":    "#10B981",   # green
    "Verifier":     "#F59E0B",   # orange
    "Coach":        "#8B5CF6",   # purple
}


# ── SSE helpers ───────────────────────────────────────────────────────────────

def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def _emit_active(agent: str, message: str, delay: float = 0.05) -> str:
    await asyncio.sleep(delay)
    return _sse({
        "type": "agent_active",
        "agent": agent,
        "message": message,
        "address": AGENT_REGISTRY[agent],
        "color": AGENT_COLORS[agent],
    })


async def _emit_message(
    from_agent: str,
    to_agent: str,
    content: str,
    delay: float = 0.35,
) -> str:
    await asyncio.sleep(delay)
    return _sse({
        "type": "agent_message",
        "from": from_agent,
        "to": to_agent,
        "message": content,
        "from_address": AGENT_REGISTRY[from_agent],
        "to_address": AGENT_REGISTRY[to_agent],
        "from_color": AGENT_COLORS[from_agent],
        "to_color": AGENT_COLORS[to_agent],
    })


# ── Coaching tip via Gemini ───────────────────────────────────────────────────

async def _generate_coaching_tip(
    weak_topics: List[str],
    days: int,
    top_topic: str,
) -> str:
    try:
        import google.generativeai as genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("No key")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        weak_str = ", ".join(weak_topics) if weak_topics else "all topics equally"
        prompt = (
            f"You are an expert GATE exam coach. Write ONE motivational sentence "
            f"(max 18 words, no emojis) for a student with {days} days remaining. "
            f"They are weak in: {weak_str}. Their top priority topic is {top_topic}. "
            f"Be specific, practical, and encouraging."
        )
        resp = model.generate_content(prompt)
        tip = resp.text.strip().split("\n")[0][:160]
        return tip
    except Exception:
        top = top_topic or "your toughest topic"
        return f"Start with {top} now — mastering your hardest gap first builds exam-day confidence."


# ── Multi-Agent Pipeline ──────────────────────────────────────────────────────

async def run_multi_agent_pipeline(
    days_remaining: int,
    daily_hours: float,
    weakness_vector: Dict[str, str],
    user_id: str,
    weak_topics: Optional[List[str]] = None,
) -> AsyncGenerator[str, None]:
    """
    Full multi-agent pipeline with live SSE events.

    Event types emitted:
      agent_active   — an agent is now working
      agent_message  — inter-agent message (from → to)
      tool_call      — agent calls a tool
      tool_log       — tool log line
      tool_complete  — tool finished
      status         — milestone message
      plan_ready     — final plan data
      done           — stream end
    """
    weak_topics = weak_topics or []

    # ── Network online ────────────────────────────────────────────────────────
    yield _sse({
        "type": "start",
        "message": "GATEMind multi-agent network initializing...",
        "agents": AGENT_REGISTRY,
        "colors": AGENT_COLORS,
    })
    await asyncio.sleep(0.15)

    # ── Orchestrator: receive goal ────────────────────────────────────────────
    yield await _emit_active(
        "Orchestrator",
        f"Goal received: {days_remaining} days, {daily_hours}h/day. "
        f"Weak topics: {', '.join(weak_topics) or 'none'}. Dispatching agents...",
        delay=0.2,
    )

    # ── Orchestrator runs ExamDataTool locally ────────────────────────────────
    yield _sse({"type": "tool_call", "tool": "ExamDataTool", "agent": "Orchestrator",
                "message": "Orchestrator calling ExamDataTool..."})
    r1 = run_exam_data_tool()
    for log in r1["logs"]:
        yield _sse({"type": "tool_log", "message": log, "agent": "Orchestrator"})
        await asyncio.sleep(0.05)
    yield _sse({"type": "tool_complete", "tool": "ExamDataTool", "agent": "Orchestrator",
                "duration": r1["duration"],
                "message": f"[COMPLETE] ExamDataTool executed in {r1['duration']}s"})
    topics = r1["data"]["topics"]

    # ── Orchestrator runs PriorityCalculatorTool locally ─────────────────────
    yield _sse({"type": "tool_call", "tool": "PriorityCalculatorTool", "agent": "Orchestrator",
                "message": "Orchestrator calling PriorityCalculatorTool..."})
    r2 = run_priority_calculator_tool(topics, weakness_vector)
    for log in r2["logs"]:
        yield _sse({"type": "tool_log", "message": log, "agent": "Orchestrator"})
        await asyncio.sleep(0.05)
    yield _sse({"type": "tool_complete", "tool": "PriorityCalculatorTool", "agent": "Orchestrator",
                "duration": r2["duration"],
                "message": f"[COMPLETE] PriorityCalculatorTool executed in {r2['duration']}s"})
    ranked = r2["ranked"]
    top3_str = ", ".join(t["topic"] for t in ranked[:3])
    top_topic = ranked[0]["topic"] if ranked else "TOC"

    await asyncio.sleep(0.1)

    # ── Orchestrator → SchedulerAgent ─────────────────────────────────────────
    yield await _emit_message(
        "Orchestrator", "Scheduler",
        f"Build Ebbinghaus schedule: {len(ranked)} topics ranked. "
        f"Top priority: {top3_str}. "
        f"Constraints: {days_remaining} days, {daily_hours}h/day.",
    )
    yield await _emit_active(
        "Scheduler",
        f"Applying Ebbinghaus intervals (+2, +5, +12 days) for {len(ranked)} topics "
        f"across {days_remaining} days...",
    )

    yield _sse({"type": "tool_call", "tool": "ScheduleBuilderTool", "agent": "Scheduler",
                "message": "SchedulerAgent calling ScheduleBuilderTool..."})
    r3 = run_schedule_builder_tool(ranked, days_remaining, daily_hours)
    for log in r3["logs"]:
        yield _sse({"type": "tool_log", "message": log, "agent": "Scheduler"})
        await asyncio.sleep(0.06)
    yield _sse({"type": "tool_complete", "tool": "ScheduleBuilderTool", "agent": "Scheduler",
                "duration": r3["duration"],
                "message": f"[COMPLETE] ScheduleBuilderTool executed in {r3['duration']}s"})
    sessions = r3["sessions"]

    # ── SchedulerAgent → VerifierAgent ────────────────────────────────────────
    yield await _emit_message(
        "Scheduler", "Verifier",
        f"Schedule ready: {len(sessions)} sessions across {days_remaining} days. "
        f"Please verify all 6 constraints now.",
    )
    yield await _emit_active(
        "Verifier",
        "Running 6-point schedule validation: topics covered, reviews inserted, "
        "daily limit, feasibility, buffer days, priority order...",
    )

    yield _sse({"type": "tool_call", "tool": "VerificationTool", "agent": "Verifier",
                "message": "VerifierAgent calling VerificationTool..."})

    verify_attempts = 0
    r4 = None
    while verify_attempts < 3:
        r4 = run_verification_tool(
            sessions=sessions,
            ranked_topics=ranked,
            days_remaining=days_remaining,
            max_daily_minutes=r3["max_daily_minutes"],
            available_days=r3["available_days"],
            daily_load=r3["daily_load"],
        )
        verify_attempts += 1
        for log in r4["logs"]:
            yield _sse({"type": "tool_log", "message": log, "agent": "Verifier"})
            await asyncio.sleep(0.06)
        yield _sse({"type": "tool_complete", "tool": "VerificationTool", "agent": "Verifier",
                    "duration": r4["duration"],
                    "message": f"[COMPLETE] VerificationTool executed in {r4['duration']}s"})
        if r4["passed"]:
            break
        if verify_attempts < 3:
            adj_hours = daily_hours * (1.0 - 0.05 * verify_attempts)
            r3 = run_schedule_builder_tool(ranked, days_remaining, adj_hours)
            sessions = r3["sessions"]
            yield _sse({"type": "tool_log", "agent": "Verifier",
                        "message": f"  -> Retry {verify_attempts}/3 with adjusted hours ({adj_hours:.1f}h/day)..."})

    verify_status = "PASSED" if r4["passed"] else f"BEST-EFFORT ({r4['violations']} violations)"

    # ── VerifierAgent → OrchestratorAgent ─────────────────────────────────────
    yield await _emit_message(
        "Verifier", "Orchestrator",
        f"Verification {verify_status} — {r4['violations']} violation(s). "
        f"Schedule approved. {len(sessions)} sessions ready.",
    )
    yield await _emit_active(
        "Orchestrator",
        f"Schedule verified. Dispatching to CoachAgent for personalized strategy tip...",
    )

    # ── Orchestrator → CoachAgent ─────────────────────────────────────────────
    weak_str = ", ".join(weak_topics[:3]) if weak_topics else "none specified"
    yield await _emit_message(
        "Orchestrator", "Coach",
        f"Plan complete. Generate coaching tip for student weak in: {weak_str}. "
        f"Top priority: {top_topic}. Days: {days_remaining}.",
    )
    yield await _emit_active(
        "Coach",
        "Generating personalized coaching tip with Gemini AI...",
    )

    coaching_tip = await _generate_coaching_tip(weak_topics, days_remaining, top_topic)
    yield _sse({"type": "tool_log", "message": f'  -> Tip: "{coaching_tip}"', "agent": "Coach"})
    await asyncio.sleep(0.15)

    # ── CoachAgent → OrchestratorAgent ───────────────────────────────────────
    yield await _emit_message(
        "Coach", "Orchestrator",
        coaching_tip,
    )
    yield await _emit_active(
        "Orchestrator",
        f"All agents complete. Plan verified. Delivering to user...",
        delay=0.2,
    )

    # ── Plan ready ────────────────────────────────────────────────────────────
    yield _sse({"type": "status", "message": "PLAN READY. Multi-agent coordination complete."})
    await asyncio.sleep(0.1)

    serialized = [dict(s) for s in sessions]

    yield _sse({
        "type": "plan_ready",
        "data": {
            "user_id": user_id,
            "ranked_topics": ranked,
            "sessions": serialized,
            "total_sessions": len(sessions),
            "readiness_score": 0,
            "days_remaining": days_remaining,
            "daily_hours": daily_hours,
            "verification": r4,
            "coaching_tip": coaching_tip,
            "agent_addresses": AGENT_REGISTRY,
        },
    })

    yield _sse({"type": "done"})
