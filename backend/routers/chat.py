from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db, ChatMessageDB, SessionLocal
from auth import get_current_user
from chat_orchestrator import orchestrate
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from typing import Optional
import json

router = APIRouter()


class ChatInput(BaseModel):
    message: str
    plan_context: Optional[dict] = None  # Passed from frontend with current plan data


@router.post("/chat/{user_id}")
async def chat(user_id: int, body: ChatInput, db: Session = Depends(get_db)):
    # Load recent chat history for context
    history = db.query(ChatMessageDB).filter(
        ChatMessageDB.user_id == user_id
    ).order_by(ChatMessageDB.created_at.desc()).limit(10).all()
    history.reverse()  # Oldest first
    chat_history = [{"role": m.role, "content": m.content} for m in history]

    # Save user message
    db.add(ChatMessageDB(user_id=user_id, role="user", content=body.message))
    db.commit()

    async def event_stream():
        agent_trace = []
        final_response = ""
        async for event in orchestrate(
            user_id, body.message, db,
            chat_history=chat_history,
            plan_context=body.plan_context
        ):
            if event["type"] == "agent_step":
                agent_trace.append(event)
            if event["type"] == "chat_response":
                final_response = event["content"]
            yield {"data": json.dumps(event)}

        # Save assistant response
        fresh_db = SessionLocal()
        try:
            fresh_db.add(ChatMessageDB(
                user_id=user_id, role="assistant",
                content=final_response,
                agent_trace=json.dumps(agent_trace)
            ))
            fresh_db.commit()
        finally:
            fresh_db.close()

    return EventSourceResponse(event_stream())


@router.get("/chat-history/{user_id}")
def chat_history(user_id: int, db: Session = Depends(get_db)):
    messages = db.query(ChatMessageDB).filter(
        ChatMessageDB.user_id == user_id
    ).order_by(ChatMessageDB.created_at.asc()).limit(50).all()
    return [
        {
            "role": m.role,
            "content": m.content,
            "agent_trace": m.agent_trace,
            "created_at": m.created_at
        }
        for m in messages
    ]


@router.delete("/chat-history/{user_id}")
def clear_chat_history(user_id: int, db: Session = Depends(get_db)):
    count = db.query(ChatMessageDB).filter(
        ChatMessageDB.user_id == user_id
    ).delete()
    db.commit()
    return {"deleted": count}
