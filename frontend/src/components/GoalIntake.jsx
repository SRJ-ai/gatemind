import React, { useState, useRef, useEffect } from 'react'
import axios from 'axios'

const PLACEHOLDER = 'e.g. GATE CSE in 45 days. 4 hours daily. Weak in TOC and OS. Strong in DSA.'

const EXAMPLE_GOALS = [
  'GATE CSE in 45 days. 4 hours daily. Weak in TOC and OS. Strong in DSA.',
  'GATE CSE exam in 30 days, 5 hours per day, weak in CN and DBMS.',
  'Preparing for GATE CSE, 60 days left, 3 hours/day, weak in TOC, COA, and Discrete Math.',
]

export default function GoalIntake({ onConfirmed }) {
  const [goalText, setGoalText] = useState('')
  const [loading, setLoading] = useState(false)
  const [parsed, setParsed] = useState(null)
  const [error, setError] = useState(null)
  const [warnings, setWarnings] = useState([])
  const [userId, setUserId] = useState(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    textareaRef.current?.focus()
  }, [])

  const handleParse = async () => {
    if (!goalText.trim()) return
    setLoading(true)
    setError(null)
    setParsed(null)
    setWarnings([])

    try {
      const res = await axios.post('/api/parse-goal', { goal_text: goalText })
      setParsed(res.data)
      setUserId(res.data.user_id)
      setWarnings(res.data.warnings || [])
    } catch (err) {
      setError('Failed to connect to backend. Make sure the server is running on port 8000.')
    } finally {
      setLoading(false)
    }
  }

  const handleConfirm = () => {
    if (parsed && userId) {
      onConfirmed(userId, parsed)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      handleParse()
    }
  }

  const useExample = (example) => {
    setGoalText(example)
    setParsed(null)
    setError(null)
    textareaRef.current?.focus()
  }

  return (
    <div className="min-h-[calc(100vh-49px)] flex flex-col items-center justify-center px-4 py-12">
      {/* Title block */}
      <div className="text-center mb-12 animate-fade-in">
        <h1 className="text-5xl font-bold text-white tracking-tight mb-2">
          <span className="text-agent-blue">GATE</span>Mind
        </h1>
        <p className="text-navy-300 text-sm tracking-widest uppercase mb-1">
          Autonomous Exam Strategy Agent
        </p>
        <p className="text-navy-400 text-xs">
          Powered by Ebbinghaus Science · Priority-Weighted Planning · Adaptive Replanning
        </p>
      </div>

      {/* Main input card */}
      <div className="w-full max-w-2xl animate-slide-up">
        <div className="agent-card p-6 relative">
          {loading && (
            <div className="absolute inset-0 bg-navy-800/60 rounded-lg flex items-center justify-center z-10">
              <div className="flex items-center gap-2 text-agent-blue text-xs font-bold">
                <LoadingDots /> Parsing with Gemini...
              </div>
            </div>
          )}
          {/* Input label */}
          <div className="flex items-center gap-2 mb-3">
            <div className="w-1.5 h-1.5 rounded-full bg-agent-blue" />
            <label className="text-navy-300 text-xs tracking-wider uppercase">
              Describe your exam goal
            </label>
            <span className="ml-auto text-navy-600 text-xs">Ctrl+Enter to parse</span>
          </div>

          {/* Textarea */}
          <textarea
            ref={textareaRef}
            value={goalText}
            onChange={(e) => { setGoalText(e.target.value); setParsed(null); setError(null) }}
            onKeyDown={handleKeyDown}
            placeholder={PLACEHOLDER}
            className="w-full bg-navy-900/50 border border-navy-600 rounded-lg
                       text-white placeholder-navy-600 font-mono text-sm
                       p-4 resize-none outline-none focus:border-agent-blue
                       transition-colors duration-150"
            style={{ height: '120px' }}
          />

          {/* Examples */}
          <div className="mt-3 flex flex-wrap gap-2">
            <span className="text-navy-600 text-xs self-center">Examples:</span>
            {EXAMPLE_GOALS.map((eg, i) => (
              <button
                key={i}
                onClick={() => useExample(eg)}
                className="text-xs text-navy-400 hover:text-agent-blue border border-navy-700
                           hover:border-agent-blue/40 rounded px-2 py-1 transition-colors"
              >
                Example {i + 1}
              </button>
            ))}
          </div>

          {/* Error */}
          {error && (
            <div className="mt-4 border border-agent-red/40 bg-red-900/20 rounded p-3 text-agent-red text-xs">
              {error}
            </div>
          )}

          {/* Warnings */}
          {warnings.map((w, i) => (
            <div key={i} className="mt-3 border border-agent-orange/40 bg-orange-900/20 rounded p-3 text-agent-orange text-xs">
              ⚠ {w}
            </div>
          ))}

          {/* Parsed confirmation */}
          {parsed && (
            <div className="mt-4 border border-agent-blue/40 bg-blue-900/10 rounded-lg p-4 animate-fade-in">
              <div className="flex items-center gap-2 mb-3">
                <div className="w-1.5 h-1.5 rounded-full bg-agent-green" />
                <span className="text-agent-green text-xs font-bold tracking-wider">AGENT UNDERSTOOD</span>
              </div>

              <p className="text-white text-sm mb-4 leading-relaxed">
                {parsed.confirmation}
              </p>

              {/* Parsed breakdown */}
              <div className="grid grid-cols-2 gap-2 text-xs mb-4">
                <div className="bg-navy-900/60 rounded p-2">
                  <span className="text-navy-400">Exam</span>
                  <div className="text-agent-blue font-bold">{parsed.parsed?.exam_type || 'GATE CSE'}</div>
                </div>
                <div className="bg-navy-900/60 rounded p-2">
                  <span className="text-navy-400">Days Remaining</span>
                  <div className="text-white font-bold">{parsed.parsed?.days_remaining}</div>
                </div>
                <div className="bg-navy-900/60 rounded p-2">
                  <span className="text-navy-400">Daily Hours</span>
                  <div className="text-white font-bold">{parsed.parsed?.daily_hours}h</div>
                </div>
                <div className="bg-navy-900/60 rounded p-2">
                  <span className="text-navy-400">Weak Topics</span>
                  <div className="text-agent-red font-bold">
                    {parsed.parsed?.weak_topics?.length > 0
                      ? parsed.parsed.weak_topics.join(', ')
                      : 'None'}
                  </div>
                </div>
              </div>

              {/* Confirm button */}
              <button
                onClick={handleConfirm}
                className="w-full agent-btn-primary text-center py-4 text-sm tracking-wider"
              >
                ▶ Generate My Strategy
              </button>
            </div>
          )}

          {/* Parse button (shown when no parsed result yet) */}
          {!parsed && (
            <button
              onClick={handleParse}
              disabled={!goalText.trim() || loading}
              className="mt-4 w-full agent-btn-primary py-4 text-sm tracking-wider
                         disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <LoadingDots />
                  Agent parsing goal...
                </span>
              ) : (
                'Parse My Goal'
              )}
            </button>
          )}
        </div>

        {/* How it works */}
        <div className="mt-8 grid grid-cols-4 gap-3 text-center">
          {[
            { icon: '⚖', label: 'Priority Score', sub: 'Weightage × Formula' },
            { icon: '📅', label: 'Spaced Schedule', sub: 'Ebbinghaus +2,+5,+12' },
            { icon: '✓', label: 'Verification', sub: '6-point check' },
            { icon: '↺', label: 'Adaptive Replan', sub: 'Missed → Rebuild' },
          ].map((item, i) => (
            <div key={i} className="agent-card p-3">
              <div className="text-2xl mb-1">{item.icon}</div>
              <div className="text-xs text-agent-blue font-bold">{item.label}</div>
              <div className="text-xs text-navy-500 mt-0.5">{item.sub}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function LoadingDots() {
  return (
    <span className="flex gap-0.5">
      {[0, 1, 2].map(i => (
        <span
          key={i}
          className="w-1 h-1 bg-current rounded-full animate-bounce"
          style={{ animationDelay: `${i * 0.15}s` }}
        />
      ))}
    </span>
  )
}
