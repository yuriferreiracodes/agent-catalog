import { useEffect, useState } from 'react'
import { api } from './api'
import type { Run, RunEvent } from './types'

const POLL_MS = 1500

// Live progress: Server-Sent Events from /api/discoveries/{id}/events; polling if SSE fails.
type Live = { runId: string; events: RunEvent[]; latest: Run | null }

export function useRun(started: Run | null): Run | null {
  const [live, setLive] = useState<Live | null>(null)
  useEffect(() => {
    if (!started) return
    const runId = started.id
    let stop = false
    let timer: number | undefined
    const mine = (l: Live | null): Live => (l?.runId === runId ? l : { runId, events: [], latest: null })
    const source = new EventSource(`/api/discoveries/${runId}/events`)
    source.addEventListener('progress', (e) => {
      const event = JSON.parse((e as MessageEvent<string>).data) as RunEvent
      setLive((l) => ({ ...mine(l), events: [...mine(l).events, event] }))
    })
    source.addEventListener('end', (e) => {
      const finished = JSON.parse((e as MessageEvent<string>).data) as Run
      setLive((l) => ({ ...mine(l), latest: finished }))
      source.close()
    })
    source.onerror = () => {
      source.close()
      if (!stop) void poll()
    }
    async function poll() {
      try {
        const found = await api<Run>(`/api/discoveries/${runId}`)
        if (stop) return
        setLive({ runId, events: found.events ?? [], latest: found })
        if (found.status === 'queued' || found.status === 'running') timer = window.setTimeout(() => void poll(), POLL_MS)
      } catch {
        if (!stop) timer = window.setTimeout(() => void poll(), POLL_MS)
      }
    }
    return () => {
      stop = true
      source.close()
      window.clearTimeout(timer)
    }
  }, [started])
  if (!started) return null
  const current = live?.runId === started.id ? live : null
  return { ...(current?.latest ?? started), events: current?.events ?? [] }
}

export const isRunning = (run: Run | null) => run?.status === 'queued' || run?.status === 'running'
