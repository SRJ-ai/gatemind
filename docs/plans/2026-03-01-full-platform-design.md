# GATEMind Full Platform Design — Orchestrator-First Architecture

**Date:** 2026-03-01
**Approach:** A (Orchestrator-First) — extend existing GATEMind in place
**Status:** All 5 sections approved

---

## Section 1: Authentication & Accounts

### New DB Tables

**`users`**: id (PK, int autoincrement), email (unique), password_hash (bcrypt string), name (string), role (enum: admin/student), created_at (datetime)

**`auth_sessions`**: session_id (PK, UUID string), user_id (FK -> users.id), created_at (datetime), expires_at (datetime, +24h)

### Pre-Seeded Accounts (hashed at DB init)

| Email | Password | Role |
|-------|----------|------|
| admin@gatemind.com | admin@123 | admin |
| student1@gatemind.com | student@123 | student |
| student2@gatemind.com | student@123 | student |
| topper@gatemind.com | topper@123 | student |

### Auth Endpoints

- `POST /api/auth/login` — validate bcrypt hash -> create session row -> Set-Cookie: session_id=uuid; HttpOnly; SameSite=Lax
- `POST /api/auth/logout` — delete session row -> clear cookie
- `GET /api/auth/me` — read cookie -> lookup session -> return {user_id, email, name, role}

### Auth Middleware

FastAPI `Depends(get_current_user)` on all protected routes. Admin routes additionally check `role == 'admin'`.

### Frontend

- Login page at `/login` — email + password form, dark themed, mobile-first
- App.jsx checks `/api/auth/me` on mount -> redirect to login if no session
- Navbar shows user name + role badge + logout button

---

## Section 2: Question Bank & Quiz Engine

### New DB Tables

**`questions`**: id (PK), subject (string), year (int 2018-2024), difficulty (enum: easy/medium/hard), question_text (text), option_a (text), option_b (text), option_c (text), option_d (text), correct_answer (char A/B/C/D), explanation (text), concept_ref (string), created_by (FK -> users.id nullable), created_at (datetime)

**`quiz_attempts`**: id (PK), user_id (FK -> users.id), subject (string), difficulty (string nullable), score (int), total (int), accuracy_pct (float), time_taken_seconds (int nullable), started_at (datetime), completed_at (datetime)

### Dual Question Source

1. **Gemini-generated**: POST /api/practice/{topic} calls Gemini for 5 MCQs. Good questions cached into `questions` table with `created_by=NULL` (AI-generated flag).
2. **Admin-seeded**: admin adds via CRUD endpoints. 50 seed questions at init (5 per subject x 10 subjects, mix of 2 easy + 2 medium + 1 hard).

### Quiz Flow

1. User clicks Quiz on topic -> full-screen modal
2. Backend picks 5 questions: first from DB pool for that subject, fills remaining with Gemini
3. Each question: question text + 4 full-width tappable buttons (mobile-optimized, no overflow)
4. On answer: correct -> green. Wrong -> red + correct highlighted green + explanation + concept reference
5. Optional timer: 90s countdown per question
6. On finish: score summary, accuracy %, mastery update

### Weakness Auto-Detection

POST /api/practice/submit now also:
- Inserts row into `quiz_attempts` (persistent history)
- Recalculates `topics.mastery_level` as rolling avg of last 3 attempts
- mastery < 0.4 -> weakness "High" in weakness_vector
- mastery 0.4-0.7 -> "Medium"
- mastery > 0.7 -> "Low" (strong)

### Admin Endpoints

- `GET /api/admin/questions?subject=&difficulty=&year=` — filterable list
- `POST /api/admin/questions` — add question
- `PUT /api/admin/questions/{id}` — edit question
- `DELETE /api/admin/questions/{id}` — delete question
- `GET /api/admin/analytics` — aggregate stats

---

## Section 3: Multi-Agent Chat Orchestrator

### Agent Architecture (6 agents + 1 orchestrator)

```
User NL input -> OrchestratorAgent
                  |-> IntentAnalysisAgent    (classify intent, extract entities)
                  |-> SyllabusAgent          (GATE topic/weightage lookups)
                  |-> PerformanceAgent       (read quiz history, mastery, weak areas)
                  |-> PlanningAgent          (generate/adjust study schedule)
                  |-> UrgencyAgent           (days left -> intensity calculation)
                  |-> RecommendationAgent    (aggregate -> human-like response via Gemini)
```

### SSE Event Flow

| Step | Agent | Action | SSE Type |
|------|-------|--------|----------|
| 1 | IntentAnalysisAgent | Parse intent + entities from NL | agent_thinking |
| 2 | PerformanceAgent | Read DB: mastery scores, quiz history | agent_analyzing |
| 3 | SyllabusAgent | Lookup topic weightage, density, remaining sessions | agent_lookup |
| 4 | UrgencyAgent | Calculate effective days, intensity level | agent_calculating |
| 5 | PlanningAgent | Call replan pipeline with adjusted params | agent_planning |
| 6 | RecommendationAgent | Aggregate all -> Gemini formats conversational response | agent_responding |
| 7 | Orchestrator | Stream final response + plan changes | chat_response |

### Structured Commands (parsed by IntentAnalysisAgent)

- `/startquiz DSA` -> intent: start_quiz, topic: DSA -> triggers quiz
- `/showweakareas` -> intent: show_weak -> return mastery < 0.5 topics
- `/daysleft 30` -> intent: update_days -> UrgencyAgent recalculates
- `/syllabus` -> intent: show_syllabus -> 11 topics with weightages
- `/revise networks` -> intent: revise_topic, topic: CN -> schedule extra review

### NL Understanding (non-command inputs)

IntentAnalysisAgent uses Gemini to classify from fixed set:
[plan_generation, recovery_plan, show_weak, topic_advice, urgency_check, quiz_request, schedule_adjust, motivation, general_question]

Extracts entities: topics, numbers (days/hours), sentiment.
Falls back to general_question -> RecommendationAgent handles.

### New DB Table

**`chat_messages`**: id (PK), user_id (FK -> users.id), role (enum: user/assistant), content (text), agent_trace (JSON — which agents fired + outputs), created_at (datetime)

### Frontend ChatBar Upgrade

- Shows agent-by-agent thinking animation as each fires
- Response appears as chat bubble with markdown
- If response includes plan changes, "Apply changes" button updates dashboard
- Chat history persisted

---

## Section 4: Frontend — Mobile-First UI & Dashboard

### Page Structure (React Router)

| Route | Component | Access |
|-------|-----------|--------|
| /login | LoginPage | Public |
| / | Dashboard (enhanced) | Student + Admin |
| /quiz/:topic | QuizPage (full-screen) | Student + Admin |
| /analytics | AnalyticsPage | Student (own) + Admin (all) |
| /admin | AdminPanel | Admin only |

### Mobile-First Principles

- All layouts flex-col on mobile, flex-row md: on desktop
- Touch targets min 48px height (py-3)
- No horizontal scroll — quiz options stack vertically, full-width
- Bottom ChatBar with safe-area-inset-bottom for iOS
- Tabs use overflow-x-auto on mobile

### Dashboard Enhancements

- Header bar: user avatar/name + role badge + logout (hamburger on mobile)
- Live Plan Visualization: session status badges (Pending/In Progress/Completed/Failed)
- Weakness radar chart: mastery across 11 subjects from quiz performance
- Recent activity feed: last 5 actions

### Analytics Page

**Student view:** score trend chart, accuracy by subject, weak subject flags, time invested, attempt history table

**Admin view:** all students stats, cohort weakest subjects, question difficulty analysis, leaderboard

### Admin Panel (/admin)

- Question bank table with filters (subject, difficulty, year)
- Add/Edit/Delete question forms
- Bulk stats: questions per subject, coverage gaps

### Dark Mode

Existing navy theme IS the brand. All new components use navy-* + agent-* CSS variables.

---

## Section 5: Demo Data, API Architecture & Extras

### Demo Data (seeded at first startup)

**student1**: Plan (30d, 4h/day), 8 quiz attempts (OS avg 50%, DSA avg 70%, TOC avg 30%), 6 sessions completed, mastery auto-computed, 5 chat messages

**student2**: Plan (45d, 3h/day), 12 attempts (Math/DM/CN avg 68%), 15 sessions completed, 3 chat messages

**topper**: Plan (60d, 5h/day), 25 attempts all subjects (avg 82%), 40 sessions completed, readiness 71, leaderboard #1, 8 chat messages

**admin**: No plan data, 10 questions added to bank

### Seed Questions

50 total: 5 per subject x 10 subjects (skip DL). Mix: 2 easy, 2 medium, 1 hard. Years 2018-2024. Real GATE-style with explanations. Stored in backend/seed_questions.py.

### API Architecture — Modular Routers

```
main.py (thin)
  app.include_router(auth_router,      prefix="/api/auth")
  app.include_router(plan_router,      prefix="/api")
  app.include_router(quiz_router,      prefix="/api")
  app.include_router(chat_router,      prefix="/api")
  app.include_router(admin_router,     prefix="/api/admin")
  app.include_router(analytics_router, prefix="/api")
```

Existing main.py endpoints refactored into backend/routers/*.py files.

### Error Handling

- All endpoints try/except -> {error, code}
- 401 for auth failures, 403 for admin-only, 422 for validation
- Frontend toast notifications for errors

### ASI:One Chat Protocol

POST /api/chat/{user_id} accepts {"message": "...", "protocol": "asi1"}
Response includes agent_trace showing which agents fired.
SSE events: {"type": "agent_step", "agent": "IntentAnalysis", "status": "completed", "output": {...}}

### Optional Features

- Timer-based quizzes: 90s countdown, auto-submit
- Leaderboard: GET /api/leaderboard -> top 10 by avg accuracy
- Adaptive difficulty: >80% last 2 quizzes -> harder; <40% -> easier
