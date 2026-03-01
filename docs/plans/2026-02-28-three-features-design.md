# Three New Features Design

**Date:** 2026-02-28
**Project:** GATEMind — Autonomous Exam Strategy Agent
**Hackathon:** Solasta 2026, GDG on Campus IIITDM Kurnool, PS1

---

## Overview

Three new features integrated inline into the existing single-page dashboard (no new routes):

1. **B) Conversational Replan Chat** — natural language plan adjustment via chat bar
2. **A) Live Practice Q&A** — per-topic Gemini MCQ quiz with mastery tracking
3. **C) Predictive Simulation** — "What if?" slider panel, pure frontend

---

## Feature B: Conversational Replan Chat

### Goal
Let the user adjust their study plan by typing natural language constraints.

### UI
- Sticky `<ChatBar>` component fixed to the bottom of `Dashboard.jsx`
- Always visible: single-line input + send button
- On submit → transitions to `phase=reasoning` (agent network re-fires via SSE) → returns to `phase=plan` with updated schedule

### Example inputs
- "I only have 1 hour tomorrow" → `daily_hours: 1.0`
- "TOC is breaking me, slow it down" → TOC sessions spread wider
- "Skip DL entirely" → `skip_topics: ["DL"]`
- "Give me a harder schedule" → `daily_hours * 1.2`

### Backend
- **New endpoint:** `POST /api/chat-replan/{user_id}` — body `{message: string}`
- Gemini parses message into structured constraint diff:
  ```json
  {"daily_hours": 1.0, "skip_topics": ["DL"], "boost_topics": ["TOC"]}
  ```
- Re-fires `run_multi_agent_pipeline()` with merged params
- SSE streams back — frontend reuses existing ReasoningPanel
- `_persist_plan()` replaces old sessions in SQLite

### Gemini prompt
```
You are a GATE study planner. The student says: "{message}"
Extract constraints as JSON: {daily_hours, skip_topics, boost_topics, days_remaining}.
Use null for unchanged fields. Return only valid JSON.
```

---

## Feature A: Live Practice Q&A

### Goal
Let the user quiz themselves on any topic with Gemini-generated GATE MCQs, and feed performance back into mastery/readiness score.

### UI
- "Practice" button on each session card in Day view
- Opens `<PracticeModal>` full-screen overlay
- One question at a time, 4 option buttons (A/B/C/D)
- On selection: highlight correct (green) / wrong (red) + 1-line explanation
- After Q5: score card (e.g. 3/5) + "Mastery updated" badge
- Modal closes, session card shows small score badge

### Backend
- **New endpoint:** `POST /api/practice/{topic_name}` — calls Gemini, returns 5 MCQs as JSON
- **New endpoint:** `POST /api/practice/submit` — body `{user_id, topic_name, score, total}`
  - Updates `mastery_level` in `TopicDB`: `mastery = score / total`
  - Recalculates readiness score
  - Returns `{mastery_level, readiness_score}`

### Gemini prompt
```
Generate exactly 5 GATE CSE exam-level MCQs on the topic: {topic}.
Return a JSON array only, no markdown:
[{"question": "...", "options": ["A. ...", "B. ...", "C. ...", "D. ..."], "answer": "A", "explanation": "..."}]
```

### DB changes
- `TopicDB.mastery_level` already exists (Float, default 0.0) — just update it
- No new tables needed

---

## Feature C: Predictive Simulation

### Goal
Let the user explore "what if" scenarios instantly without committing to a replan.

### UI
- New **"Simulate"** tab in existing tab bar (alongside Day 1 / All Sessions / Calendar / Stats)
- Two columns:
  - **Left — Controls:**
    - Slider: "Miss N days" (0–10)
    - Slider: "Daily hours" (1–8h, step 0.5)
    - Dropdown: "Boost weak topic" (any of the 11 topics)
  - **Right — Impact:**
    - Before vs After: Readiness Score, Total Sessions, Topics Covered
    - Simple bar comparison (green = current, orange = simulated)
    - Warning badges: "⚠ 3 topics may be dropped", "✓ On track", "🔴 Critical"

### Logic
- Pure frontend calculation — no API call
- Uses plan data already in React state (`sessions`, `rankedTopics`)
- Simulation: recompute available days = `days_remaining - missedDays`, repack sessions linearly
- Instant live update as sliders move (`onChange`)
- Read-only — no DB writes

### Integration with Chat
- "Apply this simulation" is NOT a button
- User manually types the simulated params into the chat bar ("Study 6 hours a day, skip 3 days")
- Real agent network then replans with those params

---

## Integration Architecture

```
Dashboard.jsx
├── TabBar: [Day 1 | All Sessions | Calendar | Stats | Simulate ← NEW]
├── SessionCard (per session)
│   └── [Practice] button → <PracticeModal> ← NEW
├── <SimulatePanel> (shown when Simulate tab active) ← NEW
└── <ChatBar> (fixed bottom) ← NEW
    └── POST /api/chat-replan/{user_id} → SSE → ReasoningPanel → plan update
```

---

## Implementation Order

1. **ChatBar + chat-replan endpoint** (Feature B) — highest impact, reuses existing SSE
2. **PracticeModal + practice endpoints** (Feature A) — closes the learn→practice loop
3. **SimulatePanel** (Feature C) — pure frontend, fastest to build

---

## Tech Stack
- Backend: FastAPI + Gemini (`gemini-1.5-flash`) + SQLAlchemy SQLite
- Frontend: React + Tailwind CSS
- Streaming: existing SSE infrastructure reused for Feature B
