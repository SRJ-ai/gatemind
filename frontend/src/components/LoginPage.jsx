import React, { useState } from 'react'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
    const { login } = useAuth()
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(false)

    const handleSubmit = async (e) => {
        e.preventDefault()
        setError('')
        setLoading(true)
        try {
            await login(email, password)
        } catch {
            setError('Invalid email or password')
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="min-h-screen bg-[var(--navy-bg)] flex items-center justify-center p-4">
            <div className="agent-card w-full max-w-md p-8">
                <div className="text-center mb-8">
                    <h1 className="text-3xl font-bold mb-1">
                        <span className="text-agent-blue">GATE</span><span className="text-white">Mind</span>
                    </h1>
                    <p className="text-navy-400 text-sm">Autonomous Exam Strategy Agent</p>
                    <div className="mt-4 h-0.5 w-16 mx-auto bg-gradient-to-r from-transparent via-agent-blue to-transparent"></div>
                </div>

                <form onSubmit={handleSubmit} className="space-y-5">
                    {error && (
                        <div className="bg-agent-red/15 border border-agent-red/30 text-agent-red text-sm px-4 py-2.5 rounded-lg animate-fade-in">
                            {error}
                        </div>
                    )}

                    <div>
                        <label className="text-navy-300 text-xs uppercase tracking-wider block mb-1.5">Email</label>
                        <input
                            type="email"
                            value={email}
                            onChange={e => setEmail(e.target.value)}
                            className="w-full bg-navy-900 border border-navy-600 text-white rounded-lg px-4 py-3
                         focus:outline-none focus:border-agent-blue/50 focus:ring-1 focus:ring-agent-blue/20
                         transition-all placeholder:text-navy-500"
                            placeholder="student1@gatemind.com"
                            required
                        />
                    </div>

                    <div>
                        <label className="text-navy-300 text-xs uppercase tracking-wider block mb-1.5">Password</label>
                        <input
                            type="password"
                            value={password}
                            onChange={e => setPassword(e.target.value)}
                            className="w-full bg-navy-900 border border-navy-600 text-white rounded-lg px-4 py-3
                         focus:outline-none focus:border-agent-blue/50 focus:ring-1 focus:ring-agent-blue/20
                         transition-all placeholder:text-navy-500"
                            placeholder="••••••••"
                            required
                        />
                    </div>

                    <button
                        type="submit"
                        disabled={loading}
                        className="agent-btn-primary w-full py-3.5 text-sm font-semibold disabled:opacity-50
                       relative overflow-hidden group"
                    >
                        <span className="relative z-10">{loading ? 'Signing in...' : 'Sign In'}</span>
                        <div className="absolute inset-0 bg-gradient-to-r from-blue-500 to-agent-blue opacity-0
                            group-hover:opacity-100 transition-opacity duration-300"></div>
                    </button>

                    <div className="text-navy-500 text-xs text-center mt-6 space-y-1.5 pt-4 border-t border-navy-700">
                        <p className="text-navy-400 mb-2 font-bold">Demo Credentials</p>
                        <p>📧 student1@gatemind.com / student@123</p>
                        <p>🔑 admin@gatemind.com / admin@123</p>
                    </div>
                </form>
            </div>
        </div>
    )
}
