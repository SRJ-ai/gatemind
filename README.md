<div align="center">

# GATEMind
### Autonomous Exam Strategy Agent

**Solasta 2026 · PS1 (+5 Bonus) · GDG on Campus, IIITDM Kurnool**

![GATEMind Demo](demo.gif)

> *Other tools tell you what to study. GATEMind decides what matters, schedules it using Ebbinghaus forgetting curve science, and rebuilds your plan when you fall behind.*

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react)](https://react.dev)
[![Gemini](https://img.shields.io/badge/Gemini-1.5--flash-4285F4?style=flat&logo=google)](https://aistudio.google.com)
[![uAgents](https://img.shields.io/badge/uAgents-Chat_Protocol-6C47FF?style=flat)](https://agentverse.ai)

</div>

---

## What is GATEMind?

GATEMind is an autonomous exam strategy agent that takes a single natural-language goal — *"GATE CSE in 45 days, 4 hours/day, weak in TOC and OS"* — and produces a complete, science-backed study plan in under 60 seconds.

It doesn't just suggest topics. It:
- **Ranks** all 11 GATE CSE topics by a priority formula (weightage × weakness × density)
- **Schedules** every session using Ebbinghaus spaced repetition (+2, +5, +12 day reviews)
- **Verifies** the schedule with 6 automated checks and 3 retry attempts
- **Adapts** in real time when sessions are missed — urgency-weighted replan from Day N
- **Streams** the entire reasoning process live so you see every tool call happen

---

## Agent Identity

| Field | Value |
|-------|-------|
| **Agent Name** | GATEMind |
| **Agent Address** | `agent1qdjajxu48pvwfv7fxmr3yqk3g3nm28v0yvm5dm8vhvthggj2v6teqdk5tpz` |
| **Framework** | uAgents (Fetch.ai) — AgentChatProtocol v0.3.0 |
| **Discoverable at** | [agentverse.ai/agents/...](https://agentverse.ai/agents/agent1qdjajxu48pvwfv7fxmr3yqk3g3nm28v0yvm5dm8vhvthggj2v6teqdk5tpz) |

---

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- Gemini API key — free at [aistudio.google.com](https://aistudio.google.com)

### Step 1 — Configure API keys
```bash
cd backend
copy .env.example .env
# Add your GEMINI_API_KEY (required)
# Add your AGENTVERSE_API_KEY (optional, for ASI:One)
```

### Step 2 — Start Backend
```bash
# Windows: double-click start_backend.bat
# OR
cd backend
pip install -r requirements.txt
py -m uvicorn main:app --reload
```
> Backend runs at **http://localhost:8000**

### Step 3 — Start Frontend
```bash
# Windows: double-click start_frontend.bat
# OR
cd frontend
npm install && npm run dev
```
> Frontend runs at **http://localhost:5173**

### Step 4 (Optional) — Start Chat Agent for ASI:One
```bash
# Windows: double-click start_chat_agent.bat
# OR
cd backend && py chat_agent.py
```
> The agent registers on Agentverse and becomes searchable on ASI:One.

---

## How It Works

### User Flow
```
1. Type goal in natural language (or pick an example)
2. GATEMind parses intent with Gemini → shows "AGENT UNDERSTOOD" summary
3. Click "Generate My Strategy" → 5-tool pipeline streams live
4. Dashboard loads: priority ranking, sessions, calendar, forgetting curves
5. Daily Check-In: mark sessions complete/missed → trigger adaptive replan
```

### Agent Pipeline (5 Deterministic Tools)
```
ExamDataTool ──► PriorityCalculatorTool ──► ScheduleBuilderTool ──► VerificationTool
                                                                           │
                                                              (3 retries if invalid)
                                                                           │
                                                                    ReplanTool
                                                              (triggered on missed sessions)
```

| Tool | Purpose |
|------|---------|
| **ExamDataTool** | GATE CSE 2018–2024 historical weightage dataset (11 topics) |
| **PriorityCalculatorTool** | Scores each topic: `(W×0.5) + (Weakness×0.3) + (Density×0.2)` |
| **ScheduleBuilderTool** | Ebbinghaus spaced repetition — reviews at Day+2, Day+5, Day+12 |
| **VerificationTool** | 6-point validation: no overlaps, coverage, density limits, review spacing |
| **ReplanTool** | Stateful urgency-weighted rebuild from Day N when sessions are missed |

---

## Formulas

### Priority Score
```
Priority Score = (Weightage × 0.50) + (Weakness × 0.30) + (Density × 0.20)

  Weightage = Normalized GATE exam weight  (0.0 – 1.0)
  Weakness  = User self-report             (High=1.0, Medium=0.6, Low=0.2)
  Density   = Topic complexity             (High=1.0, Medium=0.6, Low=0.2)

Output: Score 0–100  |  Critical >85  |  High 70–85  |  Medium <70
```

### Readiness Score
```
Readiness = (Topics Completed / Total Topics) × 70
           + (Reviews On-Track / Total Reviews) × 30
```

### Ebbinghaus Forgetting Curve (ForgettingCurve component)
```
Retention R(t) = e^(−t / stability)
stability doubles with each successful review
```

---

## Architecture

```
Natural Language Goal
        │
        ├── Web UI (React, port 5173)
        │
        └── ASI:One / Agentverse (chat_agent.py, port 8001)
                    │
                    ▼
        FastAPI Backend (Python, port 8000)
                    │
            SSE-streamed pipeline
         ┌──────┬──────┬──────┬──────┐
         ▼      ▼      ▼      ▼      ▼
      Exam   Priority  Sched  Verify Replan
      Data   Calc      Builder Tool   Tool
         └──────┴──────┴──────┴──────┘
                    │
                    ▼
         SQLite (gatemind.db)
                    │
                    ▼
         React Dashboard (4 screens)
         GoalIntake → Reasoning → Dashboard → CheckIn
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Google Gemini 1.5 Flash |
| Backend | FastAPI + Uvicorn (Python 3.10) |
| Agent Framework | uAgents (Fetch.ai) — AgentChatProtocol v0.3.0 |
| Streaming | Server-Sent Events (SSE) |
| Frontend | React 18 + Vite + Tailwind CSS |
| Database | SQLite + SQLAlchemy |
| Scheduling Science | Ebbinghaus Forgetting Curve (pure Python) |

---

## Chat Protocol — ASI:One Integration

`backend/chat_agent.py` implements the uAgents Chat Protocol, making GATEMind
discoverable and usable directly from **ASI:One** without opening the web UI.

**Message flow:**
```
User on ASI:One  ──►  StartSession   ──►  GATEMind: sends welcome + capabilities
User on ASI:One  ──►  "GATE CSE..."  ──►  GATEMind: parse → pipeline → plan summary
User on ASI:One  ──►  EndSession     ──►  GATEMind: cleanup
```

Search for GATEMind on [ASI:One](https://asi1.ai) or use the agent address directly.

---

## PS1 Compliance

| PS1 Requirement | GATEMind Implementation |
|----------------|------------------------|
| Accept natural language goal | Web UI + ASI:One chat, Gemini parsing with regex fallback |
| Decompose into multi-step plan | Priority-scored topic graph + Ebbinghaus session array |
| Execute through agent tools | 5-tool pipeline — each tool is a discrete, logged execution step |
| Verify each step | VerificationTool — 6 checks, 3 auto-retry attempts with feedback |
| Adapt and replan in real time | ReplanTool — stateful urgency-weighted rebuild from Day N |
| Live reasoning display | SSE-streamed reasoning panel — every tool call visible in real time |
| Dashboard with plan and outcomes | 4-screen UI: Intake → Reasoning → Dashboard → Check-in |
| **Chat Protocol for ASI:One (+5)** | `chat_agent.py` — uAgents AgentChatProtocol v0.3.0, Agentverse-registered |

---

## Project Structure

```
gatemind/
├── backend/
│   ├── main.py              # FastAPI app + SSE endpoints
│   ├── agent.py             # 5-tool pipeline orchestrator
│   ├── chat_agent.py        # uAgents Chat Protocol (ASI:One)
│   ├── goal_parser.py       # Gemini NL parsing + regex fallback
│   ├── database.py          # SQLite models + sessions
│   ├── tools/
│   │   ├── exam_data.py     # GATE CSE weightage dataset
│   │   ├── priority.py      # Priority score calculator
│   │   ├── scheduler.py     # Ebbinghaus schedule builder
│   │   ├── verification.py  # 6-point schedule validator
│   │   └── replan.py        # Adaptive replan engine
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── App.jsx           # Root — screen router
│       └── components/
│           ├── GoalIntake.jsx     # NL goal input screen
│           ├── ReasoningPanel.jsx # Live SSE tool stream
│           ├── Dashboard.jsx      # Plan + stats + calendar
│           └── CheckIn.jsx        # Daily session check-in
├── demo.gif                  # Demo recording
├── start_backend.bat
├── start_frontend.bat
└── start_chat_agent.bat
```

---

<div align="center">

*Built for Solasta 2026 Hackathon · GDG on Campus IIITDM Kurnool*

</div>
