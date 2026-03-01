import React, { useState, useEffect, useCallback, useMemo } from 'react'
import axios from 'axios'

const LABEL_COLORS = {
  CRITICAL: 'agent-tag-critical',
  HIGH: 'agent-tag-high',
  MEDIUM: 'agent-tag-medium',
  LOW: 'agent-tag-low',
}

const SESSION_TYPE_COLORS = {
  learn: 'bg-blue-900/60 border-agent-blue/50 text-agent-blue',
  review_1: 'bg-green-900/60 border-agent-green/50 text-agent-green',
  review_2: 'bg-green-900/60 border-agent-green/50 text-agent-green',
  review_3: 'bg-green-900/60 border-agent-green/50 text-agent-green',
  practice: 'bg-purple-900/60 border-purple-500/50 text-purple-400',
  mock: 'bg-gray-900/60 border-gray-600/50 text-gray-400',
}

const SESSION_TYPE_LABELS = {
  learn: 'Learn',
  review_1: 'Rev 1',
  review_2: 'Rev 2',
  review_3: 'Rev 3',
  practice: 'Practice',
  mock: 'Mock',
}

function ReadinessBar({ score }) {
  const color =
    score <= 40 ? 'bg-agent-red' :
      score <= 65 ? 'bg-agent-orange' :
        score <= 85 ? 'bg-yellow-400' :
          'bg-agent-green'

  const label =
    score <= 40 ? 'Critical' :
      score <= 65 ? 'On Track' :
        score <= 85 ? 'Strong' :
          'Exam Ready'

  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-navy-400">Readiness Score</span>
        <span className="font-bold text-white">{score}/100 — {label}</span>
      </div>
      <div className="w-full bg-navy-900 rounded-full h-2">
        <div
          className={`h-2 rounded-full readiness-bar transition-all duration-1000 ${color}`}
          style={{ width: `${score}%` }}
        />
      </div>
    </div>
  )
}

function TopicCard({ topic, index, sessions, currentDay, urgentMode }) {
  const labelClass = LABEL_COLORS[topic.label] || 'agent-tag-medium'
  const barWidth = topic.score

  const barColor =
    topic.label === 'CRITICAL' ? 'bg-agent-red' :
      topic.label === 'HIGH' ? 'bg-agent-orange' :
        topic.label === 'MEDIUM' ? 'bg-yellow-400' :
          'bg-agent-green'

  return (
    <div className={`agent-card p-3 hover:border-navy-600 transition-colors ${urgentMode && topic.label === 'CRITICAL' ? 'border-agent-red/60 shadow-[0_0_8px_rgba(255,74,110,0.25)]' : ''
      }`}>
      <div className="flex items-center gap-2 mb-2">
        <span className="text-navy-500 text-xs w-4">#{index}</span>
        <span className="text-white text-sm font-bold flex-1">{topic.topic}</span>
        <span className={labelClass}>{topic.label}</span>
      </div>
      <div className="flex items-center gap-2">
        <div className="flex-1 bg-navy-900 rounded-full h-1.5">
          <div
            className={`h-1.5 rounded-full ${barColor}`}
            style={{ width: `${barWidth}%` }}
          />
        </div>
        <span className="text-xs text-navy-400 w-12 text-right">{topic.score}/100</span>
      </div>
      <div className="flex gap-3 mt-2 text-xs text-navy-500">
        <span>Weight: {Math.round(topic.weightage * 100)}%</span>
        <span>Density: {topic.density}</span>
        <span>Weakness: {topic.weakness}</span>
      </div>
      <ForgettingCurve topic={topic.topic} sessions={sessions} currentDay={currentDay} />
    </div>
  )
}

function SessionCard({ session, onStatusChange, onPractice }) {
  const [popping, setPopping] = useState(false)
  const typeClass = SESSION_TYPE_COLORS[session.type] || 'bg-navy-800 border-navy-600 text-navy-300'
  const typeLabel = SESSION_TYPE_LABELS[session.type] || session.type

  const statusIcon =
    session.status === 'completed' ? '✓' :
      session.status === 'missed' ? '✕' :
        '○'
  const statusColor =
    session.status === 'completed' ? 'text-agent-green' :
      session.status === 'missed' ? 'text-agent-red' :
        'text-navy-500'

  return (
    <div className={`border rounded p-2 text-xs ${typeClass} flex items-center gap-2 ${popping ? 'session-complete-pop' : ''}`}>
      <button
        onClick={() => {
          if (session.status === 'pending') {
            setPopping(true)
            setTimeout(() => setPopping(false), 250)
          }
          onStatusChange(session.session_id, session.status)
        }}
        className={`font-bold text-sm w-4 ${statusColor} hover:opacity-70 transition-opacity`}
        title={`Click to toggle status (current: ${session.status})`}
      >
        {statusIcon}
      </button>
      <div className="flex-1 min-w-0">
        <div className="font-bold truncate">{session.topic}</div>
        <div className="text-current/60 flex gap-2">
          <span>{typeLabel}</span>
          <span>·</span>
          <span>{session.duration_minutes}m</span>
          <span>·</span>
          <span>Day {session.scheduled_day}</span>
        </div>
      </div>
      {onPractice && (session.type === 'learn' || session.type.startsWith('review')) && (
        <button
          onClick={() => onPractice(session.topic)}
          className="text-xs text-purple-400 hover:text-purple-300 border border-purple-500/30
                     rounded px-2 py-0.5 transition-colors flex-shrink-0"
          title="Practice quiz for this topic"
        >
          ✎ Quiz
        </button>
      )}
    </div>
  )
}

function ForgettingCurve({ topic, sessions, currentDay }) {
  const learnSession = sessions.find(s => s.topic === topic && s.type === 'learn')
  const reviewSessions = sessions
    .filter(s => s.topic === topic && s.type.startsWith('review'))
    .sort((a, b) => a.scheduled_day - b.scheduled_day)

  if (!learnSession) return null

  const learnDay = learnSession.scheduled_day
  const reviewDays = reviewSessions.map(s => s.scheduled_day)
  const endDay = learnDay + 20
  const W = 120, H = 28

  const getRetention = (day) => {
    let stability = 2.5
    let lastReview = learnDay
    for (let d = learnDay + 1; d <= day; d++) {
      if (reviewDays.includes(d)) {
        stability = stability * 2.2
        lastReview = d
      }
    }
    const t = day - lastReview
    return Math.max(0, Math.exp(-t / stability))
  }

  const points = []
  for (let d = learnDay; d <= endDay; d++) {
    const x = ((d - learnDay) / (endDay - learnDay)) * W
    const r = getRetention(d)
    const y = H - r * (H - 2)
    points.push({ x, y, d, r })
  }

  const pathD = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(' ')

  const curRetention = getRetention(Math.max(learnDay, currentDay))
  const lineColor = curRetention > 0.7 ? '#4AFF91' : curRetention > 0.4 ? '#FF9F4A' : '#FF4A6E'

  const curX = Math.min(((Math.max(learnDay, currentDay) - learnDay) / (endDay - learnDay)) * W, W)
  const curY = H - curRetention * (H - 2)

  return (
    <div className="mt-2" title={`Ebbinghaus retention — current: ${Math.round(curRetention * 100)}%`}>
      <svg width={W} height={H + 2} className="overflow-visible">
        {reviewDays.map(rd => {
          const x = ((rd - learnDay) / (endDay - learnDay)) * W
          return x <= W ? (
            <line key={rd} x1={x} y1={0} x2={x} y2={H}
              stroke="#4AFF9140" strokeWidth="1" strokeDasharray="2,2" />
          ) : null
        })}
        <path d={pathD} fill="none" stroke={lineColor} strokeWidth="1.5" opacity="0.8" />
        {currentDay >= learnDay && (
          <circle cx={curX} cy={curY} r="2.5" fill={lineColor} />
        )}
      </svg>
      <div className="text-xs text-navy-600 mt-0.5 leading-tight">
        retention <span style={{ color: lineColor }}>{Math.round(curRetention * 100)}%</span>
        <span className="ml-1">· rev: {reviewDays.slice(0, 3).map(d => `D${d}`).join(' ')}</span>
      </div>
    </div>
  )
}

function StatsPanel({ sessions, daysRemaining, dailyHours }) {
  const completedDays = new Set(
    sessions.filter(s => s.status === 'completed').map(s => s.scheduled_day)
  )
  const maxCompletedDay = completedDays.size > 0 ? Math.max(...completedDays) : 0
  let streak = 0
  for (let d = maxCompletedDay; d >= 1; d--) {
    if (completedDays.has(d)) streak++
    else break
  }

  const timeInvestedMin = sessions
    .filter(s => s.status === 'completed')
    .reduce((sum, s) => sum + s.duration_minutes, 0)
  const timeInvestedHrs = (timeInvestedMin / 60).toFixed(1)

  const totalNonMock = sessions.filter(s => s.type !== 'mock').length
  const completedCount = sessions.filter(s => s.status === 'completed' && s.type !== 'mock').length
  const completionRate = totalNonMock > 0 ? completedCount / totalNonMock : 0

  const topicNames = [...new Set(sessions.filter(s => s.type === 'learn').map(s => s.topic))]
  const topicStats = topicNames.map(topic => {
    const topicSessions = sessions.filter(s => s.topic === topic && s.type !== 'mock')
    const done = topicSessions.filter(s => s.status === 'completed').length
    const pct = topicSessions.length > 0 ? Math.round(done / topicSessions.length * 100) : 0
    return { topic, pct, done, total: topicSessions.length }
  }).sort((a, b) => b.pct - a.pct)

  const allScheduledDays = [...new Set(sessions.map(s => s.scheduled_day))].sort((a, b) => a - b)
  const heatmapDays = allScheduledDays.slice(0, 7)
  const heatmap = heatmapDays.map(day => {
    const daySessions = sessions.filter(s => s.scheduled_day === day && s.type !== 'mock')
    const done = daySessions.filter(s => s.status === 'completed').length
    return { day, done, total: daySessions.length }
  })

  const projectedReadiness = Math.min(100, Math.round(completionRate * 100))

  return (
    <div className="space-y-4 max-h-[calc(100vh-320px)] overflow-y-auto pr-1">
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

      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-2">First 7 Study Days</div>
        <div className="flex gap-1">
          {heatmap.map(({ day, done, total }) => {
            const intensity = total > 0 ? done / total : 0
            const bg = intensity === 0 ? 'bg-navy-900' :
              intensity < 0.5 ? 'bg-agent-blue/20' :
                intensity < 1 ? 'bg-agent-blue/50' : 'bg-agent-blue'
            return (
              <div key={day} className="flex-1 flex flex-col items-center gap-1">
                <div className={`w-full h-8 rounded ${bg} flex items-center justify-center`}
                  title={`Day ${day}: ${done}/${total} done`}>
                  <span className="text-xs text-navy-300">{done > 0 ? done : ''}</span>
                </div>
                <span className="text-xs text-navy-600">D{day}</span>
              </div>
            )
          })}
        </div>
      </div>

      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-2">Topic Progress</div>
        <div className="space-y-2">
          {topicStats.map(({ topic, pct, done, total }) => (
            <div key={topic}>
              <div className="flex justify-between text-xs mb-0.5">
                <span className="text-navy-300 truncate">{topic}</span>
                <span className="text-navy-500 ml-2 flex-shrink-0">{done}/{total}</span>
              </div>
              <div className="w-full bg-navy-900 rounded-full h-1.5">
                <div
                  className={`h-1.5 rounded-full transition-all duration-500 ${pct >= 80 ? 'bg-agent-green' : pct >= 40 ? 'bg-agent-blue' : 'bg-navy-700'
                    }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="agent-card p-3">
        <div className="text-xs text-navy-400 uppercase tracking-wider mb-1">Projected Readiness at Exam</div>
        <div className="text-2xl font-bold text-agent-green">{projectedReadiness}%</div>
        <div className="text-xs text-navy-500 mt-0.5">
          Based on {Math.round(completionRate * 100)}% session completion rate
        </div>
      </div>
    </div>
  )
}

function SimulatePanel({ sessions, daysRemaining, dailyHours, rankedTopics }) {
  const [missedDays, setMissedDays] = React.useState(0)
  const [simHours, setSimHours] = React.useState(dailyHours)
  const [boostTopic, setBoostTopic] = React.useState('')

  const topics = [...new Set(sessions.filter(s => s.type === 'learn').map(s => s.topic))]

  const totalSessions = sessions.filter(s => s.type !== 'mock').length
  const learnCount = sessions.filter(s => s.type === 'learn').length
  const reviewCount = sessions.filter(s => s.type.startsWith('review')).length

  const completedLearn = sessions.filter(s => s.type === 'learn' && s.status === 'completed').length
  const completedReview = sessions.filter(s => s.type.startsWith('review') && s.status === 'completed').length
  const currentReadiness = learnCount > 0
    ? Math.min(100, Math.round((completedLearn / learnCount) * 70 + (reviewCount > 0 ? (completedReview / reviewCount) * 30 : 0)))
    : 0

  const simAvailDays = Math.max(1, daysRemaining - missedDays)
  const ratio = (simAvailDays / Math.max(1, daysRemaining)) * (simHours / Math.max(0.5, dailyHours))
  const simSessions = Math.round(totalSessions * Math.min(1, ratio))
  const droppedTopics = Math.max(0, Math.round((1 - Math.min(1, ratio)) * learnCount))
  const simReadiness = Math.min(100, Math.max(0, Math.round(currentReadiness * Math.min(1, ratio) + (boostTopic ? 5 : 0))))

  const statusColor = simReadiness >= 70 ? 'text-agent-green' : simReadiness >= 40 ? 'text-agent-orange' : 'text-agent-red'
  const statusLabel = simReadiness >= 70 ? '✓ On Track' : simReadiness >= 40 ? '⚠ At Risk' : '🔴 Critical'

  const chatHint = [
    missedDays > 0 ? `I'll miss ${missedDays} day${missedDays > 1 ? 's' : ''}` : null,
    simHours !== dailyHours ? `study ${simHours} hours daily` : null,
    boostTopic ? `boost ${boostTopic}` : null,
  ].filter(Boolean).join(', ')

  return (
    <div className="space-y-4">
      <div className="text-xs text-navy-400 uppercase tracking-wider">⚡ What-If Simulation</div>

      <div className="grid grid-cols-2 gap-4">
        {/* Controls */}
        <div className="agent-card p-4 space-y-4">
          <div className="text-xs text-navy-400 uppercase tracking-wider mb-1">Adjust Variables</div>

          <div>
            <div className="flex justify-between text-xs mb-2">
              <span className="text-navy-300">Miss N days</span>
              <span className="text-agent-orange font-bold">{missedDays} day{missedDays !== 1 ? 's' : ''}</span>
            </div>
            <input type="range" min="0" max={Math.min(10, Math.max(1, daysRemaining - 1))}
              value={missedDays} onChange={e => setMissedDays(Number(e.target.value))}
              className="w-full accent-orange-400" />
          </div>

          <div>
            <div className="flex justify-between text-xs mb-2">
              <span className="text-navy-300">Daily hours</span>
              <span className="text-agent-blue font-bold">{simHours}h</span>
            </div>
            <input type="range" min="0.5" max="10" step="0.5"
              value={simHours} onChange={e => setSimHours(Number(e.target.value))}
              className="w-full accent-blue-400" />
          </div>

          <div>
            <div className="text-xs text-navy-300 mb-2">Boost weak topic</div>
            <select value={boostTopic} onChange={e => setBoostTopic(e.target.value)}
              className="w-full bg-navy-800 border border-navy-600 text-navy-300 text-xs
                         rounded px-2 py-1.5 focus:outline-none focus:border-agent-blue/50">
              <option value="">None</option>
              {topics.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
        </div>

        {/* Impact */}
        <div className="space-y-3">
          <div className="agent-card p-4 space-y-3">
            <div className="text-xs text-navy-400 uppercase tracking-wider">Impact Preview</div>

            <div>
              <div className="text-xs text-navy-500 mb-2">Readiness Score</div>
              <div className="flex items-center gap-4 mb-2">
                <div className="text-center">
                  <div className="text-xl font-bold text-white">{currentReadiness}</div>
                  <div className="text-xs text-navy-600">Current</div>
                </div>
                <div className="text-navy-600 text-lg">→</div>
                <div className="text-center">
                  <div className={`text-xl font-bold ${statusColor}`}>{simReadiness}</div>
                  <div className="text-xs text-navy-600">Simulated</div>
                </div>
              </div>
              <div className="space-y-1">
                <div className="w-full bg-navy-900 rounded-full h-1.5">
                  <div className="h-1.5 rounded-full bg-agent-green transition-all" style={{ width: `${currentReadiness}%` }} />
                </div>
                <div className="w-full bg-navy-900 rounded-full h-1.5">
                  <div className={`h-1.5 rounded-full transition-all ${simReadiness >= 70 ? 'bg-agent-green' : simReadiness >= 40 ? 'bg-agent-orange' : 'bg-agent-red'}`}
                    style={{ width: `${simReadiness}%` }} />
                </div>
              </div>
            </div>

            <div className="flex justify-between text-xs pt-1 border-t border-navy-800">
              <span className="text-navy-400">Sessions</span>
              <span>{totalSessions} → <span className={simSessions < totalSessions ? 'text-agent-red' : 'text-agent-green'}>{simSessions}</span></span>
            </div>

            {droppedTopics > 0 && (
              <div className="text-xs text-agent-red">⚠ ~{droppedTopics} topic{droppedTopics > 1 ? 's' : ''} may be dropped</div>
            )}

            <div className={`text-sm font-bold ${statusColor}`}>{statusLabel}</div>
          </div>

          {chatHint && (
            <div className="agent-card p-3 text-xs text-navy-500 leading-relaxed">
              To apply this simulation, type in the chat bar:
              <div className="text-navy-300 mt-1 font-mono">"{chatHint}"</div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function PracticeModal({ userId, topicName, onClose }) {
  const [questions, setQuestions] = React.useState([])
  const [loading, setLoading] = React.useState(true)
  const [current, setCurrent] = React.useState(0)
  const [selected, setSelected] = React.useState(null)
  const [answered, setAnswered] = React.useState(false)
  const [score, setScore] = React.useState(0)
  const [done, setDone] = React.useState(false)

  React.useEffect(() => {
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

  const q = questions[current]

  const handleSelect = (opt) => {
    if (answered) return
    setSelected(opt)
    setAnswered(true)
    if (q && opt.startsWith(q.answer)) setScore(s => s + 1)
  }

  const handleNext = async () => {
    if (current + 1 >= questions.length) {
      setDone(true)
      try {
        await fetch('/api/practice/submit', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_id: userId, topic_name: topicName, score, total: questions.length }),
        })
      } catch { /* ignore */ }
      return
    }
    setCurrent(c => c + 1)
    setSelected(null)
    setAnswered(false)
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur flex items-center justify-center p-4">
      <div className="bg-navy-900 border border-navy-700 rounded-xl w-full max-w-2xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <span className="text-xs text-navy-400 uppercase tracking-wider">Practice Quiz</span>
            <h2 className="text-white font-bold text-lg">{topicName}</h2>
          </div>
          <button onClick={onClose} className="text-navy-500 hover:text-white text-xl leading-none">✕</button>
        </div>

        {loading && (
          <div className="text-center py-12 text-navy-400 text-sm">
            <div className="animate-spin text-2xl mb-2">⟳</div>
            Generating GATE-level questions with Gemini...
          </div>
        )}

        {!loading && done && (
          <div className="text-center py-8 space-y-3">
            <div className="text-5xl font-bold text-agent-green">{score}/{questions.length}</div>
            <div className="text-white text-lg font-semibold">
              {score === questions.length ? '🎯 Perfect!' : score >= Math.ceil(questions.length / 2) ? '✓ Good work!' : '📚 Keep studying!'}
            </div>
            <div className="text-navy-400 text-sm">
              Mastery updated to {Math.round((score / Math.max(1, questions.length)) * 100)}%
            </div>
            <button onClick={onClose}
              className="mt-4 bg-agent-blue/20 border border-agent-blue/50 text-agent-blue
                         rounded-lg px-6 py-2 text-sm font-bold hover:bg-agent-blue/30 transition-colors">
              Close
            </button>
          </div>
        )}

        {!loading && !done && q && (
          <>
            <div className="flex items-center gap-2">
              <span className="text-xs text-navy-400">Q{current + 1} of {questions.length}</span>
              <div className="flex-1 bg-navy-800 rounded-full h-1">
                <div className="h-1 rounded-full bg-agent-blue transition-all"
                  style={{ width: `${((current + 1) / questions.length) * 100}%` }} />
              </div>
              <span className="text-xs text-agent-green">{score} correct</span>
            </div>

            <div className="bg-navy-800 rounded-lg p-4 text-white text-sm leading-relaxed">
              {q.question}
            </div>

            <div className="space-y-2">
              {(q.options || []).map((opt) => {
                const isCorrect = opt.startsWith(q.answer)
                const isSelected = selected === opt
                let cls = 'border border-navy-700 text-navy-300 hover:border-navy-500 hover:text-white cursor-pointer'
                if (answered) {
                  if (isCorrect) cls = 'border border-agent-green text-agent-green bg-green-900/20 cursor-default'
                  else if (isSelected) cls = 'border border-agent-red text-agent-red bg-red-900/20 cursor-default'
                  else cls = 'border border-navy-800 text-navy-600 opacity-40 cursor-default'
                }
                return (
                  <button key={opt} onClick={() => handleSelect(opt)} disabled={answered}
                    className={`w-full text-left rounded-lg px-4 py-3 text-sm transition-all ${cls}`}>
                    {opt}
                  </button>
                )
              })}
            </div>

            {answered && (
              <div className="bg-navy-800/60 border border-navy-700 rounded-lg px-4 py-3 text-xs text-navy-300">
                <span className="font-bold text-white">Explanation: </span>{q.explanation}
              </div>
            )}

            {answered && (
              <button onClick={handleNext}
                className="w-full bg-agent-blue/20 border border-agent-blue/50 text-agent-blue
                           rounded-lg py-2.5 text-sm font-bold hover:bg-agent-blue/30 transition-colors">
                {current + 1 >= questions.length ? 'Finish →' : 'Next →'}
              </button>
            )}
          </>
        )}

        {!loading && !done && !q && (
          <div className="text-center py-8 text-navy-500 text-sm">
            No questions available. Try again later.
          </div>
        )}
      </div>
    </div>
  )
}

function ChatPanelInline({ userId, user, onStartQuiz, planData }) {
  const [messages, setMessages] = React.useState([])
  const [input, setInput] = React.useState('')
  const [sending, setSending] = React.useState(false)
  const [expanded, setExpanded] = React.useState(false)
  const [agentStates, setAgentStates] = React.useState({})
  const [showSlashMenu, setShowSlashMenu] = React.useState(false)
  const scrollRef = React.useRef(null)
  const inputRef = React.useRef(null)
  // Always use auth integer user_id for chat API calls (endpoint expects int, not UUID)
  // Plan data is sent separately via plan_context in the request body
  const authUserId = user?.user_id || 1
  const effectiveUserId = authUserId

  const AGENTS = [
    { id: 'intent', name: 'Intent', icon: '🎯' },
    { id: 'performance', name: 'Perf', icon: '📊' },
    { id: 'syllabus', name: 'Syllabus', icon: '📚' },
    { id: 'urgency', name: 'Urgency', icon: '⏰' },
    { id: 'planning', name: 'Plan', icon: '📋' },
    { id: 'recommendation', name: 'Advisor', icon: '🤖' },
  ]

  const SLASH_COMMANDS = [
    { cmd: '/startquiz', desc: 'Start a quiz on a topic' },
    { cmd: '/showweakareas', desc: 'Show your weak areas' },
    { cmd: '/daysleft', desc: 'Check days remaining' },
    { cmd: '/syllabus', desc: 'View syllabus coverage' },
    { cmd: '/revise', desc: 'Get revision recommendations' },
    { cmd: '/addpyqs', desc: 'Auto-generate PYQ questions' },
  ]

  // Load chat history on mount
  React.useEffect(() => {
    const loadHistory = async () => {
      try {
        // Try loading with auth user_id first (chat messages stored with auth id)
        const r = await axios.get(`/api/chat-history/${authUserId}`)
        if (r.data && r.data.length > 0) {
          setMessages(r.data.map(m => ({
            role: m.role,
            content: m.content,
          })))
        }
      } catch { /* no history */ }
    }
    loadHistory()
  }, [authUserId])

  // Auto-scroll
  React.useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages, agentStates])

  const handleSend = React.useCallback(async () => {
    if (!input.trim() || sending) return
    const msg = input.trim()
    setInput('')
    setSending(true)
    setExpanded(true)
    setAgentStates({})
    setShowSlashMenu(false)

    // Handle /addpyqs locally
    if (msg.toLowerCase().startsWith('/addpyqs')) {
      const parts = msg.split(/\s+/)
      const subject = parts[1] || 'all'
      const count = parseInt(parts[2]) || 10
      setMessages(prev => [...prev, { role: 'user', content: msg }])
      setMessages(prev => [...prev, { role: 'assistant', content: `⏳ Generating ${count} PYQ-style questions for "${subject}"... This may take 10-15 seconds.` }])

      try {
        const r = await axios.post('/api/admin/generate-pyqs', { subject, count })
        setMessages(prev => {
          const newMsgs = [...prev]
          newMsgs[newMsgs.length - 1] = { role: 'assistant', content: `✅ Generated ${r.data.added} new PYQ-style questions for ${r.data.subject}!\n\nTotal questions in bank: ${r.data.total}\n\nUse /startquiz ${r.data.subject} to test yourself!` }
          return newMsgs
        })
      } catch (err) {
        setMessages(prev => {
          const newMsgs = [...prev]
          newMsgs[newMsgs.length - 1] = { role: 'assistant', content: `❌ Failed to generate questions. Make sure you have the GEMINI_API_KEY set and try again.` }
          return newMsgs
        })
      }
      setSending(false)
      return
    }

    setMessages(prev => [...prev, { role: 'user', content: msg }])

    try {
      const response = await fetch(`/api/chat/${effectiveUserId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: msg,
          plan_context: planData ? {
            days_remaining: planData.days_remaining,
            daily_hours: planData.daily_hours,
            total_sessions: (planData.sessions || []).length,
            completed_sessions: (planData.sessions || []).filter(s => s.status === 'completed').length,
            missed_sessions: (planData.sessions || []).filter(s => s.status === 'missed').length,
            readiness_score: planData.readiness_score,
            ranked_topics: (planData.ranked_topics || []).map(t => ({ name: t.topic, priority: t.label, score: t.priority_score })),
          } : null
        }),
      })

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let finalResponse = ''

      while (true) {
        const { value, done } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          try {
            const event = JSON.parse(line.substring(6))
            if (event.type === 'agent_step') {
              setAgentStates(prev => ({
                ...prev,
                [event.agent]: event.status
              }))
            }
            if (event.type === 'chat_response') {
              finalResponse = event.content
            }
          } catch { /* skip */ }
        }
      }

      if (finalResponse) {
        setMessages(prev => [...prev, { role: 'assistant', content: finalResponse }])
      }
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.'
      }])
    } finally {
      setSending(false)
      setAgentStates({})
    }
  }, [input, sending, effectiveUserId])

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleInputChange = (e) => {
    const val = e.target.value
    setInput(val)
    setShowSlashMenu(val.startsWith('/') && val.length < 15)
  }

  const selectSlashCommand = (cmd) => {
    setInput(cmd + ' ')
    setShowSlashMenu(false)
    inputRef.current?.focus()
  }

  return (
    <div className={`fixed bottom-0 left-0 right-0 z-40 transition-all duration-300 ${expanded ? 'h-[50vh]' : 'h-[56px]'
      }`}>
      {expanded && (
        <div className="absolute inset-0 bg-navy-900/95 backdrop-blur-sm border-t border-navy-700" />
      )}

      <div className="relative h-full flex flex-col">
        {/* Expand/collapse handle */}
        <button
          onClick={() => setExpanded(!expanded)}
          className="w-full py-1 text-center text-navy-500 hover:text-agent-blue transition-colors text-xs bg-navy-900 border-t border-navy-700"
        >
          {expanded ? '▼ Collapse Chat' : '▲ Open Chat — Ask GATEMind anything'}
        </button>

        {/* Agent thinking strip */}
        {sending && expanded && (
          <div className="flex items-center gap-1 px-4 py-1.5 overflow-x-auto bg-navy-900/80 border-b border-navy-800">
            {AGENTS.map(agent => {
              const status = agentStates[agent.id]
              return (
                <div
                  key={agent.id}
                  className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10px] whitespace-nowrap transition-all duration-300 ${status === 'completed' ? 'bg-agent-green/15 text-agent-green border border-agent-green/30' :
                    status === 'thinking' ? 'bg-agent-blue/15 text-agent-blue border border-agent-blue/30 animate-pulse' :
                      'bg-navy-800 text-navy-500 border border-navy-700'
                    }`}
                >
                  <span>{agent.icon}</span>
                  <span>{agent.name}</span>
                  {status === 'thinking' && <span className="animate-spin">⟳</span>}
                  {status === 'completed' && <span>✓</span>}
                </div>
              )
            })}
          </div>
        )}

        {/* Messages */}
        {expanded && (
          <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
            {messages.length === 0 && (
              <div className="text-center text-navy-500 text-sm py-8">
                <p className="text-lg mb-2">💬</p>
                <p>Ask GATEMind anything about your preparation!</p>
                <p className="text-xs mt-2">Try: "I missed 5 days", "/showweakareas", "/startquiz OS", "/addpyqs OS 10"</p>
              </div>
            )}
            {messages.map((msg, i) => (
              <div
                key={i}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div className={`max-w-[85%] md:max-w-[70%] px-4 py-2.5 rounded-lg text-sm ${msg.role === 'user'
                  ? 'bg-agent-blue/20 text-white border border-agent-blue/30 rounded-br-none'
                  : 'bg-navy-800 text-navy-200 border border-navy-700 rounded-bl-none'
                  }`}>
                  <div className="whitespace-pre-wrap break-words">{msg.content}</div>
                </div>
              </div>
            ))}
            {sending && (
              <div className="flex justify-start">
                <div className="bg-navy-800 border border-navy-700 rounded-lg rounded-bl-none px-4 py-3">
                  <div className="flex gap-1">
                    <span className="w-2 h-2 bg-agent-blue rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></span>
                    <span className="w-2 h-2 bg-agent-blue rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></span>
                    <span className="w-2 h-2 bg-agent-blue rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Input area */}
        <div className="relative px-4 py-2 bg-navy-900 border-t border-navy-700">
          {showSlashMenu && (
            <div className="absolute bottom-full left-4 right-4 mb-1 bg-navy-800 border border-navy-600 rounded-lg overflow-hidden shadow-lg">
              {SLASH_COMMANDS.filter(c => c.cmd.startsWith(input)).map(cmd => (
                <button
                  key={cmd.cmd}
                  onClick={() => selectSlashCommand(cmd.cmd)}
                  className="w-full text-left px-3 py-2 text-sm hover:bg-navy-700 transition-colors flex justify-between"
                >
                  <span className="text-agent-blue font-bold">{cmd.cmd}</span>
                  <span className="text-navy-400 text-xs">{cmd.desc}</span>
                </button>
              ))}
            </div>
          )}

          <div className="max-w-5xl mx-auto flex gap-2">
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              onFocus={() => setExpanded(true)}
              placeholder='Ask GATEMind... (e.g. "weak areas?", "/startquiz OS", "/addpyqs CN 10")'
              className="flex-1 bg-navy-800 border border-navy-600 text-white rounded-lg px-4 py-2 text-sm
                         focus:outline-none focus:border-agent-blue/50 placeholder:text-navy-500"
              disabled={sending}
            />
            <button
              onClick={handleSend}
              disabled={sending || !input.trim()}
              className="bg-agent-blue/20 border border-agent-blue/50 text-agent-blue rounded-lg px-4 py-2
                         text-sm font-bold hover:bg-agent-blue/30 transition-colors disabled:opacity-40
                         disabled:cursor-not-allowed whitespace-nowrap"
            >
              {sending ? '⟳' : '↑ Send'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function Dashboard({ userId, initialPlan, onTriggerReplan, onReplanReady, onChatReplanStart, onChatReplanEnd, onStartQuiz, user }) {
  const [plan, setPlan] = useState(initialPlan)
  const [activeDay, setActiveDay] = useState(1)
  const [updating, setUpdating] = useState(null)
  const [tab, setTab] = useState('today') // today | all | calendar
  const [practiceTopicName, setPracticeTopicName] = React.useState(null)

  const readiness = plan?.readiness_score ?? 0
  const sessions = plan?.sessions ?? []
  const currentDay = useMemo(() => {
    const pendingDays = sessions
      .filter(s => s.status === 'pending' && s.type !== 'mock')
      .map(s => s.scheduled_day)
    return pendingDays.length > 0 ? Math.min(...pendingDays) : 1
  }, [sessions])
  const rankedTopics = plan?.ranked_topics ?? []
  const daysRemaining = plan?.days_remaining ?? 45

  // Refresh plan from API
  const refreshPlan = useCallback(async () => {
    try {
      const res = await axios.get(`/api/plan/${userId}`)
      setPlan(res.data)
    } catch { /* silent */ }
  }, [userId])

  // Only fetch from DB on mount if we don't have plan data from SSE.
  // This prevents a race condition where refreshPlan() overwrites the valid
  // initialPlan (from SSE plan_ready) with empty DB data before _persist_plan completes.
  useEffect(() => {
    if (!initialPlan?.sessions?.length) {
      refreshPlan()
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Sync internal plan when App.jsx updates planData (e.g. after CheckIn save)
  useEffect(() => {
    if (initialPlan) setPlan(initialPlan)
  }, [initialPlan])

  // Group sessions by day
  const sessionsByDay = {}
  sessions.forEach(s => {
    if (!sessionsByDay[s.scheduled_day]) sessionsByDay[s.scheduled_day] = []
    sessionsByDay[s.scheduled_day].push(s)
  })

  const todaySessions = sessionsByDay[activeDay] || []

  const handleStatusChange = async (sessionId, currentStatus) => {
    const nextStatus =
      currentStatus === 'pending' ? 'completed' :
        currentStatus === 'completed' ? 'missed' :
          'pending'

    setUpdating(sessionId)
    try {
      const res = await axios.post(`/api/session/${sessionId}/status`, { status: nextStatus })
      setPlan(prev => ({
        ...prev,
        readiness_score: res.data.readiness_score,
        sessions: prev.sessions.map(s =>
          s.session_id === sessionId ? { ...s, status: nextStatus } : s
        ),
      }))
    } catch {
      alert('Failed to update session status')
    } finally {
      setUpdating(null)
    }
  }

  const handleReplan = useCallback(() => {
    onTriggerReplan()
  }, [onTriggerReplan])

  // Stats
  const totalLearn = sessions.filter(s => s.type === 'learn').length
  const completedLearn = sessions.filter(s => s.type === 'learn' && s.status === 'completed').length
  const missedCount = sessions.filter(s => s.status === 'missed').length
  const avgDailyLoad = plan?.daily_hours ?? 4
  const urgentMode = daysRemaining <= 7

  return (
    <div className="p-4 space-y-4">
      {urgentMode && (
        <div className="border border-agent-red/60 bg-red-900/20 rounded-lg p-3 flex items-center gap-3 urgency-glow">
          <span className="text-agent-red text-xl">⚠</span>
          <div>
            <div className="text-agent-red font-bold text-sm">
              EXAM IN {daysRemaining} DAYS — CRITICAL MODE ACTIVE
            </div>
            <div className="text-navy-400 text-xs">Focus only on CRITICAL and HIGH priority topics</div>
          </div>
        </div>
      )}
      {/* Top Stats Bar */}
      <div className="grid grid-cols-5 gap-3">
        {[
          { label: 'Days Remaining', value: daysRemaining, color: urgentMode ? 'text-agent-red' : 'text-white' },
          { label: 'Topics', value: `${completedLearn}/${totalLearn}`, color: 'text-agent-blue' },
          { label: 'Total Sessions', value: sessions.length, color: 'text-white' },
          { label: 'Missed', value: missedCount, color: missedCount > 0 ? 'text-agent-red' : 'text-agent-green' },
          { label: 'Daily Hours', value: `${avgDailyLoad}h`, color: 'text-agent-orange' },
        ].map((stat, i) => (
          <div
            key={i}
            className={`agent-card p-3 text-center ${i === 0 && urgentMode ? 'border-agent-red/60' : ''}`}
            style={{ animation: `slideUp 0.4s ease-out ${i * 60}ms both` }}
          >
            <div className={`text-2xl font-bold ${stat.color}`}>{stat.value}</div>
            <div className="text-navy-400 text-xs mt-1">{stat.label}</div>
          </div>
        ))}
      </div>

      {/* Readiness Score */}
      <div className="agent-card p-4">
        <ReadinessBar score={readiness} />
      </div>

      {/* Main 2-column layout */}
      <div className="grid grid-cols-12 gap-4">
        {/* Left: Priority Panel */}
        <div className="col-span-4 space-y-3">
          <div className="flex items-center gap-2 mb-2">
            <span className="text-xs text-navy-400 uppercase tracking-wider">Priority Ranking</span>
            <span className="text-xs text-navy-600 ml-auto">by Priority Score</span>
          </div>
          <div className="space-y-2 max-h-[calc(100vh-320px)] overflow-y-auto pr-1">
            {rankedTopics.map((topic, i) => (
              <TopicCard key={topic.topic} topic={topic} index={i + 1} sessions={sessions} currentDay={currentDay} urgentMode={urgentMode} />
            ))}
          </div>

          {/* Replan button */}
          {missedCount > 0 && (
            <button
              onClick={handleReplan}
              disabled={false}
              className="w-full mt-4 border border-agent-orange text-agent-orange rounded-lg py-3
                         hover:bg-agent-orange/10 transition-colors text-sm font-bold
                         disabled:opacity-50"
            >
              ↺ Replan Schedule ({missedCount} missed)
            </button>
          )}
        </div>

        {/* Right: Sessions View */}
        <div className="col-span-8">
          {/* Tab switcher */}
          <div className="flex gap-2 mb-4">
            {[
              { key: 'today', label: `Day ${activeDay}` },
              { key: 'all', label: 'All Sessions' },
              { key: 'calendar', label: 'Calendar' },
              { key: 'stats', label: 'Stats' },
              { key: 'simulate', label: '⚡ Simulate' },
            ].map(t => (
              <button
                key={t.key}
                onClick={() => setTab(t.key)}
                className={`text-xs px-4 py-2 rounded transition-colors
                  ${tab === t.key
                    ? 'bg-agent-blue/20 border border-agent-blue/50 text-agent-blue'
                    : 'border border-navy-700 text-navy-400 hover:text-white'
                  }`}
              >
                {t.label}
              </button>
            ))}

            {/* Day navigator */}
            {tab === 'today' && (
              <div className="ml-auto flex items-center gap-2">
                <button
                  onClick={() => setActiveDay(d => Math.max(1, d - 1))}
                  className="text-navy-400 hover:text-white px-2"
                >
                  ‹
                </button>
                <span className="text-xs text-navy-300">Day {activeDay} of {daysRemaining}</span>
                <button
                  onClick={() => setActiveDay(d => Math.min(daysRemaining, d + 1))}
                  className="text-navy-400 hover:text-white px-2"
                >
                  ›
                </button>
              </div>
            )}
          </div>

          {/* Today view */}
          {tab === 'today' && (
            <div className="space-y-2 tab-content">
              {todaySessions.length === 0 ? (
                <div className="text-center text-navy-500 py-12 text-sm">
                  No sessions scheduled for Day {activeDay}
                </div>
              ) : (
                todaySessions.map(session => (
                  <SessionCard
                    key={session.session_id}
                    session={session}
                    onStatusChange={handleStatusChange}
                    onPractice={(topic) => setPracticeTopicName(topic)}
                  />
                ))
              )}
            </div>
          )}

          {/* All sessions view */}
          {tab === 'all' && (
            <div className="space-y-2 max-h-[calc(100vh-320px)] overflow-y-auto tab-content">
              {sessions.map(session => (
                <SessionCard
                  key={session.session_id}
                  session={session}
                  onStatusChange={handleStatusChange}
                  onPractice={(topic) => setPracticeTopicName(topic)}
                />
              ))}
            </div>
          )}

          {/* Calendar view */}
          {tab === 'calendar' && (
            <div className="tab-content">
              <CalendarView
                sessionsByDay={sessionsByDay}
                daysRemaining={daysRemaining}
                onDayClick={(day) => { setActiveDay(day); setTab('today') }}
              />
            </div>
          )}

          {tab === 'stats' && (
            <div className="tab-content">
              <StatsPanel
                sessions={sessions}
                daysRemaining={daysRemaining}
                dailyHours={avgDailyLoad}
              />
            </div>
          )}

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
        </div>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-6 text-xs text-navy-500 pt-2">
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded border border-agent-blue/50 bg-blue-900/60 inline-block" />
          Learn Session
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded border border-agent-green/50 bg-green-900/60 inline-block" />
          Review Session
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded border border-purple-500/50 bg-purple-900/60 inline-block" />
          Practice
        </span>
        <span className="flex items-center gap-1">
          <span className="w-3 h-3 rounded border border-gray-600/50 bg-gray-900/60 inline-block" />
          Buffer/Mock
        </span>
        <span className="ml-auto flex items-center gap-3">
          <span className="text-agent-green">✓ = Complete</span>
          <span className="text-agent-red">✕ = Missed</span>
          <span className="text-navy-500">○ = Pending</span>
          <span className="text-navy-600">(click icons to toggle)</span>
        </span>
      </div>
      {practiceTopicName && (
        <PracticeModal
          userId={userId}
          topicName={practiceTopicName}
          onClose={() => setPracticeTopicName(null)}
        />
      )}
      {/* Spacer so content isn't hidden behind ChatPanel */}
      <div className="h-16" />
      <ChatPanelInline
        userId={userId}
        user={user}
        onStartQuiz={(topic) => setPracticeTopicName(topic)}
        planData={plan}
      />
    </div>
  )
}

function CalendarView({ sessionsByDay, daysRemaining, onDayClick }) {
  const allDays = Array.from({ length: Math.min(daysRemaining, 60) }, (_, i) => i + 1)
  const weeks = []
  for (let i = 0; i < allDays.length; i += 7) {
    weeks.push(allDays.slice(i, i + 7))
  }

  return (
    <div className="max-h-[calc(100vh-320px)] overflow-y-auto">
      {weeks.map((week, wi) => (
        <div key={wi} className="grid grid-cols-7 gap-1 mb-1">
          {week.map(day => {
            const daySessions = sessionsByDay[day] || []
            const hasLearn = daySessions.some(s => s.type === 'learn')
            const hasReview = daySessions.some(s => s.type.startsWith('review'))
            const hasPractice = daySessions.some(s => s.type === 'practice')
            const isBuffer = daySessions.every(s => s.type === 'mock' && s.topic === 'Revision & Rest')
            const hasMissed = daySessions.some(s => s.status === 'missed')
            const allDone = daySessions.length > 0 && daySessions.every(s => s.status === 'completed')

            let dayClass = 'border-navy-700 bg-navy-900/30'
            if (hasPractice && !hasLearn && !hasReview) dayClass = 'border-purple-500/30 bg-purple-900/10'
            if (hasLearn) dayClass = 'border-agent-blue/40 bg-blue-900/20'
            if (hasReview && !hasLearn) dayClass = 'border-agent-green/30 bg-green-900/10'
            if (isBuffer) dayClass = 'border-gray-700/40 bg-gray-900/20'
            if (hasMissed) dayClass = 'border-agent-red/40 bg-red-900/10'
            if (allDone) dayClass = 'border-agent-green/40 bg-green-900/20'

            return (
              <button
                key={day}
                onClick={() => onDayClick(day)}
                className={`calendar-day text-left hover:border-agent-blue/60 transition-colors ${dayClass}`}
              >
                <div className="text-navy-500 text-xs mb-1">D{day}</div>
                {daySessions.slice(0, 3).map((s, i) => (
                  <div
                    key={i}
                    className={`text-xs truncate leading-tight ${s.type === 'learn' ? 'text-agent-blue' :
                      s.type.startsWith('review') ? 'text-agent-green' :
                        s.type === 'practice' ? 'text-purple-400' :
                          'text-navy-500'
                      }`}
                  >
                    {s.topic.slice(0, 4)}
                  </div>
                ))}
                {daySessions.length > 3 && (
                  <div className="text-navy-600 text-xs">+{daySessions.length - 3}</div>
                )}
              </button>
            )
          })}
        </div>
      ))}
    </div>
  )
}
