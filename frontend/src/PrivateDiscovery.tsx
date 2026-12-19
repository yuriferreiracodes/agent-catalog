import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'

type RunEvent = { at: string; stage: string; message: string }
type Run = {
  id: string
  kind: string
  origin: string | null
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  events?: RunEvent[]
  error: string | null
  result: {
    product: string
    version: number
    new_version: boolean
    counts: Record<string, number>
    private_found: number | null
    same_as_public: number | null
    noise_skipped: number | null
    named_by: string | null
  } | null
}
type ActionSummary = { id: string; name: string; category: string; visibility: string; effect: string; method: string; path: string }

const POLL_MS = 1500

// Live progress: Server-Sent Events from /api/discoveries/{id}/events; polling if SSE fails.
type Live = { runId: string; events: RunEvent[]; latest: Run | null }

function useRun(started: Run | null): Run | null {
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

function Actions({ product }: { product: string }) {
  const [actions, setActions] = useState<ActionSummary[] | null>(null)
  useEffect(() => {
    Promise.all(
      ['private', 'both'].map((v) => api<ActionSummary[]>(`/api/catalogs/${product}/actions?visibility=${v}&limit=500`)),
    )
      .then(([priv, both]) => setActions([...priv, ...both]))
      .catch(() => setActions([]))
  }, [product])
  if (!actions) return <p className="muted">Loading actions…</p>
  if (actions.length === 0) return <p className="muted">No private actions in the catalog yet.</p>
  return (
    <table className="actions">
      <thead>
        <tr>
          <th>Action</th>
          <th>Label</th>
          <th>Call</th>
          <th>Effect</th>
        </tr>
      </thead>
      <tbody>
        {actions.map((a) => (
          <tr key={a.id}>
            <td>
              <strong>{a.name}</strong>
              <br />
              <code className="muted">{a.id}</code>
            </td>
            <td>
              <span className={`tag ${a.visibility}`}>{a.visibility}</span>
            </td>
            <td>
              <code>
                {a.method} {a.path}
              </code>
            </td>
            <td>{a.effect}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function PrivateDiscovery() {
  const [productUrl, setProductUrl] = useState('https://www.brevo.com')
  const [maxPages, setMaxPages] = useState(30)
  const [mode, setMode] = useState<'ai' | 'links'>('ai')
  const [maxSteps, setMaxSteps] = useState(40)
  const [replace, setReplace] = useState(false)
  const [har, setHar] = useState<File | null>(null)
  const [started, setStarted] = useState<Run | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const run = useRun(started)
  const running = busy || run?.status === 'queued' || run?.status === 'running'

  async function start(request: () => Promise<Run>) {
    setBusy(true)
    setError(null)
    try {
      setStarted(await request())
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  function explore(e: FormEvent) {
    e.preventDefault()
    void start(() =>
      api<Run>('/api/discoveries/private', {
        method: 'POST',
        body: JSON.stringify({ product_url: productUrl, mode, max_pages: maxPages, max_steps: maxSteps, replace }),
      }),
    )
  }

  function upload(e: FormEvent) {
    e.preventDefault()
    if (!har) return
    const url = `/api/discoveries/private/har?product_url=${encodeURIComponent(productUrl)}&replace=${replace}`
    // the file goes straight to our backend, which reads it in memory and never stores it
    void start(() => api<Run>(url, { method: 'POST', body: har }))
  }

  return (
    <section className="card">
      <h2>Private discovery</h2>
      <p className="muted">
        Find what a signed-in user can do in the web app that the public API does not offer. The app records the web app's own
        network calls, groups them into actions and saves a redacted capture for each one.
      </p>
      <label>
        Product URL
        <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} />
      </label>

      <label className="row">
        <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Start fresh (drop private
        actions found before)
      </label>

      <h3>Option 1: explore with my session</h3>
      <form onSubmit={explore} className="stack">
        <p className="muted">
          Needs a connected browser session (above). A headless browser opens the app with your session.{' '}
          <strong>AI-guided</strong>: an LLM looks at each screen and picks the next link, tab, menu or &quot;create&quot; form to
          open, like a user. <strong>Follow links</strong>: visits the app&apos;s links, no LLM. Safety: no typing, no form is
          submitted, nothing that looks like delete, send, pay or logout is clicked, and every write call is recorded but{' '}
          <strong>not sent</strong>, so your data does not change.
        </p>
        <div className="row">
          <label>
            Mode
            <select value={mode} onChange={(e) => setMode(e.target.value as 'ai' | 'links')}>
              <option value="ai">AI-guided (LLM)</option>
              <option value="links">Follow links</option>
            </select>
          </label>
          {mode === 'ai' && (
            <label>
              Max steps
              <select value={maxSteps} onChange={(e) => setMaxSteps(Number(e.target.value))}>
                {[20, 40, 80, 150].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Pages to visit
            <select value={maxPages} onChange={(e) => setMaxPages(Number(e.target.value))}>
              {[10, 30, 60, 100].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" disabled={running}>
            Explore with my session
          </button>
        </div>
      </form>

      <h3>Option 2: upload a HAR file</h3>
      <form onSubmit={upload} className="stack">
        <p className="muted">
          Use the app in your browser with DevTools open (Network tab), then right click a request &gt; Save all as HAR. Here you
          can also do writes on purpose (create a test contact…). The file holds your cookies: it is read in memory, never stored,
          and only redacted captures are saved. Delete the file after.
        </p>
        <div className="row">
          <input type="file" accept=".har,application/json" onChange={(e) => setHar(e.target.files?.[0] ?? null)} />
          <button type="submit" disabled={running || !har}>
            Upload and discover
          </button>
        </div>
      </form>

      {error && <p className="bad">{error}</p>}
      {run && (
        <div aria-live="polite">
          <h3>
            Run: <span className={run.status === 'failed' ? 'bad' : run.status === 'succeeded' ? 'good' : ''}>{run.status}</span>
          </h3>
          <ol className="events">
            {(run.events ?? []).map((ev, i) => (
              <li key={i}>
                <code>{ev.stage}</code> {ev.message}
              </li>
            ))}
          </ol>
          {run.error && <p className="bad">{run.error}</p>}
          {run.result && (
            <>
              <p>
                <strong>{run.result.private_found}</strong> business actions found ({run.result.same_as_public} are the same as a
                public action), {run.result.noise_skipped} endpoints skipped as noise, named by {run.result.named_by}. Catalog
                version {run.result.version}:{' '}
                {Object.entries(run.result.counts)
                  .map(([k, n]) => `${k} ${n}`)
                  .join(', ')}
                .
              </p>
              <Actions product={run.result.product} />
            </>
          )}
        </div>
      )}
    </section>
  )
}
