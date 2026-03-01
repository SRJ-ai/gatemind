from sqlalchemy import create_engine, Column, String, Float, Integer, DateTime, Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from datetime import datetime
import uuid

DATABASE_URL = "sqlite:///./gatemind.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class UserProfileDB(Base):
    __tablename__ = "user_profiles"
    user_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    exam = Column(String, default="GATE_CSE")
    exam_date = Column(String)
    days_remaining = Column(Integer)
    daily_hours = Column(Float)
    weakness_vector = Column(String)  # JSON string
    created_at = Column(DateTime, default=datetime.utcnow)


class TopicDB(Base):
    __tablename__ = "topics"
    topic_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String)
    name = Column(String)
    weightage = Column(Float)
    density = Column(String)
    priority_score = Column(Integer)
    mastery_level = Column(Float, default=0.0)


class SessionDB(Base):
    __tablename__ = "sessions"
    session_id = Column(String, primary_key=True)
    user_id = Column(String)
    topic_id = Column(String)
    topic_name = Column(String)
    type = Column(String)
    scheduled_day = Column(Integer)
    duration_minutes = Column(Integer)
    status = Column(String, default="pending")
    completed_at = Column(DateTime, nullable=True)
    rescheduled_from = Column(Integer, nullable=True)


class PlanMetaDB(Base):
    __tablename__ = "plan_meta"
    plan_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String)
    total_sessions = Column(Integer)
    readiness_score = Column(Integer, default=0)
    last_replan_at = Column(DateTime, nullable=True)
    replan_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class UserDB(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False, default="student")  # "admin" or "student"
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())


class AuthSessionDB(Base):
    __tablename__ = "auth_sessions"
    session_id = Column(String, primary_key=True)
    user_id = Column(Integer, nullable=False)
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())
    expires_at = Column(String, nullable=False)


class QuestionDB(Base):
    __tablename__ = "questions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    subject = Column(String, nullable=False, index=True)
    year = Column(Integer, nullable=True)
    difficulty = Column(String, nullable=False, default="medium")  # easy/medium/hard
    question_text = Column(String, nullable=False)
    option_a = Column(String, nullable=False)
    option_b = Column(String, nullable=False)
    option_c = Column(String, nullable=False)
    option_d = Column(String, nullable=False)
    correct_answer = Column(String, nullable=False)  # A/B/C/D
    explanation = Column(String, nullable=False, default="")
    concept_ref = Column(String, nullable=True)
    created_by = Column(Integer, nullable=True)  # FK to users.id, NULL = seeded/AI
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())


class QuizAttemptDB(Base):
    __tablename__ = "quiz_attempts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    subject = Column(String, nullable=False)
    difficulty = Column(String, nullable=True)
    score = Column(Integer, nullable=False)
    total = Column(Integer, nullable=False)
    accuracy_pct = Column(Float, nullable=False)
    time_taken_seconds = Column(Integer, nullable=True)
    started_at = Column(String, nullable=True)
    completed_at = Column(String, default=lambda: datetime.utcnow().isoformat())


class ChatMessageDB(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    role = Column(String, nullable=False)  # "user" or "assistant"
    content = Column(String, nullable=False)
    agent_trace = Column(String, nullable=True)  # JSON string of agent outputs
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())


def create_tables():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

