import React, { useState, useEffect, useRef, useCallback } from 'react'

// ── Tool metadata ─────────────────────────────────────────────────────────────
const TOOL_COLORS = {
  ExamDataTool:           'text-agent-blue',
  PriorityCalculatorTool: 'text-agent-purple',
  ScheduleBuilderTool:    'text-agent-orange',
  VerificationTool:       'text-agent-green',
  ReplanTool:             'text-agent-red',
}
const TOOL_ICONS = {
  ExamDataTool:           '📊',
  PriorityCalculatorTool: '⚖',
  ScheduleBuilderTool:    '📅',
  VerificationTool:       '✓',
  ReplanTool:             '↺',
}

// ── Agent graph constants ─────────────────────────────────────────────────────
const W = 320, H = 290
const NODES = {
  Orchestrator: { x: W / 2,  y: 62,  color: '#3B82F6', label: 'Orchestrator' },
  Scheduler:    { x: 68,     y: 220, color: '#10B981', label: 'Scheduler'    },
  Verifier:     { x: W / 2,  y: 248, color: '#F59E0B', label: 'Verifier'     },
  Coach:        { x: W - 68, y: 220, color: '#8B5CF6', label: 'Coach'        },
}
const EDGES = [
  ['Orchestrator', 'Scheduler'],
  ['Orchestrator', 'Verifier'],
  ['Orchestrator', 'Coach'],
  ['Scheduler',    'Verifier'],
]

// ── AgentNetworkGraph ─────────────────────────────────────────────────────────
function AgentNetworkGraph({ activeAgent, animatingEdge, lastMessage, agentAddresses }) {
  const [dotPos, setDotPos] = useState(null)
  const animRef = useRef(null)

  useEffect(() => {
    if (!animatingEdge) { setDotPos(null); return }
    const from = NODES[animatingEdge.from]
    const to   = NODES[animatingEdge.to]
    if (!from || !to) return
    let start = null
    const duration = 480
    const frame = (ts) => {
      if (!start) start = ts
      const t = Math.min((ts - start) / duration, 1)
      setDotPos({ x: from.x + (to.x - from.x) * t, y: from.y + (to.y - from.y) * t, color: from.color })
      if (t < 1) { animRef.current = requestAnimationFrame(frame) }
      else { setDotPos(null) }
    }
    animRef.current = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(animRef.current)
  }, [animatingEdge])

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center gap-2 mb-2">
        <div className="w-2 h-2 rounded-full bg-agent-blue animate-pulse" />
        <span className="text-agent-blue text-xs font-bold tracking-wider">AGENT NETWORK</span>
        <span className="text-navy-500 text-xs ml-auto">uAgents v0.23.7</span>
      </div>

      {/* SVG graph */}
      <div className="agent-card p-2 flex-shrink-0">
        <svg width="100%" viewBox={`0 0 ${W} ${H}`} style={{ display: 'block' }}>
          {/* Edges */}
          {EDGES.map(([a, b]) => {
            const na = NODES[a], nb = NODES[b]
            const isAnim = animatingEdge &&
              ((animatingEdge.from === a && animatingEdge.to === b) ||
               (animatingEdge.from === b && animatingEdge.to === a))
            return (
              <line key={`${a}-${b}`}
                x1={na.x} y1={na.y} x2={nb.x} y2={nb.y}
                stroke={isAnim ? '#4B5563' : '#1E3A5F'}
                strokeWidth={isAnim ? 2 : 1}
                strokeDasharray={isAnim ? '5 3' : 'none'}
              />
            )
          })}

          {/* Traveling dot */}
          {dotPos && <circle cx={dotPos.x} cy={dotPos.y} r={5} fill={dotPos.color} opacity={0.95} />}

          {/* Nodes */}
          {Object.entries(NODES).map(([name, node]) => {
            const isActive = activeAgent === name
            const addr = agentAddresses?.[name] || ''
            const short = addr ? addr.slice(0, 12) + '…' : ''
            return (
              <g key={name}>
                {isActive && (
                  <circle cx={node.x} cy={node.y} r={29}
                    fill="none" stroke={node.color} strokeWidth={2} opacity={0.35} />
                )}
                <circle cx={node.x} cy={node.y} r={22}
                  fill={isActive ? node.color : '#0F2236'}
                  stroke={node.color} strokeWidth={isActive ? 2.5 : 1.5}
                  opacity={isActive ? 1 : 0.8}
                />
                <text x={node.x} y={node.y + 1}
                  textAnchor="middle" dominantBaseline="middle"
                  fontSize={12} fontWeight="bold"
                  fill={isActive ? '#fff' : node.color}>{name[0]}</text>
                <text x={node.x} y={node.y + 33}
                  textAnchor="middle" dominantBaseline="middle"
                  fontSize={8.5} fill="#94A3B8" fontFamily="monospace">{name}</text>
                {short && (
                  <text x={node.x} y={node.y + 44}
                    textAnchor="middle" dominantBaseline="middle"
                    fontSize={6.5} fill="#475569" fontFamily="monospace">{short}</text>
                )}
              </g>
            )
          })}
        </svg>
      </div>

      {/* Last message bubble */}
      <div className="mt-2 flex-1">
        <div className="text-navy-500 text-xs uppercase tracking-wider mb-1">Last Message</div>
        {lastMessage ? (
          <div className="agent-card p-2 text-xs" style={{ borderColor: (NODES[lastMessage.from]?.color || '#3B82F6') + '44' }}>
            <div className="flex items-center gap-1 mb-1">
              <span className="font-bold" style={{ color: NODES[lastMessage.from]?.color }}>{lastMessage.from}</span>
              <span className="text-navy-500 text-xs">→</span>
              <span className="font-bold" style={{ color: NODES[lastMessage.to]?.color }}>{lastMessage.to}</span>
            </div>
            <div className="text-navy-300 leading-relaxed" style={{ wordBreak: 'break-word' }}>
              {lastMessage.text.length > 110 ? lastMessage.text.slice(0, 110) + '…' : lastMessage.text}
            </div>
          </div>
        ) : (
          <div className="agent-card p-2 text-navy-600 text-xs italic">Waiting for messages…</div>
        )}
      </div>

      {/* Status dots */}
      <div className="mt-2 space-y-1">
        {Object.entries(NODES).map(([name, node]) => (
          <div key={name} className="flex items-center gap-2 text-xs">
            <div className="w-1.5 h-1.5 rounded-full flex-shrink-0"
              style={{ backgroundColor: node.color, opacity: activeAgent === name ? 1 : 0.3,
                       boxShadow: activeAgent === name ? `0 0 5px ${node.color}` : 'none' }} />
            <span className="font-bold w-22" style={{ color: node.color }}>{name}</span>
            <span className="text-navy-500 text-xs">
              {activeAgent === name
                ? <span className="text-agent-orange animate-pulse">● active</span>
                : '— idle'}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Main ReasoningPanel ───────────────────────────────────────────────────────
export default function ReasoningPanel({
  userId, isReplan, planData, onPlanReady, onReplanReady, onBack,
}) {
  const [lines, setLines]           = useState([])
  const [activeTool, setActiveTool] = useState(null)
  const [toolStatus, setToolStatus] = useState({})
  const [isDone, setIsDone]         = useState(false)
  const [hasError, setHasError]     = useState(false)
  const [currentDay]                = useState(1)

  // Agent network
  const [activeAgent, setActiveAgent]       = useState(null)
  const [animatingEdge, setAnimatingEdge]   = useState(null)
  const [lastMessage, setLastMessage]       = useState(null)
  const [agentAddresses, setAgentAddresses] = useState({})

  const scrollRef    = useRef(null)
  const edgeTimerRef = useRef(null)

  const addLine = useCallback((line) => {
    setLines(prev => [...prev, line])
    setTimeout(() => {
      if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }, 50)
  }, [])

  const triggerEdge = useCallback((from, to) => {
    setAnimatingEdge({ from, to })
    clearTimeout(edgeTimerRef.current)
    edgeTimerRef.current = setTimeout(() => setAnimatingEdge(null), 650)
  }, [])

  useEffect(() => {
    if (!userId) return
    const url = isReplan
      ? `/api/replan/${userId}?current_day=${currentDay}`
      : `/api/multi-agent-plan/${userId}`
    const es = new EventSource(url)

    es.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data)
        switch (data.type) {
          case 'start':
            addLine({ type: 'start', text: data.message })
            if (data.agents) setAgentAddresses(data.agents)
            break
          case 'tool_call':
            setActiveTool(data.tool)
            setToolStatus(prev => ({ ...prev, [data.tool]: 'running' }))
            addLine({ type: 'tool_call', tool: data.tool, text: data.message })
            break
          case 'tool_log':
            addLine({ type: 'tool_log', text: data.message })
            break
          case 'tool_complete':
            setToolStatus(prev => ({ ...prev, [data.tool]: 'done' }))
            addLine({ type: 'tool_complete', tool: data.tool, text: data.message, duration: data.duration })
            break
          case 'status':
            addLine({ type: 'status', text: data.message })
            break
          case 'plan_ready':
            setIsDone(true); setActiveTool(null); setActiveAgent(null)
            addLine({ type: 'ready', text: 'PLAN READY — Launching Strategy Dashboard...' })
            setTimeout(() => { es.close(); onPlanReady(data.data) }, 1500)
            break
          case 'replan_ready':
            setIsDone(true); setActiveTool(null)
            addLine({ type: 'ready', text: 'REPLAN COMPLETE — Returning to Dashboard...' })
            setTimeout(() => { es.close(); onReplanReady(data.data); onBack() }, 1500)
            break
          case 'done':
            es.close(); break
          // ── Multi-agent events ──
          case 'agent_active':
            setActiveAgent(data.agent)
            addLine({ type: 'agent_active', agent: data.agent, text: data.message, color: data.color })
            break
          case 'agent_message':
            triggerEdge(data.from, data.to)
            setActiveAgent(data.to)
            setLastMessage({ from: data.from, to: data.to, text: data.message })
            addLine({ type: 'agent_message', from: data.from, to: data.to, text: data.message,
                      fromColor: data.from_color, toColor: data.to_color })
            break
          default: break
        }
      } catch { /* ignore */ }
    }
    es.onerror = () => {
      setHasError(true)
      addLine({ type: 'error', text: 'Connection error. Check backend is running on port 8000.' })
      es.close()
    }
    return () => { es.close(); clearTimeout(edgeTimerRef.current) }
  }, [userId, isReplan, currentDay])

  const toolOrder = isReplan
    ? ['ReplanTool']
    : ['ExamDataTool', 'PriorityCalculatorTool', 'ScheduleBuilderTool', 'VerificationTool']

  return (
    <div className="min-h-[calc(100vh-49px)] flex gap-4 p-6">

      {/* LEFT: Agent Network (non-replan only) */}
      {!isReplan && (
        <div className="w-72 flex-shrink-0 flex flex-col gap-3">
          <AgentNetworkGraph
            activeAgent={activeAgent}
            animatingEdge={animatingEdge}
            lastMessage={lastMessage}
            agentAddresses={agentAddresses}
          />
          {/* Compact tool panel */}
          <div className="agent-card p-3">
            <div className="text-xs text-navy-400 uppercase tracking-wider mb-2">Tools</div>
            <div className="space-y-1.5">
              {toolOrder.map((tool) => {
                const status = toolStatus[tool] || 'waiting'
                const isActive = activeTool === tool
                return (
                  <div key={tool} className={`flex items-center gap-2 rounded p-1.5 transition-all ${isActive ? 'bg-navy-700' : ''}`}>
                    <span className={`text-xs ${isActive ? 'animate-pulse' : ''}`}>{TOOL_ICONS[tool] || '⚙'}</span>
                    <div className="flex-1 min-w-0">
                      <div className={`text-xs font-bold truncate ${TOOL_COLORS[tool] || 'text-navy-400'}`}>{tool}</div>
                      <div className="text-xs text-navy-600">
                        {status === 'waiting' && '— waiting'}
                        {status === 'running' && <span className="text-agent-orange animate-pulse">● running</span>}
                        {status === 'done'    && <span className="text-agent-green">✓ done</span>}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
            {isDone && <div className="mt-3 pt-2 border-t border-navy-700 text-agent-green text-xs font-bold text-center animate-pulse">✓ ALL COMPLETE</div>}
          </div>
        </div>
      )}

      {/* LEFT: Replan compact sidebar */}
      {isReplan && (
        <div className="w-56 flex-shrink-0">
          <div className="agent-card p-4 sticky top-6">
            <div className="text-xs text-navy-400 uppercase tracking-wider mb-4">Agent Tools</div>
            <div className="space-y-3">
              {toolOrder.map((tool) => {
                const status = toolStatus[tool] || 'waiting'
                const isActive = activeTool === tool
                return (
                  <div key={tool} className={`flex items-center gap-2 rounded-lg p-2 transition-all ${isActive ? 'bg-navy-700 border border-navy-600' : 'border border-transparent'}`}>
                    <span className={`text-sm ${isActive ? 'animate-pulse' : ''}`}>{TOOL_ICONS[tool] || '⚙'}</span>
                    <div className="flex-1 min-w-0">
                      <div className={`text-xs font-bold truncate ${TOOL_COLORS[tool] || 'text-navy-400'}`}>{tool}</div>
                      <div className="text-xs text-navy-600">
                        {status === 'waiting' && '— waiting'}
                        {status === 'running' && <span className="text-agent-orange animate-pulse">● running</span>}
                        {status === 'done'    && <span className="text-agent-green">✓ done</span>}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
            {isDone && <div className="mt-6 pt-4 border-t border-navy-700 text-agent-green text-xs font-bold text-center animate-pulse">✓ ALL TOOLS COMPLETE</div>}
          </div>
        </div>
      )}

      {/* RIGHT: Reasoning Log */}
      <div className="flex-1 flex flex-col">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-2 h-2 rounded-full bg-agent-green animate-pulse" />
          <span className="text-agent-green text-sm font-bold tracking-wider">
            {isReplan ? 'REPLAN REASONING PANEL' : 'LIVE REASONING PANEL'}
          </span>
          <span className="text-navy-500 text-xs ml-auto">{lines.length} events</span>
        </div>

        <div ref={scrollRef}
          className="flex-1 bg-navy-900 border border-navy-700 rounded-lg p-4 overflow-y-auto font-mono text-xs"
          style={{ maxHeight: 'calc(100vh - 160px)', minHeight: '400px' }}>
          <div className="text-navy-500 mb-4 pb-3 border-b border-navy-800">
            <div>{'>'} GATEMind Multi-Agent Network v2.0</div>
            <div>{'>'} Orchestrator · Scheduler · Verifier · Coach</div>
            <div>{'>'} {isReplan ? 'Mode: ADAPTIVE REPLAN' : 'Mode: MULTI-AGENT PLAN GENERATION'}</div>
            <div className="mt-2 border-t border-navy-800 pt-2 text-navy-600">{'─'.repeat(60)}</div>
          </div>

          {lines.map((line, idx) => <ReasoningLine key={idx} line={line} />)}

          {!isDone && !hasError && <span className="text-agent-blue cursor-blink"> </span>}
          {hasError && (
            <div className="mt-4 p-3 border border-agent-red/40 bg-red-900/20 rounded text-agent-red">
              ✕ Connection failed. Start the backend: uvicorn main:app --reload
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ── ReasoningLine ─────────────────────────────────────────────────────────────
function ReasoningLine({ line }) {
  switch (line.type) {
    case 'start':
      return <div className="reasoning-line text-navy-400 mb-3">{'>'} {line.text}</div>

    case 'agent_active':
      return (
        <div className="reasoning-line mt-3 mb-1 flex items-center gap-2">
          <span className="w-2 h-2 rounded-full animate-pulse flex-shrink-0"
                style={{ backgroundColor: line.color || '#3B82F6' }} />
          <span className="font-bold" style={{ color: line.color || '#3B82F6' }}>[{line.agent}]</span>
          <span className="text-navy-300">{line.text}</span>
        </div>
      )

    case 'agent_message':
      return (
        <div className="reasoning-line my-1 flex items-start gap-1 pl-2 border-l-2"
             style={{ borderColor: (line.fromColor || '#3B82F6') + 'aa' }}>
          <span className="font-bold flex-shrink-0" style={{ color: line.fromColor }}>{line.from}</span>
          <span className="text-navy-500 flex-shrink-0 mx-1">→</span>
          <span className="font-bold flex-shrink-0" style={{ color: line.toColor }}>{line.to}:</span>
          <span className="text-navy-300 ml-1" style={{ wordBreak: 'break-word' }}>{line.text}</span>
        </div>
      )

    case 'tool_call':
      return (
        <div className="reasoning-line mt-4 mb-1">
          <span className={`font-bold ${TOOL_COLORS[line.tool] || 'text-white'}`}>
            {TOOL_ICONS[line.tool]} {line.text}
          </span>
        </div>
      )

    case 'tool_log': {
      const t = line.text
      const isFormula  = t.includes('Formula')
      const isScore    = t.includes('/100') || t.includes('→')
      const isCheck    = t.includes('PASS') || t.includes('FAIL')
      const isWarning  = t.includes('WARNING') || t.includes('CRITICAL')
      const isComplete = t.includes('[COMPLETE]') || t.includes('[TOTAL]')
      let cls = 'text-navy-300'
      if (isFormula) cls = 'text-agent-blue'
      if (isScore && t.includes('CRITICAL')) cls = 'text-agent-red'
      else if (isScore && t.includes('HIGH')) cls = 'text-agent-orange'
      else if (isScore) cls = 'text-yellow-300'
      if (isCheck && t.includes('PASS')) cls = 'text-agent-green'
      if (isCheck && t.includes('FAIL')) cls = 'text-agent-red'
      if (isWarning) cls = 'text-agent-orange'
      if (isComplete) cls = 'text-agent-green font-bold'
      return <div className={`reasoning-line ${cls} leading-relaxed`}>{t}</div>
    }

    case 'tool_complete':
      return (
        <div className="reasoning-line text-agent-green mb-2 font-bold">
          {line.text}
          {line.duration && <span className="text-navy-600 font-normal ml-2 text-xs">({line.duration}s)</span>}
        </div>
      )

    case 'status':
      return (
        <div className="reasoning-line mt-3 mb-1 text-white font-bold border-t border-navy-800 pt-3">
          {'>'} {line.text}
        </div>
      )

    case 'ready':
      return (
        <div className="reasoning-line mt-4 p-3 border border-agent-green/40 bg-green-900/20 rounded text-agent-green font-bold animate-pulse">
          ✓ {line.text}
        </div>
      )

    case 'error':
      return <div className="reasoning-line text-agent-red">✕ {line.text}</div>

    default:
      return <div className="reasoning-line text-navy-500">{line.text}</div>
  }
}
