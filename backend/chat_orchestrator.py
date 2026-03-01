"""
GATEMind Multi-Agent Chat Orchestrator — FAST + RELIABLE
- Intent: keyword-only (instant)
- Data agents: use plan_context from frontend (always available) + DB for quiz data
- Known intents: instant template responses (no Gemini)
- General/unknown: single Gemini call with conversation context
"""
import json
import os
import re
from datetime import datetime

import google.generativeai as genai
from sqlalchemy.orm import Session

from database import (
    QuizAttemptDB, TopicDB, UserProfileDB, SessionDB, PlanMetaDB
)


# ── Gemini Setup ────────────────────────────────────────────────────────
def _get_model():
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return None
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.0-flash")


# ── Agent 1: Intent Analysis (keyword-only, instant) ──────────────────
def detect_intent(message: str) -> dict:
    low = message.lower().strip()

    # Slash commands
    if low.startswith("/startquiz"):
        topic = low.replace("/startquiz", "").strip().upper() or "OS"
        return {"intent": "quiz_request", "entities": {"topic": topic}, "confidence": 1.0}
    if low.startswith("/showweak"):
        return {"intent": "show_weak", "entities": {}, "confidence": 1.0}
    if low.startswith("/daysleft"):
        return {"intent": "urgency_check", "entities": {}, "confidence": 1.0}
    if low.startswith("/syllabus"):
        return {"intent": "syllabus_check", "entities": {}, "confidence": 1.0}
    if low.startswith("/revise"):
        return {"intent": "revision_advice", "entities": {}, "confidence": 1.0}
    if low.startswith("/addpyqs"):
        return {"intent": "add_pyqs", "entities": {}, "confidence": 1.0}

    # Keyword matching
    if any(w in low for w in ["miss", "behind", "skip", "lost", "recovery", "fell behind", "gap"]):
        return {"intent": "recovery_plan", "entities": {}, "confidence": 0.8}
    if any(w in low for w in ["weak", "struggle", "bad at", "poor", "low score", "failing"]):
        return {"intent": "show_weak", "entities": {}, "confidence": 0.8}
    if any(w in low for w in ["quiz", "practice", "test me", "mcq"]):
        return {"intent": "quiz_request", "entities": {}, "confidence": 0.7}
    if any(w in low for w in ["days left", "time left", "how long", "urgent", "deadline", "exam date", "how many day"]):
        return {"intent": "urgency_check", "entities": {}, "confidence": 0.7}
    if any(w in low for w in ["syllabus", "weightage", "marks", "important topic"]):
        return {"intent": "syllabus_check", "entities": {}, "confidence": 0.7}
    if any(w in low for w in ["revise", "revision", "review", "recap"]):
        return {"intent": "revision_advice", "entities": {}, "confidence": 0.7}
    if any(w in low for w in ["schedule", "adjust", "change plan", "reschedule", "modify"]):
        return {"intent": "schedule_adjust", "entities": {}, "confidence": 0.7}
    if any(w in low for w in ["motivat", "stress", "anxious", "worried", "scared", "nervous"]):
        return {"intent": "motivation", "entities": {}, "confidence": 0.7}

    # Fall through to Gemini for any other text
    return {"intent": "general_question", "entities": {}, "confidence": 0.5}


# ── Get quiz performance data from DB ─────────────────────────────────
def get_quiz_data(user_id: int, db: Session) -> dict:
    """Get quiz attempt data — works with both auth user_id and plan user_id."""
    attempts = []
    # Try integer user_id
    attempts = db.query(QuizAttemptDB).filter(
        QuizAttemptDB.user_id == user_id
    ).order_by(QuizAttemptDB.completed_at.desc()).limit(20).all()

    # Try to get topic mastery from TopicDB
    uid_str = str(user_id)
    topics = db.query(TopicDB).filter(TopicDB.user_id == uid_str).all()
    mastery_map = {t.name: round(t.mastery_level, 2) for t in topics}
    weak_topics = [t.name for t in topics if t.mastery_level < 0.4]
    strong_topics = [t.name for t in topics if t.mastery_level >= 0.7]

    # Build per-subject accuracy from quiz attempts
    subject_accuracy = {}
    for a in attempts:
        if a.subject not in subject_accuracy:
            subject_accuracy[a.subject] = []
        subject_accuracy[a.subject].append(a.accuracy_pct)

    computed_weak = []
    computed_strong = []
    for subj, accs in subject_accuracy.items():
        avg = sum(accs) / len(accs)
        if avg < 50:
            computed_weak.append(f"{subj} ({avg:.0f}%)")
        elif avg >= 75:
            computed_strong.append(f"{subj} ({avg:.0f}%)")

    avg_accuracy = 0.0
    if attempts:
        avg_accuracy = round(sum(a.accuracy_pct for a in attempts) / len(attempts), 1)

    return {
        "weak_topics": weak_topics or [w.split(" (")[0] for w in computed_weak],
        "strong_topics": strong_topics or [s.split(" (")[0] for s in computed_strong],
        "weak_details": computed_weak,
        "strong_details": computed_strong,
        "avg_accuracy": avg_accuracy,
        "total_attempts": len(attempts),
        "mastery_map": mastery_map,
        "subject_accuracy": {s: round(sum(a)/len(a), 1) for s, a in subject_accuracy.items()},
    }


# ── Get topic syllabus data (local, instant) ──────────────────────────
def get_syllabus() -> dict:
    try:
        from tools.exam_data import GATE_CSE_TOPICS
        return {
            "topics": [
                {
                    "name": t["topic"],
                    "weightage": t["weightage"],
                    "density": t["density"],
                    "priority": "high" if t["weightage"] >= 12 else "medium" if t["weightage"] >= 7 else "low"
                }
                for t in GATE_CSE_TOPICS
            ]
        }
    except Exception:
        return {"topics": []}


# ── Build template responses (instant, no Gemini) ─────────────────────
def build_response(intent: str, quiz_data: dict, plan_ctx: dict, syllabus: dict = None) -> str:
    """Build structured response from data. Returns None if Gemini should handle it."""

    if intent == "show_weak":
        lines = ["📊 Your Performance Analysis:\n"]
        if quiz_data["total_attempts"] == 0:
            lines.append("You haven't taken any quizzes yet!")
            lines.append("Try /startquiz OS or /startquiz DSA to assess your strengths and weaknesses.")
            if plan_ctx:
                topics = plan_ctx.get("ranked_topics", [])[:3]
                if topics:
                    lines.append(f"\nBased on your plan, start with: {', '.join(t['name'] for t in topics)}")
            return "\n".join(lines)

        # Show per-subject accuracy
        sa = quiz_data.get("subject_accuracy", {})
        if sa:
            for subj, acc in sorted(sa.items(), key=lambda x: x[1]):
                emoji = "🔴" if acc < 50 else "🟡" if acc < 70 else "🟢"
                label = "Needs focus" if acc < 50 else "Average" if acc < 70 else "Strong"
                lines.append(f"{emoji} {subj} — {acc}% accuracy ({label})")

        lines.append(f"\nOverall accuracy: {quiz_data['avg_accuracy']}% ({quiz_data['total_attempts']} quizzes)")

        if quiz_data.get("weak_details"):
            lines.append(f"\n💡 Focus on: {', '.join(quiz_data['weak_details'][:3])}")

        return "\n".join(lines)

    if intent == "urgency_check":
        if not plan_ctx or not plan_ctx.get("days_remaining"):
            return "📅 No active study plan found. Go to the main page and create a plan first!"

        d = plan_ctx["days_remaining"]
        completed = plan_ctx.get("completed_sessions", 0)
        total = plan_ctx.get("total_sessions", 0)
        missed = plan_ctx.get("missed_sessions", 0)
        hours = plan_ctx.get("daily_hours", 4)
        readiness = plan_ctx.get("readiness_score", 0)

        intensity = "CRITICAL" if d <= 7 else "HIGH" if d <= 15 else "MEDIUM" if d <= 30 else "LOW"

        lines = [
            "⏰ Time Report:\n",
            f"📅 Days remaining: {d}",
            f"⚡ Intensity: {intensity}",
            f"📊 Progress: {completed}/{total} sessions done",
        ]
        if missed > 0:
            lines.append(f"⚠️ Missed sessions: {missed}")
        lines.append(f"🎯 Readiness: {readiness}/100")
        lines.append(f"⏱️ Study pace: {hours}h/day = {d * hours}h total remaining")

        if d <= 7:
            lines.append("\n🚨 CRITICAL WEEK! Focus only on high-weightage topics and PYQs!")
        elif d <= 15:
            lines.append("\n⚠️ Push harder. Daily mock tests + focus on weak areas.")
        else:
            lines.append("\n✅ On track. Stay consistent and keep reviewing.")

        return "\n".join(lines)

    if intent == "syllabus_check":
        syl = syllabus or get_syllabus()
        topics = syl.get("topics", [])
        if not topics:
            return "Could not load syllabus data."

        lines = ["📚 GATE CSE Syllabus Weightage:\n"]
        high = [t for t in topics if t["priority"] == "high"]
        medium = [t for t in topics if t["priority"] == "medium"]
        low_p = [t for t in topics if t["priority"] == "low"]

        if high:
            lines.append("🔴 HIGH priority (12%+ weightage):")
            for t in high:
                lines.append(f"  • {t['name']}: {t['weightage']}% ({t['density']})")
        if medium:
            lines.append("\n🟡 MEDIUM priority (7-11%):")
            for t in medium:
                lines.append(f"  • {t['name']}: {t['weightage']}% ({t['density']})")
        if low_p:
            lines.append("\n🟢 LOW priority (<7%):")
            for t in low_p:
                lines.append(f"  • {t['name']}: {t['weightage']}% ({t['density']})")

        return "\n".join(lines)

    if intent == "recovery_plan":
        lines = ["🔄 Recovery Plan:\n"]
        if plan_ctx:
            missed = plan_ctx.get("missed_sessions", 0)
            total = plan_ctx.get("total_sessions", 0)
            completed = plan_ctx.get("completed_sessions", 0)
            days = plan_ctx.get("days_remaining", 0)

            if missed > 0:
                lines.append(f"📌 {missed} sessions missed out of {total}")
                lines.append(f"📌 {completed} completed, {total - completed - missed} pending")
                lines.append(f"\n💡 Recovery Strategy:")
                lines.append(f"  1. Use the Dashboard's '⚡ Simulate' to see impact")
                lines.append(f"  2. Click 'Replan Schedule' button to auto-adjust")
                lines.append(f"  3. Focus on high-weightage topics: use /syllabus to check")
            else:
                lines.append(f"✅ No missed sessions! {completed}/{total} done. Great pace!")

            if quiz_data.get("weak_details"):
                lines.append(f"\n🎯 Prioritize weak areas: {', '.join(quiz_data['weak_details'][:3])}")
        else:
            lines.append("No active plan. Create one first to track your progress!")

        return "\n".join(lines)

    if intent == "motivation":
        d = plan_ctx.get("days_remaining", "?") if plan_ctx else "?"
        return (
            f"💪 Stay strong! You've got this!\n\n"
            f"• {d} days is enough time to make real progress\n"
            f"• Focus on one topic at a time — small wins compound\n"
            f"• Take breaks every 45-50 min (Pomodoro technique)\n"
            f"• Sleep well — your brain consolidates during sleep\n"
            f"• Every PYQ you solve builds real exam confidence\n\n"
            f"Remember: GATE toppers aren't geniuses — they're consistent. Keep going! 🚀"
        )

    if intent == "revision_advice":
        lines = ["📖 Revision Strategy:\n"]
        if quiz_data.get("weak_details"):
            lines.append(f"🎯 Focus revision on: {', '.join(quiz_data['weak_details'][:3])}")
        lines.append("\n📋 Recommended approach:")
        lines.append("  1. Review short notes/formulas (15 min per topic)")
        lines.append("  2. Solve 5-10 PYQs per topic — use /addpyqs to generate more")
        lines.append("  3. Mark incorrect questions for re-review")
        lines.append("  4. Take a mini quiz after each session — /startquiz <topic>")
        if quiz_data.get("strong_details"):
            lines.append(f"\n✅ Strong areas (light review): {', '.join(quiz_data['strong_details'][:3])}")
        return "\n".join(lines)

    if intent == "schedule_adjust":
        lines = ["📋 Schedule Adjustment:\n"]
        if plan_ctx:
            lines.append(f"Current plan: {plan_ctx.get('total_sessions', 0)} sessions over {plan_ctx.get('days_remaining', 0)} days")
            lines.append(f"\nTo adjust your schedule:")
            lines.append(f"  1. Use '⚡ Simulate' tab to model changes")
            lines.append(f"  2. Click 'Replan Schedule' to auto-rebuild")
            lines.append(f"  3. Or create a new plan via '← New Goal'")
        else:
            lines.append("No active plan. Create one from the Goal Intake page!")
        return "\n".join(lines)

    # For general_question and any other intent → use Gemini
    return None


# ── Gemini response for general questions ─────────────────────────────
async def gemini_response(message: str, quiz_data: dict, plan_ctx: dict,
                          chat_history: list = None) -> str:
    """Call Gemini for complex/general questions with full context."""
    model = _get_model()
    if not model:
        return (
            "I'd love to help with your question! However, the AI service isn't configured right now.\n\n"
            "In the meantime, try these commands:\n"
            "• /showweakareas — See your performance analysis\n"
            "• /daysleft — Check your time remaining\n"
            "• /syllabus — View topic weightages\n"
            "• /startquiz OS — Take a quiz\n"
            "• /addpyqs CN 10 — Generate practice questions"
        )

    # Build context
    history_text = ""
    if chat_history:
        recent = chat_history[-6:]
        history_text = "Previous conversation:\n"
        for msg in recent:
            role = "Student" if msg["role"] == "user" else "GATEMind"
            history_text += f"{role}: {msg['content'][:150]}\n"
        history_text += "\n"

    plan_text = ""
    if plan_ctx:
        plan_text = (
            f"Student's plan: {plan_ctx.get('days_remaining', '?')} days left, "
            f"{plan_ctx.get('daily_hours', '?')}h/day, "
            f"{plan_ctx.get('completed_sessions', 0)}/{plan_ctx.get('total_sessions', 0)} sessions done, "
            f"readiness {plan_ctx.get('readiness_score', 0)}/100\n"
        )
        topics = plan_ctx.get("ranked_topics", [])
        if topics:
            plan_text += f"Top priorities: {', '.join(t['name'] for t in topics[:5])}\n"

    quiz_text = ""
    if quiz_data.get("total_attempts") > 0:
        quiz_text = f"Quiz accuracy: {quiz_data['avg_accuracy']}%, {quiz_data['total_attempts']} quizzes taken\n"
        sa = quiz_data.get("subject_accuracy", {})
        if sa:
            quiz_text += "Per-subject: " + ", ".join(f"{s}: {a}%" for s, a in sorted(sa.items(), key=lambda x: x[1])) + "\n"

    prompt = (
        f"You are GATEMind, an AI GATE (Graduate Aptitude Test in Engineering) CSE exam preparation coach.\n\n"
        f"{history_text}"
        f"{plan_text}"
        f"{quiz_text}"
        f"Student's message: \"{message}\"\n\n"
        f"Instructions:\n"
        f"- Answer the student's EXACT question directly and specifically\n"
        f"- If they ask about a CS/GATE topic (OS, DBMS, DSA, etc.), give a clear technical explanation\n"
        f"- If they ask about strategy/planning, reference their actual data\n"
        f"- Be concise: 2-4 short paragraphs max\n"
        f"- Use bullet points (•) for lists, NOT markdown headers or code blocks\n"
        f"- Mention /startquiz, /showweakareas, /addpyqs commands when relevant\n"
        f"- Be encouraging but real"
    )

    try:
        resp = model.generate_content(prompt)
        return resp.text.strip()
    except Exception as e:
        print(f"[CHAT] Gemini error: {e}")
        return (
            f"I understand you're asking about \"{message[:60]}\".\n\n"
            f"I couldn't generate a detailed response right now, but here are some quick actions:\n"
            f"• /showweakareas — Check your weak areas\n"
            f"• /startquiz OS — Test yourself on a topic\n"
            f"• /syllabus — See topic weightages"
        )


# ── Main Orchestrator ─────────────────────────────────────────────────
async def orchestrate(user_id: int, message: str, db: Session,
                      chat_history: list = None, plan_context: dict = None):
    """Yields SSE events. Fast for known intents, Gemini for general queries."""

    # 1. Intent (instant)
    yield {"type": "agent_step", "agent": "intent", "status": "thinking"}
    intent_result = detect_intent(message)
    intent = intent_result.get("intent", "general_question")
    yield {"type": "agent_step", "agent": "intent", "status": "completed"}

    # 2. Quick exit for quiz
    if intent == "quiz_request":
        topic = intent_result.get("entities", {}).get("topic", "OS")
        yield {"type": "chat_response", "content": f"Ready to quiz on {topic}! Use the Quiz button on any session card, or navigate to the Quiz tab."}
        return

    # 3. Gather data (all instant — DB only)
    yield {"type": "agent_step", "agent": "performance", "status": "thinking"}
    quiz_data = get_quiz_data(user_id, db)
    yield {"type": "agent_step", "agent": "performance", "status": "completed"}

    # 4. Get syllabus if needed
    syllabus = None
    if intent == "syllabus_check":
        yield {"type": "agent_step", "agent": "syllabus", "status": "thinking"}
        syllabus = get_syllabus()
        yield {"type": "agent_step", "agent": "syllabus", "status": "completed"}

    # 5. Try template response (instant, no Gemini)
    yield {"type": "agent_step", "agent": "recommendation", "status": "thinking"}
    fast_response = build_response(intent, quiz_data, plan_context, syllabus)

    if fast_response:
        yield {"type": "agent_step", "agent": "recommendation", "status": "completed"}
        yield {"type": "chat_response", "content": fast_response}
    else:
        # 6. General question → Gemini with full context
        response = await gemini_response(message, quiz_data, plan_context, chat_history)
        yield {"type": "agent_step", "agent": "recommendation", "status": "completed"}
        yield {"type": "chat_response", "content": response}
