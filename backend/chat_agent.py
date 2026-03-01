"""
GATEMind Chat Agent — ASI:One / Agentverse Chat Protocol Integration.

Implements the uAgents Chat Protocol (AgentChatProtocol v0.3.0), making
GATEMind discoverable and interactive via ASI:One.

Usage:
    py chat_agent.py

The agent address is printed on startup — paste it into README.md.
The FastAPI server (main.py) does NOT need to be running; this agent
calls the GATEMind pipeline functions directly.

Setup:
    pip install uagents
    Set GEMINI_API_KEY in backend/.env
    (Optional) Register on agentverse.ai and add AGENTVERSE_API_KEY
    to backend/.env to enable mailbox/ASI:One discoverability.
"""

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

# Load .env from the backend directory
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Add backend/ to path so GATEMind modules resolve
sys.path.insert(0, os.path.dirname(__file__))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)

from agent import run_agent_pipeline
from database import create_tables
from goal_parser import (
    build_confirmation_message,
    build_weakness_vector,
    parse_goal_with_gemini,
)

# ---------------------------------------------------------------------------
# Agent setup
# ---------------------------------------------------------------------------

# Deterministic seed — same address every run.
# DO NOT change after first deployment (address would change).
AGENT_SEED = "gatemind-solasta2026-gdg-iiitdm-kurnool-ps1"

# mailbox=True enables Agentverse mailbox for ASI:One discoverability.
# Works without AGENTVERSE_API_KEY in local mode (agent authenticates
# with its seed-derived keypair when mailbox registers on Agentverse).
agent = Agent(
    name="GATEMind",
    seed=AGENT_SEED,
    mailbox=True,
    port=8001,
)

# Build Chat Protocol from the official AgentChatProtocol spec
chat_proto = Protocol(spec=chat_protocol_spec)

# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------


@agent.on_event("startup")
async def on_startup(ctx: Context):
    create_tables()
    ctx.logger.info("=" * 62)
    ctx.logger.info("  GATEMind — Autonomous Exam Strategy Agent")
    ctx.logger.info(f"  Agent name    : GATEMind")
    ctx.logger.info(f"  Agent address : {ctx.agent.address}")
    ctx.logger.info(f"  Framework     : uAgents {agent._version} (Fetch.ai)")
    ctx.logger.info(f"  Protocol      : AgentChatProtocol v0.3.0")
    ctx.logger.info(f"  Agentverse    : https://agentverse.ai/agents/{ctx.agent.address}")
    ctx.logger.info("=" * 62)


# ---------------------------------------------------------------------------
# Chat Protocol — single handler for all ChatMessage types
# ---------------------------------------------------------------------------


@chat_proto.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    """Handle all incoming ChatMessage content types."""

    # --- Session start ---
    if any(isinstance(c, StartSessionContent) for c in msg.content):
        await _send(
            ctx,
            sender,
            (
                "Welcome to GATEMind — Autonomous GATE CSE Exam Strategy Agent.\n\n"
                "Describe your exam preparation goal in natural language:\n"
                "  • Days remaining\n"
                "  • Daily study hours\n"
                "  • Weak and strong topics (optional)\n\n"
                "Example:\n"
                "  'GATE CSE in 45 days, 4 hours/day, weak in TOC and OS, strong in DSA'"
            ),
        )
        # Acknowledge
        await ctx.send(
            sender,
            ChatAcknowledgement(
                timestamp=msg.timestamp,
                acknowledged_msg_id=msg.msg_id,
            ),
        )
        return

    # --- Session end ---
    if any(isinstance(c, EndSessionContent) for c in msg.content):
        ctx.logger.info(f"[{sender[:12]}] Session ended.")
        await ctx.send(
            sender,
            ChatAcknowledgement(
                timestamp=msg.timestamp,
                acknowledged_msg_id=msg.msg_id,
            ),
        )
        return

    # --- Acknowledge receipt ---
    await ctx.send(
        sender,
        ChatAcknowledgement(
            timestamp=msg.timestamp,
            acknowledged_msg_id=msg.msg_id,
        ),
    )

    # --- Extract text content ---
    text_block = next((c for c in msg.content if isinstance(c, TextContent)), None)
    if not text_block or not text_block.text.strip():
        await _send(
            ctx,
            sender,
            (
                "Please describe your GATE preparation goal.\n\n"
                "Example: 'GATE CSE in 45 days, 4 hours/day, weak in TOC and OS'"
            ),
        )
        return

    goal_text = text_block.text.strip()
    ctx.logger.info(f"[{sender[:12]}] Goal: {goal_text[:100]}")

    # --- Step 1: Parse goal ---
    await _send(ctx, sender, "Parsing your goal with Gemini AI...")
    try:
        parsed = await parse_goal_with_gemini(goal_text)
    except Exception as exc:
        ctx.logger.error(f"Parse failed: {exc}")
        await _send(
            ctx,
            sender,
            (
                "Could not parse the goal. Please try again.\n"
                "Example: 'GATE CSE in 45 days, 4 hours/day, weak in TOC and OS'"
            ),
        )
        return

    weakness_vector = build_weakness_vector(
        parsed.get("weak_topics", []),
        parsed.get("strong_topics", []),
        parsed.get("unknown_topics", []),
    )

    confirmation = build_confirmation_message(parsed)
    await _send(
        ctx,
        sender,
        f"Understood: {confirmation}\n\nRunning GATEMind 5-tool pipeline...",
    )

    # --- Step 2: Run pipeline ---
    user_id = str(uuid.uuid4())
    plan_data: dict = {}

    try:
        async for raw in run_agent_pipeline(
            days_remaining=parsed["days_remaining"],
            daily_hours=parsed["daily_hours"],
            weakness_vector=weakness_vector,
            user_id=user_id,
        ):
            # SSE format: "data: {json}\n\n"
            if not raw.startswith("data:"):
                continue
            event = json.loads(raw[5:].strip())
            if event.get("type") == "plan_ready":
                plan_data = event.get("data", {})
    except Exception as exc:
        ctx.logger.error(f"Pipeline error: {exc}")
        await _send(ctx, sender, f"Pipeline error — {str(exc)[:200]}")
        return

    if not plan_data:
        await _send(ctx, sender, "Pipeline completed but no plan was generated. Please retry.")
        return

    # --- Step 3: Build response summary ---
    topics = plan_data.get("ranked_topics", [])
    sessions = plan_data.get("sessions", [])
    top3 = ", ".join(t["name"] for t in topics[:3]) if topics else "N/A"
    total = len(sessions)
    learn_count = sum(1 for s in sessions if s.get("type") == "learn")
    review_count = sum(1 for s in sessions if s.get("type", "").startswith("review"))
    weak_str = ", ".join(parsed.get("weak_topics") or ["None"])
    verification = plan_data.get("verification", {})
    verify_status = "✔ Passed" if verification.get("passed") else "⚠ Best-effort"

    summary = (
        f"✅ GATEMind Plan Ready — {parsed.get('exam_type', 'GATE CSE')}\n\n"
        f"📅  {parsed['days_remaining']} days  ·  {parsed['daily_hours']}h/day\n"
        f"📚  {total} sessions  ({learn_count} learn · {review_count} spaced reviews)\n"
        f"🎯  Priority topics: {top3}\n"
        f"⚠   Weak areas boosted: {weak_str}\n"
        f"🔬  Ebbinghaus intervals: +2, +5, +12 days per topic\n"
        f"🔢  Priority = (Weightage×0.5) + (Weakness×0.3) + (Density×0.2)\n"
        f"✔   Schedule verification: {verify_status} (6-point, 3-retry)\n"
        f"↺   Adaptive replan: triggers on missed sessions\n\n"
        f"Open the GATEMind dashboard to view your full schedule,\n"
        f"track daily sessions, and monitor your Readiness Score.\n"
        f"  → http://localhost:5173"
    )

    await _send(ctx, sender, summary)
    ctx.logger.info(f"[{sender[:12]}] Plan delivered — {total} sessions, top: {top3}")


# ---------------------------------------------------------------------------
# Acknowledgement handler (required by AgentChatProtocol spec)
# ---------------------------------------------------------------------------


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    """Handle acknowledgements sent back to us by the user agent."""
    ctx.logger.debug(f"[{sender[:12]}] ACK received for {str(msg.acknowledged_msg_id)[:8]}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _send(ctx: Context, recipient: str, text: str) -> None:
    """Send a plain-text ChatMessage to a recipient."""
    await ctx.send(
        recipient,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid.uuid4(),
            content=[TextContent(type="text", text=text)],
        ),
    )


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
