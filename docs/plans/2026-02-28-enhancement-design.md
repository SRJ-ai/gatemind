# GATEMind Enhancement Design
**Date:** 2026-02-28
**Goal:** Win Solasta 2026 PS1 — technical depth + demo impact + completeness
**Time budget:** 8–12 hours

---

## Approach: Layered Strike

Work top-down by impact × build speed. Each layer is shippable independently.

---

## Layer 1 — Daily Check-in Screen (4th Screen)

**What:** New `SCREEN.CHECKIN` added to App.jsx. Accessible from Dashboard header.

**UI:**
- Today's sessions list with one-tap Done / Skip buttons
- After marking all: shows readiness delta ("On track" or "Replan available")
- Streak counter (consecutive days with ≥1 completed session)
- Missed sessions → trigger existing Replan flow

**Data flow:**
- Calls existing `POST /api/session/{id}/status`
- Streak computed client-side from sessions array
- No backend changes required

**Files:** `App.jsx`, new `CheckIn.jsx`

---

## Layer 2 — Forgetting Curve Visualization

**What:** Inline SVG sparkline on each TopicCard showing Ebbinghaus retention curve with review spikes.

**UI:**
- Small curve below priority bar on each topic card
- Curve: 100% → exponential decay → spike at review day → decay → spike → ...
- Hover tooltip: "Memory at Day X: ~Y%"
- Color: red zone (<40%), yellow (40-70%), green (>70%)

**Data flow:**
- Pure frontend — computed from topic's scheduled review days
- Ebbinghaus formula: R = e^(-t/S) where S=stability, t=days since last review
- No backend changes

**Files:** `Dashboard.jsx` — new `ForgettingCurve` component

---

## Layer 3 — Analytics Panel

**What:** New "Stats" tab in Dashboard sessions panel (alongside Day / All / Calendar).

**Metrics:**
- Study streak (days with ≥1 complete session)
- 7-day completion heatmap (color intensity = sessions done that day)
- Topic completion bars (% of learn+reviews done per topic)
- Total time invested (sum of completed session durations in hours)
- Projected readiness at exam (linear extrapolation)

**Data flow:**
- All computed client-side from sessions array
- No backend changes

**Files:** `Dashboard.jsx` — new `StatsPanel` component, new `tab='stats'` state

---

## Layer 4 — Exam Countdown Urgency Mode

**What:** When `daysRemaining <= 7`, entire Dashboard shifts to urgent visual state.

**Changes:**
- Header pulse → red
- "Days Remaining" stat card → red + `⚠` icon + pulsing border
- CRITICAL topic cards → pulsing red border
- Top banner: "⚠ EXAM IN {N} DAYS — CRITICAL MODE ACTIVE"
- Missed sessions highlighted more aggressively

**Data flow:**
- Pure conditional class logic — `const urgentMode = daysRemaining <= 7`
- No backend changes

**Files:** `Dashboard.jsx`, `App.jsx` header

---

## Layer 5 — UI Polish Pass

**Animations:**
- Dashboard cards: staggered fade-in on load (`animation-delay: i * 50ms`)
- Session completion: CSS scale+fade micro-animation when marking done
- Tab transitions: opacity fade between Day/All/Calendar/Stats
- Readiness bar: smooth width transition on first render

**Loading states:**
- Skeleton cards on Dashboard while SSE is still running
- GoalIntake: animated placeholder typing effect

**Files:** `Dashboard.jsx`, `GoalIntake.jsx`, `index.css`

---

## Implementation Order

1. `CheckIn.jsx` + App.jsx routing → Layer 1
2. `ForgettingCurve` component in Dashboard → Layer 2
3. `StatsPanel` component in Dashboard → Layer 3
4. Urgency mode CSS/logic in Dashboard + App header → Layer 4
5. Polish pass across all components + index.css → Layer 5

## Non-Goals (V1)
- No backend changes for any layer
- No mobile layout (desktop demo only)
- No real-time collaboration
- No export/PDF features
