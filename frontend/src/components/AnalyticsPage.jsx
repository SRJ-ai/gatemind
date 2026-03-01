import React, { useState, useEffect } from 'react'
import axios from 'axios'

export default function AnalyticsPage({ user, userId }) {
    const [data, setData] = useState(null)
    const [adminData, setAdminData] = useState(null)
    const [loading, setLoading] = useState(true)

    useEffect(() => {
        const load = async () => {
            try {
                if (user.role === 'admin') {
                    const r = await axios.get('/api/admin/analytics')
                    setAdminData(r.data)
                }
                if (user.user_id) {
                    const r = await axios.get(`/api/quiz-history/${user.user_id}`)
                    setData(r.data)
                }
            } catch (err) {
                console.error('Analytics load error:', err)
            } finally {
                setLoading(false)
            }
        }
        load()
    }, [user])

    if (loading) {
        return (
            <div className="flex items-center justify-center h-64">
                <div className="w-8 h-8 border-2 border-agent-blue border-t-transparent rounded-full animate-spin"></div>
            </div>
        )
    }

    return (
        <div className="max-w-5xl mx-auto p-4 md:p-6">
            <h2 className="text-xl font-bold text-white mb-6 flex items-center gap-2">
                📊 <span>Analytics</span>
                {user.role === 'admin' && <span className="agent-tag-high ml-2">Admin View</span>}
            </h2>

            {/* Admin Overview */}
            {user.role === 'admin' && adminData && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-8">
                    <div className="agent-card p-4 text-center">
                        <div className="text-2xl font-bold text-agent-blue">{adminData.total_questions}</div>
                        <div className="text-xs text-navy-400 mt-1">Total Questions</div>
                    </div>
                    <div className="agent-card p-4 text-center">
                        <div className="text-2xl font-bold text-agent-green">{adminData.total_students}</div>
                        <div className="text-xs text-navy-400 mt-1">Students</div>
                    </div>
                    <div className="agent-card p-4 text-center">
                        <div className="text-2xl font-bold text-agent-orange">{adminData.total_attempts}</div>
                        <div className="text-xs text-navy-400 mt-1">Quiz Attempts</div>
                    </div>
                    <div className="agent-card p-4 text-center">
                        <div className="text-2xl font-bold text-agent-purple">
                            {adminData.by_subject.length > 0
                                ? Math.round(adminData.by_subject.reduce((s, x) => s + x.avg_accuracy, 0) / adminData.by_subject.length)
                                : 0}%
                        </div>
                        <div className="text-xs text-navy-400 mt-1">Avg Accuracy</div>
                    </div>
                </div>
            )}

            {/* Subject Accuracy Chart (Admin) */}
            {user.role === 'admin' && adminData && adminData.by_subject.length > 0 && (
                <div className="agent-card p-4 mb-6">
                    <h3 className="text-sm font-bold text-navy-300 mb-4">Accuracy by Subject</h3>
                    <div className="space-y-2">
                        {adminData.by_subject.map(item => (
                            <div key={item.subject} className="flex items-center gap-3">
                                <span className="text-xs text-navy-300 w-16 text-right">{item.subject}</span>
                                <div className="flex-1 h-5 bg-navy-900 rounded overflow-hidden">
                                    <div
                                        className={`h-full rounded transition-all duration-700 ${item.avg_accuracy >= 70 ? 'bg-agent-green' :
                                                item.avg_accuracy >= 40 ? 'bg-agent-orange' : 'bg-agent-red'
                                            }`}
                                        style={{ width: `${item.avg_accuracy}%` }}
                                    />
                                </div>
                                <span className="text-xs text-navy-300 w-12">{item.avg_accuracy}%</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Quiz History */}
            {data && data.length > 0 && (
                <div className="agent-card p-4">
                    <h3 className="text-sm font-bold text-navy-300 mb-4">Quiz History</h3>
                    <div className="overflow-x-auto">
                        <table className="w-full text-xs">
                            <thead>
                                <tr className="text-navy-400 border-b border-navy-700">
                                    <th className="text-left py-2 px-2">Subject</th>
                                    <th className="text-center py-2 px-2">Score</th>
                                    <th className="text-center py-2 px-2">Accuracy</th>
                                    <th className="text-right py-2 px-2">Date</th>
                                </tr>
                            </thead>
                            <tbody>
                                {data.map((a, i) => (
                                    <tr key={i} className="border-b border-navy-800 hover:bg-navy-900/50">
                                        <td className="py-2 px-2 text-white">{a.subject}</td>
                                        <td className="py-2 px-2 text-center">{a.score}/{a.total}</td>
                                        <td className="py-2 px-2 text-center">
                                            <span className={`font-bold ${a.accuracy_pct >= 70 ? 'text-agent-green' :
                                                    a.accuracy_pct >= 40 ? 'text-agent-orange' : 'text-agent-red'
                                                }`}>
                                                {Math.round(a.accuracy_pct)}%
                                            </span>
                                        </td>
                                        <td className="py-2 px-2 text-right text-navy-400">
                                            {a.completed_at?.split('T')[0] || '—'}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            {(!data || data.length === 0) && user.role !== 'admin' && (
                <div className="agent-card p-8 text-center text-navy-400">
                    <p>No quiz history yet. Take a quiz to see your analytics!</p>
                </div>
            )}
        </div>
    )
}
