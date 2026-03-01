# GATEMind Enhancement Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add 5 enhancement layers to GATEMind to win Solasta 2026 — Daily Check-in screen, Forgetting Curve visualization, Analytics panel, Urgency mode, and UI polish.

**Architecture:** Pure frontend enhancements (zero backend changes). All data computed client-side from the existing sessions array returned by SSE. New components are isolated and dropped into existing Dashboard/App structure.

**Tech Stack:** React 18, Vite, Tailwind CSS (custom navy/agent color palette), inline SVG for charts, existing axios+SSE plumbing unchanged.

---

## Key Files Reference

- `frontend/src/App.jsx` — screen router, SCREEN enum
- `frontend/src/components/Dashboard.jsx` — main dashboard, TopicCard, SessionCard, CalendarView
- `frontend/src/components/GoalIntake.jsx` — goal intake screen
- `frontend/src/components/ReasoningPanel.jsx` — SSE reasoning panel
- `frontend/src/index.css` — global CSS, animations, component classes
- CSS vars: `--agent-blue: #4A9EFF`, `--agent-green: #4AFF91`, `--agent-orange: #FF9F4A`, `--agent-red: #FF4A6E`

---

## Task 1: Daily Check-in Screen — `CheckIn.jsx`

**Files:**
- Create: `frontend/src/components/CheckIn.jsx`
- Modify: `frontend/src/App.jsx`

### Step 1: Add CHECKIN to SCREEN enum in App.jsx

In `App.jsx`, change:
```jsx
const SCREEN = {
  INTAKE: 'intake',
  REASONING: 'reasoning',
  DASHBOARD: 'dashboard',
}
```
To:
```jsx
const SCREEN = {
  INTAKE: 'intake',
  REASONING: 'reasoning',
  DASHBOARD: 'dashboard',
  CHECKIN: 'checkin',
}
```

### Step 2: Add handleCheckIn state + navigation in App.jsx

Add to App component state and handlers:
```jsx
const handleOpenCheckIn = useCallback(() => {
  setScreen(SCREEN.CHECKIN)
}, [])

const handleCheckInDone = useCallback((updatedPlan) => {
  if (updatedPlan) setPlanData(prev => ({ ...prev, ...updatedPlan }))
  setScreen(SCREEN.DASHBOARD)
}, [])
```

### Step 3: Add CheckIn route in App.jsx JSX

After the Dashboard block, add:
```jsx
{screen === SCREEN.CHECKIN && planData && (
  <CheckIn
    userId={userId}
    plan={planData}
    onDone={handleCheckInDone}
    onTriggerReplan={() => { setReplanMode(true); setScreen(SCREEN.REASONING) }}
  />
)}
```

Import at top: `import CheckIn from './components/CheckIn'`

### Step 4: Add "Today's Check-in" button in App.jsx header

In the header, after the `← New Goal` button:
```jsx
{screen === SCREEN.DASHBOARD && (
  <button
    onClick={handleOpenCheckIn}
    className="text-xs bg-agent-green/10 border border-agent-green/40 text-agent-green
               px-3 py-1 rounded hover:bg-agent-green/20 transition-colors font-bold"
  >
    ✓ Check-in
  </button>
)}
```

### Step 5: Create `CheckIn.jsx`

```jsx
import React, { useState, useMemo } from 'react'
import axios from 'axios'

function computeStreak(sessions) {
  // Find all days that have at least one completed session
  const completedDays = new Set(
    sessions
      .filter(s => s.status === 'completed')
      .map(s => s.scheduled_day)
  )
  if (completedDays.size === 0) return 0
  const maxDay = Math.max(...completedDays)
  let streak = 0
  for (let d = maxDay; d >= 1; d--) {
    if (completedDays.has(d)) streak++
    else break
  }
  return streak
}

export default function CheckIn({ userId, plan, onDone, onTriggerReplan }) {
  const sessions = plan?.sessions ?? []
  const daysRemaining = plan?.days_remaining ?? 45

  // Determine "today" = first day with any pending session
  const activeDay = useMemo(() => {
    const pendingDays = sessions
      .filter(s => s.status === 'pending' && s.type !== 'mock')
      .map(s => s.scheduled_day)
    return pendingDays.length > 0 ? Math.min(...pendingDays) : 1
  }, [sessions])

  const todaySessions = sessions.filter(
    s => s.scheduled_day === activeDay && s.type !== 'mock'
  )

  const [statuses, setStatuses] = useState(() => {
    const init = {}
    todaySessions.forEach(s => { init[s.session_id] = s.status })
    return init
  })
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  const streak = computeStreak(sessions)
  const allMarked = todaySessions.every(s =>
    statuses[s.session_id] === 'completed' || statuses[s.session_id] === 'missed'
  )
  const missedCount = Object.values(statuses).filter(s => s === 'missed').length
  const completedCount = Object.values(statuses).filter(s => s === 'completed').length

  const toggle = (sessionId) => {
    setStatuses(prev => {
      const cur = prev[sessionId]
      const next = cur === 'pending' ? 'completed' : cur === 'completed' ? 'missed' : 'pending'
      return { ...prev, [sessionId]: next }
    })
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      await Promise.all(
        Object.entries(statuses).map(([id, status]) =>
          axios.post(`/api/session/${id}/status`, { status })
        )
      )
      setSaved(true)
    } catch {
      // silent
    } finally {
      setSaving(false)
    }
  }

  const TYPE_LABEL = { learn: 'Learn', review_1: 'Rev 1', review_2: 'Rev 2', review_3: 'Rev 3', practice: 'Practice' }
  const TYPE_COLOR = {
    learn: 'text-agent-blue',
    review_1: 'text-agent-green', review_2: 'text-agent-green', review_3: 'text-agent-green',
    practice: 'text-purple-400',
  }

  return (
    <div className="min-h-[calc(100vh-49px)] flex flex-col items-center justify-center px-4 py-8">
      <div className="w-full max-w-lg space-y-4">

        {/* Header */}
        <div className="text-center mb-6">
          <div className="text-4xl font-bold text-white mb-1">Day {activeDay}</div>
          <div className="text-navy-400 text-xs uppercase tracking-wider">Daily Check-in</div>
          {streak > 0 && (
            <div className="mt-2 inline-flex items-center gap-2 bg-agent-orange/10 border border-agent-orange/30
                            text-agent-orange text-xs px-3 py-1 rounded-full font-bold">
              🔥 {streak}-day streak
            </div>
          )}
        </div>

        {/* Sessions */}
        <div className="agent-card p-4 space-y-2">
          <div className="text-xs text-navy-400 uppercase tracking-wider mb-3">
            Today's Sessions — {completedCount}/{todaySessions.length} done
          </div>
          {todaySessions.length === 0 ? (
            <div className="text-center text-navy-500 py-8 text-sm">
              No sessions scheduled for today
            </div>
          ) : (
            todaySessions.map(s => {
              const status = statuses[s.session_id]
              return (
                <button
                  key={s.session_id}
                  onClick={() => toggle(s.session_id)}
                  className={`w-full flex items-center gap-3 p-3 rounded border transition-all text-left
                    ${status === 'completed' ? 'border-agent-green/40 bg-green-900/20' :
                      status === 'missed'    ? 'border-agent-red/40 bg-red-900/10 opacity-60' :
                                              'border-navy-600 bg-navy-900/40 hover:border-navy-500'}`}
                >
                  <span className={`text-lg font-bold w-6 text-center
                    ${status === 'completed' ? 'text-agent-green' :
                      status === 'missed'    ? 'text-agent-red' : 'text-navy-500'}`}>
                    {status === 'completed' ? '✓' : status === 'missed' ? '✕' : '○'}
                  </span>
                  <div className="flex-1">
                    <div className="text-white text-sm font-bold">{s.topic}</div>
                    <div className={`text-xs ${TYPE_COLOR[s.type] || 'text-navy-400'}`}>
                      {TYPE_LABEL[s.type] || s.type} · {s.duration_minutes}m
                    </div>
                  </div>
                  <div className="text-xs text-navy-600">tap to toggle</div>
                </button>
              )
            })
          )}
        </div>

        {/* Result after marking all */}
        {allMarked && !saved && (
          <div className={`agent-card p-4 border ${missedCount > 0 ? 'border-agent-orange/40' : 'border-agent-green/40'}`}>
            <div className={`text-sm font-bold mb-1 ${missedCount > 0 ? 'text-agent-orange' : 'text-agent-green'}`}>
              {missedCount > 0
                ? `${missedCount} session${missedCount > 1 ? 's' : ''} missed — Replan available`
                : '✓ All done — Great work!'}
            </div>
            <div className="text-xs text-navy-400">
              {completedCount} completed · {missedCount} missed
            </div>
          </div>
        )}

        {saved && (
          <div className="agent-card p-4 border border-agent-green/40 text-center">
            <div className="text-agent-green font-bold">✓ Check-in saved!</div>
            {missedCount > 0 && (
              <button
                onClick={onTriggerReplan}
                className="mt-2 text-xs text-agent-orange border border-agent-orange/40
                           px-3 py-1 rounded hover:bg-agent-orange/10 transition-colors"
              >
                ↺ Replan now
              </button>
            )}
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-3">
          <button
            onClick={() => onDone(null)}
            className="flex-1 agent-btn-secondary py-3 text-sm"
          >
            ← Back to Dashboard
          </button>
          {!saved && todaySessions.length > 0 && (
            <button
              onClick={handleSave}
              disabled={saving}
              className="flex-1 agent-btn-primary py-3 text-sm disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Check-in'}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
```

### Step 6: Verify in browser
- Open Dashboard → click "✓ Check-in" in header
- Tap sessions to toggle Done/Skip/Pending
- Click Save → sessions update
- If missed > 0 → "Replan now" button appears
- Streak counter shows correctly

---

## Task 2: Forgetting Curve Visualization

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`

### Step 1: Add `ForgettingCurve` component to Dashboard.jsx

Add this component inside `Dashboard.jsx` (before `export default`):

```jsx
function ForgettingCurve({ topic, sessions, currentDay }) {
  // Get learn day and review days for this topic
  const learnSession = sessions.find(s => s.topic === topic && s.type === 'learn')
  const reviewSessions = sessions.filter(s => s.topic === topic && s.type.startsWith('review'))
    .sort((a, b) => a.scheduled_day - b.scheduled_day)

  if (!learnSession) return null

  const learnDay = learnSession.scheduled_day
  const reviewDays = reviewSessions.map(s => s.scheduled_day)
  const maxDay = Math.max(...reviewDays, learnDay + 14, currentDay + 2)

  // Ebbinghaus retention: R = e^(-t/stability)
  // stability resets at each review (doubles each time)
  const getRetention = (day) => {
    let stability = 2.5  // days, initial stability
    let lastReview = learnDay
    let R = 1.0

    for (let d = learnDay; d <= day; d++) {
      const t = d - lastReview
      R = Math.exp(-t / stability)
      if (reviewDays.includes(d)) {
        stability = stability * 2.2  // retention increases with each review
        lastReview = d
        R = Math.min(1.0, R + 0.4)  // spike up on review
      }
    }
    return Math.max(0, R)
  }

  // Sample points
  const W = 120, H = 28
  const points = []
  for (let d = learnDay; d <= Math.min(maxDay, learnDay + 20); d++) {
    const x = ((d - learnDay) / (Math.min(maxDay, learnDay + 20) - learnDay)) * W
    const r = getRetention(d)
    const y = H - r * H
    points.push({ x, y, d, r })
  }

  const pathD = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ')

  // Color based on current retention
  const curRetention = getRetention(currentDay >= learnDay ? currentDay : learnDay)
  const lineColor = curRetention > 0.7 ? '#4AFF91' : curRetention > 0.4 ? '#FF9F4A' : '#FF4A6E'

  return (
    <div className="mt-2" title={`Memory retention curve — current: ${Math.round(curRetention * 100)}%`}>
      <svg width={W} height={H + 2} className="overflow-visible">
        {/* Review day markers */}
        {reviewDays.map(rd => {
          const x = ((rd - learnDay) / (Math.min(maxDay, learnDay + 20) - learnDay)) * W
          return x <= W ? (
            <line key={rd} x1={x} y1={0} x2={x} y2={H}
              stroke="#4AFF9140" strokeWidth="1" strokeDasharray="2,2" />
          ) : null
        })}
        {/* Curve */}
        <path d={pathD} fill="none" stroke={lineColor} strokeWidth="1.5" opacity="0.8" />
        {/* Current day marker */}
        {currentDay >= learnDay && currentDay <= learnDay + 20 && (() => {
          const cx = ((currentDay - learnDay) / (Math.min(maxDay, learnDay + 20) - learnDay)) * W
          const cy = H - curRetention * H
          return <circle cx={cx} cy={cy} r={2.5} fill={lineColor} />
        })()}
      </svg>
      <div className="text-xs text-navy-600 mt-0.5">
        retention: <span style={{ color: lineColor }}>{Math.round(curRetention * 100)}%</span>
        <span className="ml-2 text-navy-700">│ reviews: {reviewDays.map(d => `D${d}`).join(' ')}</span>
      </div>
    </div>
  )
}
```

### Step 2: Add `currentDay` prop to Dashboard and thread it through

In `Dashboard` component, add:
```jsx
// Compute current day = first day with any pending session
const currentDay = useMemo(() => {
  const pendingDays = sessions
    .filter(s => s.status === 'pending' && s.type !== 'mock')
    .map(s => s.scheduled_day)
  return pendingDays.length > 0 ? Math.min(...pendingDays) : 1
}, [sessions])
```

Add `useMemo` to imports: `import React, { useState, useEffect, useCallback, useMemo } from 'react'`

### Step 3: Add ForgettingCurve to TopicCard

Change `TopicCard` signature to accept sessions and currentDay:
```jsx
function TopicCard({ topic, index, sessions, currentDay }) {
```

At the end of TopicCard's JSX (after the flex gap-3 stats div), add:
```jsx
<ForgettingCurve topic={topic.topic} sessions={sessions} currentDay={currentDay} />
```

### Step 4: Pass sessions and currentDay into TopicCard render

Find where TopicCard is rendered:
```jsx
{rankedTopics.map((topic, i) => (
  <TopicCard key={topic.topic} topic={topic} index={i + 1} />
))}
```
Change to:
```jsx
{rankedTopics.map((topic, i) => (
  <TopicCard key={topic.topic} topic={topic} index={i + 1} sessions={sessions} currentDay={currentDay} />
))}
```

### Step 5: Verify in browser
- Dashboard loads → each topic card has a small SVG curve below the score bar
- Curve is red/orange/green based on current retention
- Dashed vertical lines show review days
- Hover shows "Memory retention curve — current: X%"

---

## Task 3: Analytics / Stats Panel

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`

### Step 1: Add `StatsPanel` component to Dashboard.jsx

```jsx
function StatsPanel({ sessions, daysRemaining, dailyHours }) {
  // Streak: consecutive days (from latest) with ≥1 completed session
  const completedDays = new Set(
    sessions.filter(s => s.status === 'completed').map(s => s.scheduled_day)
  )
  const maxCompletedDay = completedDays.size > 0 ? Math.max(...completedDays) : 0
  let streak = 0
  for (let d = maxCompletedDay; d >= 1; d--) {
    if (completedDays.has(d)) streak++
    else break
  }

  // Time invested (completed sessions only)
  const timeInvestedMin = sessions
    .filter(s => s.status === 'completed')
    .reduce((sum, s) => sum + s.duration_minutes, 0)
  const timeInvestedHrs = (timeInvestedMin / 60).toFixed(1)

  // Topic completion %
  const topicNames = [...new Set(sessions.filter(s => s.type === 'learn').map(s => s.topic))]
  const topicStats = topicNames.map(topic => {
    const topicSessions = sessions.filter(s => s.topic === topic && s.type !== 'mock')
    const completed = topicSessions.filter(s => s.status === 'completed').length
    return { topic, pct: topicSessions.length > 0 ? Math.round(completed / topicSessions.length * 100) : 0, total: topicSessions.length, completed }
  }).sort((a, b) => b.pct - a.pct)

  // 7-day heatmap (last 7 days with any scheduled sessions)
  const allScheduledDays = [...new Set(sessions.map(s => s.scheduled_day))].sort((a, b) => a - b)
  const recentDays = allScheduledDays.slice(0, 7)
  const heatmap = recentDays.map(day => {
    const daySessions = sessions.filter(s => s.scheduled_day === day && s.type !== 'mock')
    const done = daySessions.filter(s => s.status === 'completed').length
    return { day, done, total: daySessions.length }
  })

  // Projected readiness
  const totalSessions = sessions.filter(s => s.type !== 'mock').length
  const completedCount = sessions.filter(s => s.status === 'completed').length
  const completionRate = totalSessions > 0 ? completedCount / totalSessions : 0
  const projectedReadiness = Math.min(100, Math.round(completionRate * 100))

  return (
    <div className="space-y-4 max-h-[calc(100vh-320px)] overflow-y-auto pr-1">

      {/* Top stats row */}
      <div className="grid grid-cols-3 gap-2">
        {[
          { label: 'Study Streak', value: `${streak}d`, color: streak >= 3 ? 'text-agent-orange' : 'text-white', icon: '🔥' },
          { label: 'Time Invested', value: `${timeInvestedHrs}h`, color: 'text-agent-blue', icon: '⏱' },
          { label: 'Completion', value: `${Math.round(completionRate * 100)}%`, color: 'text-agent-green', icon: '✓' },
        ].map((s, i) => (
          <div key={i} className="agent-card p-3 text-center">
            <div className="text-lg mb-0.5">{s.icon}</div>
            <div className={`text-xl font-bold ${s.color}`}>{s.value}</div>
            <div className="text-navy-500 text-xs">{s.label}</div>
          </div>
        ))}
      </div>

      {/* 7-day heatmap */}
      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-2">First 7 Study Days</div>
        <div className="flex gap-1">
          {heatmap.map(({ day, done, total }) => {
            const intensity = total > 0 ? done / total : 0
            const bg = intensity === 0 ? 'bg-navy-900' :
                       intensity < 0.5 ? 'bg-agent-blue/20' :
                       intensity < 1   ? 'bg-agent-blue/50' : 'bg-agent-blue'
            return (
              <div key={day} className="flex-1 flex flex-col items-center gap-1">
                <div className={`w-full h-8 rounded ${bg} flex items-center justify-center`} title={`Day ${day}: ${done}/${total}`}>
                  <span className="text-xs text-navy-300">{done > 0 ? done : ''}</span>
                </div>
                <span className="text-xs text-navy-600">D{day}</span>
              </div>
            )
          })}
        </div>
      </div>

      {/* Topic completion bars */}
      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-2">Topic Progress</div>
        <div className="space-y-2">
          {topicStats.map(({ topic, pct, completed, total }) => (
            <div key={topic}>
              <div className="flex justify-between text-xs mb-0.5">
                <span className="text-navy-300 truncate">{topic}</span>
                <span className="text-navy-400 ml-2 flex-shrink-0">{completed}/{total}</span>
              </div>
              <div className="w-full bg-navy-900 rounded-full h-1.5">
                <div
                  className={`h-1.5 rounded-full transition-all duration-500 ${
                    pct >= 80 ? 'bg-agent-green' : pct >= 40 ? 'bg-agent-blue' : 'bg-navy-600'
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Projected readiness */}
      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-1">Projected Readiness at Exam</div>
        <div className="text-2xl font-bold text-agent-green">{projectedReadiness}%</div>
        <div className="text-xs text-navy-500 mt-0.5">
          Based on current completion rate ({Math.round(completionRate * 100)}% of sessions done)
        </div>
      </div>
    </div>
  )
}
```

### Step 2: Add 'stats' to tab state and tab switcher

Find the tab state: `const [tab, setTab] = useState('today')`

Add stats tab to the tab switcher array:
```jsx
{ key: 'today',    label: `Day ${activeDay}` },
{ key: 'all',      label: 'All Sessions' },
{ key: 'calendar', label: 'Calendar' },
{ key: 'stats',    label: 'Stats' },   // ADD THIS
```

### Step 3: Add StatsPanel render block

After the CalendarView block, add:
```jsx
{tab === 'stats' && (
  <StatsPanel
    sessions={sessions}
    daysRemaining={daysRemaining}
    dailyHours={avgDailyLoad}
  />
)}
```

### Step 4: Verify in browser
- Dashboard → click "Stats" tab
- See streak, time invested, completion %
- Heatmap shows first 7 study days colored by completion
- Topic progress bars show per-topic completion
- Projected readiness shows %

---

## Task 4: Exam Countdown Urgency Mode

**Files:**
- Modify: `frontend/src/components/Dashboard.jsx`
- Modify: `frontend/src/App.jsx`

### Step 1: Add urgency mode logic in Dashboard.jsx

At the top of the Dashboard component body, add:
```jsx
const urgentMode = daysRemaining <= 7
```

### Step 2: Add urgency banner at top of Dashboard JSX

As the FIRST element inside the `<div className="p-4 space-y-4">`:
```jsx
{urgentMode && (
  <div className="border border-agent-red/60 bg-red-900/20 rounded-lg p-3 flex items-center gap-3 animate-pulse">
    <span className="text-agent-red text-xl">⚠</span>
    <div>
      <div className="text-agent-red font-bold text-sm">EXAM IN {daysRemaining} DAYS — CRITICAL MODE ACTIVE</div>
      <div className="text-navy-400 text-xs">Focus only on CRITICAL and HIGH priority topics</div>
    </div>
  </div>
)}
```

### Step 3: Make "Days Remaining" stat card react to urgency

Find the stats grid. Change the Days Remaining entry:
```jsx
{ label: 'Days Remaining', value: daysRemaining, color: urgentMode ? 'text-agent-red' : 'text-white' },
```

Wrap the stat card div with urgency border:
```jsx
<div key={i} className={`agent-card p-3 text-center ${
  stat.label === 'Days Remaining' && urgentMode
    ? 'border-agent-red/60 animate-pulse' : ''
}`}>
```

### Step 4: Add pulsing border to CRITICAL topic cards

In `TopicCard`, add urgency prop and conditional class:
```jsx
function TopicCard({ topic, index, sessions, currentDay, urgentMode }) {
```

Change the card wrapper:
```jsx
<div className={`agent-card p-3 hover:border-navy-600 transition-colors ${
  urgentMode && topic.label === 'CRITICAL' ? 'border-agent-red/60 shadow-[0_0_8px_rgba(255,74,110,0.3)]' : ''
}`}>
```

Pass `urgentMode` into each TopicCard:
```jsx
<TopicCard key={topic.topic} topic={topic} index={i + 1}
  sessions={sessions} currentDay={currentDay} urgentMode={urgentMode} />
```

### Step 5: Update App.jsx header pulse color for urgency

Pass `daysRemaining` up through App state, or check it in App:
In App.jsx header, change the green pulse dot:
```jsx
<div className={`w-2 h-2 rounded-full animate-pulse ${
  planData?.days_remaining <= 7 ? 'bg-agent-red' : 'bg-agent-green'
}`} />
```

### Step 6: Verify by temporarily setting urgentMode = true
In Dashboard.jsx, temporarily change:
```jsx
const urgentMode = true  // test
```
Check: red banner, pulsing Days Remaining, red glow on CRITICAL cards.
Then revert to `daysRemaining <= 7`.

---

## Task 5: UI Polish Pass

**Files:**
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/components/Dashboard.jsx`
- Modify: `frontend/src/components/GoalIntake.jsx`

### Step 1: Add animation classes to index.css

Append to `index.css`:
```css
/* Staggered fade-in for dashboard cards */
@keyframes slideUp {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

.animate-slide-up {
  animation: slideUp 0.4s ease-out forwards;
}

/* Already exists, but add slide-up variant */
.animate-fade-in {
  animation: fadeIn 0.3s ease-out forwards;
}

/* Session completion micro-animation */
@keyframes completePop {
  0%   { transform: scale(1); }
  40%  { transform: scale(1.08); }
  100% { transform: scale(1); }
}

.session-complete-pop {
  animation: completePop 0.25s ease-out;
}

/* Skeleton loading pulse */
@keyframes shimmer {
  0%   { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}

.skeleton {
  background: linear-gradient(90deg, #1e3056 25%, #2d4470 50%, #1e3056 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
  border-radius: 4px;
}

/* Tab transition */
.tab-content {
  animation: fadeIn 0.15s ease-out;
}

/* Urgency glow */
@keyframes urgencyPulse {
  0%, 100% { box-shadow: 0 0 4px rgba(255, 74, 110, 0.3); }
  50%       { box-shadow: 0 0 12px rgba(255, 74, 110, 0.6); }
}

.urgency-glow {
  animation: urgencyPulse 2s ease-in-out infinite;
}
```

### Step 2: Add stagger animation to Dashboard stats cards

Find the stats grid map. Add animation delay:
```jsx
<div key={i} className={`agent-card p-3 text-center animate-slide-up ...`}
  style={{ animationDelay: `${i * 60}ms`, animationFillMode: 'both', opacity: 0 }}>
```

### Step 3: Add tab-content class to all tab panels

Wrap each tab panel content div with `className="tab-content"`:
```jsx
{tab === 'today' && (
  <div className="space-y-2 tab-content">
    ...
  </div>
)}
// same for 'all', 'calendar', 'stats'
```

### Step 4: Add session completion pop animation

In `SessionCard`, detect when status just changed to 'completed'. Add a `popping` state:
```jsx
function SessionCard({ session, onStatusChange }) {
  const [popping, setPopping] = useState(false)

  const handleClick = () => {
    if (session.status === 'pending') {
      setPopping(true)
      setTimeout(() => setPopping(false), 300)
    }
    onStatusChange(session.session_id, session.status)
  }
  // replace onClick on the button: onClick={handleClick}
  // add to card div: className={`... ${popping ? 'session-complete-pop' : ''}`}
```

### Step 5: Add skeleton loading state to GoalIntake

In `GoalIntake`, during `loading` state show a skeleton preview instead of just dots. Already has `LoadingDots` — enhance the button state to also dim the card slightly:

In the `handleParse` function, show a subtle overlay:
```jsx
{loading && (
  <div className="absolute inset-0 bg-navy-800/40 rounded-lg flex items-center justify-center">
    <div className="text-agent-blue text-xs flex items-center gap-2">
      <LoadingDots /> Parsing with Gemini...
    </div>
  </div>
)}
```
Wrap the card div in `relative`: `<div className="agent-card p-6 relative">`.

### Step 6: Verify full polish in browser
- Dashboard loads with staggered card entrance
- Clicking a session → brief scale pop
- Switching tabs → smooth fade
- GoalIntake → loading overlay during parse
- Urgency mode glow pulses correctly

---

## Final Integration Checklist

After all tasks complete, run through this demo flow end-to-end:

1. Open `http://localhost:5173`
2. Type goal → Parse → confirm → Generate
3. Watch Live Reasoning Panel SSE stream
4. Land on Dashboard — stats cards stagger in
5. Topic cards show forgetting curve sparklines
6. Click "Stats" tab → full analytics panel
7. Click "✓ Check-in" in header → check-in screen with streak
8. Mark some sessions done, some missed → Save
9. Replan → reasoning panel → back to dashboard
10. (demo) Set `urgentMode = true` temporarily to show red urgency banner

---

## Commit Strategy

After each Task (1–5), commit:
```bash
git add frontend/src/
git commit -m "feat: [layer name]"
```

Final commit:
```bash
git commit -m "feat: complete enhancement pass — check-in, forgetting curve, analytics, urgency, polish"
```
