import React, { useState, useCallback } from 'react'
import { useAuth } from './context/AuthContext'
import LoginPage from './components/LoginPage'
import GoalIntake from './components/GoalIntake'
import ReasoningPanel from './components/ReasoningPanel'
import Dashboard from './components/Dashboard'
import CheckIn from './components/CheckIn'

// App screens
const SCREEN = {
  INTAKE: 'intake',
  REASONING: 'reasoning',
  DASHBOARD: 'dashboard',
  CHECKIN: 'checkin',
  QUIZ: 'quiz',
  ANALYTICS: 'analytics',
  ADMIN: 'admin',
}

export { SCREEN }

export default function App() {
  const { user, loading, logout } = useAuth()

  const [screen, setScreen] = useState(SCREEN.INTAKE)
  const [userId, setUserId] = useState(null)
  const [parsedGoal, setParsedGoal] = useState(null)
  const [planData, setPlanData] = useState(null)
  const [replanMode, setReplanMode] = useState(false)
  const [quizTopic, setQuizTopic] = useState(null)

  const handleGoalConfirmed = useCallback((userId, parsed) => {
    setUserId(userId)
    setParsedGoal(parsed)
    setReplanMode(false)
    setScreen(SCREEN.REASONING)
  }, [])

  const handlePlanReady = useCallback((data) => {
    setPlanData(data)
    setScreen(SCREEN.DASHBOARD)
  }, [])

  const handleReplan = useCallback((updatedPlan) => {
    setPlanData(prev => ({ ...prev, ...updatedPlan }))
  }, [])

  const handleTriggerReplan = useCallback(() => {
    setReplanMode(true)
    setScreen(SCREEN.REASONING)
  }, [])

  const handleOpenCheckIn = useCallback(() => {
    setScreen(SCREEN.CHECKIN)
  }, [])

  const handleCheckInDone = useCallback((updatedStatuses) => {
    if (updatedStatuses) {
      setPlanData(prev => {
        if (!prev) return prev
        return {
          ...prev,
          sessions: prev.sessions.map(s =>
            updatedStatuses[s.session_id] !== undefined
              ? { ...s, status: updatedStatuses[s.session_id] }
              : s
          ),
        }
      })
    }
    setScreen(SCREEN.DASHBOARD)
  }, [])

  const handleBack = useCallback(() => {
    setScreen(SCREEN.INTAKE)
    setUserId(null)
    setParsedGoal(null)
    setPlanData(null)
  }, [])

  const handleStartQuiz = useCallback((topic) => {
    setQuizTopic(topic)
    setScreen(SCREEN.QUIZ)
  }, [])

  // Auth loading state
  if (loading) {
    return (
      <div className="min-h-screen bg-[var(--navy-bg)] flex items-center justify-center">
        <div className="text-center">
          <div className="w-8 h-8 border-2 border-agent-blue border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <div className="text-agent-blue font-bold tracking-widest text-sm">GATEMIND</div>
          <div className="text-navy-400 text-xs mt-1">Loading...</div>
        </div>
      </div>
    )
  }

  // Not logged in → show login page
  if (!user) return <LoginPage />

  // Lazy-load optional screens
  const QuizPage = React.lazy(() => import('./components/QuizPage'))
  const AnalyticsPage = React.lazy(() => import('./components/AnalyticsPage'))
  const AdminPanel = React.lazy(() => import('./components/AdminPanel'))
  const ChatPanel = React.lazy(() => import('./components/ChatPanel'))

  return (
    <div className="min-h-screen bg-navy-800 font-mono">
      {/* Header — always visible */}
      <header className="border-b border-navy-700 px-4 md:px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className={`w-2 h-2 rounded-full animate-pulse ${planData?.days_remaining <= 7 ? 'bg-agent-red' : 'bg-agent-green'
            }`} />
          <span className="text-agent-blue font-bold tracking-widest text-sm">GATEMIND</span>
          <span className="text-navy-400 text-xs hidden md:inline">Autonomous Exam Strategy Agent v2.0</span>
        </div>
        <div className="flex items-center gap-2 md:gap-4 text-xs text-navy-400">
          {/* Navigation tabs */}
          {planData && (
            <>
              <button
                onClick={() => setScreen(SCREEN.DASHBOARD)}
                className={`px-2 py-1 rounded transition-colors ${screen === SCREEN.DASHBOARD ? 'text-agent-blue bg-agent-blue/10' : 'hover:text-white'}`}
              >
                Dashboard
              </button>
              <button
                onClick={() => setScreen(SCREEN.ANALYTICS)}
                className={`px-2 py-1 rounded transition-colors ${screen === SCREEN.ANALYTICS ? 'text-agent-blue bg-agent-blue/10' : 'hover:text-white'}`}
              >
                Analytics
              </button>
            </>
          )}
          {user.role === 'admin' && (
            <button
              onClick={() => setScreen(SCREEN.ADMIN)}
              className={`px-2 py-1 rounded transition-colors ${screen === SCREEN.ADMIN ? 'text-agent-orange bg-agent-orange/10' : 'hover:text-white'}`}
            >
              Admin
            </button>
          )}
          {screen === SCREEN.DASHBOARD && (
            <button
              onClick={handleOpenCheckIn}
              className="text-xs bg-agent-green/10 border border-agent-green/40 text-agent-green
                         px-3 py-1 rounded hover:bg-agent-green/20 transition-colors font-bold"
            >
              ✓ Check-in
            </button>
          )}

          {/* User info */}
          <div className="hidden md:flex items-center gap-2 border-l border-navy-600 pl-3 ml-1">
            <span className="text-navy-300">{user.name}</span>
            <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${user.role === 'admin'
                ? 'bg-agent-orange/20 text-agent-orange border border-agent-orange/30'
                : 'bg-agent-blue/20 text-agent-blue border border-agent-blue/30'
              }`}>
              {user.role}
            </span>
          </div>

          <button
            onClick={logout}
            className="text-navy-500 hover:text-agent-red transition-colors ml-1"
            title="Logout"
          >
            ⏻ Logout
          </button>

          {screen !== SCREEN.INTAKE && (
            <button
              onClick={handleBack}
              className="text-navy-500 hover:text-agent-blue transition-colors"
            >
              ← New Goal
            </button>
          )}
        </div>
      </header>

      {/* Screen Router */}
      {screen === SCREEN.INTAKE && (
        <GoalIntake onConfirmed={handleGoalConfirmed} />
      )}

      {screen === SCREEN.REASONING && (
        <ReasoningPanel
          userId={userId}
          isReplan={replanMode}
          planData={planData}
          onPlanReady={handlePlanReady}
          onReplanReady={handleReplan}
          onBack={() => setScreen(SCREEN.DASHBOARD)}
        />
      )}

      {screen === SCREEN.DASHBOARD && planData && (
        <Dashboard
          userId={userId}
          initialPlan={planData}
          onTriggerReplan={handleTriggerReplan}
          onReplanReady={handleReplan}
          onChatReplanStart={() => {
            setReplanMode(false)
            setScreen(SCREEN.REASONING)
          }}
          onChatReplanEnd={(data) => {
            if (data) setPlanData(prev => ({ ...prev, ...data }))
            setScreen(SCREEN.DASHBOARD)
          }}
          onStartQuiz={handleStartQuiz}
          user={user}
        />
      )}

      {screen === SCREEN.CHECKIN && planData && (
        <CheckIn
          userId={userId}
          plan={planData}
          onDone={handleCheckInDone}
          onTriggerReplan={() => { setReplanMode(true); setScreen(SCREEN.REASONING) }}
        />
      )}

      {screen === SCREEN.QUIZ && (
        <React.Suspense fallback={<div className="flex items-center justify-center h-64 text-agent-blue">Loading quiz...</div>}>
          <QuizPage
            topic={quizTopic}
            userId={userId}
            authUserId={user.user_id}
            onBack={() => setScreen(SCREEN.DASHBOARD)}
          />
        </React.Suspense>
      )}

      {screen === SCREEN.ANALYTICS && (
        <React.Suspense fallback={<div className="flex items-center justify-center h-64 text-agent-blue">Loading analytics...</div>}>
          <AnalyticsPage user={user} userId={userId} />
        </React.Suspense>
      )}

      {screen === SCREEN.ADMIN && user.role === 'admin' && (
        <React.Suspense fallback={<div className="flex items-center justify-center h-64 text-agent-blue">Loading admin panel...</div>}>
          <AdminPanel user={user} />
        </React.Suspense>
      )}
    </div>
  )
}
