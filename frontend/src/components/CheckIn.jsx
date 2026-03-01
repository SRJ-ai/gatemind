import React, { useState, useMemo, useEffect } from 'react'
import axios from 'axios'

function computeStreak(sessions) {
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
  const [saveError, setSaveError] = useState(false)

  // Reset statuses when the active day or plan changes (e.g. after replan)
  useEffect(() => {
    const init = {}
    sessions.filter(s => s.scheduled_day === activeDay && s.type !== 'mock')
      .forEach(s => { init[s.session_id] = s.status })
    setStatuses(init)
    setSaved(false)
  }, [activeDay, sessions]) // eslint-disable-line react-hooks/exhaustive-deps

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
    setSaveError(false)
    try {
      await Promise.all(
        Object.entries(statuses).map(([id, status]) =>
          axios.post(`/api/session/${id}/status`, { status })
        )
      )
      setSaved(true)
    } catch {
      setSaveError(true)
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
                  aria-label={`Toggle ${s.topic} status (current: ${status})`}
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
        {allMarked && !saved && todaySessions.length > 0 && (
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
                aria-label="Start replan session"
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
            onClick={() => onDone(saved ? statuses : null)}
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
        {saveError && (
          <div className="text-agent-red text-xs text-center">Failed to save — check connection</div>
        )}
      </div>
    </div>
  )
}
