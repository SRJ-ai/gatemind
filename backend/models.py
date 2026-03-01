from pydantic import BaseModel, Field
from typing import Optional, Dict, List
from datetime import datetime


class GoalInput(BaseModel):
    goal_text: str


class ParsedGoal(BaseModel):
    exam_type: str
    days_remaining: int
    daily_hours: float
    weak_topics: List[str]
    strong_topics: List[str]
    unknown_topics: List[str]
    user_id: str
    confirmation_message: str


class SessionModel(BaseModel):
    session_id: str
    topic: str
    type: str  # learn | review_1 | review_2 | review_3 | mock
    scheduled_day: int
    duration_minutes: int
    status: str  # pending | completed | missed
    completed_at: Optional[datetime] = None
    rescheduled_from: Optional[int] = None


class TopicModel(BaseModel):
    rank: int
    topic: str
    score: int
    reason: str
    weightage: float
    density: str


class PlanResponse(BaseModel):
    user_id: str
    ranked_topics: List[TopicModel]
    sessions: List[SessionModel]
    total_sessions: int
    readiness_score: int
    days_remaining: int
    daily_hours: float


class SessionStatusUpdate(BaseModel):
    status: str  # completed | missed


class ReplanResponse(BaseModel):
    user_id: str
    sessions: List[SessionModel]
    readiness_score: int
    at_risk_topics: List[str]
    message: str

class ChatReplanInput(BaseModel):
    message: str = Field(..., max_length=1000)

class PracticeSubmit(BaseModel):
    user_id: str
    topic_name: str
    score: int    # number correct
    total: int    # total questions (5)
