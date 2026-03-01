import React, { useState, useEffect, useRef, useCallback } from 'react'
import axios from 'axios'

const AGENTS = [
    { id: 'intent', name: 'Intent Analysis', icon: '🎯' },
    { id: 'performance', name: 'Performance', icon: '📊' },
    { id: 'syllabus', name: 'Syllabus', icon: '📚' },
    { id: 'urgency', name: 'Urgency', icon: '⏰' },
    { id: 'planning', name: 'Planning', icon: '📋' },
    { id: 'recommendation', name: 'Advisor', icon: '🤖' },
]

const SLASH_COMMANDS = [
    { cmd: '/startquiz', desc: 'Start a quiz on a topic' },
    { cmd: '/showweakareas', desc: 'Show your weak areas' },
    { cmd: '/daysleft', desc: 'Check days remaining' },
    { cmd: '/syllabus', desc: 'View syllabus coverage' },
    { cmd: '/revise', desc: 'Get revision recommendations' },
]

export default function ChatPanel({ userId, authUserId, onStartQuiz }) {
    const [messages, setMessages] = useState([])
    const [input, setInput] = useState('')
    const [sending, setSending] = useState(false)
    const [expanded, setExpanded] = useState(false)
    const [agentStates, setAgentStates] = useState({})
    const [showSlashMenu, setShowSlashMenu] = useState(false)
    const scrollRef = useRef(null)
    const inputRef = useRef(null)

    const effectiveUserId = authUserId || userId || 1

    // Load chat history on mount
    useEffect(() => {
        const loadHistory = async () => {
            try {
                const r = await axios.get(`/api/chat-history/${effectiveUserId}`)
                setMessages(r.data.map(m => ({
                    role: m.role,
                    content: m.content,
                    created_at: m.created_at
                })))
            } catch (err) {
                // No history yet
            }
        }
        loadHistory()
    }, [effectiveUserId])

    // Auto-scroll
    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight
        }
    }, [messages, agentStates])

    const handleSend = useCallback(async () => {
        if (!input.trim() || sending) return
        const msg = input.trim()
        setInput('')
        setSending(true)
        setExpanded(true)
        setAgentStates({})
        setShowSlashMenu(false)

        // Add user message
        setMessages(prev => [...prev, { role: 'user', content: msg }])

        try {
            const response = await fetch(`/api/chat/${effectiveUserId}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: msg }),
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
                    } catch { }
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
        <div className={`fixed bottom-0 left-0 right-0 z-40 transition-all duration-300 ${expanded ? 'h-[50vh] md:h-[50vh]' : 'h-[60px]'
            }`}>
            {/* Backdrop */}
            {expanded && (
                <div className="absolute inset-0 bg-navy-900/95 backdrop-blur-sm border-t border-navy-700" />
            )}

            <div className="relative h-full flex flex-col">
                {/* Expand/collapse handle */}
                <button
                    onClick={() => setExpanded(!expanded)}
                    className="w-full py-1 text-center text-navy-500 hover:text-agent-blue transition-colors text-xs bg-navy-900 border-t border-navy-700"
                >
                    {expanded ? '▼ Collapse Chat' : '▲ Open Chat'}
                </button>

                {/* Agent thinking strip */}
                {sending && expanded && (
                    <div className="flex items-center gap-1 px-4 py-2 overflow-x-auto bg-navy-900/80 border-b border-navy-800">
                        {AGENTS.map(agent => {
                            const status = agentStates[agent.id]
                            return (
                                <div
                                    key={agent.id}
                                    className={`flex items-center gap-1 px-2 py-1 rounded text-[10px] whitespace-nowrap transition-all duration-300 ${status === 'completed' ? 'bg-agent-green/15 text-agent-green border border-agent-green/30' :
                                            status === 'thinking' ? 'bg-agent-blue/15 text-agent-blue border border-agent-blue/30 animate-pulse' :
                                                'bg-navy-800 text-navy-500 border border-navy-700'
                                        }`}
                                >
                                    <span>{agent.icon}</span>
                                    <span className="hidden md:inline">{agent.name}</span>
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
                                <p className="text-xs mt-2">Try: "I missed 5 days", "/showweakareas", "/startquiz OS"</p>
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
                    {/* Slash command menu */}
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

                    <div className="flex gap-2">
                        <input
                            ref={inputRef}
                            type="text"
                            value={input}
                            onChange={handleInputChange}
                            onKeyDown={handleKeyDown}
                            onFocus={() => setExpanded(true)}
                            placeholder="Ask GATEMind... (try /startquiz OS)"
                            className="flex-1 bg-navy-800 border border-navy-600 text-white rounded-lg px-4 py-2.5 text-sm
                         focus:outline-none focus:border-agent-blue/50 placeholder:text-navy-500"
                            disabled={sending}
                        />
                        <button
                            onClick={handleSend}
                            disabled={sending || !input.trim()}
                            className="agent-btn-primary px-4 py-2 text-sm disabled:opacity-50"
                        >
                            {sending ? '...' : '→'}
                        </button>
                    </div>
                </div>
            </div>
        </div>
    )
}
