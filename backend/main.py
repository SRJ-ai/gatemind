"""
GATEMind — FastAPI Backend
Autonomous Exam Strategy Agent

Endpoints:
  POST /api/parse-goal          — Parse natural language goal
  GET  /api/generate-plan       — Run agent pipeline (SSE stream)
  GET  /api/plan/{user_id}      — Retrieve current plan
  POST /api/session/{sid}/status — Update session status
  GET  /api/replan/{user_id}    — Trigger adaptive replan (SSE stream)
  GET  /api/readiness/{user_id} — Get readiness score
"""
import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from database import (
    create_tables, get_db, SessionLocal,
    UserProfileDB, TopicDB, SessionDB, PlanMetaDB,
    UserDB, AuthSessionDB, QuestionDB, QuizAttemptDB, ChatMessageDB,
)
from models import GoalInput, ParsedGoal, SessionStatusUpdate, ChatReplanInput, PracticeSubmit
from goal_parser import (
    parse_goal_with_gemini,
    build_weakness_vector,
    build_confirmation_message,
    get_edge_case_warnings,
)
from agent import run_agent_pipeline, run_replan_pipeline
from agent_network import run_multi_agent_pipeline, AGENT_REGISTRY
from tools.replan import compute_readiness_score
from routers.auth import router as auth_router
from routers.admin import router as admin_router
from routers.chat import router as chat_router
from routers.analytics import router as analytics_router
from auth import seed_users
from seed_questions import seed_questions
from seed_demo_data import seed_demo_data

import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

# ---------------------------------------------------------------------------
# Pre-cached fallback plan (§13.2 demo resilience)
# Generated from: "GATE CSE in 45 days. 4 hours daily. Weak in TOC and OS."
# Served verbatim if the live pipeline fails during demo.
# ---------------------------------------------------------------------------
_FALLBACK_PATH = Path(__file__).parent / "fallback_plan.json"

def _load_fallback_events() -> list[str]:
    """Return SSE lines that replay the cached plan_ready event."""
    if not _FALLBACK_PATH.exists():
        return []
    with open(_FALLBACK_PATH) as f:
        cached = json.load(f)
    events = [
        'data: {"type": "start", "message": "GATEMind agent pipeline initiated (cached)..."}\n\n',
        'data: {"type": "tool_call", "tool": "ExamDataTool", "message": "Calling ExamDataTool..."}\n\n',
        'data: {"type": "tool_log", "message": "  -> Loading GATE CSE topic weightage database"}\n\n',
        'data: {"type": "tool_log", "message": "  -> 11 topics loaded successfully"}\n\n',
        'data: {"type": "tool_complete", "tool": "ExamDataTool", "duration": 0.0, "message": "[COMPLETE] ExamDataTool executed in 0.0s"}\n\n',
        'data: {"type": "tool_call", "tool": "PriorityCalculatorTool", "message": "Calling PriorityCalculatorTool..."}\n\n',
        'data: {"type": "tool_log", "message": "  -> Applying Priority Formula: (Weightage x 0.5) + (Weakness x 0.3) + (Density x 0.2)"}\n\n',
        'data: {"type": "tool_log", "message": "  -> OS: 92/100 [CRITICAL]"}\n\n',
        'data: {"type": "tool_log", "message": "  -> TOC: 90/100 [CRITICAL]"}\n\n',
        'data: {"type": "tool_log", "message": "  [COMPLETE] 11 topics ranked"}\n\n',
        'data: {"type": "tool_complete", "tool": "PriorityCalculatorTool", "duration": 0.0, "message": "[COMPLETE] PriorityCalculatorTool executed in 0.0s"}\n\n',
        'data: {"type": "tool_call", "tool": "ScheduleBuilderTool", "message": "Calling ScheduleBuilderTool..."}\n\n',
        'data: {"type": "tool_log", "message": "  -> Available days: 45 | Daily hours: 4.0 | Total capacity: 168.0 hrs"}\n\n',
        'data: {"type": "tool_log", "message": "  -> Applying Ebbinghaus intervals: +2, +5, +12 days per topic"}\n\n',
        'data: {"type": "tool_log", "message": "  -> Buffer days reserved: Day 43-45 (pre-exam revision)"}\n\n',
        'data: {"type": "tool_log", "message": "  [COMPLETE] 59 sessions created across 45 days"}\n\n',
        'data: {"type": "tool_complete", "tool": "ScheduleBuilderTool", "duration": 0.0, "message": "[COMPLETE] ScheduleBuilderTool executed in 0.0s"}\n\n',
        'data: {"type": "tool_call", "tool": "VerificationTool", "message": "Calling VerificationTool..."}\n\n',
        'data: {"type": "tool_log", "message": "  -> All 11 topics have Learn sessions: PASS"}\n\n',
        'data: {"type": "tool_log", "message": "  -> All review sessions inserted: PASS (33 review sessions)"}\n\n',
        'data: {"type": "tool_log", "message": "  -> No day exceeds 4.0-hour limit: PASS"}\n\n',
        'data: {"type": "tool_log", "message": "  -> 3 buffer days before exam: PASS"}\n\n',
        'data: {"type": "tool_log", "message": "  -> Priority order preserved: PASS"}\n\n',
        'data: {"type": "tool_log", "message": "  [COMPLETE] Schedule verified - 0 violation(s)"}\n\n',
        'data: {"type": "tool_complete", "tool": "VerificationTool", "duration": 0.0, "message": "[COMPLETE] VerificationTool executed in 0.0s"}\n\n',
        'data: {"type": "status", "message": "PLAN READY. Readiness Score: 0/100 (Day 0 baseline)"}\n\n',
        f'data: {json.dumps(cached)}\n\n',
        'data: {"type": "done"}\n\n',
    ]
    return events


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    # Seed default users and questions
    db = SessionLocal()
    try:
        seed_users(db)
        seed_questions(db)
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="GATEMind API",
    description="Autonomous Exam Strategy Agent — Solasta 2026",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(admin_router, prefix="/api/admin", tags=["admin"])
app.include_router(chat_router, prefix="/api", tags=["chat"])
app.include_router(analytics_router, prefix="/api", tags=["analytics"])


# ─── Utility ───────────────────────────────────────────────────────────────────

def get_or_create_user(user_id: str, db: Session) -> UserProfileDB:
    user = db.query(UserProfileDB).filter(UserProfileDB.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "GATEMind Agent Online", "version": "1.0.0"}


@app.post("/api/parse-goal")
async def parse_goal(body: GoalInput, db: Session = Depends(get_db)):
    """
    Parse natural language goal and return structured parameters + confirmation.
    Creates a UserProfile in the DB.
    """
    try:
        parsed = await parse_goal_with_gemini(body.goal_text)
    except Exception:
        # Both Gemini and regex failed — serve hardcoded demo defaults (§11 fallback)
        parsed = {
            "exam_type": "GATE CSE",
            "days_remaining": 45,
            "daily_hours": 4.0,
            "weak_topics": ["TOC", "OS"],
            "strong_topics": ["DSA"],
            "unknown_topics": ["Aptitude", "DM", "Math", "CN", "COA", "DBMS", "CD", "DL"],
        }

    # Build weakness vector
    weakness_vector = build_weakness_vector(
        parsed["weak_topics"],
        parsed["strong_topics"],
        parsed["unknown_topics"],
    )

    # Get warnings
    warnings = get_edge_case_warnings(parsed)

    # Create user profile
    user_id = str(uuid.uuid4())
    user = UserProfileDB(
        user_id=user_id,
        exam=parsed["exam_type"].replace(" ", "_"),
        days_remaining=parsed["days_remaining"],
        daily_hours=parsed["daily_hours"],
        weakness_vector=json.dumps(weakness_vector),
    )
    db.add(user)
    db.commit()

    confirmation = build_confirmation_message(parsed)

    return {
        "user_id": user_id,
        "parsed": parsed,
        "weakness_vector": weakness_vector,
        "confirmation": confirmation,
        "warnings": warnings,
    }


@app.get("/api/generate-plan/{user_id}")
async def generate_plan(user_id: str, db: Session = Depends(get_db)):
    """
    Run the full agent pipeline and stream SSE events.
    Returns an SSE stream of tool calls and the final plan.
    """
    user = get_or_create_user(user_id, db)
    weakness_vector = json.loads(user.weakness_vector)

    async def event_stream():
        try:
            async for event_str in run_agent_pipeline(
                days_remaining=user.days_remaining,
                daily_hours=user.daily_hours,
                weakness_vector=weakness_vector,
                user_id=user_id,
            ):
                yield event_str

                # Parse events to capture plan_ready for DB persistence
                try:
                    event_data = json.loads(event_str.replace("data: ", "").strip())
                    if event_data.get("type") == "plan_ready":
                        plan_data = event_data["data"]
                        asyncio.create_task(_persist_plan(plan_data, user, db))
                except Exception:
                    pass
        except Exception as pipeline_err:
            # ── Fallback: serve pre-cached plan so demo continues (§13.2) ──
            fallback_events = _load_fallback_events()
            if fallback_events:
                yield 'data: {"type": "status", "message": "Pipeline error — serving cached demo plan"}\n\n'
                for ev in fallback_events:
                    yield ev
                    await asyncio.sleep(0.05)
                    # Persist fallback plan to DB too
                    try:
                        ev_data = json.loads(ev.replace("data: ", "").strip())
                        if ev_data.get("type") == "plan_ready":
                            asyncio.create_task(_persist_plan(ev_data["data"], user, db))
                    except Exception:
                        pass
            else:
                yield f'data: {{"type": "error", "message": "Pipeline failed: {str(pipeline_err)}"}}\n\n'

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


async def _persist_plan(plan_data: dict, user: UserProfileDB, db: Session = None):
    """Persist the generated plan to SQLite using a fresh session."""
    from database import SessionLocal
    db = SessionLocal()
    try:
        user_id = user.user_id

        # Delete existing plan data for this user
        db.query(SessionDB).filter(SessionDB.user_id == user_id).delete()
        db.query(TopicDB).filter(TopicDB.user_id == user_id).delete()
        db.query(PlanMetaDB).filter(PlanMetaDB.user_id == user_id).delete()

        # Save topics
        for topic_item in plan_data.get("ranked_topics", []):
            topic_db = TopicDB(
                topic_id=str(uuid.uuid4()),
                user_id=user_id,
                name=topic_item["topic"],
                weightage=topic_item["weightage"],
                density=topic_item["density"],
                priority_score=topic_item["score"],
                mastery_level=0.0,
            )
            db.add(topic_db)

        # Save sessions
        for s in plan_data.get("sessions", []):
            session_db = SessionDB(
                session_id=s["session_id"],
                user_id=user_id,
                topic_id="",
                topic_name=s["topic"],
                type=s["type"],
                scheduled_day=s["scheduled_day"],
                duration_minutes=s["duration_minutes"],
                status=s["status"],
            )
            db.add(session_db)

        # Save plan meta
        plan_meta = PlanMetaDB(
            plan_id=str(uuid.uuid4()),
            user_id=user_id,
            total_sessions=plan_data.get("total_sessions", 0),
            readiness_score=0,
            replan_count=0,
        )
        db.add(plan_meta)

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Error persisting plan: {e}")
    finally:
        db.close()


@app.get("/api/plan/{user_id}")
def get_plan(user_id: str, db: Session = Depends(get_db)):
    """Get the current plan for a user."""
    user = get_or_create_user(user_id, db)

    topics = db.query(TopicDB).filter(TopicDB.user_id == user_id).order_by(TopicDB.priority_score.desc()).all()
    sessions = db.query(SessionDB).filter(SessionDB.user_id == user_id).order_by(SessionDB.scheduled_day).all()
    plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == user_id).first()

    weakness_vector = json.loads(user.weakness_vector)

    ranked_topics = [
        {
            "rank": i + 1,
            "topic": t.name,
            "score": t.priority_score,
            "weightage": t.weightage,
            "density": t.density,
            "weakness": weakness_vector.get(t.name, "Medium"),
            "reason": "",
            "label": _get_label(t.priority_score),
        }
        for i, t in enumerate(topics)
    ]

    sessions_list = [
        {
            "session_id": s.session_id,
            "topic": s.topic_name,
            "type": s.type,
            "scheduled_day": s.scheduled_day,
            "duration_minutes": s.duration_minutes,
            "status": s.status,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "rescheduled_from": s.rescheduled_from,
        }
        for s in sessions
    ]

    return {
        "user_id": user_id,
        "days_remaining": user.days_remaining,
        "daily_hours": user.daily_hours,
        "ranked_topics": ranked_topics,
        "sessions": sessions_list,
        "total_sessions": len(sessions_list),
        "readiness_score": plan_meta.readiness_score if plan_meta else 0,
        "replan_count": plan_meta.replan_count if plan_meta else 0,
    }


@app.post("/api/session/{session_id}/status")
def update_session_status(
    session_id: str,
    body: SessionStatusUpdate,
    db: Session = Depends(get_db),
):
    """Mark a session as completed or missed."""
    session = db.query(SessionDB).filter(SessionDB.session_id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if body.status not in ["completed", "missed", "pending"]:
        raise HTTPException(status_code=400, detail="Status must be: completed | missed | pending")

    from datetime import datetime
    session.status = body.status
    if body.status == "completed":
        session.completed_at = datetime.utcnow()
    else:
        session.completed_at = None

    # Recalculate readiness score
    all_sessions = db.query(SessionDB).filter(SessionDB.user_id == session.user_id).all()
    sessions_list = [{"type": s.type, "status": s.status} for s in all_sessions]
    readiness = compute_readiness_score(sessions_list)

    plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == session.user_id).first()
    if plan_meta:
        plan_meta.readiness_score = readiness

    db.commit()

    return {
        "session_id": session_id,
        "status": body.status,
        "readiness_score": readiness,
    }


@app.get("/api/replan/{user_id}")
async def replan(
    user_id: str,
    current_day: int = 1,
    missed_session_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Trigger adaptive replan. Returns SSE stream."""
    user = get_or_create_user(user_id, db)

    # Load current sessions and topics
    topics_db = db.query(TopicDB).filter(TopicDB.user_id == user_id).order_by(TopicDB.priority_score.desc()).all()
    sessions_db = db.query(SessionDB).filter(SessionDB.user_id == user_id).all()
    weakness_vector = json.loads(user.weakness_vector)

    ranked_topics = [
        {
            "rank": i + 1,
            "topic": t.name,
            "score": t.priority_score,
            "weightage": t.weightage,
            "density": t.density,
            "weakness": weakness_vector.get(t.name, "Medium"),
            "reason": "",
            "label": _get_label(t.priority_score),
        }
        for i, t in enumerate(topics_db)
    ]

    all_sessions = [
        {
            "session_id": s.session_id,
            "topic": s.topic_name,
            "type": s.type,
            "scheduled_day": s.scheduled_day,
            "duration_minutes": s.duration_minutes,
            "status": s.status,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "rescheduled_from": s.rescheduled_from,
        }
        for s in sessions_db
    ]

    async def replan_stream():
        async for event_str in run_replan_pipeline(
            all_sessions=all_sessions,
            ranked_topics=ranked_topics,
            days_remaining=user.days_remaining,
            daily_hours=user.daily_hours,
            current_day=current_day,
            user_id=user_id,
            missed_session_id=missed_session_id,
        ):
            yield event_str

            try:
                event_data = json.loads(event_str.replace("data: ", "").strip())
                if event_data.get("type") == "replan_ready":
                    new_plan_data = event_data["data"]
                    # Fire-and-forget — don't block or cancel with SSE client
                    asyncio.create_task(_update_sessions_after_replan(new_plan_data, user_id, db))
            except Exception:
                pass

    return StreamingResponse(
        replan_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _update_sessions_after_replan(plan_data: dict, user_id: str, db: Session = None):
    """Update sessions in DB after replan using a fresh session."""
    from database import SessionLocal
    db = SessionLocal()
    try:
        for s in plan_data.get("sessions", []):
            existing = db.query(SessionDB).filter(SessionDB.session_id == s["session_id"]).first()
            if existing:
                existing.status = s["status"]
                existing.scheduled_day = s["scheduled_day"]
                if s.get("rescheduled_from"):
                    existing.rescheduled_from = s["rescheduled_from"]
            else:
                session_db = SessionDB(
                    session_id=s["session_id"],
                    user_id=user_id,
                    topic_id="",
                    topic_name=s["topic"],
                    type=s["type"],
                    scheduled_day=s["scheduled_day"],
                    duration_minutes=s["duration_minutes"],
                    status=s["status"],
                    rescheduled_from=s.get("rescheduled_from"),
                )
                db.add(session_db)

        plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == user_id).first()
        if plan_meta:
            plan_meta.readiness_score = plan_data.get("readiness_score", 0)
            plan_meta.replan_count = (plan_meta.replan_count or 0) + 1
            from datetime import datetime
            plan_meta.last_replan_at = datetime.utcnow()

        db.commit()
    except Exception as e:
        db.rollback()
        print(f"Replan DB update error: {e}")
    finally:
        db.close()


@app.get("/api/agent-addresses")
def get_agent_addresses():
    """Return all 4 agent addresses for the network graph."""
    return AGENT_REGISTRY



@app.post("/api/chat-replan/{user_id}")
async def chat_replan(user_id: str, body: ChatReplanInput, db: Session = Depends(get_db)):
    """
    Parse a natural language constraint message with Gemini,
    then re-fire the multi-agent pipeline with adjusted params.
    Streams SSE events identical to /api/multi-agent-plan.
    """
    user = get_or_create_user(user_id, db)
    weakness_vector = json.loads(user.weakness_vector)

    # Parse constraint with Gemini
    adjusted = await _parse_chat_constraint(
        message=body.message,
        current_days=user.days_remaining,
        current_hours=user.daily_hours,
        weakness_vector=weakness_vector,
    )

    # Apply adjustments with bounds validation
    raw_days = adjusted.get("days_remaining")
    raw_hours = adjusted.get("daily_hours")
    days = int(raw_days) if raw_days and 1 <= raw_days <= 365 else user.days_remaining
    hours = float(raw_hours) if raw_hours and 0.5 <= raw_hours <= 12 else user.daily_hours
    skip = adjusted.get("skip_topics") or []
    boost = adjusted.get("boost_topics") or []

    # Boost topics: set weakness to High (case-insensitive match)
    boost_lower = [b.lower() for b in boost]
    for k in list(weakness_vector.keys()):
        if k.lower() in boost_lower:
            weakness_vector[k] = "High"
    # Skip topics: remove from weakness_vector (case-insensitive match)
    skip_lower = [s.lower() for s in skip]
    filtered_weakness = {k: v for k, v in weakness_vector.items() if k.lower() not in skip_lower}

    # Update user profile in DB
    user.days_remaining = days
    user.daily_hours = hours
    user.weakness_vector = json.dumps(filtered_weakness)
    db.commit()

    async def event_stream():
        try:
            async for event_str in run_multi_agent_pipeline(
                days_remaining=days,
                daily_hours=hours,
                weakness_vector=filtered_weakness,
                user_id=user_id,
                weak_topics=[t for t, v in filtered_weakness.items() if v == "High"],
            ):
                yield event_str
                try:
                    event_data = json.loads(event_str.replace("data: ", "").strip())
                    if event_data.get("type") == "plan_ready":
                        asyncio.create_task(_persist_plan(event_data["data"], user, None))
                except Exception:
                    pass
        except Exception as err:
            yield f'data: {{"type": "error", "message": "Chat replan failed: {str(err)}"}}\n\n'

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _parse_chat_constraint(
    message: str,
    current_days: int,
    current_hours: float,
    weakness_vector: dict,
) -> dict:
    """Use Gemini to extract structured constraints from a natural language message."""
    try:
        import google.generativeai as genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("No key")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        topics = list(weakness_vector.keys())
        prompt = (
            f"You are a GATE study planner. Current plan: {current_days} days, {current_hours}h/day. "
            f"Available topics: {', '.join(topics)}. "
            f"The student says: \"{message}\"\n"
            f"Extract constraints as JSON with these optional fields (use null if unchanged):\n"
            f"{{\"daily_hours\": float|null, \"days_remaining\": int|null, "
            f"\"skip_topics\": [list of topic names from {topics}]|null, "
            f"\"boost_topics\": [list of topic names from {topics}]|null}}\n"
            f"Return only valid JSON, no markdown."
        )
        resp = model.generate_content(prompt)
        text = resp.text.strip()
        import re as _re
        text = _re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=_re.MULTILINE).strip()
        return json.loads(text.strip())
    except Exception:
        result = {}
        low = message.lower()
        if "hour" in low:
            import re
            m = re.search(r"(\d+(?:\.\d+)?)\s*hour", low)
            if m:
                result["daily_hours"] = float(m.group(1))
        if "skip" in low or "remove" in low or "drop" in low:
            for t in weakness_vector.keys():
                if t.lower() in low:
                    result.setdefault("skip_topics", []).append(t)
        return result


@app.get("/api/multi-agent-plan/{user_id}")
async def multi_agent_plan(user_id: str, db: Session = Depends(get_db)):
    """
    Run the multi-agent pipeline (Orchestrator → Scheduler → Verifier → Coach).
    Streams SSE events including agent_active and agent_message for the network graph.
    """
    user = get_or_create_user(user_id, db)
    weakness_vector = json.loads(user.weakness_vector)
    weak_topics = [t for t, v in weakness_vector.items() if v == "High"]

    async def event_stream():
        try:
            async for event_str in run_multi_agent_pipeline(
                days_remaining=user.days_remaining,
                daily_hours=user.daily_hours,
                weakness_vector=weakness_vector,
                user_id=user_id,
                weak_topics=weak_topics,
            ):
                yield event_str
                try:
                    event_data = json.loads(event_str.replace("data: ", "").strip())
                    if event_data.get("type") == "plan_ready":
                        asyncio.create_task(_persist_plan(event_data["data"], user, db))
                except Exception:
                    pass
        except Exception as pipeline_err:
            fallback_events = _load_fallback_events()
            if fallback_events:
                yield 'data: {"type": "status", "message": "Pipeline error — serving cached demo plan"}\n\n'
                for ev in fallback_events:
                    yield ev
                    await asyncio.sleep(0.05)
                    try:
                        ev_data = json.loads(ev.replace("data: ", "").strip())
                        if ev_data.get("type") == "plan_ready":
                            asyncio.create_task(_persist_plan(ev_data["data"], user, db))
                    except Exception:
                        pass
            else:
                yield f'data: {{"type": "error", "message": "Pipeline failed: {str(pipeline_err)}"}}\n\n'

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/readiness/{user_id}")
def get_readiness(user_id: str, db: Session = Depends(get_db)):
    """Get current readiness score and interpretation."""
    plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == user_id).first()
    score = plan_meta.readiness_score if plan_meta else 0

    if score <= 40:
        interpretation = "Critical — major syllabus gaps remain"
        color = "red"
    elif score <= 65:
        interpretation = "On Track — maintain current pace"
        color = "orange"
    elif score <= 85:
        interpretation = "Strong — minor gaps only"
        color = "yellow"
    else:
        interpretation = "Exam Ready"
        color = "green"

    return {
        "user_id": user_id,
        "readiness_score": score,
        "interpretation": interpretation,
        "color": color,
    }


def _get_label(score: int) -> str:
    if score >= 80:
        return "CRITICAL"
    elif score >= 65:
        return "HIGH"
    elif score >= 50:
        return "MEDIUM"
    else:
        return "LOW"


@app.post("/api/practice/submit")
def submit_practice(body: PracticeSubmit, db: Session = Depends(get_db)):
    """Update mastery level after a practice quiz + save quiz attempt."""
    topic_db = db.query(TopicDB).filter(
        TopicDB.user_id == body.user_id,
        TopicDB.name == body.topic_name,
    ).first()

    mastery = round(body.score / body.total, 2) if body.total > 0 else 0.0
    accuracy_pct = round((body.score / body.total) * 100, 1) if body.total > 0 else 0.0

    # Save QuizAttemptDB
    try:
        # Try to parse user_id as int for quiz_attempts
        uid_int = int(body.user_id) if body.user_id.isdigit() else 0
        if uid_int > 0:
            attempt = QuizAttemptDB(
                user_id=uid_int,
                subject=body.topic_name,
                difficulty="mixed",
                score=body.score,
                total=body.total,
                accuracy_pct=accuracy_pct,
            )
            db.add(attempt)
            db.commit()
    except Exception:
        pass

    if not topic_db:
        return {"mastery_level": mastery, "readiness_score": 0}

    # Rolling mastery: average of last 3 attempts
    try:
        uid_int = int(body.user_id) if body.user_id.isdigit() else 0
        if uid_int > 0:
            recent = db.query(QuizAttemptDB).filter(
                QuizAttemptDB.user_id == uid_int,
                QuizAttemptDB.subject == body.topic_name,
            ).order_by(QuizAttemptDB.completed_at.desc()).limit(3).all()
            if recent:
                rolling_mastery = round(sum(a.accuracy_pct for a in recent) / (100 * len(recent)), 2)
                topic_db.mastery_level = rolling_mastery
            else:
                topic_db.mastery_level = mastery
        else:
            topic_db.mastery_level = mastery
    except Exception:
        topic_db.mastery_level = mastery

    db.commit()

    # Update weakness vector
    weakness_updated = False
    try:
        user_profile = db.query(UserProfileDB).filter(UserProfileDB.user_id == body.user_id).first()
        if user_profile and user_profile.weakness_vector:
            wv = json.loads(user_profile.weakness_vector)
            level = topic_db.mastery_level
            if level < 0.4:
                wv[body.topic_name] = "High"
            elif level < 0.7:
                wv[body.topic_name] = "Medium"
            else:
                wv[body.topic_name] = "Low"
            user_profile.weakness_vector = json.dumps(wv)
            db.commit()
            weakness_updated = True
    except Exception:
        pass

    # Recalculate readiness
    all_sessions = db.query(SessionDB).filter(SessionDB.user_id == body.user_id).all()
    sessions_list = [{"type": s.type, "status": s.status} for s in all_sessions]
    readiness = compute_readiness_score(sessions_list)
    plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == body.user_id).first()
    if plan_meta:
        plan_meta.readiness_score = readiness
        db.commit()

    return {
        "mastery_level": topic_db.mastery_level,
        "readiness_score": readiness,
        "accuracy_pct": accuracy_pct,
        "weakness_updated": weakness_updated,
    }


@app.post("/api/practice/{topic_name}")
async def get_practice_questions(topic_name: str, db: Session = Depends(get_db)):
    """Get 5 GATE quiz questions — DB-first, Gemini fallback."""
    import random

    # Normalize subject name
    subject_map = {
        "os": "OS", "toc": "TOC", "dsa": "DSA", "dm": "DM",
        "math": "Math", "cn": "CN", "coa": "COA", "dbms": "DBMS",
        "cd": "CD", "aptitude": "Aptitude",
        "operating systems": "OS", "data structures": "DSA",
        "computer networks": "CN", "compiler design": "CD",
        "discrete math": "DM", "discrete mathematics": "DM",
        "computer organization": "COA",
    }
    normalized = subject_map.get(topic_name.lower(), topic_name)

    # Try DB first
    db_questions = db.query(QuestionDB).filter(
        QuestionDB.subject == normalized
    ).all()

    if len(db_questions) >= 5:
        selected = random.sample(db_questions, 5)
        questions = [
            {
                "id": q.id,
                "question": q.question_text,
                "options": [f"A. {q.option_a}", f"B. {q.option_b}",
                           f"C. {q.option_c}", f"D. {q.option_d}"],
                "answer": q.correct_answer,
                "explanation": q.explanation,
                "concept_ref": q.concept_ref or "",
            }
            for q in selected
        ]
        return {"topic": topic_name, "questions": questions}
    elif db_questions:
        # Mix DB + Gemini
        db_formatted = [
            {
                "id": q.id,
                "question": q.question_text,
                "options": [f"A. {q.option_a}", f"B. {q.option_b}",
                           f"C. {q.option_c}", f"D. {q.option_d}"],
                "answer": q.correct_answer,
                "explanation": q.explanation,
                "concept_ref": q.concept_ref or "",
            }
            for q in db_questions
        ]
        needed = 5 - len(db_formatted)
        gemini_qs = await _generate_mcqs(topic_name, count=needed)
        return {"topic": topic_name, "questions": db_formatted + gemini_qs}
    else:
        # Pure Gemini
        questions = await _generate_mcqs(topic_name)
        return {"topic": topic_name, "questions": questions}


@app.get("/api/quiz-history/{user_id}")
def get_quiz_history(user_id: int, db: Session = Depends(get_db)):
    """Get quiz history for a user."""
    attempts = db.query(QuizAttemptDB).filter(
        QuizAttemptDB.user_id == user_id
    ).order_by(QuizAttemptDB.completed_at.desc()).limit(50).all()
    return [
        {
            "id": a.id, "subject": a.subject, "score": a.score, "total": a.total,
            "accuracy_pct": a.accuracy_pct, "time_taken": a.time_taken_seconds,
            "completed_at": a.completed_at,
        }
        for a in attempts
    ]


@app.get("/api/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    """Get leaderboard of top students by quiz accuracy."""
    from sqlalchemy import func
    results = db.query(
        QuizAttemptDB.user_id,
        func.avg(QuizAttemptDB.accuracy_pct).label("avg_accuracy"),
        func.count(QuizAttemptDB.id).label("total_attempts"),
    ).group_by(QuizAttemptDB.user_id).order_by(
        func.avg(QuizAttemptDB.accuracy_pct).desc()
    ).limit(10).all()

    board = []
    for uid, avg_acc, count in results:
        user = db.query(UserDB).filter(UserDB.id == uid).first()
        board.append({
            "name": user.name if user else "Unknown",
            "avg_accuracy": round(avg_acc, 1),
            "attempts": count,
        })
    return board


async def _generate_mcqs(topic_name: str, count: int = 5) -> list:
    """Call Gemini to generate GATE MCQs for the given topic."""
    try:
        import google.generativeai as genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("No key")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = (
            f"Generate exactly {count} GATE CSE exam-level multiple choice questions on: {topic_name}.\n"
            f"Return a JSON array only, no markdown, no explanation:\n"
            f'[{{"question": "...", "options": ["A. ...", "B. ...", "C. ...", "D. ..."], '
            f'"answer": "A", "explanation": "one sentence why", "concept_ref": "Topic — Subtopic"}}]'
        )
        resp = model.generate_content(prompt)
        text = resp.text.strip()
        import re as _re
        text = _re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=_re.MULTILINE).strip()
        questions = json.loads(text)
        return questions[:count]
    except Exception:
        return [
            {
                "question": f"Which of the following best describes a core concept in {topic_name}?",
                "options": ["A. Option A", "B. Option B", "C. Option C", "D. Option D"],
                "answer": "A",
                "explanation": f"This is a fundamental concept in {topic_name}.",
                "concept_ref": topic_name,
            }
        ] * count



