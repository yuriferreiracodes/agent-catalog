import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { CircleCheck, CircleDashed, CircleX, Clock, Library, LoaderCircle } from 'lucide-react'
import type { Run } from './types'
import { duration } from './format'
import { Badge } from './ui'
import { isRunning } from './useRun'

// The stages are the backend's own event stages (discovery/*.py `emit(...)`), grouped.
type Stage = { name: string; events: string[] }
const PUBLIC: Stage[] = [
  { name: 'Find API specs', events: ['roots', 'spec', 'fetch_error', 'blocked'] },
  { name: 'Extract actions', events: ['extract'] },
  { name: 'Save version', events: ['saved'] },
  { name: 'Verify with official spec', events: ['verify'] },
]
const PRIVATE: Stage[] = [
  { name: 'Capture network calls', events: ['explore', 'step', 'blocked', 'skipped', 'llm', 'recorded'] },
  { name: 'Group endpoints', events: ['filter', 'group'] },
  { name: 'Name business actions', events: ['describe', 'noise', 'actions'] },
  { name: 'Save version', events: ['saved'] },
]

type State = 'done' | 'active' | 'failed' | 'pending'

function stageStates(run: Run, stages: Stage[]): State[] {
  const seen = (run.events ?? []).map((e) => stages.findIndex((s) => s.events.includes(e.stage))).filter((i) => i >= 0)
  const last = seen.length ? Math.max(...seen) : -1
  return stages.map((_, i) => {
    if (run.status === 'succeeded') return 'done'
    if (i < last) return 'done'
    if (i === last) return run.status === 'failed' ? 'failed' : 'active'
    if (run.status === 'failed' && last === -1 && i === 0) return 'failed'
    return 'pending'
  })
}

const ICON: Record<State, ReactNode> = {
  done: <CircleCheck size={18} />,
  active: <LoaderCircle size={18} className="spin" />,
  failed: <CircleX size={18} />,
  pending: <CircleDashed size={18} />,
}

function useNow(active: boolean): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [active])
  return now
}

// Actions found so far: only numbers the backend reported (an event's `count`, or the result).
function actionsFound(run: Run): number | null {
  if (run.result) return run.result.private_found ?? run.result.counts.total ?? null
  for (const e of [...(run.events ?? [])].reverse()) {
    const n = e.data?.count
    if (typeof n === 'number') return n
  }
  return null
}

const STATUS_TONE = { queued: 'neutral', running: 'primary', succeeded: 'success', failed: 'danger' } as const

// One discovery run: real stages, elapsed time, live events (SSE) and the result.
export default function RunProgress({ run, onOpenCatalog }: { run: Run; onOpenCatalog?: () => void }) {
  const list = useRef<HTMLOListElement>(null)
  const running = isRunning(run)
  const now = useNow(running)
  const count = run.events?.length ?? 0
  useEffect(() => {
    const el = list.current
    if (el) el.scrollTop = el.scrollHeight // follow the newest event
  }, [count])

  const stages = run.kind === 'private' ? PRIVATE : PUBLIC
  const states = stageStates(run, stages)
  const start = run.started_at ?? run.created_at
  const end = run.finished_at ? new Date(run.finished_at).getTime() : now
  const found = actionsFound(run)
  const result = run.result

  return (
    <div className="stack" aria-live="polite">
      <div className="row">
        <Badge tone={STATUS_TONE[run.status]}>{run.status}</Badge>
        {start && (
          <span className="muted row" style={{ gap: 4 }}>
            <Clock size={14} /> {duration(end - new Date(start).getTime())}
          </span>
        )}
        {found != null && (
          <span className="muted row" style={{ gap: 4 }}>
            <Library size={14} /> {found} {run.kind === 'private' ? 'private actions' : 'actions'}
          </span>
        )}
        <span className="muted small">{count} events</span>
      </div>
      <ol className="steps" aria-label="Stages">
        {stages.map((s, i) => (
          <li key={s.name} className={states[i]}>
            <span className="track">
              <span className="icon">{ICON[states[i]]}</span>
            </span>
            <span className="name">{s.name}</span>
          </li>
        ))}
      </ol>
      {count > 0 && (
        <ol className="log" ref={list} aria-label="Events">
          {(run.events ?? []).map((ev, i) => (
            <li key={i}>
              <time>{new Date(ev.at).toLocaleTimeString()}</time>
              <code>{ev.stage}</code>
              <span>{ev.message}</span>
            </li>
          ))}
        </ol>
      )}
      {run.error && <div className="alert danger">{run.error}</div>}
      {result && (
        <div className="alert success">
          <div className="grow stack tight">
            <span>
              Catalog version <strong>{result.version}</strong> {result.new_version ? '(new)' : '(no changes)'} ·{' '}
              {Object.entries(result.counts)
                .map(([k, n]) => `${k} ${n}`)
                .join(' · ')}
            </span>
            {result.private_found != null && (
              <span className="small">
                {result.private_found} private business actions · {result.same_as_public} the same as a public action ·{' '}
                {result.noise_skipped} endpoints skipped as noise · named by {result.named_by}
              </span>
            )}
            {result.coverage_percent != null && (
              <span className="small">
                Verified against the official spec: {result.coverage_percent}% coverage, {result.verification_ok ? 'PASS' : 'FAIL'}
              </span>
            )}
          </div>
          {onOpenCatalog && (
            <button type="button" className="btn sm" onClick={onOpenCatalog}>
              Open catalog
            </button>
          )}
        </div>
      )}
    </div>
  )
}
