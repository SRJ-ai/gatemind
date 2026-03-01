# B-A-C Features Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add three features to GATEMind: Conversational Replan Chat (B), Live Practice Q&A (A), and Predictive Simulation (C).

**Architecture:** All three features integrate inline into the existing single-page dashboard. Feature B adds a sticky ChatBar at the bottom of Dashboard.jsx that calls a new `/api/chat-replan/{user_id}` endpoint which uses Gemini to parse constraints then re-fires the existing multi-agent SSE pipeline. Feature A adds a Practice button to each SessionCard that opens a PracticeModal using Gemini-generated MCQs and persists mastery to SQLite. Feature C adds a "Simulate" tab with pure-frontend sliders showing before/after readiness impact.

**Tech Stack:** FastAPI, Gemini (`gemini-1.5-flash`), React, Tailwind CSS, SQLite/SQLAlchemy, existing SSE infrastructure.

---

### Task 1: Backend — ChatReplan endpoint (`POST /api/chat-replan/{user_id}`)

**Files:**
- Modify: `backend/models.py`
- Modify: `backend/main.py`

**Step 1: Add Pydantic model for chat replan request**

Add to `backend/models.py` (end of file):

```python
class ChatReplanInput(BaseModel):
    message: str
```

**Step 2: Add the endpoint to `backend/main.py`**

Add this import at the top (alongside existing imports):
```python
from models import GoalInput, ParsedGoal, SessionStatusUpdate, ChatReplanInput
```

Add this endpoint after the `get_agent_addresses` endpoint (around line 494):

```python
@app.post("/api/chat-replan/{user_id}")
async def chat_replan(user_id: str, body: ChatReplanInput, db: Session = Depends(get_db)):
    """
    Parse a natural language constraint message with Gemini,
    then re-fire the multi-agent pipeline with adjusted params.
    Streams SSE events identical to /api/multi-agent-plan.
    """
    user = get_or_create_user(user_id, db)
    weakness_vector = json.loads(user.weakness_vector)
    weak_topics = [t for t, v in weakness_vector.items() if v == "High"]

    # Parse constraint with Gemini
    adjusted = await _parse_chat_constraint(
        message=body.message,
        current_days=user.days_remaining,
        current_hours=user.daily_hours,
        weakness_vector=weakness_vector,
    )

    # Apply adjustments (only non-None fields change)
    days = adjusted.get("days_remaining") or user.days_remaining
    hours = adjusted.get("daily_hours") or user.daily_hours
    skip = adjusted.get("skip_topics") or []
    boost = adjusted.get("boost_topics") or []

    # Boost topics: set weakness to High
    for t in boost:
        if t in weakness_vector:
            weakness_vector[t] = "High"
    # Skip topics: remove from weakness_vector so priority drops
    filtered_weakness = {k: v for k, v in weakness_vector.items() if k not in skip}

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
        model = genai.GenerativeModel("gemini-1.5-flash")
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
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip())
    except Exception:
        # Fallback: simple keyword parsing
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
```

**Step 3: Restart backend and test**

```bash
# Kill existing backend, restart:
cd backend && py -m uvicorn main:app --reload

# Test in another terminal:
curl -X POST http://localhost:8000/api/chat-replan/TEST_USER_ID \
  -H "Content-Type: application/json" \
  -d '{"message": "I only have 2 hours tomorrow"}'
# Expected: SSE stream starting with data: {"type": "start", ...}
```

---

### Task 2: Backend — Practice endpoints

**Files:**
- Modify: `backend/main.py`
- Modify: `backend/models.py`

**Step 1: Add Pydantic model for practice submit**

Add to `backend/models.py`:

```python
class PracticeSubmit(BaseModel):
    user_id: str
    topic_name: str
    score: int    # number correct
    total: int    # total questions (5)
```

**Step 2: Add practice endpoints to `backend/main.py`**

Add import alongside existing ones:
```python
from models import GoalInput, ParsedGoal, SessionStatusUpdate, ChatReplanInput, PracticeSubmit
```

Add two endpoints at the end of the routes section:

```python
@app.post("/api/practice/{topic_name}")
async def get_practice_questions(topic_name: str):
    """Generate 5 GATE-style MCQs for a topic using Gemini."""
    questions = await _generate_mcqs(topic_name)
    return {"topic": topic_name, "questions": questions}


@app.post("/api/practice/submit")
def submit_practice(body: PracticeSubmit, db: Session = Depends(get_db)):
    """Update mastery level after a practice quiz."""
    topic_db = db.query(TopicDB).filter(
        TopicDB.user_id == body.user_id,
        TopicDB.name == body.topic_name,
    ).first()

    mastery = round(body.score / body.total, 2) if body.total > 0 else 0.0

    if topic_db:
        topic_db.mastery_level = mastery
        db.commit()

    # Recalculate readiness
    all_sessions = db.query(SessionDB).filter(SessionDB.user_id == body.user_id).all()
    sessions_list = [{"type": s.type, "status": s.status} for s in all_sessions]
    readiness = compute_readiness_score(sessions_list)
    plan_meta = db.query(PlanMetaDB).filter(PlanMetaDB.user_id == body.user_id).first()
    if plan_meta:
        plan_meta.readiness_score = readiness
        db.commit()

    return {"mastery_level": mastery, "readiness_score": readiness}


async def _generate_mcqs(topic_name: str) -> list:
    """Call Gemini to generate 5 GATE MCQs for the given topic."""
    try:
        import google.generativeai as genai
        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("No key")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = (
            f"Generate exactly 5 GATE CSE exam-level multiple choice questions on: {topic_name}.\n"
            f"Return a JSON array only, no markdown, no explanation:\n"
            f'[{{"question": "...", "options": ["A. ...", "B. ...", "C. ...", "D. ..."], '
            f'"answer": "A", "explanation": "one sentence why"}}]'
        )
        resp = model.generate_content(prompt)
        text = resp.text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        questions = json.loads(text.strip())
        return questions[:5]
    except Exception:
        # Fallback hardcoded question set
        return [
            {
                "question": f"Which of the following best describes a core concept in {topic_name}?",
                "options": ["A. Option A", "B. Option B", "C. Option C", "D. Option D"],
                "answer": "A",
                "explanation": f"This is a fundamental concept in {topic_name}.",
            }
        ] * 5
```

**Step 3: Test**

```bash
curl -X POST http://localhost:8000/api/practice/OS
# Expected: {"topic": "OS", "questions": [{...}, {...}, {...}, {...}, {...}]}

curl -X POST http://localhost:8000/api/practice/submit \
  -H "Content-Type: application/json" \
  -d '{"user_id": "YOUR_ID", "topic_name": "OS", "score": 3, "total": 5}'
# Expected: {"mastery_level": 0.6, "readiness_score": N}
```

---

### Task 3: Frontend — `ChatBar` component + wire to Dashboard

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`

**Step 1: Add ChatBar component (add before the `export default function Dashboard` line)**

```jsx
function ChatBar({ userId, onReplanStart, onReplanEnd }) {
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [lastTip, setLastTip] = useState('')

  const handleSend = async () => {
    if (!message.trim() || loading) return
    setLoading(true)
    onReplanStart(message)
    setMessage('')

    try {
      const response = await fetch(`/api/chat-replan/${userId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message }),
      })
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const chunk = decoder.decode(value)
        const lines = chunk.split('\n').filter(l => l.startsWith('data: '))
        for (const line of lines) {
          try {
            const evt = JSON.parse(line.replace('data: ', ''))
            if (evt.type === 'plan_ready') {
              onReplanEnd(evt.data)
            }
          } catch { /* ignore parse errors */ }
        }
      }
    } catch (err) {
      onReplanEnd(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed bottom-0 left-0 right-0 z-50 bg-navy-950/95 backdrop-blur border-t border-navy-700 px-4 py-3">
      <div className="max-w-4xl mx-auto flex items-center gap-3">
        <div className="flex-1 relative">
          <input
            type="text"
            value={message}
            onChange={e => setMessage(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSend()}
            placeholder='Ask the agent to adjust your plan... e.g. "I only have 1 hour today" or "Skip DL entirely"'
            disabled={loading}
            className="w-full bg-navy-800 border border-navy-600 rounded-lg px-4 py-2.5 text-sm text-white
                       placeholder-navy-500 focus:outline-none focus:border-agent-blue/60
                       disabled:opacity-50"
          />
        </div>
        <button
          onClick={handleSend}
          disabled={loading || !message.trim()}
          className="bg-agent-blue/20 border border-agent-blue/50 text-agent-blue rounded-lg px-4 py-2.5
                     text-sm font-bold hover:bg-agent-blue/30 transition-colors disabled:opacity-40
                     disabled:cursor-not-allowed whitespace-nowrap"
        >
          {loading ? '⟳ Replanning...' : '↑ Send'}
        </button>
        <div className="text-xs text-navy-600 hidden md:block w-48 text-right leading-tight">
          Natural language plan adjustment
        </div>
      </div>
    </div>
  )
}
```

**Step 2: Wire ChatBar into `Dashboard` component**

In the `Dashboard` function, add a prop and handler. The function signature currently is:
```jsx
export default function Dashboard({ userId, initialPlan, onTriggerReplan, onReplanReady }) {
```

Change it to:
```jsx
export default function Dashboard({ userId, initialPlan, onTriggerReplan, onReplanReady, onChatReplanStart, onChatReplanEnd }) {
```

At the bottom of the returned JSX, just before the closing `</div>` of the outermost `<div className="p-4 space-y-4">`, add:

```jsx
      {/* Chat Bar — fixed bottom */}
      <div className="h-16" /> {/* spacer so content isn't hidden behind ChatBar */}
      <ChatBar
        userId={userId}
        onReplanStart={(msg) => onChatReplanStart && onChatReplanStart(msg)}
        onReplanEnd={(data) => onChatReplanEnd && onChatReplanEnd(data)}
      />
```

**Step 3: Wire ChatBar callbacks in `App.jsx`**

Open `frontend/src/components/App.jsx`. Find where `<Dashboard>` is rendered and add two props:

```jsx
<Dashboard
  userId={userId}
  initialPlan={planData}
  onTriggerReplan={handleTriggerReplan}
  onReplanReady={handleReplanReady}
  onChatReplanStart={(msg) => {
    setPhase('reasoning')
    setReasoningMode('replan')
  }}
  onChatReplanEnd={(data) => {
    if (data) {
      setPlanData(prev => ({ ...prev, ...data }))
    }
    setPhase('plan')
  }}
/>
```

---

### Task 4: Frontend — `PracticeModal` component

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`

**Step 1: Add PracticeModal component (add after ChatBar, before `export default`)**

```jsx
function PracticeModal({ userId, topicName, onClose }) {
  const [questions, setQuestions] = useState([])
  const [loading, setLoading] = useState(true)
  const [current, setCurrent] = useState(0)
  const [selected, setSelected] = useState(null)
  const [answered, setAnswered] = useState(false)
  const [score, setScore] = useState(0)
  const [done, setDone] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const load = async () => {
      try {
        const res = await fetch(`/api/practice/${encodeURIComponent(topicName)}`, { method: 'POST' })
        const data = await res.json()
        setQuestions(data.questions || [])
      } catch {
        setQuestions([])
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [topicName])

  const handleSelect = (opt) => {
    if (answered) return
    setSelected(opt)
    setAnswered(true)
    const q = questions[current]
    if (opt.startsWith(q.answer)) {
      setScore(s => s + 1)
    }
  }

  const handleNext = async () => {
    if (current + 1 >= questions.length) {
      setDone(true)
      setSubmitting(true)
      try {
        await fetch('/api/practice/submit', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId,
            topic_name: topicName,
            score: score + (selected?.startsWith(questions[current].answer) ? 0 : 0),
            total: questions.length,
          }),
        })
      } catch { /* ignore */ }
      setSubmitting(false)
      return
    }
    setCurrent(c => c + 1)
    setSelected(null)
    setAnswered(false)
  }

  const q = questions[current]

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur flex items-center justify-center p-4">
      <div className="bg-navy-900 border border-navy-700 rounded-xl w-full max-w-2xl p-6 space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <span className="text-xs text-navy-400 uppercase tracking-wider">Practice Quiz</span>
            <h2 className="text-white font-bold text-lg">{topicName}</h2>
          </div>
          <button onClick={onClose} className="text-navy-500 hover:text-white text-xl">✕</button>
        </div>

        {loading && (
          <div className="text-center py-12 text-navy-400 text-sm">
            <div className="text-2xl mb-2">⟳</div>
            Gemini is generating GATE-level questions...
          </div>
        )}

        {!loading && done && (
          <div className="text-center py-8 space-y-3">
            <div className="text-5xl font-bold text-agent-green">{score}/{questions.length}</div>
            <div className="text-white text-lg font-semibold">
              {score === questions.length ? '🎯 Perfect!' :
               score >= 3 ? '✓ Good work!' : '📚 Keep studying!'}
            </div>
            <div className="text-navy-400 text-sm">
              Mastery updated to {Math.round((score / questions.length) * 100)}%
            </div>
            <button
              onClick={onClose}
              className="mt-4 bg-agent-blue/20 border border-agent-blue/50 text-agent-blue
                         rounded-lg px-6 py-2 text-sm font-bold hover:bg-agent-blue/30 transition-colors"
            >
              Close
            </button>
          </div>
        )}

        {!loading && !done && q && (
          <>
            {/* Progress */}
            <div className="flex items-center gap-2">
              <span className="text-xs text-navy-400">Q{current + 1} of {questions.length}</span>
              <div className="flex-1 bg-navy-800 rounded-full h-1">
                <div
                  className="h-1 rounded-full bg-agent-blue transition-all"
                  style={{ width: `${((current + 1) / questions.length) * 100}%` }}
                />
              </div>
              <span className="text-xs text-agent-green">{score} correct</span>
            </div>

            {/* Question */}
            <div className="bg-navy-800 rounded-lg p-4 text-white text-sm leading-relaxed">
              {q.question}
            </div>

            {/* Options */}
            <div className="space-y-2">
              {q.options.map((opt) => {
                const isCorrect = opt.startsWith(q.answer)
                const isSelected = selected === opt
                let cls = 'border border-navy-700 text-navy-300 hover:border-navy-500 hover:text-white'
                if (answered) {
                  if (isCorrect) cls = 'border border-agent-green text-agent-green bg-green-900/20'
                  else if (isSelected && !isCorrect) cls = 'border border-agent-red text-agent-red bg-red-900/20'
                  else cls = 'border border-navy-800 text-navy-600 opacity-50'
                }
                return (
                  <button
                    key={opt}
                    onClick={() => handleSelect(opt)}
                    disabled={answered}
                    className={`w-full text-left rounded-lg px-4 py-3 text-sm transition-all ${cls}`}
                  >
                    {opt}
                  </button>
                )
              })}
            </div>

            {/* Explanation */}
            {answered && (
              <div className="bg-navy-800/60 border border-navy-700 rounded-lg px-4 py-3 text-xs text-navy-300">
                <span className="font-bold text-white">Explanation: </span>{q.explanation}
              </div>
            )}

            {/* Next button */}
            {answered && (
              <button
                onClick={handleNext}
                className="w-full bg-agent-blue/20 border border-agent-blue/50 text-agent-blue
                           rounded-lg py-2.5 text-sm font-bold hover:bg-agent-blue/30 transition-colors"
              >
                {current + 1 >= questions.length ? 'Finish →' : 'Next →'}
              </button>
            )}
          </>
        )}
      </div>
    </div>
  )
}
```

**Step 2: Add Practice button to SessionCard**

Current `SessionCard` signature:
```jsx
function SessionCard({ session, onStatusChange }) {
```

Change to:
```jsx
function SessionCard({ session, onStatusChange, onPractice }) {
```

Inside the returned JSX, add a Practice button after the status/topic info div (at the end, inside the flex container):

```jsx
      {onPractice && (session.type === 'learn' || session.type.startsWith('review')) && (
        <button
          onClick={() => onPractice(session.topic)}
          className="text-xs text-purple-400 hover:text-purple-300 border border-purple-500/30
                     rounded px-2 py-0.5 transition-colors flex-shrink-0"
          title="Practice MCQ quiz for this topic"
        >
          ✎ Quiz
        </button>
      )}
```

**Step 3: Add practice state and modal to Dashboard**

In the `Dashboard` function body, add state:
```jsx
const [practiceTopicname, setPracticeTopicname] = useState(null)
```

Pass `onPractice` to every `SessionCard` render (there are 2 places — the `today` tab and the `all` tab):
```jsx
<SessionCard
  key={session.session_id}
  session={session}
  onStatusChange={handleStatusChange}
  onPractice={(topic) => setPracticeTopicname(topic)}
/>
```

Add the modal at the end of the Dashboard return (before the ChatBar spacer):
```jsx
{practiceTopicname && (
  <PracticeModal
    userId={userId}
    topicName={practiceTopicname}
    onClose={() => setPracticeTopicname(null)}
  />
)}
```

---

### Task 5: Frontend — `SimulatePanel` + "Simulate" tab

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`

**Step 1: Add SimulatePanel component (add after StatsPanel, before ChatBar)**

```jsx
function SimulatePanel({ sessions, daysRemaining, dailyHours, rankedTopics }) {
  const [missedDays, setMissedDays] = useState(0)
  const [simHours, setSimHours] = useState(dailyHours)
  const [boostTopic, setBoostTopic] = useState('')

  const topics = [...new Set(sessions.filter(s => s.type === 'learn').map(s => s.topic))]

  // Current stats
  const totalSessions = sessions.filter(s => s.type !== 'mock').length
  const learnCount = sessions.filter(s => s.type === 'learn').length
  const reviewCount = sessions.filter(s => s.type.startsWith('review')).length

  // Current readiness formula (simplified)
  const completedLearn = sessions.filter(s => s.type === 'learn' && s.status === 'completed').length
  const completedReview = sessions.filter(s => s.type.startsWith('review') && s.status === 'completed').length
  const currentReadiness = learnCount > 0
    ? Math.min(100, Math.round((completedLearn / learnCount) * 70 + (reviewCount > 0 ? (completedReview / reviewCount) * 30 : 0)))
    : 0

  // Simulate: available days shrink, hours change
  const simAvailDays = Math.max(1, daysRemaining - missedDays)
  const ratio = (simAvailDays / daysRemaining) * (simHours / Math.max(0.5, dailyHours))
  const simSessions = Math.round(totalSessions * Math.min(1, ratio))
  const droppedTopics = Math.max(0, Math.round((1 - ratio) * learnCount))
  const simReadiness = Math.min(100, Math.max(0, Math.round(currentReadiness * ratio)))

  const statusColor = simReadiness >= 70 ? 'text-agent-green' :
                      simReadiness >= 40 ? 'text-agent-orange' : 'text-agent-red'
  const statusLabel = simReadiness >= 70 ? '✓ On Track' :
                      simReadiness >= 40 ? '⚠ At Risk' : '🔴 Critical'

  return (
    <div className="space-y-4">
      <div className="text-xs text-navy-400 uppercase tracking-wider">What-If Simulation</div>

      <div className="grid grid-cols-2 gap-4">
        {/* Controls */}
        <div className="space-y-4">
          <div className="agent-card p-4 space-y-3">
            <div className="text-xs text-navy-400 uppercase tracking-wider mb-1">Adjust Variables</div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-navy-300">Miss N days</span>
                <span className="text-agent-orange font-bold">{missedDays} days</span>
              </div>
              <input
                type="range" min="0" max={Math.min(10, daysRemaining - 1)}
                value={missedDays}
                onChange={e => setMissedDays(Number(e.target.value))}
                className="w-full accent-orange-400"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-navy-300">Daily hours</span>
                <span className="text-agent-blue font-bold">{simHours}h</span>
              </div>
              <input
                type="range" min="0.5" max="10" step="0.5"
                value={simHours}
                onChange={e => setSimHours(Number(e.target.value))}
                className="w-full accent-blue-400"
              />
            </div>

            <div>
              <div className="text-xs text-navy-300 mb-1">Boost weak topic</div>
              <select
                value={boostTopic}
                onChange={e => setBoostTopic(e.target.value)}
                className="w-full bg-navy-800 border border-navy-600 text-navy-300 text-xs
                           rounded px-2 py-1.5 focus:outline-none focus:border-agent-blue/50"
              >
                <option value="">None</option>
                {topics.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
          </div>
        </div>

        {/* Impact */}
        <div className="space-y-3">
          <div className="agent-card p-4">
            <div className="text-xs text-navy-400 uppercase tracking-wider mb-3">Impact</div>

            <div className="space-y-3">
              {/* Readiness */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-navy-400">Readiness Score</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-center">
                    <div className="text-lg font-bold text-white">{currentReadiness}</div>
                    <div className="text-xs text-navy-500">Now</div>
                  </div>
                  <div className="flex-1 text-center text-navy-600">→</div>
                  <div className="text-center">
                    <div className={`text-lg font-bold ${statusColor}`}>{simReadiness}</div>
                    <div className="text-xs text-navy-500">Simulated</div>
                  </div>
                </div>
                <div className="mt-1 flex gap-1">
                  <div className="flex-1 bg-navy-900 rounded-full h-2">
                    <div className="h-2 rounded-full bg-agent-green" style={{ width: `${currentReadiness}%` }} />
                  </div>
                </div>
                <div className="mt-1 flex gap-1">
                  <div className="flex-1 bg-navy-900 rounded-full h-2">
                    <div className={`h-2 rounded-full ${simReadiness >= 70 ? 'bg-agent-green' : simReadiness >= 40 ? 'bg-agent-orange' : 'bg-agent-red'}`}
                      style={{ width: `${simReadiness}%` }} />
                  </div>
                </div>
              </div>

              {/* Sessions */}
              <div className="flex justify-between text-xs">
                <span className="text-navy-400">Sessions</span>
                <span className="text-white">{totalSessions} → <span className={simSessions < totalSessions ? 'text-agent-red' : 'text-agent-green'}>{simSessions}</span></span>
              </div>

              {/* Dropped */}
              {droppedTopics > 0 && (
                <div className="text-xs text-agent-red">
                  ⚠ ~{droppedTopics} topic{droppedTopics > 1 ? 's' : ''} may be dropped
                </div>
              )}

              {/* Status badge */}
              <div className={`text-sm font-bold ${statusColor} pt-1`}>{statusLabel}</div>
            </div>
          </div>

          <div className="agent-card p-3 text-xs text-navy-500 leading-relaxed">
            Simulation is read-only. To apply these changes, type them in the chat bar below.
            <br />
            e.g. <span className="text-navy-300">"{missedDays > 0 ? `I'll miss ${missedDays} days` : `Study ${simHours} hours daily`}"</span>
          </div>
        </div>
      </div>
    </div>
  )
}
```

**Step 2: Add "Simulate" tab to the tab switcher**

In `Dashboard`, find the tab array:
```jsx
{ key: 'today',    label: `Day ${activeDay}` },
{ key: 'all',      label: 'All Sessions' },
{ key: 'calendar', label: 'Calendar' },
{ key: 'stats',    label: 'Stats' },
```

Change to:
```jsx
{ key: 'today',    label: `Day ${activeDay}` },
{ key: 'all',      label: 'All Sessions' },
{ key: 'calendar', label: 'Calendar' },
{ key: 'stats',    label: 'Stats' },
{ key: 'simulate', label: '⚡ Simulate' },
```

**Step 3: Add SimulatePanel render**

After the `{tab === 'stats' && ...}` block, add:

```jsx
{tab === 'simulate' && (
  <div className="tab-content">
    <SimulatePanel
      sessions={sessions}
      daysRemaining={daysRemaining}
      dailyHours={avgDailyLoad}
      rankedTopics={rankedTopics}
    />
  </div>
)}
```

---

### Task 6: Wire `App.jsx` for ChatBar callbacks

**Files:**
- Read then modify: `frontend/src/components/App.jsx`

**Step 1: Read App.jsx** to find how Dashboard is currently rendered and where `phase` state is managed.

**Step 2: Add `onChatReplanStart` and `onChatReplanEnd` props to `<Dashboard />`**

The Dashboard currently receives:
```jsx
<Dashboard
  userId={userId}
  initialPlan={planData}
  onTriggerReplan={handleTriggerReplan}
  onReplanReady={handleReplanReady}
/>
```

Change to:
```jsx
<Dashboard
  userId={userId}
  initialPlan={planData}
  onTriggerReplan={handleTriggerReplan}
  onReplanReady={handleReplanReady}
  onChatReplanStart={() => {
    setPhase('reasoning')
  }}
  onChatReplanEnd={(data) => {
    if (data) setPlanData(prev => ({ ...prev, ...data }))
    setPhase('plan')
  }}
/>
```

---

### Task 7: Smoke test all three features

**Step 1: Start backend**
```bash
cd backend && py -m uvicorn main:app --reload
```

**Step 2: Start frontend**
```bash
cd frontend && npm run dev
```

**Step 3: Test Feature B — Chat Replan**
- Go to http://localhost:5173 (or 5174)
- Parse a goal and generate a plan
- In the chat bar at the bottom, type: `I only have 2 hours today`
- Expected: ReasoningPanel re-appears briefly with agent network, then plan updates

**Step 4: Test Feature A — Practice Quiz**
- On the Day 1 view, find a session card (e.g. OS — Learn)
- Click `✎ Quiz`
- Expected: Modal opens, 5 MCQs load within ~3 seconds, you can answer them
- After finishing: score shown, modal closes

**Step 5: Test Feature C — Simulate**
- Click the `⚡ Simulate` tab
- Drag "Miss N days" slider to 5
- Expected: Simulated readiness drops, warning appears
- Drag "Daily hours" to 8
- Expected: Numbers update instantly with no API call
