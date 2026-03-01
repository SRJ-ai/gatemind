import React, { useState, useEffect, useCallback } from 'react'
import axios from 'axios'

const SUBJECTS = ['OS', 'TOC', 'DSA', 'DM', 'Math', 'CN', 'COA', 'DBMS', 'CD', 'Aptitude']
const DIFFICULTIES = ['easy', 'medium', 'hard']

export default function AdminPanel({ user }) {
    const [questions, setQuestions] = useState([])
    const [loading, setLoading] = useState(true)
    const [filterSubject, setFilterSubject] = useState('')
    const [filterDifficulty, setFilterDifficulty] = useState('')
    const [showForm, setShowForm] = useState(false)
    const [editingId, setEditingId] = useState(null)
    const [analytics, setAnalytics] = useState(null)
    const [form, setForm] = useState({
        subject: 'OS', year: 2024, difficulty: 'medium',
        question_text: '', option_a: '', option_b: '', option_c: '', option_d: '',
        correct_answer: 'A', explanation: '', concept_ref: ''
    })

    const loadQuestions = useCallback(async () => {
        try {
            let url = '/api/admin/questions?'
            if (filterSubject) url += `subject=${filterSubject}&`
            if (filterDifficulty) url += `difficulty=${filterDifficulty}&`
            const r = await axios.get(url)
            setQuestions(r.data)
        } catch (err) {
            console.error('Load questions failed:', err)
        } finally {
            setLoading(false)
        }
    }, [filterSubject, filterDifficulty])

    useEffect(() => { loadQuestions() }, [loadQuestions])

    useEffect(() => {
        axios.get('/api/admin/analytics').then(r => setAnalytics(r.data)).catch(() => { })
    }, [])

    const handleSubmit = async (e) => {
        e.preventDefault()
        try {
            if (editingId) {
                await axios.put(`/api/admin/questions/${editingId}`, form)
            } else {
                await axios.post('/api/admin/questions', form)
            }
            setShowForm(false)
            setEditingId(null)
            setForm({
                subject: 'OS', year: 2024, difficulty: 'medium',
                question_text: '', option_a: '', option_b: '', option_c: '', option_d: '',
                correct_answer: 'A', explanation: '', concept_ref: ''
            })
            loadQuestions()
        } catch (err) {
            alert('Error saving question')
        }
    }

    const handleEdit = (q) => {
        setForm({
            subject: q.subject, year: q.year || 2024, difficulty: q.difficulty,
            question_text: q.question_text, option_a: q.option_a, option_b: q.option_b,
            option_c: q.option_c, option_d: q.option_d,
            correct_answer: q.correct_answer, explanation: q.explanation, concept_ref: q.concept_ref || ''
        })
        setEditingId(q.id)
        setShowForm(true)
    }

    const handleDelete = async (qid) => {
        if (!confirm('Delete this question?')) return
        try {
            await axios.delete(`/api/admin/questions/${qid}`)
            loadQuestions()
        } catch (err) {
            alert('Delete failed')
        }
    }

    return (
        <div className="max-w-6xl mx-auto p-4 md:p-6">
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 mb-6">
                <h2 className="text-xl font-bold text-white flex items-center gap-2">
                    ⚙️ Admin Panel
                </h2>
                <button
                    onClick={() => { setShowForm(true); setEditingId(null) }}
                    className="agent-btn-primary text-sm px-4 py-2"
                >
                    + Add Question
                </button>
            </div>

            {/* Stats */}
            {analytics && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
                    <div className="agent-card p-3 text-center">
                        <div className="text-xl font-bold text-agent-blue">{analytics.total_questions}</div>
                        <div className="text-xs text-navy-400">Questions</div>
                    </div>
                    <div className="agent-card p-3 text-center">
                        <div className="text-xl font-bold text-agent-green">{analytics.total_students}</div>
                        <div className="text-xs text-navy-400">Students</div>
                    </div>
                    <div className="agent-card p-3 text-center">
                        <div className="text-xl font-bold text-agent-orange">{analytics.total_attempts}</div>
                        <div className="text-xs text-navy-400">Attempts</div>
                    </div>
                    <div className="agent-card p-3 text-center">
                        <div className="text-xl font-bold text-white">{SUBJECTS.length}</div>
                        <div className="text-xs text-navy-400">Subjects</div>
                    </div>
                </div>
            )}

            {/* Filters */}
            <div className="flex flex-wrap gap-2 mb-4">
                <select
                    value={filterSubject}
                    onChange={e => setFilterSubject(e.target.value)}
                    className="bg-navy-900 border border-navy-600 text-white rounded px-3 py-1.5 text-sm focus:outline-none focus:border-agent-blue/50"
                >
                    <option value="">All Subjects</option>
                    {SUBJECTS.map(s => <option key={s} value={s}>{s}</option>)}
                </select>
                <select
                    value={filterDifficulty}
                    onChange={e => setFilterDifficulty(e.target.value)}
                    className="bg-navy-900 border border-navy-600 text-white rounded px-3 py-1.5 text-sm focus:outline-none focus:border-agent-blue/50"
                >
                    <option value="">All Difficulties</option>
                    {DIFFICULTIES.map(d => <option key={d} value={d}>{d.charAt(0).toUpperCase() + d.slice(1)}</option>)}
                </select>
                <span className="text-xs text-navy-400 self-center ml-2">{questions.length} questions</span>
            </div>

            {/* Question Table / Cards */}
            {loading ? (
                <div className="text-center py-12 text-navy-400">Loading questions...</div>
            ) : (
                <div className="space-y-2">
                    {questions.map(q => (
                        <div key={q.id} className="agent-card p-3 md:p-4 flex flex-col md:flex-row md:items-center gap-2 md:gap-4">
                            <div className="flex-1 min-w-0">
                                <div className="flex items-center gap-2 mb-1 flex-wrap">
                                    <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${q.difficulty === 'hard' ? 'bg-agent-red/20 text-agent-red' :
                                            q.difficulty === 'medium' ? 'bg-agent-orange/20 text-agent-orange' :
                                                'bg-agent-green/20 text-agent-green'
                                        }`}>{q.difficulty}</span>
                                    <span className="text-xs text-agent-blue font-bold">{q.subject}</span>
                                    {q.year && <span className="text-xs text-navy-400">{q.year}</span>}
                                </div>
                                <p className="text-sm text-white truncate">{q.question_text}</p>
                            </div>
                            <div className="flex gap-1 shrink-0">
                                <button onClick={() => handleEdit(q)} className="text-xs text-agent-blue hover:text-blue-300 px-2 py-1 border border-agent-blue/30 rounded">
                                    Edit
                                </button>
                                <button onClick={() => handleDelete(q.id)} className="text-xs text-agent-red hover:text-red-300 px-2 py-1 border border-agent-red/30 rounded">
                                    Delete
                                </button>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Form Modal */}
            {showForm && (
                <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
                    <div className="agent-card w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6">
                        <h3 className="text-lg font-bold text-white mb-4">
                            {editingId ? 'Edit Question' : 'Add New Question'}
                        </h3>
                        <form onSubmit={handleSubmit} className="space-y-3">
                            <div className="grid grid-cols-3 gap-3">
                                <div>
                                    <label className="text-xs text-navy-400 block mb-1">Subject</label>
                                    <select value={form.subject} onChange={e => setForm({ ...form, subject: e.target.value })}
                                        className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm">
                                        {SUBJECTS.map(s => <option key={s} value={s}>{s}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="text-xs text-navy-400 block mb-1">Difficulty</label>
                                    <select value={form.difficulty} onChange={e => setForm({ ...form, difficulty: e.target.value })}
                                        className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm">
                                        {DIFFICULTIES.map(d => <option key={d} value={d}>{d}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="text-xs text-navy-400 block mb-1">Year</label>
                                    <input type="number" value={form.year} onChange={e => setForm({ ...form, year: parseInt(e.target.value) })}
                                        className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm" />
                                </div>
                            </div>

                            <div>
                                <label className="text-xs text-navy-400 block mb-1">Question Text</label>
                                <textarea value={form.question_text} onChange={e => setForm({ ...form, question_text: e.target.value })}
                                    rows={3} required
                                    className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm resize-none" />
                            </div>

                            <div className="grid grid-cols-2 gap-3">
                                {['a', 'b', 'c', 'd'].map(l => (
                                    <div key={l}>
                                        <label className="text-xs text-navy-400 block mb-1">Option {l.toUpperCase()}</label>
                                        <input value={form[`option_${l}`]} onChange={e => setForm({ ...form, [`option_${l}`]: e.target.value })}
                                            required
                                            className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm" />
                                    </div>
                                ))}
                            </div>

                            <div className="grid grid-cols-2 gap-3">
                                <div>
                                    <label className="text-xs text-navy-400 block mb-1">Correct Answer</label>
                                    <select value={form.correct_answer} onChange={e => setForm({ ...form, correct_answer: e.target.value })}
                                        className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm">
                                        {['A', 'B', 'C', 'D'].map(l => <option key={l} value={l}>{l}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="text-xs text-navy-400 block mb-1">Concept Ref</label>
                                    <input value={form.concept_ref} onChange={e => setForm({ ...form, concept_ref: e.target.value })}
                                        className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm" />
                                </div>
                            </div>

                            <div>
                                <label className="text-xs text-navy-400 block mb-1">Explanation</label>
                                <textarea value={form.explanation} onChange={e => setForm({ ...form, explanation: e.target.value })}
                                    rows={2}
                                    className="w-full bg-navy-900 border border-navy-600 text-white rounded px-3 py-2 text-sm resize-none" />
                            </div>

                            <div className="flex gap-3 pt-2">
                                <button type="submit" className="agent-btn-primary flex-1 py-2.5 text-sm">
                                    {editingId ? 'Update Question' : 'Add Question'}
                                </button>
                                <button type="button" onClick={() => { setShowForm(false); setEditingId(null) }}
                                    className="agent-btn-secondary flex-1 py-2.5 text-sm">
                                    Cancel
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    )
}
