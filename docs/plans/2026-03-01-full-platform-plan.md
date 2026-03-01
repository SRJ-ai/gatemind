# GATEMind Full Platform Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extend GATEMind from a study planner into a full GATE prep platform with auth, question bank, multi-agent chat orchestrator, analytics, and admin panel.

**Architecture:** Extend existing FastAPI + React (Vite + Tailwind) + SQLite stack. Add session-cookie auth, 5 new DB tables, 6 specialized chat agents under an orchestrator, modular API routers, mobile-first quiz UI. All existing uAgents pipeline preserved.

**Tech Stack:** FastAPI, SQLAlchemy, bcrypt, React 18, React Router 6, Tailwind CSS, Vite, Gemini 1.5-flash, SSE, SQLite

---

## Task 1: Backend Auth System

**Files:**
- Modify: `backend/database.py` — add UserDB, AuthSessionDB models
- Create: `backend/routers/auth.py` — login/logout/me endpoints
- Create: `backend/auth.py` — get_current_user dependency, password hashing
- Modify: `backend/main.py` — include auth_router, call seed_users() on startup
- Modify: `backend/requirements.txt` — add bcrypt

**Step 1: Add bcrypt to requirements.txt**

Append `bcrypt` to `backend/requirements.txt` and run `pip install bcrypt`.

**Step 2: Add UserDB and AuthSessionDB to database.py**

After existing PlanMetaDB class, add:

```python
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
```

**Step 3: Create backend/auth.py**

```python
import bcrypt
import uuid
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from database import get_db, UserDB, AuthSessionDB

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_session(db: Session, user_id: int) -> str:
    session_id = str(uuid.uuid4())
    expires = (datetime.utcnow() + timedelta(hours=24)).isoformat()
    db.add(AuthSessionDB(session_id=session_id, user_id=user_id, expires_at=expires))
    db.commit()
    return session_id

def get_current_user(request: Request, db: Session = Depends(get_db)):
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    auth = db.query(AuthSessionDB).filter(AuthSessionDB.session_id == session_id).first()
    if not auth or auth.expires_at < datetime.utcnow().isoformat():
        raise HTTPException(status_code=401, detail="Session expired")
    user = db.query(UserDB).filter(UserDB.id == auth.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def require_admin(user: UserDB = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

def seed_users(db: Session):
    if db.query(UserDB).count() > 0:
        return
    accounts = [
        ("admin@gatemind.com", "admin@123", "Admin", "admin"),
        ("student1@gatemind.com", "student@123", "Student One", "student"),
        ("student2@gatemind.com", "student@123", "Student Two", "student"),
        ("topper@gatemind.com", "topper@123", "Topper", "student"),
    ]
    for email, pwd, name, role in accounts:
        db.add(UserDB(email=email, password_hash=hash_password(pwd), name=name, role=role))
    db.commit()
```

**Step 4: Create backend/routers/auth.py**

```python
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db, UserDB, AuthSessionDB
from auth import verify_password, create_session, get_current_user

router = APIRouter()

class LoginInput(BaseModel):
    email: str
    password: str

@router.post("/login")
def login(body: LoginInput, response: Response, db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    session_id = create_session(db, user.id)
    response.set_cookie(
        key="session_id", value=session_id,
        httponly=True, samesite="lax", max_age=86400
    )
    return {"user_id": user.id, "email": user.email, "name": user.name, "role": user.role}

@router.post("/logout")
def logout(response: Response, request=None, db: Session = Depends(get_db)):
    session_id = request.cookies.get("session_id") if request else None
    if session_id:
        db.query(AuthSessionDB).filter(AuthSessionDB.session_id == session_id).delete()
        db.commit()
    response.delete_cookie("session_id")
    return {"ok": True}

@router.get("/me")
def me(user: UserDB = Depends(get_current_user)):
    return {"user_id": user.id, "email": user.email, "name": user.name, "role": user.role}
```

**Step 5: Wire auth into main.py**

At the top of main.py, add imports:
```python
from routers.auth import router as auth_router
from auth import seed_users
from database import SessionLocal
```

After `app = FastAPI(...)`, add:
```python
app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
```

In the startup event (or after `create_tables()`), add:
```python
db = SessionLocal()
try:
    seed_users(db)
finally:
    db.close()
```

Create `backend/routers/__init__.py` (empty file).

**Step 6: Verify**

Run: `curl -X POST http://localhost:8000/api/auth/login -H "Content-Type: application/json" -d '{"email":"admin@gatemind.com","password":"admin@123"}'`

Expected: `{"user_id":1,"email":"admin@gatemind.com","name":"Admin","role":"admin"}` with Set-Cookie header.

---

## Task 2: Frontend Auth — Login Page + Protected Routes

**Files:**
- Create: `frontend/src/components/LoginPage.jsx`
- Create: `frontend/src/context/AuthContext.jsx`
- Modify: `frontend/src/App.jsx` — add auth check, routing
- Modify: `frontend/src/main.jsx` — wrap with AuthProvider

**Step 1: Create AuthContext**

```jsx
// frontend/src/context/AuthContext.jsx
import React, { createContext, useContext, useState, useEffect } from 'react'
import axios from 'axios'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    axios.get('/api/auth/me').then(r => setUser(r.data)).catch(() => setUser(null)).finally(() => setLoading(false))
  }, [])

  const login = async (email, password) => {
    const r = await axios.post('/api/auth/login', { email, password })
    setUser(r.data)
    return r.data
  }

  const logout = async () => {
    await axios.post('/api/auth/logout')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
```

**Step 2: Create LoginPage**

```jsx
// frontend/src/components/LoginPage.jsx
import React, { useState } from 'react'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
    } catch {
      setError('Invalid email or password')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--navy-bg)] flex items-center justify-center p-4">
      <div className="agent-card w-full max-w-md p-8">
        <h1 className="text-2xl font-bold text-center mb-1">
          <span className="text-agent-blue">GATE</span><span className="text-white">Mind</span>
        </h1>
        <p className="text-navy-400 text-center text-sm mb-8">Autonomous Exam Strategy Agent</p>

        <form onSubmit={handleSubmit} className="space-y-4">
          {error && <div className="bg-agent-red/20 text-agent-red text-sm px-4 py-2 rounded">{error}</div>}

          <div>
            <label className="text-navy-300 text-xs uppercase tracking-wider block mb-1">Email</label>
            <input type="email" value={email} onChange={e => setEmail(e.target.value)}
              className="w-full bg-navy-800 border border-navy-600 text-white rounded px-4 py-3
                         focus:outline-none focus:border-agent-blue/50"
              placeholder="student1@gatemind.com" required />
          </div>

          <div>
            <label className="text-navy-300 text-xs uppercase tracking-wider block mb-1">Password</label>
            <input type="password" value={password} onChange={e => setPassword(e.target.value)}
              className="w-full bg-navy-800 border border-navy-600 text-white rounded px-4 py-3
                         focus:outline-none focus:border-agent-blue/50"
              placeholder="********" required />
          </div>

          <button type="submit" disabled={loading}
            className="agent-btn-primary w-full py-3 text-sm font-semibold disabled:opacity-50">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>

          <div className="text-navy-500 text-xs text-center mt-4 space-y-1">
            <p>Demo: student1@gatemind.com / student@123</p>
            <p>Admin: admin@gatemind.com / admin@123</p>
          </div>
        </form>
      </div>
    </div>
  )
}
```

**Step 3: Modify App.jsx**

Wrap the entire app render in an auth check. If `user` is null, show LoginPage. Add a top navbar with user info + logout on all screens. Pass `user` into Dashboard so it can show admin-specific UI.

Add to App.jsx imports:
```jsx
import { useAuth } from './context/AuthContext'
import LoginPage from './components/LoginPage'
```

Inside App function, at the top:
```jsx
const { user, loading, logout } = useAuth()
if (loading) return <div className="min-h-screen bg-[var(--navy-bg)] flex items-center justify-center"><div className="text-agent-blue">Loading...</div></div>
if (!user) return <LoginPage />
```

Add user info to the existing header bar — show `user.name`, role badge, logout button.

**Step 4: Modify main.jsx**

```jsx
import { AuthProvider } from './context/AuthContext'
// Wrap <App /> with <AuthProvider>
```

**Step 5: Update vite proxy**

Add `/api/auth` to the proxy config in `vite.config.js` (the existing `/api` proxy already covers it — verify).

**Step 6: Verify**

Open browser → should see Login page. Enter `student1@gatemind.com` / `student@123` → should redirect to existing GoalIntake screen. Refresh → should stay logged in (cookie). Click logout → back to login.

---

## Task 3: Question Bank Backend — DB, CRUD, Seed Data

**Files:**
- Modify: `backend/database.py` — add QuestionDB, QuizAttemptDB models
- Create: `backend/seed_questions.py` — 50 seed GATE questions
- Create: `backend/routers/admin.py` — CRUD endpoints for questions
- Modify: `backend/main.py` — include admin_router, call seed_questions on startup
- Modify: `backend/models.py` — add QuestionInput, QuestionResponse models

**Step 1: Add QuestionDB and QuizAttemptDB to database.py**

```python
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
    created_by = Column(Integer, nullable=True)  # FK to users.id, NULL = AI-generated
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
```

**Step 2: Create backend/seed_questions.py**

Module with a `SEED_QUESTIONS` list of 50 dicts (5 per subject x 10 subjects). Each dict has: subject, year, difficulty, question_text, option_a/b/c/d, correct_answer, explanation, concept_ref.

Function `seed_questions(db)` that inserts them if `questions` table is empty.

Use real GATE CSE-style questions covering: OS, TOC, DSA, DM, Math, CN, COA, DBMS, CD, Aptitude.

Example entry:
```python
{
    "subject": "OS",
    "year": 2022,
    "difficulty": "medium",
    "question_text": "Which page replacement algorithm suffers from Belady's anomaly?",
    "option_a": "LRU",
    "option_b": "FIFO",
    "option_c": "Optimal",
    "option_d": "LFU",
    "correct_answer": "B",
    "explanation": "FIFO is the only common page replacement algorithm that exhibits Belady's anomaly, where increasing the number of frames can increase page faults.",
    "concept_ref": "Virtual Memory — Page Replacement"
}
```

**Step 3: Create backend/routers/admin.py**

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db, QuestionDB, QuizAttemptDB, UserDB
from auth import require_admin
from pydantic import BaseModel
from typing import Optional

router = APIRouter()

class QuestionInput(BaseModel):
    subject: str
    year: Optional[int] = None
    difficulty: str = "medium"
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_answer: str
    explanation: str = ""
    concept_ref: Optional[str] = None

@router.get("/questions")
def list_questions(subject: str = None, difficulty: str = None, year: int = None,
                   db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB)
    if subject: q = q.filter(QuestionDB.subject == subject)
    if difficulty: q = q.filter(QuestionDB.difficulty == difficulty)
    if year: q = q.filter(QuestionDB.year == year)
    return [{"id": r.id, "subject": r.subject, "year": r.year, "difficulty": r.difficulty,
             "question_text": r.question_text, "option_a": r.option_a, "option_b": r.option_b,
             "option_c": r.option_c, "option_d": r.option_d, "correct_answer": r.correct_answer,
             "explanation": r.explanation, "concept_ref": r.concept_ref} for r in q.all()]

@router.post("/questions")
def add_question(body: QuestionInput, db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    q = QuestionDB(**body.dict(), created_by=user.id)
    db.add(q)
    db.commit()
    return {"id": q.id, "status": "created"}

@router.put("/questions/{qid}")
def edit_question(qid: int, body: QuestionInput, db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB).filter(QuestionDB.id == qid).first()
    if not q: raise HTTPException(404, "Question not found")
    for k, v in body.dict().items():
        setattr(q, k, v)
    db.commit()
    return {"id": q.id, "status": "updated"}

@router.delete("/questions/{qid}")
def delete_question(qid: int, db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    q = db.query(QuestionDB).filter(QuestionDB.id == qid).first()
    if not q: raise HTTPException(404, "Question not found")
    db.delete(q)
    db.commit()
    return {"status": "deleted"}

@router.get("/analytics")
def admin_analytics(db: Session = Depends(get_db), user: UserDB = Depends(require_admin)):
    from sqlalchemy import func
    attempts = db.query(QuizAttemptDB).all()
    total = len(attempts)
    by_subject = db.query(QuizAttemptDB.subject, func.avg(QuizAttemptDB.accuracy_pct)).group_by(QuizAttemptDB.subject).all()
    return {
        "total_attempts": total,
        "by_subject": [{"subject": s, "avg_accuracy": round(a, 1)} for s, a in by_subject],
        "total_questions": db.query(QuestionDB).count(),
        "total_students": db.query(UserDB).filter(UserDB.role == "student").count()
    }
```

**Step 4: Wire into main.py**

```python
from routers.admin import router as admin_router
from seed_questions import seed_questions
app.include_router(admin_router, prefix="/api/admin", tags=["admin"])
# In startup: seed_questions(db)
```

**Step 5: Verify**

Login as admin, then: `curl -b cookies.txt http://localhost:8000/api/admin/questions?subject=OS`
Expected: list of 5 OS questions from seed data.

---

## Task 4: Enhanced Quiz Backend — DB Hybrid + Weakness Auto-Detection

**Files:**
- Modify: `backend/main.py` — rewrite practice endpoints to use DB + Gemini hybrid, insert quiz_attempts, auto-detect weakness

**Step 1: Rewrite GET practice endpoint**

Replace the existing `POST /api/practice/{topic_name}` with a version that:
1. First queries `QuestionDB` for questions matching the subject
2. If DB has >= 5, pick 5 random questions from DB
3. If DB has < 5, fill remaining with Gemini-generated (existing `_generate_mcqs`)
4. Return in a consistent format: `{topic, questions: [{id, question, options: [A,B,C,D], answer, explanation, concept_ref}]}`

**Step 2: Rewrite POST practice/submit**

Enhance the existing submit to also:
1. Insert a row into `QuizAttemptDB` with accuracy_pct calculated
2. Query last 3 `QuizAttemptDB` rows for this user+subject
3. Compute rolling average mastery
4. Update `TopicDB.mastery_level` with this rolling average
5. Update `UserProfileDB.weakness_vector` JSON: mastery < 0.4 → "High", 0.4-0.7 → "Medium", > 0.7 → "Low"
6. Return: `{mastery_level, readiness_score, accuracy_pct, weakness_updated: true/false}`

**Step 3: Add quiz history endpoint**

```python
@app.get("/api/quiz-history/{user_id}")
def get_quiz_history(user_id: int, db: Session = Depends(get_db)):
    attempts = db.query(QuizAttemptDB).filter(
        QuizAttemptDB.user_id == user_id
    ).order_by(QuizAttemptDB.completed_at.desc()).limit(50).all()
    return [{"id": a.id, "subject": a.subject, "score": a.score, "total": a.total,
             "accuracy_pct": a.accuracy_pct, "time_taken": a.time_taken_seconds,
             "completed_at": a.completed_at} for a in attempts]
```

**Step 4: Add leaderboard endpoint**

```python
@app.get("/api/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    from sqlalchemy import func
    results = db.query(
        QuizAttemptDB.user_id,
        func.avg(QuizAttemptDB.accuracy_pct).label("avg_accuracy"),
        func.count(QuizAttemptDB.id).label("total_attempts")
    ).group_by(QuizAttemptDB.user_id).order_by(func.avg(QuizAttemptDB.accuracy_pct).desc()).limit(10).all()
    leaderboard = []
    for user_id, avg_acc, count in results:
        user = db.query(UserDB).filter(UserDB.id == user_id).first()
        leaderboard.append({"name": user.name if user else "Unknown", "avg_accuracy": round(avg_acc, 1), "attempts": count})
    return leaderboard
```

**Step 5: Verify**

Take a quiz on OS, submit. Check: `GET /api/quiz-history/2` → should show the attempt. Check `GET /api/leaderboard` → should list students.

---

## Task 5: Frontend Quiz — Mobile-First Full-Screen Quiz Page

**Files:**
- Create: `frontend/src/components/QuizPage.jsx` — full-screen mobile quiz
- Modify: `frontend/src/components/Dashboard.jsx` — replace PracticeModal with QuizPage navigation
- Modify: `frontend/src/App.jsx` — add /quiz/:topic route

**Step 1: Create QuizPage.jsx**

Full-screen quiz component that:
- Fetches questions from `POST /api/practice/{topic}`
- Shows one question at a time with full-width option buttons (py-4, text-left, no overflow)
- Progress bar at top (Q X of 5)
- Optional 90s countdown timer per question
- On answer: correct → green bg, wrong → red bg + correct highlighted green + explanation box + concept_ref tag
- "Next" button after answering
- Final score screen with accuracy %, mastery update, "Back to Dashboard" button
- Submits to `POST /api/practice/submit` on completion
- All elements stack vertically on mobile (no horizontal overflow)
- Touch targets: min 48px height

Key mobile CSS classes:
```
Quiz container: fixed inset-0 z-50 bg-[var(--navy-bg)] overflow-y-auto
Options: w-full py-4 px-4 text-left rounded-lg border border-navy-600 mb-3
Question: text-lg md:text-xl leading-relaxed
Timer bar: h-1 bg-agent-orange transition-all duration-1000
```

**Step 2: Update Dashboard.jsx**

Remove inline PracticeModal component. Replace with navigation to `/quiz/{topic}` when Quiz button is clicked. Keep the "Quiz" button on SessionCards.

**Step 3: Add route to App.jsx**

Add React Router integration. When `screen === SCREEN.QUIZ`, render `<QuizPage topic={quizTopic} userId={userId} onBack={() => setScreen(SCREEN.DASHBOARD)} />`.

Or keep it as a modal overlay but refactored as a separate component file.

**Step 4: Verify**

On mobile viewport (375px): tap Quiz on OS session → full-screen quiz renders → all 4 options visible without scrolling → answer shows green/red feedback + explanation → finish shows score. No horizontal overflow anywhere.

---

## Task 6: Multi-Agent Chat Orchestrator Backend

**Files:**
- Create: `backend/chat_orchestrator.py` — OrchestratorAgent + 6 sub-agents
- Create: `backend/routers/chat.py` — POST /api/chat/{user_id} SSE endpoint
- Modify: `backend/database.py` — add ChatMessageDB table
- Modify: `backend/main.py` — include chat_router

**Step 1: Add ChatMessageDB to database.py**

```python
class ChatMessageDB(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    role = Column(String, nullable=False)  # "user" or "assistant"
    content = Column(String, nullable=False)
    agent_trace = Column(String, nullable=True)  # JSON string of agent outputs
    created_at = Column(String, default=lambda: datetime.utcnow().isoformat())
```

**Step 2: Create backend/chat_orchestrator.py**

This is the core PS1 module. Implement 6 agent functions + 1 orchestrator:

```python
# Each agent is an async function that receives context and returns structured output

async def intent_analysis_agent(message: str) -> dict:
    """Classify intent using Gemini. Returns {intent, entities, confidence}"""
    # Check for slash commands first: /startquiz, /showweakareas, /daysleft, /syllabus, /revise
    # Then use Gemini to classify NL intent from fixed set:
    # [plan_generation, recovery_plan, show_weak, topic_advice, urgency_check,
    #  quiz_request, schedule_adjust, motivation, general_question]
    # Extract entities: topics mentioned, numbers (days/hours), sentiment

async def performance_agent(user_id: int, db) -> dict:
    """Read quiz history, mastery levels, weak areas from DB"""
    # Query QuizAttemptDB for last 10 attempts
    # Query TopicDB for mastery levels
    # Return {weak_topics, strong_topics, avg_accuracy, total_attempts, mastery_map}

async def syllabus_agent(topics: list = None) -> dict:
    """Lookup GATE topic weightage, density, session counts"""
    # Use existing exam_data.py tool
    # Return {topics: [{name, weightage, density, priority}], total_weightage}

async def urgency_agent(user_id: int, db) -> dict:
    """Calculate urgency based on days remaining and progress"""
    # Read UserProfileDB.days_remaining
    # Compare with completed sessions ratio
    # Return {days_left, effective_days, intensity_level (LOW/MEDIUM/HIGH/CRITICAL),
    #         recommended_hours, pyq_theory_ratio, mock_frequency}

async def planning_agent(user_id: int, constraints: dict, db) -> dict:
    """Generate or adjust study schedule using existing pipeline"""
    # Calls existing replan logic or generates fresh plan
    # Return {sessions_adjusted, new_schedule_summary, topics_affected}

async def recommendation_agent(all_outputs: dict, original_message: str) -> str:
    """Aggregate all agent outputs into a human-like response via Gemini"""
    # Build context from all agent outputs
    # Call Gemini with system prompt: "You are GATEMind, an AI exam coach..."
    # Include GATE-specific awareness: vast syllabus, competitive exam, strategic advice
    # Return formatted markdown response

async def orchestrate(user_id: int, message: str, db):
    """Main orchestrator: yields SSE events as each agent fires"""
    # 1. yield agent_step(IntentAnalysis, "thinking")
    #    intent = await intent_analysis_agent(message)
    #    yield agent_step(IntentAnalysis, "completed", intent)
    #
    # 2. Based on intent, selectively fire relevant agents:
    #    - recovery_plan: Performance + Urgency + Planning + Recommendation
    #    - show_weak: Performance + Recommendation
    #    - quiz_request: just return {action: "start_quiz", topic: X}
    #    - urgency_check: Urgency + Recommendation
    #    - general_question: Recommendation only
    #    etc.
    #
    # 3. yield chat_response with final aggregated text
    # 4. Save to ChatMessageDB
```

**Step 3: Create backend/routers/chat.py**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db, ChatMessageDB
from auth import get_current_user
from chat_orchestrator import orchestrate
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
import json

router = APIRouter()

class ChatInput(BaseModel):
    message: str

@router.post("/chat/{user_id}")
async def chat(user_id: int, body: ChatInput, db: Session = Depends(get_db)):
    # Save user message
    db.add(ChatMessageDB(user_id=user_id, role="user", content=body.message))
    db.commit()

    async def event_stream():
        agent_trace = []
        final_response = ""
        async for event in orchestrate(user_id, body.message, db):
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
    return [{"role": m.role, "content": m.content, "agent_trace": m.agent_trace, "created_at": m.created_at} for m in messages]
```

**Step 4: Wire into main.py**

```python
from routers.chat import router as chat_router
app.include_router(chat_router, prefix="/api", tags=["chat"])
```

**Step 5: Verify**

```bash
curl -N -X POST http://localhost:8000/api/chat/1 \
  -H "Content-Type: application/json" \
  -d '{"message": "I missed 5 days and I am weak in OS"}'
```

Expected: SSE stream with agent_step events for each agent + final chat_response.

---

## Task 7: Frontend Chat Upgrade — Agent Thinking Animation + History

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx` — replace ChatBar with enhanced version
- Create: `frontend/src/components/ChatPanel.jsx` — chat history + agent animation

**Step 1: Create ChatPanel.jsx**

Enhanced chat component that replaces the simple ChatBar:
- Chat history area (scrollable) showing past messages as bubbles
- User messages right-aligned (blue), assistant left-aligned (dark card)
- Agent thinking animation: when SSE fires, show a horizontal strip of agent icons lighting up sequentially: `Analyzing intent → Checking performance → Calculating urgency → Planning → Generating advice`
- Each agent shows: icon + name + status (thinking/done)
- Final response renders as markdown in a chat bubble
- If response includes `{action: "start_quiz", topic: X}`, show "Start Quiz" button
- If response includes plan changes, show "Apply Changes" button
- Input at bottom: text field + send button
- Slash command autocomplete: typing `/` shows dropdown of available commands

**Step 2: Integrate into Dashboard**

Replace existing ChatBar with `<ChatPanel>` at the bottom of Dashboard. It should:
- Occupy bottom 60px when collapsed (just input bar)
- Expand to 50vh when chat history is shown (pull-up gesture or click)
- Load chat history on mount from `GET /api/chat-history/{user_id}`
- SSE connect on send to `POST /api/chat/{user_id}`

**Step 3: Verify**

Type "I missed 5 days" → see agents light up one by one → response appears as chat bubble with recovery strategy. Type "/showweakareas" → see weak topics listed. Type "/startquiz DSA" → "Start Quiz" button appears.

---

## Task 8: Analytics Page — Student + Admin Views

**Files:**
- Create: `frontend/src/components/AnalyticsPage.jsx`
- Create: `backend/routers/analytics.py` — student analytics endpoints
- Modify: `frontend/src/App.jsx` — add analytics route/screen
- Modify: `backend/main.py` — include analytics_router

**Step 1: Create backend/routers/analytics.py**

```python
@router.get("/analytics/{user_id}")
def student_analytics(user_id: int, db):
    # Return: attempts_by_subject, accuracy_trend (last 10), weak_subjects (mastery < 0.4),
    # time_invested, total_attempts, avg_accuracy, attempt_history (last 20)

@router.get("/analytics/admin/overview")
def admin_overview(db, user = Depends(require_admin)):
    # Return: all students stats, cohort weak subjects, question difficulty analysis,
    # leaderboard top 10
```

**Step 2: Create AnalyticsPage.jsx**

Student view:
- Score trend (last 10 attempts per topic) — simple bar chart using CSS (no chart library)
- Accuracy % by subject — horizontal bar chart (CSS-only)
- Weak subject flags — topics with mastery < 0.4 shown with red tags
- Attempt history table — date, subject, score, accuracy, time

Admin view (role-gated):
- All students table with avg accuracy
- Cohort weakest subjects
- Leaderboard
- Question bank stats (total per subject)

All charts built with CSS + Tailwind (no external chart library to keep bundle small).

**Step 3: Add navigation**

Dashboard header gets "Analytics" tab/button. Admin sees extra "Admin" tab.

**Step 4: Verify**

Login as student1 → Analytics shows quiz history and weak areas. Login as admin → sees all students + leaderboard.

---

## Task 9: Admin Panel Frontend

**Files:**
- Create: `frontend/src/components/AdminPanel.jsx`
- Modify: `frontend/src/App.jsx` — add admin route/screen

**Step 1: Create AdminPanel.jsx**

- Question bank table with filters (subject dropdown, difficulty dropdown, year dropdown)
- Each row: subject, year, difficulty, question preview (truncated), actions (edit/delete)
- "Add Question" button → opens form modal with all fields
- Edit → same form, pre-filled
- Delete → confirmation dialog
- Bulk stats at top: total questions per subject, coverage gaps
- Admin analytics dashboard (from Task 8 admin endpoint)

Mobile-responsive: table collapses to card layout on mobile (each question as a card).

**Step 2: Add route**

Admin-only screen accessible via "Admin" tab in navbar (only visible if `user.role === 'admin'`).

**Step 3: Verify**

Login as admin → see Admin panel → filter OS questions → edit one → add a new question → delete one. All CRUD confirmed working.

---

## Task 10: Demo Data Seeding + Mobile Polish + Smoke Test

**Files:**
- Create: `backend/seed_demo_data.py` — realistic demo data for all student accounts
- Modify: `backend/main.py` — call seed_demo_data on startup
- Various frontend files — mobile responsiveness fixes

**Step 1: Create seed_demo_data.py**

Seeds realistic data for the 3 student accounts:

**student1 (user_id=2):**
- UserProfile: 30 days, 4h/day, weak in OS/TOC
- Plan generated with sessions (6 completed, rest pending)
- 8 QuizAttempts: OS(2/5, 3/5), DSA(3/5, 4/5), TOC(1/5, 2/5), Math(3/5), CN(2/5)
- TopicDB entries with computed mastery from quiz scores
- 5 ChatMessages (user asks about weak areas, recovery, etc.)

**student2 (user_id=3):**
- UserProfile: 45 days, 3h/day
- 15 sessions completed
- 12 QuizAttempts: Math(4/5,4/5,3/5), DM(4/5,3/5), CN(3/5,4/5,3/5), OS(3/5), DSA(4/5,3/5), TOC(3/5)
- 3 ChatMessages

**topper (user_id=4):**
- UserProfile: 60 days, 5h/day
- 40 sessions completed, readiness score 71
- 25 QuizAttempts across all subjects (avg 82%)
- 8 ChatMessages showing engagement

Function: `seed_demo_data(db)` — only runs if QuizAttemptDB is empty.

**Step 2: Mobile responsiveness audit**

Check every component at 375px viewport:
- LoginPage: form fits, no overflow
- Dashboard: stats cards wrap, tabs scroll horizontally, session cards full-width
- QuizPage: options full-width, no cut-off text, explanation fits
- ChatPanel: input bar at bottom, chat bubbles don't overflow
- AnalyticsPage: bar charts scale, tables become cards
- AdminPanel: table becomes card layout

Fix any overflow or touch-target issues found.

**Step 3: Full smoke test**

1. Delete gatemind.db → restart backend → verify seed data created
2. Login as admin → verify admin panel, add question, view analytics
3. Login as student1 → verify dashboard loads with demo data, quiz works, chat works
4. Login as topper → verify leaderboard shows topper #1
5. Test on mobile viewport (375px) → no UI breakage
6. Test chat: "I missed 5 days" → multi-agent response
7. Test chat: "/startquiz OS" → quiz action triggered
8. Test chat: "/showweakareas" → weak topics listed

---

## Dependency Graph

```
Task 1 (Auth Backend) ──────────┐
                                ├── Task 2 (Auth Frontend)
Task 3 (Question Bank Backend) ─┤
                                ├── Task 4 (Quiz Backend Enhancement)
                                │       └── Task 5 (Quiz Frontend)
                                ├── Task 6 (Multi-Agent Chat Backend)
                                │       └── Task 7 (Chat Frontend)
                                ├── Task 8 (Analytics)
                                ├── Task 9 (Admin Panel)
                                └── Task 10 (Demo Data + Polish)
```

Tasks 1 + 3 can run in parallel.
Tasks 2, 4, 6 depend on Task 1.
Task 5 depends on Task 4.
Task 7 depends on Task 6.
Tasks 8, 9 depend on Tasks 1 + 3.
Task 10 runs last after everything.
