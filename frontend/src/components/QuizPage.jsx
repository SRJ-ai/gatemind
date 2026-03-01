import React, { useState, useEffect, useCallback } from 'react'
import axios from 'axios'

export default function QuizPage({ topic, userId, authUserId, onBack }) {
    const [questions, setQuestions] = useState([])
    const [currentIdx, setCurrentIdx] = useState(0)
    const [selected, setSelected] = useState(null)
    const [answered, setAnswered] = useState(false)
    const [score, setScore] = useState(0)
    const [finished, setFinished] = useState(false)
    const [loading, setLoading] = useState(true)
    const [timer, setTimer] = useState(90)
    const [submittedResult, setSubmittedResult] = useState(null)
    const [startedAt] = useState(new Date().toISOString())

    useEffect(() => {
        const loadQuestions = async () => {
            try {
                const r = await axios.post(`/api/practice/${encodeURIComponent(topic)}`)
                const qs = (r.data.questions || []).map((q, i) => ({
                    id: q.id || i,
                    question: q.question || q.question_text,
                    options: q.options || [
                        `A. ${q.option_a}`, `B. ${q.option_b}`,
                        `C. ${q.option_c}`, `D. ${q.option_d}`
                    ],
                    answer: q.answer || q.correct_answer,
                    explanation: q.explanation || '',
                    concept_ref: q.concept_ref || ''
                }))
                setQuestions(qs)
            } catch (err) {
                console.error('Failed to load questions:', err)
            } finally {
                setLoading(false)
            }
        }
        loadQuestions()
    }, [topic])

    // Timer
    useEffect(() => {
        if (finished || answered || loading) return
        if (timer <= 0) {
            handleSelect(null) // auto-skip
            return
        }
        const interval = setInterval(() => setTimer(t => t - 1), 1000)
        return () => clearInterval(interval)
    }, [timer, finished, answered, loading])

    const handleSelect = (opt) => {
        if (answered) return
        setSelected(opt)
        setAnswered(true)
        const q = questions[currentIdx]
        const optLetter = opt ? opt.charAt(0) : null
        if (optLetter === q.answer) {
            setScore(s => s + 1)
        }
    }

    const handleNext = () => {
        if (currentIdx < questions.length - 1) {
            setCurrentIdx(i => i + 1)
            setSelected(null)
            setAnswered(false)
            setTimer(90)
        } else {
            handleFinish()
        }
    }

    const handleFinish = async () => {
        setFinished(true)
        const total = questions.length
        const finalScore = score + (selected && questions[currentIdx] && selected.charAt(0) === questions[currentIdx].answer ? 0 : 0)
        try {
            const r = await axios.post('/api/practice/submit', {
                user_id: userId || String(authUserId),
                topic_name: topic,
                score: score,
                total: total,
            })
            setSubmittedResult(r.data)
        } catch (err) {
            console.error('Submit failed:', err)
        }
    }

    if (loading) {
        return (
            <div className="fixed inset-0 z-50 bg-[var(--navy-bg)] flex items-center justify-center">
                <div className="text-center">
                    <div className="w-8 h-8 border-2 border-agent-blue border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
                    <div className="text-agent-blue">Loading {topic} quiz...</div>
                </div>
            </div>
        )
    }

    if (questions.length === 0) {
        return (
            <div className="fixed inset-0 z-50 bg-[var(--navy-bg)] flex items-center justify-center p-4">
                <div className="agent-card p-8 text-center max-w-md">
                    <div className="text-agent-red text-lg mb-4">No questions available for {topic}</div>
                    <button onClick={onBack} className="agent-btn-primary">Back to Dashboard</button>
                </div>
            </div>
        )
    }

    // Score screen
    if (finished) {
        const pct = Math.round((score / questions.length) * 100)
        const color = pct >= 80 ? 'agent-green' : pct >= 50 ? 'agent-orange' : 'agent-red'
        return (
            <div className="fixed inset-0 z-50 bg-[var(--navy-bg)] overflow-y-auto">
                <div className="max-w-lg mx-auto p-6 pt-16">
                    <div className="agent-card p-8 text-center">
                        <div className="text-6xl mb-4">{pct >= 80 ? '🏆' : pct >= 50 ? '📊' : '📖'}</div>
                        <h2 className="text-2xl font-bold text-white mb-2">Quiz Complete!</h2>
                        <p className="text-navy-400 mb-6">{topic}</p>

                        <div className={`text-5xl font-bold text-${color} mb-2`}>
                            {score}/{questions.length}
                        </div>
                        <div className={`text-${color} font-bold text-lg mb-6`}>{pct}% Accuracy</div>

                        {/* Progress bar */}
                        <div className="w-full h-3 bg-navy-900 rounded-full mb-6 overflow-hidden">
                            <div
                                className={`h-full bg-${color} rounded-full transition-all duration-1000`}
                                style={{ width: `${pct}%` }}
                            />
                        </div>

                        {submittedResult && (
                            <div className="text-sm text-navy-300 mb-6 space-y-1">
                                <p>Mastery Level: <span className="text-agent-blue font-bold">{Math.round(submittedResult.mastery_level * 100)}%</span></p>
                                <p>Readiness Score: <span className="text-agent-green font-bold">{submittedResult.readiness_score}</span></p>
                            </div>
                        )}

                        <button onClick={onBack} className="agent-btn-primary w-full py-3">
                            Back to Dashboard
                        </button>
                    </div>
                </div>
            </div>
        )
    }

    // Quiz question screen
    const q = questions[currentIdx]
    const optLetter = selected ? selected.charAt(0) : null
    const correctLetter = q.answer

    return (
        <div className="fixed inset-0 z-50 bg-[var(--navy-bg)] overflow-y-auto">
            {/* Timer + Progress */}
            <div className="sticky top-0 bg-navy-900/95 backdrop-blur border-b border-navy-700 px-4 py-3 z-10">
                <div className="max-w-2xl mx-auto">
                    <div className="flex justify-between items-center text-sm mb-2">
                        <span className="text-navy-400">
                            Q {currentIdx + 1} of {questions.length}
                        </span>
                        <span className="text-agent-blue font-bold">{topic}</span>
                        <span className={`font-mono font-bold ${timer <= 10 ? 'text-agent-red animate-pulse' : 'text-agent-orange'}`}>
                            {Math.floor(timer / 60)}:{String(timer % 60).padStart(2, '0')}
                        </span>
                    </div>
                    {/* Progress bar */}
                    <div className="w-full h-1 bg-navy-700 rounded-full overflow-hidden">
                        <div
                            className="h-full bg-agent-blue rounded-full transition-all duration-300"
                            style={{ width: `${((currentIdx + 1) / questions.length) * 100}%` }}
                        />
                    </div>
                    {/* Timer bar */}
                    <div className="w-full h-0.5 bg-navy-800 mt-1 rounded-full overflow-hidden">
                        <div
                            className={`h-full rounded-full transition-all duration-1000 ${timer <= 10 ? 'bg-agent-red' : 'bg-agent-orange'}`}
                            style={{ width: `${(timer / 90) * 100}%` }}
                        />
                    </div>
                </div>
            </div>

            <div className="max-w-2xl mx-auto p-4 md:p-6 pb-32">
                {/* Question */}
                <div className="mb-6">
                    <p className="text-lg md:text-xl text-white leading-relaxed font-medium">
                        {q.question}
                    </p>
                    {q.concept_ref && (
                        <span className="inline-block mt-2 text-xs text-navy-400 bg-navy-900 px-2 py-0.5 rounded">
                            📚 {q.concept_ref}
                        </span>
                    )}
                </div>

                {/* Options */}
                <div className="space-y-3">
                    {q.options.map((opt, i) => {
                        const letter = opt.charAt(0)
                        let btnClass = 'w-full py-4 px-4 text-left rounded-lg border transition-all duration-200 min-h-[48px]'

                        if (!answered) {
                            btnClass += ' border-navy-600 bg-navy-900 text-white hover:border-agent-blue/50 hover:bg-navy-800 active:bg-navy-700'
                        } else if (letter === correctLetter) {
                            btnClass += ' border-agent-green bg-agent-green/15 text-agent-green'
                        } else if (letter === optLetter && letter !== correctLetter) {
                            btnClass += ' border-agent-red bg-agent-red/15 text-agent-red'
                        } else {
                            btnClass += ' border-navy-700 bg-navy-900/50 text-navy-500'
                        }

                        return (
                            <button
                                key={i}
                                onClick={() => handleSelect(opt)}
                                disabled={answered}
                                className={btnClass}
                            >
                                <span className="font-bold mr-2">{letter}.</span>
                                {opt.substring(3)}
                            </button>
                        )
                    })}
                </div>

                {/* Explanation (after answer) */}
                {answered && (
                    <div className="mt-6 animate-fade-in">
                        <div className={`p-4 rounded-lg border ${optLetter === correctLetter
                                ? 'border-agent-green/30 bg-agent-green/10'
                                : 'border-agent-red/30 bg-agent-red/10'
                            }`}>
                            <div className="text-sm font-bold mb-1 text-white">
                                {optLetter === correctLetter ? '✓ Correct!' : `✗ Incorrect — Answer: ${correctLetter}`}
                            </div>
                            <p className="text-sm text-navy-300">{q.explanation}</p>
                        </div>

                        <button
                            onClick={handleNext}
                            className="agent-btn-primary w-full py-3 mt-4"
                        >
                            {currentIdx < questions.length - 1 ? 'Next Question →' : 'View Results'}
                        </button>
                    </div>
                )}
            </div>
        </div>
    )
}
